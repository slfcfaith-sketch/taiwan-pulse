"""交通部觀光署「全台露營場資料」開放資料爬蟲模組（政府資料開放平臺 Dataset 132066）。

免金鑰官方 CSV 端點：`https://media.taiwan.net.tw/od/04_TD/全台露營場資料.csv`
預設篩選「營業中」且「符合相關法規露營場」，並採跨縣市輪詢（Round-Robin）均勻抽樣，
確保全台灣 5 大區域 × 22 縣市皆能均衡收錄合法安心的露營營區。
"""

from __future__ import annotations

import csv
import io
import logging
from collections import defaultdict
from typing import Any, Dict, List, Optional
from urllib.parse import quote_plus

from app.constants.regions import normalize_tai_char
from app.scrapers.base import BaseScraper
from app.scrapers.types import ScrapedItem

logger = logging.getLogger(__name__)

CAMPGROUNDS_CSV_URL = "https://media.taiwan.net.tw/od/04_TD/全台露營場資料.csv"


def _clean(value: Optional[str]) -> Optional[str]:
    if value is None:
        return None
    text = value.strip()
    if not text or text in {"-", "無", "無資料", "N/A"}:
        return None
    return text


def _parse_coord(value: Optional[str], *, min_val: float, max_val: float) -> Optional[float]:
    cleaned = _clean(value)
    if not cleaned:
        return None
    try:
        num = float(cleaned)
        if min_val <= num <= max_val:
            return num
    except ValueError:
        return None
    return None


def _normalize_website(raw_url: Optional[str]) -> Optional[str]:
    cleaned = _clean(raw_url)
    if not cleaned:
        return None
    if cleaned.startswith(("http://", "https://")):
        return cleaned
    if "." in cleaned and " " not in cleaned:
        return f"https://{cleaned}"
    return None


class TaiwanCampgroundScraper(BaseScraper):
    """交通部觀光署全台合法露營場開放資料爬蟲。"""

    source_name = "gov_campgrounds"

    def __init__(
        self,
        *,
        max_items: int = 160,
        only_legal: bool = True,
        only_operating: bool = True,
        csv_url: str = CAMPGROUNDS_CSV_URL,
        **kwargs: Any,
    ) -> None:
        super().__init__(**kwargs)
        self.max_items = max_items
        self.only_legal = only_legal
        self.only_operating = only_operating
        self.csv_url = csv_url

    def parse_csv_text(self, csv_text: str) -> List[ScrapedItem]:
        reader = csv.DictReader(io.StringIO(csv_text))
        grouped_by_city: Dict[str, List[ScrapedItem]] = defaultdict(list)

        for row in reader:
            name = _clean(row.get("露營場名稱"))
            if not name:
                continue

            operating_status = _clean(row.get("營業狀態")) or ""
            legal_status = _clean(row.get("符合相關法規露營場／違反相關法規露營場")) or ""

            if self.only_operating and operating_status and "營業中" not in operating_status:
                continue
            if self.only_legal and "符合" not in legal_status:
                continue

            raw_city = _clean(row.get("縣市別"))
            district = _clean(row.get("鄉/鎮/市/區"))
            address = _clean(row.get("地址"))
            lat = _parse_coord(row.get("緯度"), min_val=21.0, max_val=27.0)
            lon = _parse_coord(row.get("經度"), min_val=118.0, max_val=123.0)

            tel = _clean(row.get("電話"))
            mobile = _clean(row.get("手機"))
            phone = " / ".join(p for p in (tel, mobile) if p) or None

            website = _normalize_website(row.get("網站"))
            in_indigenous = (_clean(row.get("是否有在原民區")) or "") == "是"
            established_info = _clean(row.get("露營場設置時間"))

            if lat is not None and lon is not None:
                map_url = f"https://www.google.com/maps/search/?api=1&query={lat},{lon}"
            else:
                query = quote_plus(f"{name} {address or raw_city or ''}".strip())
                map_url = f"https://www.google.com/maps/search/?api=1&query={query}"

            tags = ["#戶外露營"]
            if "符合" in legal_status:
                tags.append("#合法露營場")
            if in_indigenous:
                tags.append("#原民區營地")

            loc_prefix = "".join(
                p for p in (normalize_tai_char(raw_city or ""), district or "") if p
            )
            desc_parts = [
                f"位於{loc_prefix}之{legal_status or '露營營區'}" if loc_prefix else (legal_status or "台灣露營營區"),
                f"營業狀態：{operating_status}" if operating_status else None,
                "位於原住民地區山林景觀區" if in_indigenous else None,
                established_info,
            ]
            raw_desc = "，".join(p for p in desc_parts if p) + "。"

            item = ScrapedItem(
                category="campgrounds",
                name=name,
                source_name=self.source_name,
                source_url=website or map_url,
                raw_city=raw_city,
                district=district,
                location_name=name,
                address=address,
                latitude=lat,
                longitude=lon,
                raw_description=raw_desc,
                tags=tags,
                extra={
                    "operating_status": operating_status or "營業中",
                    "legal_status": legal_status or "符合相關法規露營場",
                    "in_indigenous_area": in_indigenous,
                    "established_info": established_info,
                    "phone": phone,
                    "map_url": map_url,
                },
            )
            city_key = normalize_tai_char(raw_city or "其他")
            grouped_by_city[city_key].append(item)

        # 跨縣市輪詢（Round-Robin）均勻挑選，確保全台 5 大區域各縣市皆均衡涵蓋
        if not self.max_items or self.max_items <= 0:
            return [item for items in grouped_by_city.values() for item in items]

        city_keys = sorted(grouped_by_city.keys())
        # 同縣市優先排有精準經緯度與官方網站的營區
        for key in city_keys:
            grouped_by_city[key].sort(
                key=lambda it: (
                    0 if (it.latitude is not None and it.longitude is not None) else 1,
                    0 if (it.source_url and "google.com/maps" not in it.source_url) else 1,
                    it.name,
                )
            )

        selected: List[ScrapedItem] = []
        round_idx = 0
        while len(selected) < self.max_items:
            added_any = False
            for key in city_keys:
                bucket = grouped_by_city[key]
                if round_idx < len(bucket):
                    selected.append(bucket[round_idx])
                    added_any = True
                    if len(selected) >= self.max_items:
                        break
            if not added_any:
                break
            round_idx += 1

        return selected

    def fetch(self) -> List[ScrapedItem]:
        # 政府資料開放平臺官方 CSV 檔案端點，仍全程套用禮貌延遲、逾時與 tenacity 重試
        response = self.request("GET", self.csv_url, skip_robots=True)
        csv_text = response.content.decode("utf-8-sig", errors="replace")
        return self.parse_csv_text(csv_text)
