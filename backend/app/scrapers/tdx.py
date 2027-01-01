"""TDX 觀光資訊 V2.0 API 爬蟲模組（景點、餐飲、親子飯店、活動）。

嚴格使用 V2.0 API（不使用已下架的 V1.0），並透過 `.env` 中的
`TDX_CLIENT_ID` 與 `TDX_CLIENT_SECRET` 取得 OAuth2 Access Token。
"""

from __future__ import annotations

import logging
import re
import threading
import time
from datetime import date, datetime
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import quote_plus

from app.config import settings
from app.scrapers.base import BaseScraper
from app.scrapers.types import ScrapedItem, SkippedSourceError

logger = logging.getLogger(__name__)

TDX_TOKEN_URL = (
    "https://tdx.transportdata.tw/auth/realms/TDXConnect/protocol/openid-connect/token"
)
TDX_V2_TOURISM_BASE = "https://tdx.transportdata.tw/api/basic/v2/Tourism"

_PLACEHOLDER_SECRETS = {
    "",
    "your_tdx_client_id_here",
    "your_tdx_client_secret_here",
}

_FAMILY_HOTEL_KEYWORDS = (
    "親子",
    "兒童",
    "遊戲室",
    "溜滑梯",
    "球池",
    "沙坑",
    "泳池",
    "戲水",
    "溫泉",
    "家庭",
    "渡假",
    "度假",
    "農場",
    "樂園",
    "嬰兒",
)


def _parse_iso_date(raw_value: Optional[str]) -> Optional[date]:
    if not raw_value:
        return None
    text = raw_value.strip()
    if not text:
        return None
    try:
        # 處理 2026-05-01T00:00:00+08:00 或 2026-05-01
        if "T" in text:
            return datetime.fromisoformat(text.replace("Z", "+00:00")).date()
        return date.fromisoformat(text[:10])
    except ValueError:
        match = re.search(r"(\d{4})[-/](\d{1,2})[-/](\d{1,2})", text)
        if match:
            try:
                return date(
                    int(match.group(1)),
                    int(match.group(2)),
                    int(match.group(3)),
                )
            except ValueError:
                return None
    return None


def _extract_tdx_coords(record: Dict[str, Any]) -> Tuple[Optional[float], Optional[float]]:
    pos = record.get("Position") or {}
    lat = pos.get("PositionLat")
    lon = pos.get("PositionLon")
    try:
        lat_f = float(lat) if lat is not None else None
        lon_f = float(lon) if lon is not None else None
        if lat_f == 0.0 and lon_f == 0.0:
            return None, None
        return lat_f, lon_f
    except (TypeError, ValueError):
        return None, None


def _extract_tdx_image(record: Dict[str, Any]) -> Optional[str]:
    pic = record.get("Picture") or {}
    for key in ("PictureUrl1", "PictureUrl2", "PictureUrl3"):
        url = pic.get(key)
        if url and isinstance(url, str) and url.strip():
            return url.strip()
    return None


def _clean_optional_str(value: Any) -> Optional[str]:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


class TDXBaseScraper(BaseScraper):
    """TDX V2.0 共用 OAuth2 驗證與查詢基底類別。"""

    endpoint_path: str = ""
    _token_lock = threading.Lock()
    _cached_token: Optional[str] = None
    _token_expires_at: float = 0.0

    def __init__(
        self,
        *,
        client_id: Optional[str] = None,
        client_secret: Optional[str] = None,
        top: int = 120,
        city_tdx_code: Optional[str] = None,
        **kwargs: Any,
    ) -> None:
        super().__init__(**kwargs)
        self.client_id = (
            client_id if client_id is not None else settings.tdx_client_id
        ).strip()
        self.client_secret = (
            client_secret if client_secret is not None else settings.tdx_client_secret
        ).strip()
        self.top = top
        self.city_tdx_code = city_tdx_code

    @classmethod
    def reset_token_cache(cls) -> None:
        with cls._token_lock:
            cls._cached_token = None
            cls._token_expires_at = 0.0

    def _has_valid_credentials(self) -> bool:
        return (
            self.client_id not in _PLACEHOLDER_SECRETS
            and self.client_secret not in _PLACEHOLDER_SECRETS
        )

    def get_access_token(self) -> str:
        if not self._has_valid_credentials():
            raise SkippedSourceError(
                "尚未於 .env 配置有效的 TDX_CLIENT_ID / TDX_CLIENT_SECRET，略過 TDX V2.0 抓取。"
            )

        with self._token_lock:
            now = time.monotonic()
            if self._cached_token and now < self._token_expires_at - 60:
                return self._cached_token

            response = self.request(
                "POST",
                TDX_TOKEN_URL,
                data={
                    "grant_type": "client_credentials",
                    "client_id": self.client_id,
                    "client_secret": self.client_secret,
                },
                headers={"Content-Type": "application/x-www-form-urlencoded"},
                skip_robots=True,
            )
            token_payload = response.json()
            access_token = token_payload.get("access_token")
            if not access_token:
                raise RuntimeError("TDX OAuth2 回應缺少 access_token")

            expires_in = float(token_payload.get("expires_in", 86400))
            TDXBaseScraper._cached_token = access_token
            TDXBaseScraper._token_expires_at = time.monotonic() + expires_in
            return access_token

    def fetch_tdx_records(self) -> List[Dict[str, Any]]:
        token = self.get_access_token()
        url = f"{TDX_V2_TOURISM_BASE}/{self.endpoint_path}"
        if self.city_tdx_code:
            url = f"{url}/{self.city_tdx_code}"

        params: Dict[str, Any] = {"$format": "JSON"}
        if self.top and self.top > 0:
            params["$top"] = self.top

        data = self.fetch_json(
            url,
            params=params,
            headers={"Authorization": f"Bearer {token}"},
            skip_robots=True,
        )
        if isinstance(data, list):
            return data
        return []


