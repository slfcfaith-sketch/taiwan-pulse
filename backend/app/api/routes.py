"""Taiwan Pulse REST API 路由模組。"""

from __future__ import annotations

from collections import Counter
from datetime import date, timedelta
from typing import Any, Dict, List, Optional, Tuple

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.schemas import (
    CrawlerLogOut,
    HealthResponse,
    ItemsListResponse,
    PulseItemOut,
    WeekendPicksResponse,
    WeekendWindowInfo,
)
from app.constants.regions import (
    ALL_REGIONS,
    CATEGORIES,
    DEFAULT_MAP_VIEW,
    REGIONS_DATA,
    normalize_tai_char,
)
from app.db.base import get_db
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

router = APIRouter(prefix="/api", tags=["Taiwan Pulse"])

CATEGORY_MODELS = {
    "markets": Market,
    "events": Event,
    "attractions": Attraction,
    "family_hotels": FamilyHotel,
    "restaurants": Restaurant,
    "campgrounds": Campground,
}


def _serialize_item(category: str, row: Any) -> PulseItemOut:
    details: Dict[str, Any] = {}
    start_dt: Optional[date] = None
    end_dt: Optional[date] = None
    time_info: Optional[str] = None
    is_weekend_holiday = False

    if category == "markets":
        start_dt = row.start_date
        end_dt = row.end_date
        time_info = row.time_info
        is_weekend_holiday = bool(row.is_weekend_holiday)
        details = {"organizer": row.organizer}
    elif category == "events":
        start_dt = row.start_date
        end_dt = row.end_date
        time_info = row.time_info
        is_weekend_holiday = bool(row.is_weekend_holiday)
        details = {
            "organizer": row.organizer,
            "requires_registration": bool(row.requires_registration),
            "ticket_info": row.ticket_info,
            "target_audience": row.target_audience,
        }
    elif category == "attractions":
        details = {
            "opening_hours": row.opening_hours,
            "ticket_info": row.ticket_info,
            "seasonal_highlights": row.seasonal_highlights,
            "notes": row.notes,
        }
    elif category == "family_hotels":
        details = {
            "family_facility_tags": list(row.family_facility_tags or []),
            "price_range": row.price_range,
            "min_price": row.min_price,
            "max_price": row.max_price,
            "booking_url": row.booking_url,
            "phone": row.phone,
        }
    elif category == "restaurants":
        details = {
            "cuisine_type": row.cuisine_type,
            "opening_hours": row.opening_hours,
            "signature_dishes": list(row.signature_dishes or []),
            "map_url": row.map_url,
            "phone": row.phone,
        }
    elif category == "campgrounds":
        details = {
            "operating_status": row.operating_status,
            "legal_status": row.legal_status,
            "in_indigenous_area": bool(row.in_indigenous_area),
            "established_info": row.established_info,
            "map_url": row.map_url,
            "phone": row.phone,
        }

    return PulseItemOut(
        id=row.id,
        category=category,
        name=row.name,
        region=row.region,
        city=row.city,
        district=row.district,
        location_name=row.location_name,
        address=row.address,
        latitude=row.latitude,
        longitude=row.longitude,
        summary=row.summary,
        tags=list(row.tags or []),
        image_url=row.image_url,
        source_name=row.source_name,
        source_url=row.source_url,
        is_active=bool(row.is_active),
        start_date=start_dt,
        end_date=end_dt,
        time_info=time_info,
        is_weekend_holiday=is_weekend_holiday,
        details=details,
        updated_at=row.updated_at,
    )


def resolve_next_weekend_window(
    db: Session,
    today: Optional[date] = None,
) -> WeekendWindowInfo:
    """從政府辦公日曆表推算本週末或正在進行中的國定連假區間。"""
    ref = today or date.today()
    lookahead_end = ref + timedelta(days=10)
    rows = (
        db.execute(
            select(HolidayCalendar)
            .where(
                HolidayCalendar.calendar_date >= ref,
                HolidayCalendar.calendar_date <= lookahead_end,
            )
            .order_by(HolidayCalendar.calendar_date.asc())
        )
        .scalars()
        .all()
    )

    holiday_map = {r.calendar_date: r for r in rows if r.is_holiday}

    # 找出從今天起第一個假日（若今天本身就是假日或週末，即從今天開始）
    first_holiday: Optional[date] = None
    cursor = ref
    while cursor <= lookahead_end:
        if cursor in holiday_map or cursor.weekday() >= 5:
            first_holiday = cursor
            break
        cursor += timedelta(days=1)

    if first_holiday is None:
        # 保底取下一個週六日
        days_until_sat = (5 - ref.weekday()) % 7
        first_holiday = ref + timedelta(days=days_until_sat)

    # 往後延伸連續假日
    end_holiday = first_holiday
    holiday_names: List[str] = []
    scan = first_holiday
    while scan <= lookahead_end:
        cal_row = holiday_map.get(scan)
        is_hol = cal_row is not None or scan.weekday() >= 5
        if not is_hol:
            break
        end_holiday = scan
        if cal_row and cal_row.holiday_name and cal_row.holiday_name != "週末":
            if cal_row.holiday_name not in holiday_names:
                holiday_names.append(cal_row.holiday_name)
        scan += timedelta(days=1)

    if holiday_names:
        label = f"{holiday_names[0]}連假" if (end_holiday - first_holiday).days >= 2 else holiday_names[0]
    else:
        label = "本週末"

    return WeekendWindowInfo(
        label=label,
        start_date=first_holiday,
        end_date=end_holiday,
        holiday_names=holiday_names,
    )


