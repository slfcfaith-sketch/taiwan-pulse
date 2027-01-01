"""資料清理、去重、入庫與故障隔離管線服務。

核心職責：
1. 縣市「臺」轉「台」正規化、自動對應 5 大區域 (`region`) 與擷取行政區 (`district`)。
2. 規則式摘要（前 50 字）與特色標籤自動標記（預留 LLM 介面）。
3. 透過「分類 + 名稱 + 日期 + 地點」SHA-256 雜湊比對避免重複寫入（Upsert）。
4. 結合政府辦公日曆表自動標記週末與國定連假 (`is_weekend_holiday`)。
5. 自動下架已過期活動與市集 (`is_active = False`)。
6. 故障隔離：每個來源於獨立 try...except 執行，結果一律寫入 `crawler_logs`。
"""

from __future__ import annotations

import hashlib
import logging
from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, Iterable, List, Optional, Set, Type

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.constants.regions import (
    extract_district,
    normalize_tai_char,
    resolve_region_and_city,
)
from app.db.models import (
    Attraction,
    Campground,
    CrawlerLog,
    Event,
    FamilyHotel,
    HolidayCalendar,
    Market,
    Restaurant,
)
from app.scrapers.base import BaseScraper
from app.scrapers.types import (
    CategoryType,
    PipelineSourceReport,
    RobotsDisallowedError,
    ScrapedItem,
    SkippedSourceError,
)
from app.services.summarizer import (
    BaseContentProcessor,
    RuleBasedContentProcessor,
    get_content_processor,
)

logger = logging.getLogger(__name__)

CATEGORY_MODEL_MAP: Dict[CategoryType, Type[Any]] = {
    "markets": Market,
    "events": Event,
    "attractions": Attraction,
    "family_hotels": FamilyHotel,
    "restaurants": Restaurant,
    "campgrounds": Campground,
}


def compute_content_hash(
    *,
    category: str,
    name: str,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    city: Optional[str] = None,
    location_name: Optional[str] = None,
    address: Optional[str] = None,
) -> str:
    """依「分類 + 名稱 + 日期 + 地點」產生穩定 SHA-256 去重雜湊。"""
    norm_name = "".join(normalize_tai_char(name).lower().split())
    date_part = f"{start_date.isoformat() if start_date else ''}|{end_date.isoformat() if end_date else ''}"
    raw_loc = location_name or address or ""
    norm_loc = "".join(normalize_tai_char(raw_loc).lower().split())
    norm_city = normalize_tai_char(city or "").lower()

    canonical = f"{category}::{norm_name}::{date_part}::{norm_city}::{norm_loc}"
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def load_holiday_dates(db: Session) -> Set[date]:
    """從 holiday_calendar 讀取所有假日日期集合。"""
    rows = db.execute(
        select(HolidayCalendar.calendar_date).where(
            HolidayCalendar.is_holiday.is_(True)
        )
    ).scalars()
    return set(rows.all())


def is_range_covering_weekend_or_holiday(
    start_date: Optional[date],
    end_date: Optional[date],
    holiday_dates: Set[date],
) -> bool:
    """檢查活動期間是否涵蓋週末（週六/週日）或政府辦公日曆中的國定假日。"""
    if start_date is None and end_date is None:
        return False

    start = start_date or end_date
    end = end_date or start_date
    assert start is not None and end is not None
    if end < start:
        start, end = end, start

    # 活動橫跨超過 6 天必涵蓋至少一個週末
    if (end - start).days >= 6:
        return True

    cursor = start
    while cursor <= end:
        if cursor.weekday() >= 5 or cursor in holiday_dates:
            return True
        cursor += timedelta(days=1)
    return False


def deactivate_expired_items(
    db: Session,
    *,
    reference_date: Optional[date] = None,
) -> Dict[str, int]:
    """將已結束的市集與臨時活動自動標記為 is_active = False。"""
    today = reference_date or date.today()
    now_utc = datetime.now(timezone.utc)
    result: Dict[str, int] = {}

    for table_key, model_cls in (("markets", Market), ("events", Event)):
        stmt = (
            update(model_cls)
            .where(
                model_cls.is_active.is_(True),
                model_cls.end_date.is_not(None),
                model_cls.end_date < today,
            )
            .values(is_active=False, updated_at=now_utc)
        )
        res = db.execute(stmt)
        result[table_key] = int(res.rowcount or 0)

    db.commit()
    return result


