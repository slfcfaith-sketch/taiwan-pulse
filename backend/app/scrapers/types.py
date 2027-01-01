"""爬蟲管線共用資料模型與例外定義。"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Any, Dict, List, Literal, Optional

CategoryType = Literal[
    "markets",
    "events",
    "attractions",
    "family_hotels",
    "restaurants",
    "campgrounds",
]


class ScraperError(Exception):
    """爬蟲基礎例外。"""


class RetryableHTTPError(ScraperError):
    """暫時性 HTTP 錯誤（429 / 500 / 502 / 503 / 504），可進行指數退避重試。"""

    def __init__(self, status_code: int, url: str, message: str = "") -> None:
        self.status_code = status_code
        self.url = url
        super().__init__(message or f"HTTP {status_code} (retryable) on {url}")


class PermanentHTTPError(ScraperError):
    """永久性 HTTP 錯誤（403 / 404 等），必須立即中止重試。"""

    def __init__(self, status_code: int, url: str, message: str = "") -> None:
        self.status_code = status_code
        self.url = url
        super().__init__(message or f"HTTP {status_code} (permanent) on {url}")


class RobotsDisallowedError(ScraperError):
    """目標網址受 robots.txt Disallow 限制，依合規規範禁止抓取。"""

    def __init__(self, url: str) -> None:
        self.url = url
        super().__init__(f"Disallowed by robots.txt: {url}")


class SkippedSourceError(ScraperError):
    """資料來源因缺少金鑰、未啟用或設定條件而略過執行（非系統異常）。"""


@dataclass
class ScrapedItem:
    """所有爬蟲統一輸出的標準化資料結構。"""

    category: CategoryType
    name: str
    source_name: str
    source_id: Optional[str] = None
    source_url: Optional[str] = None

    # 原始地區資訊（由清理管線統一正規化為標準 region / city / district）
    raw_city: Optional[str] = None
    district: Optional[str] = None
    location_name: Optional[str] = None
    address: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None

    # 原始描述（供摘要與標籤處理器使用，不直接全文入庫以遵守合規原則）
    raw_description: Optional[str] = None
    tags: List[str] = field(default_factory=list)
    image_url: Optional[str] = None

    # 活動 / 市集時間欄位
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    time_info: Optional[str] = None

    # 各分類專屬欄位（由入庫服務對應寫入對應資料表）
    extra: Dict[str, Any] = field(default_factory=dict)


@dataclass
class PipelineSourceReport:
    """單一資料來源執行結果報告（同步寫入 crawler_logs）。"""

    source_name: str
    status: Literal["success", "failed", "skipped"]
    items_fetched: int = 0
    items_inserted: int = 0
    items_updated: int = 0
    error_message: Optional[str] = None
