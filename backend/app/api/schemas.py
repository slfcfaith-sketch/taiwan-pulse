"""FastAPI 回應 Schema 定義。"""

from __future__ import annotations

from datetime import date, datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class PulseItemOut(BaseModel):
    id: int
    category: str
    name: str
    region: str
    city: str
    district: Optional[str] = None
    location_name: Optional[str] = None
    address: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    summary: Optional[str] = None
    tags: List[str] = Field(default_factory=list)
    image_url: Optional[str] = None
    source_name: str
    source_url: Optional[str] = None
    is_active: bool = True
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    time_info: Optional[str] = None
    is_weekend_holiday: bool = False
    details: Dict[str, Any] = Field(default_factory=dict)
    updated_at: Optional[datetime] = None


class ItemsListResponse(BaseModel):
    total: int
    items: List[PulseItemOut]
    category_counts: Dict[str, int]
    available_tags: List[str]


class WeekendWindowInfo(BaseModel):
    label: str
    start_date: date
    end_date: date
    holiday_names: List[str] = Field(default_factory=list)


class WeekendPicksResponse(BaseModel):
    window: WeekendWindowInfo
    total: int
    items: List[PulseItemOut]


class CrawlerLogOut(BaseModel):
    id: int
    source_name: str
    status: str
    items_fetched: int
    items_inserted: int
    items_updated: int
    error_message: Optional[str] = None
    executed_at: datetime


class HealthResponse(BaseModel):
    status: str
    counts: Dict[str, int]
    total_active_items: int
    last_crawl_at: Optional[datetime] = None