class TDXActivityScraper(TDXBaseScraper):
    """TDX V2.0 觀光活動 API -> 分流寫入 events / markets。"""

    source_name = "tdx_v2_activity"
    endpoint_path = "Activity"

    def fetch(self) -> List[ScrapedItem]:
        records = self.fetch_tdx_records()
        items: List[ScrapedItem] = []

        for rec in records:
            name = _clean_optional_str(rec.get("ActivityName"))
            if not name:
                continue

            lat, lon = _extract_tdx_coords(rec)
            start_dt = _parse_iso_date(rec.get("StartTime"))
            end_dt = _parse_iso_date(rec.get("EndTime")) or start_dt
            description = _clean_optional_str(rec.get("Description"))
            charge = _clean_optional_str(rec.get("Charge"))
            website = _clean_optional_str(rec.get("WebsiteUrl"))
            location = _clean_optional_str(rec.get("Location"))
            address = _clean_optional_str(rec.get("Address"))
            organizer = _clean_optional_str(rec.get("Organizer"))

            raw_tags = [
                t
                for t in (
                    _clean_optional_str(rec.get("Class1")),
                    _clean_optional_str(rec.get("Class2")),
                )
                if t
            ]
            is_market = "市集" in name or any("市集" in t for t in raw_tags)
            category = "markets" if is_market else "events"

            extra: Dict[str, Any] = {"organizer": organizer}
            if category == "events":
                requires_reg = bool(
                    charge and any(k in charge for k in ("報名", "購票", "元", "收費"))
                )
                extra.update(
                    {
                        "requires_registration": requires_reg,
                        "ticket_info": charge,
                        "target_audience": "親子與大眾"
                        if ("親子" in name or (description and "親子" in description))
                        else "一般大眾",
                    }
                )

            items.append(
                ScrapedItem(
                    category=category,  # type: ignore[arg-type]
                    name=name,
                    source_name=self.source_name,
                    source_id=_clean_optional_str(rec.get("ActivityID")),
                    source_url=website,
                    raw_city=_clean_optional_str(rec.get("City")),
                    location_name=location,
                    address=address,
                    latitude=lat,
                    longitude=lon,
                    raw_description=description,
                    tags=raw_tags,
                    image_url=_extract_tdx_image(rec),
                    start_date=start_dt,
                    end_date=end_dt,
                    time_info=_clean_optional_str(rec.get("Cycle")),
                    extra=extra,
                )
            )

        return items


class TDXScenicSpotScraper(TDXBaseScraper):
    """TDX V2.0 觀光景點 API -> attractions。"""

    source_name = "tdx_v2_scenic_spot"
    endpoint_path = "ScenicSpot"

    def fetch(self) -> List[ScrapedItem]:
        records = self.fetch_tdx_records()
        items: List[ScrapedItem] = []

        for rec in records:
            name = _clean_optional_str(rec.get("ScenicSpotName"))
            if not name:
                continue

            lat, lon = _extract_tdx_coords(rec)
            description = _clean_optional_str(
                rec.get("DescriptionDetail") or rec.get("Description")
            )
            raw_tags = [
                t
                for t in (
                    _clean_optional_str(rec.get("Class1")),
                    _clean_optional_str(rec.get("Class2")),
                    _clean_optional_str(rec.get("Class3")),
                )
                if t
            ]
            seasonal = None
            if description:
                for kw in ("櫻花", "桐花", "楓葉", "落羽松", "螢火蟲", "繡球花", "花海", "季節"):
                    if kw in description:
                        seasonal = f"含{kw}季節特色，出發前建議確認當季花況與開放資訊"
                        break

            items.append(
                ScrapedItem(
                    category="attractions",
                    name=name,
                    source_name=self.source_name,
                    source_id=_clean_optional_str(rec.get("ScenicSpotID")),
                    source_url=_clean_optional_str(rec.get("WebsiteUrl")),
                    raw_city=_clean_optional_str(rec.get("City")),
                    location_name=name,
                    address=_clean_optional_str(rec.get("Address")),
                    latitude=lat,
                    longitude=lon,
                    raw_description=description,
                    tags=raw_tags,
                    image_url=_extract_tdx_image(rec),
                    extra={
                        "opening_hours": _clean_optional_str(rec.get("OpenTime")),
                        "ticket_info": _clean_optional_str(rec.get("TicketInfo")),
                        "seasonal_highlights": seasonal,
                        "notes": _clean_optional_str(rec.get("Remarks")),
                    },
                )
            )

        return items


