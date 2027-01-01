"""TDX 觀光資訊 V2.0 OData API 爬蟲模組（景點、餐飲、親子飯店、活動）。

嚴格採用交通部觀光署「觀光資料標準 V2.0」OData 端點：
  `https://tdx.transportdata.tw/api/tourism/service/odata/V2/Tourism/{Event,Attraction,Hotel,Restaurant}`
（不使用已於 2025/12/31 下架的舊版 V1.0 `/api/basic/v2/Tourism/*` 端點），
並透過 `.env` 中的 `TDX_CLIENT_ID` 與 `TDX_CLIENT_SECRET` 取得 OAuth2 Access Token。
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
TDX_V2_TOURISM_BASE = (
    "https://tdx.transportdata.tw/api/tourism/service/odata/V2/Tourism"
)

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


def _clean_optional_str(value: Any) -> Optional[str]:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _extract_coords(record: Dict[str, Any]) -> Tuple[Optional[float], Optional[float]]:
    lat = record.get("PositionLat")
    lon = record.get("PositionLon")
    if lat is None or lon is None:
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


def _extract_postal_address(
    record: Dict[str, Any]
) -> Tuple[Optional[str], Optional[str], Optional[str]]:
    """從新版 V2.0 PostalAddress 擷取 (city, district, full_address)。"""
    postal = record.get("PostalAddress")
    if isinstance(postal, dict):
        city = _clean_optional_str(postal.get("City"))
        town = _clean_optional_str(postal.get("Town"))
        street = _clean_optional_str(postal.get("StreetAddress"))
        parts = [p for p in (city, town, street) if p]
        full_addr = "".join(parts) if parts else None
        return city, town, full_addr

    # 兼容平鋪欄位
    return (
        _clean_optional_str(record.get("City")),
        None,
        _clean_optional_str(record.get("Address")),
    )


def _extract_image_url(record: Dict[str, Any]) -> Optional[str]:
    images = record.get("Images")
    if isinstance(images, list):
        for img in images:
            if isinstance(img, dict):
                url = _clean_optional_str(img.get("URL") or img.get("Url"))
                if url:
                    return url
    pic = record.get("Picture") or {}
    for key in ("PictureUrl1", "PictureUrl2", "PictureUrl3"):
        url = _clean_optional_str(pic.get(key))
        if url:
            return url
    return None


def _extract_phone(record: Dict[str, Any]) -> Optional[str]:
    phones = record.get("Telephones")
    if isinstance(phones, list):
        for item in phones:
            if isinstance(item, dict):
                tel = _clean_optional_str(item.get("Tel"))
                if tel:
                    ext = _clean_optional_str(item.get("Ext"))
                    return f"{tel} #{ext}" if ext else tel
    return _clean_optional_str(record.get("Phone"))


def _extract_organizer(record: Dict[str, Any]) -> Optional[str]:
    orgs = record.get("Organizations")
    if isinstance(orgs, list):
        names = [
            _clean_optional_str(o.get("Name"))
            for o in orgs
            if isinstance(o, dict) and _clean_optional_str(o.get("Name"))
        ]
        if names:
            return "、".join(n for n in names if n)[:180]
    return _clean_optional_str(record.get("Organizer"))


def _extract_first_url(record: Dict[str, Any], list_key: str) -> Optional[str]:
    values = record.get(list_key)
    if isinstance(values, list):
        for val in values:
            cleaned = _clean_optional_str(val)
            if cleaned and cleaned.startswith("http"):
                return cleaned
    return None


TDX_MAX_PAGE_SIZE = 500


class TDXBaseScraper(BaseScraper):
    """TDX 觀光資料標準 V2.0 OData 共用 OAuth2 驗證與安全分頁查詢基底類別。"""

    endpoint_path: str = ""
    _token_lock = threading.Lock()
    _cached_token: Optional[str] = None
    _token_expires_at: float = 0.0

    def __init__(
        self,
        *,
        client_id: Optional[str] = None,
        client_secret: Optional[str] = None,
        top: int = 80,
        fetch_pool_size: Optional[int] = None,
        skip_offsets: Optional[List[int]] = None,
        city_filter: Optional[str] = None,
        odata_filter: Optional[str] = None,
        odata_orderby: Optional[str] = None,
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
        self.fetch_pool_size = fetch_pool_size
        self.skip_offsets = skip_offsets
        self.city_filter = city_filter
        self.odata_filter = odata_filter
        self.odata_orderby = odata_orderby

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

        filters: List[str] = []
        if self.city_filter:
            filters.append(f"PostalAddress/City eq '{self.city_filter}'")
        if self.odata_filter:
            filters.append(self.odata_filter)
        base_params: Dict[str, Any] = {}
        if filters:
            base_params["$filter"] = " and ".join(filters)
        if self.odata_orderby:
            base_params["$orderby"] = self.odata_orderby

        headers = {"Authorization": f"Bearer {token}"}

        def _fetch_page(page_top: int, skip: int = 0) -> List[Dict[str, Any]]:
            params = dict(base_params)
            params["$top"] = min(page_top, TDX_MAX_PAGE_SIZE)
            if skip > 0:
                params["$skip"] = skip
            data = self.fetch_json(
                url,
                params=params,
                headers=headers,
                skip_robots=True,
            )
            if isinstance(data, dict) and isinstance(data.get("value"), list):
                return data["value"]
            if isinstance(data, list):
                return data
            return []

        # 模式 A：指定多組跨區段 $skip 位移抽樣（涵蓋全台各地排序區段）
        if self.skip_offsets:
            all_records: List[Dict[str, Any]] = []
            for offset in self.skip_offsets:
                batch = _fetch_page(TDX_MAX_PAGE_SIZE, skip=offset)
                all_records.extend(batch)
                if len(batch) < TDX_MAX_PAGE_SIZE and offset == 0:
                    break
            return all_records

        # 模式 B：依 fetch_pool_size / top 自動進行 $top <= 500 循序分頁
        target_total = self.fetch_pool_size or self.top or TDX_MAX_PAGE_SIZE
        if target_total <= TDX_MAX_PAGE_SIZE:
            return _fetch_page(target_total, skip=0)

        collected: List[Dict[str, Any]] = []
        skip = 0
        while len(collected) < target_total:
            remaining = target_total - len(collected)
            page_size = min(remaining, TDX_MAX_PAGE_SIZE)
            batch = _fetch_page(page_size, skip=skip)
            if not batch:
                break
            collected.extend(batch)
            if len(batch) < page_size:
                break
            skip += len(batch)
        return collected

    @staticmethod
    def balance_across_cities(
        items: List[ScrapedItem],
        max_items: Optional[int],
    ) -> List[ScrapedItem]:
        """跨台灣 22 縣市輪詢（Round-Robin）均衡篩選，優先保留含座標、圖片與描述的高品質項目。"""
        if not max_items or max_items <= 0 or len(items) <= max_items:
            return items

        from collections import defaultdict
        from app.constants.regions import normalize_city

        buckets: Dict[str, List[ScrapedItem]] = defaultdict(list)
        for it in items:
            city_key = normalize_city(it.raw_city, it.address) or "其他"
            buckets[city_key].append(it)

        def _quality_rank(it: ScrapedItem) -> Tuple[int, int, int, int, str]:
            has_coords = 0 if (it.latitude is not None and it.longitude is not None) else 1
            has_img = 0 if it.image_url else 1
            has_desc = 0 if (it.raw_description and len(it.raw_description) >= 25) else 1
            has_web = 0 if (it.source_url and "google.com/maps" not in it.source_url) else 1
            return (has_coords, has_img, has_desc, has_web, it.name)

        city_keys = sorted(k for k in buckets.keys() if k != "其他")
        if "其他" in buckets:
            city_keys.append("其他")

        for k in city_keys:
            buckets[k].sort(key=_quality_rank)

        selected: List[ScrapedItem] = []
        round_idx = 0
        while len(selected) < max_items:
            added_any = False
            for k in city_keys:
                bucket = buckets[k]
                if round_idx < len(bucket):
                    selected.append(bucket[round_idx])
                    added_any = True
                    if len(selected) >= max_items:
                        break
            if not added_any:
                break
            round_idx += 1

        return selected


class TDXActivityScraper(TDXBaseScraper):
    """TDX V2.0 OData 活動 API (`/Tourism/Event`) -> 分流寫入 events / markets。"""

    source_name = "tdx_v2_activity"
    endpoint_path = "Event"

    def __init__(self, *, only_upcoming: bool = True, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.only_upcoming = only_upcoming

    def fetch(self) -> List[ScrapedItem]:
        records = self.fetch_tdx_records()
        items: List[ScrapedItem] = []

        for rec in records:
            name = _clean_optional_str(rec.get("EventName") or rec.get("ActivityName"))
            if not name:
                continue

            city, district, address = _extract_postal_address(rec)
            lat, lon = _extract_coords(rec)
            start_dt = _parse_iso_date(rec.get("StartDateTime") or rec.get("StartTime"))
            end_dt = (
                _parse_iso_date(rec.get("EndDateTime") or rec.get("EndTime"))
                or start_dt
            )
            description = _clean_optional_str(rec.get("Description"))
            fee_info = _clean_optional_str(rec.get("FeeInfo") or rec.get("Charge"))
            is_free = rec.get("IsAccessibleForFree")
            website = _clean_optional_str(rec.get("WebsiteUrl")) or _extract_first_url(
                rec, "ReservationURLs"
            )
            organizer = _extract_organizer(rec)

            raw_tags = [
                str(t).strip()
                for t in (rec.get("Tags") or [])
                if str(t).strip()
            ][:6]
            if is_free == 1:
                raw_tags.append("#免費入場")

            is_market = "市集" in name or any("市集" in t for t in raw_tags)
            category = "markets" if is_market else "events"

            extra: Dict[str, Any] = {"organizer": organizer}
            if category == "events":
                requires_reg = bool(
                    is_free == 0
                    or (
                        fee_info
                        and any(k in fee_info for k in ("報名", "購票", "元", "收費"))
                    )
                )
                ticket_label = (
                    fee_info
                    or ("免費入場" if is_free == 1 else "依官方活動公告")
                )
                extra.update(
                    {
                        "requires_registration": requires_reg,
                        "ticket_info": ticket_label,
                        "target_audience": _clean_optional_str(rec.get("Participant"))
                        or (
                            "親子與大眾"
                            if ("親子" in name or (description and "親子" in description))
                            else "一般大眾"
                        ),
                    }
                )

            raw_start_str = _clean_optional_str(rec.get("StartDateTime"))
            time_info = (
                raw_start_str[11:16]
                if raw_start_str and "T" in raw_start_str and len(raw_start_str) >= 16
                else None
            )

            items.append(
                ScrapedItem(
                    category=category,  # type: ignore[arg-type]
                    name=name,
                    source_name=self.source_name,
                    source_id=_clean_optional_str(
                        rec.get("EventID") or rec.get("ActivityID")
                    ),
                    source_url=website,
                    raw_city=city,
                    district=district,
                    location_name=_clean_optional_str(
                        (rec.get("PostalAddress") or {}).get("StreetAddress")
                        if isinstance(rec.get("PostalAddress"), dict)
                        else rec.get("Location")
                    ),
                    address=address,
                    latitude=lat,
                    longitude=lon,
                    raw_description=description,
                    tags=raw_tags,
                    image_url=_extract_image_url(rec),
                    start_date=start_dt,
                    end_date=end_dt,
                    time_info=time_info,
                    extra=extra,
                )
            )

        return self.balance_across_cities(items, self.top)


class TDXScenicSpotScraper(TDXBaseScraper):
    """TDX V2.0 OData 景點 API (`/Tourism/Attraction`) -> attractions。"""

    source_name = "tdx_v2_scenic_spot"
    endpoint_path = "Attraction"

    def fetch(self) -> List[ScrapedItem]:
        records = self.fetch_tdx_records()
        items: List[ScrapedItem] = []

        for rec in records:
            name = _clean_optional_str(
                rec.get("AttractionName") or rec.get("ScenicSpotName")
            )
            if not name:
                continue

            city, district, address = _extract_postal_address(rec)
            lat, lon = _extract_coords(rec)
            description = _clean_optional_str(
                rec.get("Description") or rec.get("DescriptionDetail")
            )
            raw_tags = [
                str(t).strip()
                for t in (rec.get("Tags") or [])
                if str(t).strip()
            ][:6]
            if rec.get("IsAccessibleForFree") == 1:
                raw_tags.append("#免費入場")

            seasonal = None
            corpus = f"{description or ''} {' '.join(raw_tags)}"
            for kw in ("櫻花", "桐花", "賞楓", "楓葉", "落羽松", "螢火蟲", "繡球花", "花海", "雲海"):
                if kw in corpus:
                    seasonal = f"含{kw}季節特色，出發前建議確認當季景觀與開放資訊"
                    break

            ticket_info = _clean_optional_str(rec.get("FeeInfo") or rec.get("TicketInfo"))
            if not ticket_info and rec.get("IsAccessibleForFree") == 1:
                ticket_info = "免費參觀"

            notes = _clean_optional_str(rec.get("Remarks")) or _clean_optional_str(
                rec.get("ParkingInfo")
            )

            items.append(
                ScrapedItem(
                    category="attractions",
                    name=name,
                    source_name=self.source_name,
                    source_id=_clean_optional_str(
                        rec.get("AttractionID") or rec.get("ScenicSpotID")
                    ),
                    source_url=_clean_optional_str(rec.get("WebsiteUrl"))
                    or _extract_first_url(rec, "ReservationURLs"),
                    raw_city=city,
                    district=district,
                    location_name=name,
                    address=address,
                    latitude=lat,
                    longitude=lon,
                    raw_description=description,
                    tags=raw_tags,
                    image_url=_extract_image_url(rec),
                    extra={
                        "opening_hours": _clean_optional_str(
                            rec.get("ServiceTimeInfo") or rec.get("OpenTime")
                        ),
                        "ticket_info": ticket_info,
                        "seasonal_highlights": seasonal,
                        "notes": notes,
                    },
                )
            )

        return self.balance_across_cities(items, self.top)


class TDXHotelScraper(TDXBaseScraper):
    """TDX V2.0 OData 旅宿 API (`/Tourism/Hotel`) -> family_hotels。"""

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

            city, district, address = _extract_postal_address(rec)
            description = _clean_optional_str(rec.get("Description"))
            service_info = _clean_optional_str(rec.get("ServiceInfo"))
            room_info = _clean_optional_str(rec.get("RoomInfo"))

            combined = " ".join(
                part
                for part in (name, description, service_info, room_info)
                if part
            )
            is_family_match = any(kw in combined for kw in _FAMILY_HOTEL_KEYWORDS)
            if self.only_family_friendly and not is_family_match:
                continue

            lat, lon = _extract_coords(rec)
            lowest = rec.get("LowestPrice")
            ceiling = rec.get("CeilingPrice")
            min_price = int(lowest) if isinstance(lowest, (int, float)) and lowest > 0 else None
            max_price = int(ceiling) if isinstance(ceiling, (int, float)) and ceiling > 0 else None

            if min_price and max_price:
                price_range = f"NT$ {min_price:,} – {max_price:,} / 晚"
            elif min_price:
                price_range = f"NT$ {min_price:,} 起 / 晚"
            else:
                price_range = "依房型與淡旺季公告"

            raw_tags: List[str] = []
            if is_family_match:
                raw_tags.append("#親子友善")
            stars = rec.get("HotelStars")
            if isinstance(stars, int) and stars > 0:
                raw_tags.append(f"#{stars}星級旅宿")
            if rec.get("TaiwanHost") == 1:
                raw_tags.append("#好客民宿")

            website = _clean_optional_str(rec.get("WebsiteUrl")) or _extract_first_url(
                rec, "ReservationURLs"
            )

            items.append(
                ScrapedItem(
                    category="family_hotels",
                    name=name,
                    source_name=self.source_name,
                    source_id=_clean_optional_str(rec.get("HotelID")),
                    source_url=website,
                    raw_city=city,
                    district=district,
                    location_name=name,
                    address=address,
                    latitude=lat,
                    longitude=lon,
                    raw_description=description or service_info,
                    tags=raw_tags,
                    image_url=_extract_image_url(rec),
                    extra={
                        "family_facility_tags": [],
                        "price_range": price_range,
                        "min_price": min_price,
                        "max_price": max_price,
                        "booking_url": website,
                        "phone": _extract_phone(rec),
                    },
                )
            )

        return self.balance_across_cities(items, self.top)


class TDXRestaurantScraper(TDXBaseScraper):
    """TDX V2.0 OData 餐飲 API (`/Tourism/Restaurant`) -> restaurants。"""

    source_name = "tdx_v2_restaurant"
    endpoint_path = "Restaurant"

    def fetch(self) -> List[ScrapedItem]:
        records = self.fetch_tdx_records()
        items: List[ScrapedItem] = []

        for rec in records:
            name = _clean_optional_str(rec.get("RestaurantName"))
            if not name:
                continue

            city, district, address = _extract_postal_address(rec)
            lat, lon = _extract_coords(rec)
            description = _clean_optional_str(rec.get("Description"))

            map_url = _extract_first_url(rec, "MapURLs")
            if not map_url:
                if lat is not None and lon is not None:
                    map_url = (
                        f"https://www.google.com/maps/search/?api=1&query={lat},{lon}"
                    )
                else:
                    query = quote_plus(f"{name} {address or ''}".strip())
                    map_url = (
                        f"https://www.google.com/maps/search/?api=1&query={query}"
                    )

            website = (
                _clean_optional_str(rec.get("WebsiteUrl"))
                or _extract_first_url(rec, "ReservationURLs")
                or map_url
            )
            features = [
                str(f).strip()
                for f in (rec.get("RestaurantFeatures") or [])
                if str(f).strip()
            ]
            cuisine_type = _clean_optional_str(rec.get("Class")) or (
                "、".join(features[:2]) if features else "在地餐飲美食"
            )

            items.append(
                ScrapedItem(
                    category="restaurants",
                    name=name,
                    source_name=self.source_name,
                    source_id=_clean_optional_str(rec.get("RestaurantID")),
                    source_url=website,
                    raw_city=city,
                    district=district,
                    location_name=name,
                    address=address,
                    latitude=lat,
                    longitude=lon,
                    raw_description=description,
                    tags=features[:4],
                    image_url=_extract_image_url(rec),
                    extra={
                        "cuisine_type": cuisine_type,
                        "opening_hours": _clean_optional_str(
                            rec.get("ServiceTimeInfo") or rec.get("OpenTime")
                        ),
                        "signature_dishes": [],
                        "map_url": map_url,
                        "phone": _extract_phone(rec),
                    },
                )
            )

        return self.balance_across_cities(items, self.top)
