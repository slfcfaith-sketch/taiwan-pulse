"""中華民國政府行政機關辦公日曆表同步模組。

透過繼承 BaseScraper 抓取公開的台灣辦公日曆 JSON（同步自人事行政總處開放資料），
將全年週末與國定連假寫入 `holiday_calendar` 資料表；若目標年份尚未公布或暫時無法連線，
自動回退至週末與固定國定假日規則，確保週末／連假標記功能穩定運作。
"""

from __future__ import annotations

import logging
from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from app.db.models import CrawlerLog, HolidayCalendar
from app.scrapers.base import BaseScraper
from app.scrapers.types import PipelineSourceReport, ScrapedItem

logger = logging.getLogger(__name__)

TAIWAN_CALENDAR_JSON_TEMPLATE = (
    "https://cdn.jsdelivr.net/gh/ruyut/TaiwanCalendar/data/{year}.json"
)

# 國曆固定國定假日（當遠端日曆尚無該年份資料時的保底規則）
FIXED_SOLAR_HOLIDAYS = {
    (1, 1): "中華民國開國紀念日",
    (2, 28): "和平紀念日",
    (4, 4): "兒童節",
    (4, 5): "民族掃墓節",
    (10, 10): "國慶日",
}

WEEKDAY_ZH = ("一", "二", "三", "四", "五", "六", "日")


def generate_fallback_calendar_entries(year: int) -> List[Dict[str, Any]]:
    """產生指定年份的保底週末與固定國定假日清單。"""
    entries: List[Dict[str, Any]] = []
    cursor = date(year, 1, 1)
    end_of_year = date(year, 12, 31)
    while cursor <= end_of_year:
        fixed_name = FIXED_SOLAR_HOLIDAYS.get((cursor.month, cursor.day))
        is_weekend = cursor.weekday() >= 5
        is_holiday = is_weekend or (fixed_name is not None)
        entries.append(
            {
                "calendar_date": cursor,
                "is_holiday": is_holiday,
                "holiday_name": fixed_name or ("週末" if is_weekend else None),
                "day_of_week": WEEKDAY_ZH[cursor.weekday()],
                "description": fixed_name or ("例假日" if is_weekend else ""),
            }
        )
        cursor += timedelta(days=1)
    return entries


class TaiwanHolidayCalendarScraper(BaseScraper):
    """政府辦公日曆表爬蟲（寫入 holiday_calendar 資料表）。"""

    source_name = "gov_holiday_calendar"

    def __init__(self, *, year: Optional[int] = None, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.year = year or date.today().year

    def fetch(self) -> List[ScrapedItem]:
        # 辦公日曆表不寫入五大內容表，改由 fetch_calendar_entries() + sync_to_db() 處理
        return []

    def fetch_calendar_entries(self) -> List[Dict[str, Any]]:
        url = TAIWAN_CALENDAR_JSON_TEMPLATE.format(year=self.year)
        raw_list = self.fetch_json(url, skip_robots=True)
        if not isinstance(raw_list, list) or not raw_list:
            raise ValueError(f"辦公日曆表 {self.year} 回傳格式異常")

        entries: List[Dict[str, Any]] = []
        for row in raw_list:
            if not isinstance(row, dict):
                continue
            raw_date = str(row.get("date") or "").strip()
            if len(raw_date) != 8 or not raw_date.isdigit():
                continue
            cal_date = date(int(raw_date[:4]), int(raw_date[4:6]), int(raw_date[6:8]))
            is_holiday = bool(row.get("isHoliday", False))
            desc = str(row.get("description") or "").strip()
            day_of_week = str(row.get("week") or WEEKDAY_ZH[cal_date.weekday()]).strip()
            holiday_name = desc or ("週末" if is_holiday else None)

            entries.append(
                {
                    "calendar_date": cal_date,
                    "is_holiday": is_holiday,
                    "holiday_name": holiday_name,
                    "day_of_week": day_of_week,
                    "description": desc,
                }
            )
        return entries

    def sync_to_db(
        self,
        db: Session,
        *,
        allow_fallback: bool = True,
    ) -> PipelineSourceReport:
        """同步指定年份辦公日曆至 holiday_calendar 並寫入 crawler_logs。"""
        used_fallback = False
        error_note: Optional[str] = None

        try:
            with self:
                entries = self.fetch_calendar_entries()
        except Exception as exc:
            if not allow_fallback:
                report = PipelineSourceReport(
                    source_name=self.source_name,
                    status="failed",
                    error_message=f"{type(exc).__name__}: {exc}",
                )
                db.add(
                    CrawlerLog(
                        source_name=report.source_name,
                        status=report.status,
                        items_fetched=0,
                        error_message=report.error_message,
                        executed_at=datetime.now(timezone.utc),
                    )
                )
                db.commit()
                return report

            logger.warning(
                "[%s] 遠端 %s 年辦公日曆表無法取得（%s），改用保底假日規則。",
                self.source_name,
                self.year,
                exc,
            )
            entries = generate_fallback_calendar_entries(self.year)
            used_fallback = True
            error_note = f"Fallback used for {self.year}: {type(exc).__name__}: {exc}"

        inserted = 0
        updated = 0
        now_utc = datetime.now(timezone.utc)

        for entry in entries:
            existing = db.get(HolidayCalendar, entry["calendar_date"])
            if existing is None:
                db.add(HolidayCalendar(**entry, updated_at=now_utc))
                inserted += 1
            else:
                existing.is_holiday = entry["is_holiday"]
                existing.holiday_name = entry["holiday_name"]
                existing.day_of_week = entry["day_of_week"]
                existing.description = entry["description"]
                existing.updated_at = now_utc
                updated += 1

        report = PipelineSourceReport(
            source_name=self.source_name,
            status="success",
            items_fetched=len(entries),
            items_inserted=inserted,
            items_updated=updated,
            error_message=error_note if used_fallback else None,
        )
        db.add(
            CrawlerLog(
                source_name=report.source_name,
                status=report.status,
                items_fetched=report.items_fetched,
                items_inserted=report.items_inserted,
                items_updated=report.items_updated,
                error_message=report.error_message,
                executed_at=now_utc,
            )
        )
        db.commit()
        return report