class TDXHotelScraper(TDXBaseScraper):
    """TDX V2.0 旅宿 API -> 篩選與標記親子飯店寫入 family_hotels。"""

    source_name = "tdx_v2_family_hotel"
    endpoint_path = "Hotel"

    def __init__(self, *, only_family_friendly: bool = True, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.only_family_friendly = only_family_friendly

    def fetch(self) -> List[ScrapedItem]:
        records = self.fetch_tdx_records()
        items: List[ScrapedItem] = []

        for rec in records:
            name = _clean_optional_str(rec.get("HotelName"))
            if not name:
                continue

            description = _clean_optional_str(rec.get("Description"))
            service_info = _clean_optional_str(rec.get("ServiceInfo"))
            spec = _clean_optional_str(rec.get("Spec"))
            grade = _clean_optional_str(rec.get("Grade"))
            hotel_class = _clean_optional_str(rec.get("Class"))

            combined = " ".join(
                part
                for part in (name, description, service_info, spec, hotel_class)
                if part
            )
            is_family_match = any(kw in combined for kw in _FAMILY_HOTEL_KEYWORDS)
            if self.only_family_friendly and not is_family_match:
                continue

            lat, lon = _extract_tdx_coords(rec)
            raw_tags = [t for t in (hotel_class, grade) if t]
            if is_family_match:
                raw_tags.append("#親子友善")

            website = _clean_optional_str(rec.get("WebsiteUrl"))
            price_range = spec if spec and len(spec) <= 80 else "依房型與淡旺季公告"

            items.append(
                ScrapedItem(
                    category="family_hotels",
                    name=name,
                    source_name=self.source_name,
                    source_id=_clean_optional_str(rec.get("HotelID")),
                    source_url=website,
                    raw_city=_clean_optional_str(rec.get("City")),
                    location_name=name,
                    address=_clean_optional_str(rec.get("Address")),
                    latitude=lat,
                    longitude=lon,
                    raw_description=description or service_info,
                    tags=raw_tags,
                    image_url=_extract_tdx_image(rec),
                    extra={
                        "family_facility_tags": [],
                        "price_range": price_range,
                        "booking_url": website,
                        "phone": _clean_optional_str(rec.get("Phone")),
                    },
                )
            )

        return items


class TDXRestaurantScraper(TDXBaseScraper):
    """TDX V2.0 餐飲 API -> restaurants。"""

    source_name = "tdx_v2_restaurant"
    endpoint_path = "Restaurant"

    def fetch(self) -> List[ScrapedItem]:
        records = self.fetch_tdx_records()
        items: List[ScrapedItem] = []

        for rec in records:
            name = _clean_optional_str(rec.get("RestaurantName"))
            if not name:
                continue

            lat, lon = _extract_tdx_coords(rec)
            address = _clean_optional_str(rec.get("Address"))
            cuisine_type = _clean_optional_str(rec.get("Class"))
            description = _clean_optional_str(rec.get("Description"))

            if lat is not None and lon is not None:
                map_url = f"https://www.google.com/maps/search/?api=1&query={lat},{lon}"
            else:
                query = quote_plus(f"{name} {address or ''}".strip())
                map_url = f"https://www.google.com/maps/search/?api=1&query={query}"

            raw_tags = [cuisine_type] if cuisine_type else []

            items.append(
                ScrapedItem(
                    category="restaurants",
                    name=name,
                    source_name=self.source_name,
                    source_id=_clean_optional_str(rec.get("RestaurantID")),
                    source_url=_clean_optional_str(rec.get("WebsiteUrl")) or map_url,
                    raw_city=_clean_optional_str(rec.get("City")),
                    location_name=name,
                    address=address,
                    latitude=lat,
                    longitude=lon,
                    raw_description=description,
                    tags=raw_tags,
                    image_url=_extract_tdx_image(rec),
                    extra={
                        "cuisine_type": cuisine_type,
                        "opening_hours": _clean_optional_str(rec.get("OpenTime")),
                        "signature_dishes": [],
                        "map_url": map_url,
                        "phone": _clean_optional_str(rec.get("Phone")),
                    },
                )
            )

        return items