class DataPipelineRunner:
    """管理資料清理、去重入庫與來源故障隔離的管線協調器。"""

    def __init__(
        self,
        db: Session,
        *,
        processor: Optional[BaseContentProcessor] = None,
        reference_date: Optional[date] = None,
    ) -> None:
        self.db = db
        self.processor = processor or get_content_processor()
        self.reference_date = reference_date or date.today()

    def _build_record_payload(
        self,
        item: ScrapedItem,
        holiday_dates: Set[date],
    ) -> Optional[Dict[str, Any]]:
        name = normalize_tai_char(item.name)
        if not name:
            return None

        address = normalize_tai_char(item.address) if item.address else None
        location_name = (
            normalize_tai_char(item.location_name) if item.location_name else None
        )

        # 縣市「臺→台」正規化與 5 大區域自動對應
        region, city = resolve_region_and_city(
            raw_city=item.raw_city,
            address=address or location_name,
        )
        if not region or not city:
            logger.debug(
                "[%s] 略過無法對應台灣標準縣市的資料：%s (raw_city=%s, address=%s)",
                item.source_name,
                name,
                item.raw_city,
                address,
            )
            return None

        district = (
            normalize_tai_char(item.district)
            if item.district
            else extract_district(address, city)
        )

        # 摘要與標籤處理（僅保留結構化欄位、前 50 字摘要與原始連結）
        summary = self.processor.summarize(item.raw_description, max_length=50)
        tag_corpus = " ".join(
            part
            for part in [
                name,
                item.raw_description or "",
                location_name or "",
                str(item.extra.get("ticket_info") or ""),
                str(item.extra.get("cuisine_type") or ""),
            ]
            if part
        )
        tags = self.processor.extract_tags(
            tag_corpus,
            existing_tags=item.tags,
            category=item.category,
        )

        content_hash = compute_content_hash(
            category=item.category,
            name=name,
            start_date=item.start_date,
            end_date=item.end_date,
            city=city,
            location_name=location_name,
            address=address,
        )

        # 判斷是否已過期
        is_active = True
        if item.category in ("markets", "events") and item.end_date is not None:
            if item.end_date < self.reference_date:
                is_active = False

        payload: Dict[str, Any] = {
            "name": name,
            "region": region,
            "city": city,
            "district": district,
            "location_name": location_name,
            "address": address,
            "latitude": item.latitude,
            "longitude": item.longitude,
            "summary": summary,
            "tags": tags,
            "image_url": item.image_url,
            "source_name": item.source_name,
            "source_id": item.source_id,
            "source_url": item.source_url,
            "is_active": is_active,
            "content_hash": content_hash,
        }

        extra = item.extra or {}
        if item.category == "markets":
            payload.update(
                {
                    "start_date": item.start_date,
                    "end_date": item.end_date,
                    "time_info": item.time_info,
                    "organizer": extra.get("organizer"),
                    "is_weekend_holiday": is_range_covering_weekend_or_holiday(
                        item.start_date, item.end_date, holiday_dates
                    ),
                }
            )
        elif item.category == "events":
            payload.update(
                {
                    "start_date": item.start_date,
                    "end_date": item.end_date,
                    "time_info": item.time_info,
                    "requires_registration": bool(
                        extra.get("requires_registration", False)
                    ),
                    "ticket_info": extra.get("ticket_info"),
                    "target_audience": extra.get("target_audience"),
                    "organizer": extra.get("organizer"),
                    "is_weekend_holiday": is_range_covering_weekend_or_holiday(
                        item.start_date, item.end_date, holiday_dates
                    ),
                }
            )
        elif item.category == "attractions":
            payload.update(
                {
                    "opening_hours": extra.get("opening_hours"),
                    "ticket_info": extra.get("ticket_info"),
                    "seasonal_highlights": extra.get("seasonal_highlights"),
                    "notes": extra.get("notes"),
                }
            )
        elif item.category == "family_hotels":
            facility_tags = list(extra.get("family_facility_tags") or [])
            if isinstance(self.processor, RuleBasedContentProcessor):
                facility_tags = self.processor.extract_hotel_facility_tags(
                    tag_corpus, existing_tags=facility_tags
                )
            payload.update(
                {
                    "family_facility_tags": facility_tags,
                    "price_range": extra.get("price_range"),
                    "min_price": extra.get("min_price"),
                    "max_price": extra.get("max_price"),
                    "booking_url": extra.get("booking_url") or item.source_url,
                    "phone": extra.get("phone"),
                }
            )
        elif item.category == "restaurants":
            payload.update(
                {
                    "cuisine_type": extra.get("cuisine_type"),
                    "opening_hours": extra.get("opening_hours"),
                    "signature_dishes": list(extra.get("signature_dishes") or []),
                    "map_url": extra.get("map_url"),
                    "phone": extra.get("phone"),
                }
            )
        elif item.category == "campgrounds":
            payload.update(
                {
                    "operating_status": extra.get("operating_status"),
                    "legal_status": extra.get("legal_status"),
                    "in_indigenous_area": bool(extra.get("in_indigenous_area", False)),
                    "established_info": extra.get("established_info"),
                    "map_url": extra.get("map_url"),
                    "phone": extra.get("phone"),
                }
            )

        return payload

    def ingest_items(self, items: Iterable[ScrapedItem]) -> Dict[str, int]:
        """將標準化後的 ScrapedItem 批次清理、去重並 Upsert 寫入資料庫。"""
        holiday_dates = load_holiday_dates(self.db)
        fetched = 0
        inserted = 0
        updated = 0
        skipped_invalid = 0
        seen_hashes_in_batch: Set[str] = set()

        for item in items:
            fetched += 1
            payload = self._build_record_payload(item, holiday_dates)
            if payload is None:
                skipped_invalid += 1
                continue

            content_hash = payload["content_hash"]
            if content_hash in seen_hashes_in_batch:
                continue
            seen_hashes_in_batch.add(content_hash)

            model_cls = CATEGORY_MODEL_MAP[item.category]
            existing = self.db.execute(
                select(model_cls).where(model_cls.content_hash == content_hash)
            ).scalar_one_or_none()

            if existing is None:
                self.db.add(model_cls(**payload))
                inserted += 1
            else:
                for key, value in payload.items():
                    if key in ("content_hash", "created_at"):
                        continue
                    setattr(existing, key, value)
                existing.updated_at = datetime.now(timezone.utc)
                updated += 1

        self.db.commit()
        return {
            "fetched": fetched,
            "inserted": inserted,
            "updated": updated,
            "skipped_invalid": skipped_invalid,
        }

    def record_log(self, report: PipelineSourceReport) -> CrawlerLog:
        """將單一來源執行結果寫入 crawler_logs。"""
        log = CrawlerLog(
            source_name=report.source_name,
            status=report.status,
            items_fetched=report.items_fetched,
            items_inserted=report.items_inserted,
            items_updated=report.items_updated,
            error_message=report.error_message,
            executed_at=datetime.now(timezone.utc),
        )
        self.db.add(log)
        self.db.commit()
        return log

    def run_scraper(self, scraper: BaseScraper) -> PipelineSourceReport:
        """在獨立故障隔離邊界內執行單一爬蟲並寫入 crawler_logs。"""
        source_name = scraper.source_name
        try:
            with scraper:
                items = scraper.fetch()
            stats = self.ingest_items(items)
            report = PipelineSourceReport(
                source_name=source_name,
                status="success",
                items_fetched=stats["fetched"],
                items_inserted=stats["inserted"],
                items_updated=stats["updated"],
            )
        except (SkippedSourceError, RobotsDisallowedError) as exc:
            self.db.rollback()
            logger.info("[%s] 略過執行：%s", source_name, exc)
            report = PipelineSourceReport(
                source_name=source_name,
                status="skipped",
                error_message=str(exc),
            )
        except Exception as exc:
            self.db.rollback()
            logger.exception("[%s] 執行失敗（已隔離故障）：%s", source_name, exc)
            report = PipelineSourceReport(
                source_name=source_name,
                status="failed",
                error_message=f"{type(exc).__name__}: {exc}",
            )

        self.record_log(report)
        return report

    def run_all(self, scrapers: Iterable[BaseScraper]) -> List[PipelineSourceReport]:
        """循序執行多個爬蟲來源，單點失敗不影響其餘來源，最後自動下架過期活動。"""
        reports: List[PipelineSourceReport] = []
        for scraper in scrapers:
            reports.append(self.run_scraper(scraper))
        deactivate_expired_items(self.db, reference_date=self.reference_date)
        return reports