def _matches_time_range(
    item: PulseItemOut,
    time_range: str,
    window: WeekendWindowInfo,
    today: date,
) -> bool:
    if time_range == "all":
        return True

    # 常態地點類（景點、親子飯店、美食）沒有特定起訖日，除限定週末精選外可依分類策略顯示
    if item.category not in ("markets", "events"):
        return time_range != "this_weekend"

    start = item.start_date
    end = item.end_date or item.start_date
    if start is None and end is None:
        return time_range != "this_weekend"

    assert start is not None and end is not None
    if time_range == "this_weekend":
        return start <= window.end_date and end >= window.start_date
    if time_range == "this_month":
        month_end = (today.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)
        return start <= month_end and end >= today
    if time_range == "upcoming":
        return end >= today
    return True


def _matches_query(item: PulseItemOut, query: str) -> bool:
    if not query:
        return True
    needle = normalize_tai_char(query).lower()
    haystack_parts = [
        item.name,
        item.region,
        item.city,
        item.district or "",
        item.location_name or "",
        item.address or "",
        item.summary or "",
        " ".join(item.tags),
        str(item.details.get("organizer") or ""),
        str(item.details.get("cuisine_type") or ""),
        " ".join(item.details.get("family_facility_tags") or []),
    ]
    haystack = normalize_tai_char(" ".join(haystack_parts)).lower()
    return needle in haystack


def _matches_tags(item: PulseItemOut, selected_tags: List[str]) -> bool:
    if not selected_tags:
        return True
    item_tag_set = set(item.tags) | set(item.details.get("family_facility_tags") or [])
    return any(tag in item_tag_set for tag in selected_tags)


def _fetch_filtered_items(
    db: Session,
    *,
    category: str = "all",
    region: Optional[str] = None,
    cities: Optional[List[str]] = None,
    time_range: str = "all",
    tags: Optional[List[str]] = None,
    q: Optional[str] = None,
) -> Tuple[List[PulseItemOut], Dict[str, int], List[str]]:
    today = date.today()
    window = resolve_next_weekend_window(db, today=today)

    norm_region = region.strip() if region and region.strip() != "全部" else None
    norm_cities = [normalize_tai_char(c) for c in (cities or []) if c.strip()]
    norm_tags = [
        (t if t.startswith("#") else f"#{t}")
        for t in (tags or [])
        if t.strip()
    ]
    norm_q = (q or "").strip()

    all_matching_by_category: Dict[str, List[PulseItemOut]] = {}
    tag_counter: Counter = Counter()

    for cat_key, model_cls in CATEGORY_MODELS.items():
        stmt = select(model_cls).where(model_cls.is_active.is_(True))
        if norm_region and norm_region in ALL_REGIONS:
            stmt = stmt.where(model_cls.region == norm_region)
        if norm_cities:
            stmt = stmt.where(model_cls.city.in_(norm_cities))

        rows = db.execute(stmt).scalars().all()
        filtered: List[PulseItemOut] = []
        for row in rows:
            serialized = _serialize_item(cat_key, row)
            if not _matches_time_range(serialized, time_range, window, today):
                continue
            if not _matches_query(serialized, norm_q):
                continue
            for t in serialized.tags:
                tag_counter[t] += 1
            for ft in serialized.details.get("family_facility_tags") or []:
                tag_counter[ft] += 1
            if not _matches_tags(serialized, norm_tags):
                continue
            filtered.append(serialized)
        all_matching_by_category[cat_key] = filtered

    category_counts = {k: len(v) for k, v in all_matching_by_category.items()}

    if category != "all" and category in all_matching_by_category:
        combined = all_matching_by_category[category]
    else:
        combined = []
        for cat_key in (
            "markets",
            "events",
            "attractions",
            "family_hotels",
            "restaurants",
            "campgrounds",
        ):
            combined.extend(all_matching_by_category[cat_key])

    # 排序：優先週末限定與近期開始活動，其次依座標完整度與名稱穩定排序
    def _sort_key(item: PulseItemOut) -> Tuple[int, int, str, str]:
        has_date_priority = 0 if item.category in ("markets", "events") else 1
        weekend_priority = 0 if item.is_weekend_holiday else 1
        date_str = item.start_date.isoformat() if item.start_date else "9999-12-31"
        return (has_date_priority, weekend_priority, date_str, item.name)

    combined.sort(key=_sort_key)
    top_tags = [tag for tag, _ in tag_counter.most_common(16)]
    return combined, category_counts, top_tags


