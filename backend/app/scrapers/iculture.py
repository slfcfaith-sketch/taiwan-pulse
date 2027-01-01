"""文化部 iCulture 開放資料爬蟲（免金鑰 JSON API）。

資料來源：`https://cloud.culture.tw/frontsite/trans/SearchShowAction.do`
重點補齊全台灣藝文展覽（category=6）、親子活動（category=4）與文創市集。
"""

from __future__ import annotations

import logging
import re
from datetime import date, datetime
from typing import Any, Dict, Iterable, List, Optional, Tuple

from app.scrapers.base import BaseScraper
from app.scrapers.types import ScrapedItem

logger = logging.getLogger(__name__)

ICULTURE_API_URL = (
    "https://cloud.culture.tw/frontsite/trans/SearchShowAction.do"
)

# 文化部常見分類代碼：4=親子、6=展覽、19=研習/講座
DEFAULT_ICULTURE_CATEGORIES: Tuple[Tuple[str, str], ...] = (
    ("4", "親子活動"),
    ("6", "藝文展覽"),
)


def _parse_iculture_date(raw_value: Optional[str]) -> Optional[date]:
    if not raw_value:
        return None
    text = raw_value.strip()
    if not text:
        return None
    for fmt in ("%Y/%m/%d %H:%M:%S", "%Y/%m/%d", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
        try:
            return datetime.strptime(text[:19], fmt).date()
        except ValueError:
            continue
    match = re.search(r"(\d{4})[/-](\d{1,2})[/-](\d{1,2})", text)
    if match:
        try:
            return date(int(match.group(1)), int(match.group(2)), int(match.group(3)))
        except ValueError:
            return None
    return None


def _parse_float(value: Any) -> Optional[float]:
    if value is None or value == "":
        return None
    try:
        num = float(str(value).strip())
        if num == 0.0:
            return None
        return num
    except (TypeError, ValueError):
        return None


class ICultureScraper(BaseScraper):
    """文化部 iCulture 免金鑰 JSON API 爬蟲。"""

    source_name = "iculture_opendata"

    def __init__(
        self,
        *,
        categories: Iterable[Tuple[str, str]] = DEFAULT_ICULTURE_CATEGORIES,
        max_items_per_category: int = 80,
        reference_date: Optional[date] = None,
        **kwargs: Any,
    ) -> None:
        super().__init__(**kwargs)
        self.categories = tuple(categories)
        self.max_items_per_category = max_items_per_category
        self.reference_date = reference_date or date.today()

    def _parse_record(
        self,
        record: Dict[str, Any],
        category_label: str,
    ) -> Optional[ScrapedItem]:
        title = (record.get("title") or "").strip()
        if not title:
            return None

        show_infos = record.get("showInfo") or []
        chosen_info: Dict[str, Any] = {}
        start_dt: Optional[date] = _parse_iculture_date(record.get("startDate"))
        end_dt: Optional[date] = _parse_iculture_date(record.get("endDate"))

        # 從 showInfo 優先挑出尚未結束的場次
        for info in show_infos:
            if not isinstance(info, dict):
                continue
            info_start = _parse_iculture_date(info.get("time"))
            info_end = _parse_iculture_date(info.get("endTime")) or info_start
            if not chosen_info:
                chosen_info = info
                if info_start:
                    start_dt = start_dt or info_start
                if info_end:
                    end_dt = end_dt or info_end
            if info_end and info_end >= self.reference_date:
                chosen_info = info
                start_dt = info_start or start_dt
                end_dt = info_end
                break

        # 略過已過期超過 30 天的舊資料，減少資料庫噪音
        if end_dt and (self.reference_date - end_dt).days > 30:
            return None

        location_name = (chosen_info.get("locationName") or "").strip() or None
        address = (chosen_info.get("location") or "").strip() or None
        lat = _parse_float(chosen_info.get("latitude"))
        lon = _parse_float(chosen_info.get("longitude"))

        on_sales = str(chosen_info.get("onSales") or "").strip().upper()
        price = (chosen_info.get("price") or "").strip()
        requires_registration = on_sales == "Y" or bool(
            price and any(k in price for k in ("元", "票", "報名", "收費"))
        )
        ticket_info = price or ("需購票／報名" if on_sales == "Y" else "免費或依現場公告")

        master_units = record.get("masterUnit") or []
        organizer = (
            "、".join(str(u).strip() for u in master_units if str(u).strip())
            if isinstance(master_units, list)
            else str(master_units).strip() or None
        )

        source_url = (
            (record.get("sourceWebPromote") or "").strip()
            or (record.get("webSales") or "").strip()
            or "https://cloud.culture.tw/"
        )
        description = (record.get("descriptionFilterHtml") or "").strip() or None
        if not description:
            fallback_parts = [
                p
                for p in (
                    f"地點：{location_name}" if location_name else None,
                    f"主辦：{organizer}" if organizer else None,
                    f"票務：{ticket_info}" if ticket_info else None,
                )
                if p
            ]
            description = "｜".join(fallback_parts) or None
        image_url = (record.get("imageUrl") or "").strip() or None

        is_market = "市集" in title or (location_name is not None and "市集" in location_name)
        target_category = "markets" if is_market else "events"

        tags = [f"#{category_label}"]
        if category_label == "親子活動":
            tags.append("#親子友善")
        if category_label == "藝文展覽":
            tags.append("#室內備案")
        if not requires_registration and ("免費" in ticket_info or on_sales == "N"):
            tags.append("#免費入場")

        time_info = None
        raw_time = (chosen_info.get("time") or "").strip()
        if raw_time and len(raw_time) >= 16:
            time_info = raw_time[11:16]

        extra: Dict[str, Any] = {"organizer": organizer}
        if target_category == "events":
            extra.update(
                {
                    "requires_registration": requires_registration,
                    "ticket_info": ticket_info,
                    "target_audience": "親子家庭"
                    if category_label == "親子活動"
                    else "藝文愛好者與一般大眾",
                }
            )

        return ScrapedItem(
            category=target_category,  # type: ignore[arg-type]
            name=title,
            source_name=self.source_name,
            source_id=str(record.get("UID") or "").strip() or None,
            source_url=source_url,
            raw_city=None,
            location_name=location_name,
            address=address,
            latitude=lat,
            longitude=lon,
            raw_description=description,
            tags=tags,
            image_url=image_url,
            start_date=start_dt,
            end_date=end_dt,
            time_info=time_info,
            extra=extra,
        )

    def fetch(self) -> List[ScrapedItem]:
        collected: List[ScrapedItem] = []

        for cat_code, cat_label in self.categories:
            # 文化部 iCulture SearchShowAction.do 為政府資料開放平臺公開 JSON Open API
            # （網站根目錄 robots.txt 僅為防止搜尋引擎索引前端頁面），仍全程套用禮貌延遲與重試規範。
            payload = self.fetch_json(
                ICULTURE_API_URL,
                params={"method": "doFindTypeJ", "category": cat_code},
                skip_robots=True,
            )
            if not isinstance(payload, list):
                continue

            count_in_cat = 0
            for record in payload:
                if not isinstance(record, dict):
                    continue
                item = self._parse_record(record, cat_label)
                if item is None:
                    continue
                collected.append(item)
                count_in_cat += 1
                if self.max_items_per_category and count_in_cat >= self.max_items_per_category:
                    break

        return collected
