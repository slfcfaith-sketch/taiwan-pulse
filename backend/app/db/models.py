"""Taiwan Pulse 核心資料庫 Schema（SQLAlchemy 2.0 ORM）。

包含：
1. markets            - 市集即時資訊
2. events             - 臨時活動 / 快閃店
3. attractions        - 風景景點
4. family_hotels      - 親子飯店
5. restaurants        - 餐廳及小吃美食
6. line_subscriptions - LINE 訂閱設定（預留表）
7. crawler_logs       - 爬蟲執行紀錄
8. holiday_calendar   - 中華民國政府辦公日曆表（週末 / 國定連假標記輔助表）

所有 5 大內容表皆包含：
- `region`、`city`、`is_active` 複合索引 `idx_<table>_region_city_active`
- `content_hash` 唯一索引（供去重寫入使用）
- `source_url`、`created_at`、`updated_at`
"""

from __future__ import annotations

from datetime import date, datetime, timezone
from typing import Any, List, Optional

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Float,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, declared_attr, mapped_column

from app.db.base import Base


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class LocationContentMixin:
    """五大核心內容表的共用欄位與索引定義。"""

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)

    # 標準化台灣區域與縣市（已將「臺」轉為「台」）
    region: Mapped[str] = mapped_column(String(10), nullable=False)
    city: Mapped[str] = mapped_column(String(20), nullable=False)
    district: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)

    # 地點與地圖座標（Leaflet 探索模式使用）
    location_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    address: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    latitude: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    longitude: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    # 摘要與特色標籤（MVP 採規則式前 50 字摘要 + 關鍵字標籤；預留 LLM 替換）
    summary: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    tags: Mapped[List[str]] = mapped_column(JSON, nullable=False, default=list)
    image_url: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # 來源追蹤、去重雜湊與上下架狀態
    source_name: Mapped[str] = mapped_column(String(64), nullable=False)
    source_id: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    source_url: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    content_hash: Mapped[str] = mapped_column(
        String(64), nullable=False, unique=True, index=True
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now
    )

    @declared_attr.directive
    def __table_args__(cls) -> Any:
        table_name = cls.__tablename__
        return (
            Index(
                f"idx_{table_name}_region_city_active",
                "region",
                "city",
                "is_active",
            ),
        )


class Market(LocationContentMixin, Base):
    """1. 市集即時資訊。"""

    __tablename__ = "markets"

    start_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    end_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    time_info: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    organizer: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    is_weekend_holiday: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False
    )

    __table_args__ = (
        Index("idx_markets_region_city_active", "region", "city", "is_active"),
        Index("idx_markets_active_dates", "is_active", "start_date", "end_date"),
    )


class Event(LocationContentMixin, Base):
    """2. 臨時活動 / 快閃店。"""

    __tablename__ = "events"

    start_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    end_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    time_info: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    requires_registration: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False
    )
    ticket_info: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    target_audience: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    organizer: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    is_weekend_holiday: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False
    )

    __table_args__ = (
        Index("idx_events_region_city_active", "region", "city", "is_active"),
        Index("idx_events_active_dates", "is_active", "start_date", "end_date"),
    )


class Attraction(LocationContentMixin, Base):
    """3. 風景景點。"""

    __tablename__ = "attractions"

    opening_hours: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    ticket_info: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    seasonal_highlights: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)


class FamilyHotel(LocationContentMixin, Base):
    """4. 親子飯店。"""

    __tablename__ = "family_hotels"

    family_facility_tags: Mapped[List[str]] = mapped_column(
        JSON, nullable=False, default=list
    )
    price_range: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    min_price: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    max_price: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    booking_url: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    phone: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)


class Restaurant(LocationContentMixin, Base):
    """5. 餐廳及小吃美食。"""

    __tablename__ = "restaurants"

    cuisine_type: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    opening_hours: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    signature_dishes: Mapped[List[str]] = mapped_column(
        JSON, nullable=False, default=list
    )
    map_url: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    phone: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)


class Campground(LocationContentMixin, Base):
    """6. 露營營區（交通部觀光署合法露營場開放資料）。"""

    __tablename__ = "campgrounds"

    operating_status: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    legal_status: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    in_indigenous_area: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False
    )
    established_info: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    map_url: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    phone: Mapped[Optional[str]] = mapped_column(String(60), nullable=True)


class LineSubscription(Base):
    """6. LINE 訂閱設定（預留表，供日後每週五推播模組啟用）。"""

    __tablename__ = "line_subscriptions"

    line_user_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    subscribed_regions: Mapped[List[str]] = mapped_column(
        JSON, nullable=False, default=list
    )
    subscribed_cities: Mapped[List[str]] = mapped_column(
        JSON, nullable=False, default=list
    )
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now
    )

    __table_args__ = (Index("idx_line_subscriptions_active", "is_active"),)


class CrawlerLog(Base):
    """7. 爬蟲執行紀錄表（故障隔離與監控稽核）。"""

    __tablename__ = "crawler_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    source_name: Mapped[str] = mapped_column(String(100), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    items_fetched: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    items_inserted: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    items_updated: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    executed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )

    __table_args__ = (
        CheckConstraint(
            "status IN ('success', 'failed', 'skipped')",
            name="ck_crawler_logs_status",
        ),
        Index("idx_crawler_logs_source_executed", "source_name", "executed_at"),
    )


class HolidayCalendar(Base):
    """8. 中華民國政府行政機關辦公日曆表（標記週末與國定連假用）。"""

    __tablename__ = "holiday_calendar"

    calendar_date: Mapped[date] = mapped_column(Date, primary_key=True)
    is_holiday: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    holiday_name: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    day_of_week: Mapped[Optional[str]] = mapped_column(String(10), nullable=True)
    description: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now
    )

    __table_args__ = (
        Index("idx_holiday_calendar_is_holiday", "is_holiday", "calendar_date"),
    )