@router.get("/health", response_model=HealthResponse)
def get_health(db: Session = Depends(get_db)) -> HealthResponse:
    counts = {
        cat_key: int(
            db.scalar(
                select(func.count(model_cls.id)).where(model_cls.is_active.is_(True))
            )
            or 0
        )
        for cat_key, model_cls in CATEGORY_MODELS.items()
    }
    last_crawl = db.scalar(select(func.max(CrawlerLog.executed_at)))
    return HealthResponse(
        status="ok",
        counts=counts,
        total_active_items=sum(counts.values()),
        last_crawl_at=last_crawl,
    )


@router.get("/meta/regions")
def get_regions_meta(db: Session = Depends(get_db)) -> Dict[str, Any]:
    window = resolve_next_weekend_window(db)
    return {
        "defaultMapView": DEFAULT_MAP_VIEW,
        "regions": REGIONS_DATA,
        "categories": CATEGORIES,
        "weekendWindow": window.model_dump(),
    }


@router.get("/items", response_model=ItemsListResponse)
def list_items(
    category: str = Query(
        default="all",
        description="all | markets | events | attractions | family_hotels | restaurants",
    ),
    region: Optional[str] = Query(default=None, description="北部/中部/南部/東部/離島"),
    cities: Optional[str] = Query(
        default=None, description="逗號分隔的縣市名稱（支援複選）"
    ),
    time_range: str = Query(
        default="all",
        description="all | this_weekend | this_month | upcoming",
    ),
    tags: Optional[str] = Query(default=None, description="逗號分隔的特色標籤"),
    q: Optional[str] = Query(default=None, description="關鍵字搜尋"),
    limit: int = Query(default=120, ge=1, le=1000),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> ItemsListResponse:
    city_list = [c for c in cities.split(",") if c.strip()] if cities else []
    tag_list = [t for t in tags.split(",") if t.strip()] if tags else []

    items, category_counts, available_tags = _fetch_filtered_items(
        db,
        category=category,
        region=region,
        cities=city_list,
        time_range=time_range,
        tags=tag_list,
        q=q,
    )
    total = len(items)
    sliced = items[offset : offset + limit]
    return ItemsListResponse(
        total=total,
        items=sliced,
        category_counts=category_counts,
        available_tags=available_tags,
    )


@router.get("/weekend-picks", response_model=WeekendPicksResponse)
def get_weekend_picks(
    region: Optional[str] = Query(default=None),
    limit: int = Query(default=10, ge=1, le=30),
    db: Session = Depends(get_db),
) -> WeekendPicksResponse:
    window = resolve_next_weekend_window(db)
    items, _, _ = _fetch_filtered_items(
        db,
        category="all",
        region=region,
        time_range="this_weekend",
    )

    # 若當週末精選不足 4 筆，補充近期即將登場的市集與活動
    if len(items) < 4:
        upcoming, _, _ = _fetch_filtered_items(
            db,
            category="all",
            region=region,
            time_range="upcoming",
        )
        seen = {(i.category, i.id) for i in items}
        for cand in upcoming:
            if cand.category in ("markets", "events") and (cand.category, cand.id) not in seen:
                items.append(cand)
                seen.add((cand.category, cand.id))
            if len(items) >= limit:
                break

    sliced = items[:limit]
    return WeekendPicksResponse(window=window, total=len(items), items=sliced)


@router.get("/crawler-logs", response_model=List[CrawlerLogOut])
def get_crawler_logs(
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
) -> List[CrawlerLogOut]:
    rows = (
        db.execute(
            select(CrawlerLog)
            .order_by(CrawlerLog.executed_at.desc(), CrawlerLog.id.desc())
            .limit(limit)
        )
        .scalars()
        .all()
    )
    return [
        CrawlerLogOut(
            id=r.id,
            source_name=r.source_name,
            status=r.status,
            items_fetched=r.items_fetched,
            items_inserted=r.items_inserted,
            items_updated=r.items_updated,
            error_message=r.error_message,
            executed_at=r.executed_at,
        )
        for r in rows
    ]
