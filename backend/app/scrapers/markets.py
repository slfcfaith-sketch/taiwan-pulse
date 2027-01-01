"""市集爬蟲模組化介面與官網原型（華山 1914 文創園區、駁二藝術特區）。

所有市集爬蟲皆繼承 `BaseMarketScraper(BaseScraper)`，自動具備：
- robots.txt 檢查（遵守 Disallow 與 Crawl-delay）
- 同網域單線程 + 2~5 秒隨機延遲
- Timeout = 15 秒 + tenacity 指數退避（403/404 立即中止）
- 僅抽取結構化欄位、前 50 字摘要與 source_url
"""

from __future__ import annotations

import logging
import re
from abc import abstractmethod
from datetime import date
from typing import Any, List, Optional, Tuple
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from app.scrapers.base import BaseScraper
from app.scrapers.types import ScrapedItem

logger = logging.getLogger(__name__)

_DATE_RANGE_RE = re.compile(
    r"(\d{4})[./-](\d{1,2})[./-](\d{1,2})\s*(?:[-~～至]\s*(?:(\d{4})[./-])?(\d{1,2})[./-](\d{1,2}))?"
)
_MARKET_KEYWORDS = ("市集", "文創市集", "手作市集", "擺攤", "小農市集")


def parse_taiwan_date_range(text: Optional[str]) -> Tuple[Optional[date], Optional[date]]:
    """解析台灣活動網站常見的起訖日期格式（如 2026/05/01 - 2026/05/03 或 2026.05.01~05.03）。"""
    if not text:
        return None, None
    match = _DATE_RANGE_RE.search(text)
    if not match:
        return None, None
    try:
        y1, m1, d1 = int(match.group(1)), int(match.group(2)), int(match.group(3))
        start_dt = date(y1, m1, d1)
        if match.group(5) and match.group(6):
            y2 = int(match.group(4)) if match.group(4) else y1
            m2, d2 = int(match.group(5)), int(match.group(6))
            end_dt = date(y2, m2, d2)
            if end_dt < start_dt and not match.group(4):
                end_dt = date(y1 + 1, m2, d2)
        else:
            end_dt = start_dt
        return start_dt, end_dt
    except ValueError:
        return None, None


class BaseMarketScraper(BaseScraper):
    """模組化市集與文創園區活動爬蟲基底類別。"""

    listing_url: str = ""
    venue_name: str = ""
    venue_city: str = ""
    venue_district: Optional[str] = None
    venue_address: str = ""
    venue_lat: Optional[float] = None
    venue_lon: Optional[float] = None
    default_organizer: str = ""

    def __init__(self, *, max_items: int = 30, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.max_items = max_items

    def _classify_category(self, title: str, snippet: str = "") -> str:
        combined = f"{title} {snippet}"
        if any(kw in combined for kw in _MARKET_KEYWORDS):
            return "markets"
        return "events"

    @abstractmethod
    def parse_listing(self, soup: BeautifulSoup, base_url: str) -> List[ScrapedItem]:
        """由清單頁 BeautifulSoup 萃取出結構化 ScrapedItem 清單。"""

    def fetch(self) -> List[ScrapedItem]:
        soup = self.fetch_soup(self.listing_url)
        items = self.parse_listing(soup, self.listing_url)
        return items[: self.max_items]


class Huashan1914Scraper(BaseMarketScraper):
    """華山 1914 文創園區官網公開活動／市集列表原型。"""

    source_name = "market_huashan1914"
    listing_url = "https://www.huashan1914.com/exhibition"
    venue_name = "華山1914文化創意產業園區"
    venue_city = "台北市"
    venue_district = "中正區"
    venue_address = "台北市中正區八德路一段1號"
    venue_lat = 25.0441
    venue_lon = 121.5294
    default_organizer = "華山1914文化創意產業園區"

    def parse_listing(self, soup: BeautifulSoup, base_url: str) -> List[ScrapedItem]:
        items: List[ScrapedItem] = []
        seen_urls = set()

        # 華山活動卡片常見於 li.item-static / .event-list a / 包含 /exhibition_ 或 /exhibition?
        cards = soup.select("li.item-static, .event-list li, .card-list .card, article")
        if not cards:
            cards = soup.select("a[href*='exhibition']")

        for card in cards:
            link_el = card if card.name == "a" else card.find("a", href=True)
            if not link_el or not link_el.get("href"):
                continue

            href = urljoin(base_url, str(link_el["href"]).strip())
            if href in seen_urls or href.rstrip("/") == base_url.rstrip("/"):
                continue

            title_el = card.select_one(
                ".card-text-name, .event-title, .title, h2, h3, h4"
            )
            title = (
                title_el.get_text(" ", strip=True)
                if title_el
                else link_el.get_text(" ", strip=True)
            )
            title = re.sub(r"\s+", " ", title).strip()
            if len(title) < 2:
                continue

            seen_urls.add(href)
            full_text = card.get_text(" ", strip=True)
            start_dt, end_dt = parse_taiwan_date_range(full_text)

            img_el = card.find("img")
            image_url = None
            if img_el:
                raw_img = img_el.get("data-src") or img_el.get("src")
                if raw_img:
                    image_url = urljoin(base_url, str(raw_img).strip())

            category = self._classify_category(title, full_text)
            extra: Dict[str, Any] = {"organizer": self.default_organizer}
            if category == "events":
                extra.update(
                    {
                        "requires_registration": False,
                        "ticket_info": "依華山官網活動頁公告",
                        "target_audience": "文創與親子族群",
                    }
                )

            items.append(
                ScrapedItem(
                    category=category,  # type: ignore[arg-type]
                    name=title,
                    source_name=self.source_name,
                    source_url=href,
                    raw_city=self.venue_city,
                    district=self.venue_district,
                    location_name=self.venue_name,
                    address=self.venue_address,
                    latitude=self.venue_lat,
                    longitude=self.venue_lon,
                    raw_description=full_text,
                    tags=["#文創手作", "#室內備案"],
                    image_url=image_url,
                    start_date=start_dt,
                    end_date=end_dt,
                    extra=extra,
                )
            )

        return items


class Pier2Scraper(BaseMarketScraper):
    """駁二藝術特區官網公開展覽／市集列表原型。"""

    source_name = "market_pier2"
    listing_url = "https://pier2.khcc.gov.tw/exhibition/"
    venue_name = "駁二藝術特區"
    venue_city = "高雄市"
    venue_district = "鹽埕區"
    venue_address = "高雄市鹽埕區大勇路1號"
    venue_lat = 22.6199
    venue_lon = 120.2816
    default_organizer = "駁二藝術特區"

    def parse_listing(self, soup: BeautifulSoup, base_url: str) -> List[ScrapedItem]:
        items: List[ScrapedItem] = []
        seen_urls = set()

        cards = soup.select(
            ".exhibition-item, .event-item, .list-item, .card, article"
        )
        if not cards:
            cards = soup.select("a[href*='/exhibition/info/'], a[href*='/activity/info/']")

        for card in cards:
            link_el = card if card.name == "a" else card.find("a", href=True)
            if not link_el or not link_el.get("href"):
                continue

            href = urljoin(base_url, str(link_el["href"]).strip())
            if href in seen_urls or href.rstrip("/") == base_url.rstrip("/"):
                continue

            title_el = card.select_one("h2, h3, h4, .title, .name")
            title = (
                title_el.get_text(" ", strip=True)
                if title_el
                else link_el.get_text(" ", strip=True)
            )
            title = re.sub(r"\s+", " ", title).strip()
            if len(title) < 2:
                continue

            seen_urls.add(href)
            full_text = card.get_text(" ", strip=True)
            start_dt, end_dt = parse_taiwan_date_range(full_text)

            img_el = card.find("img")
            image_url = None
            if img_el:
                raw_img = img_el.get("data-src") or img_el.get("src")
                if raw_img:
                    image_url = urljoin(base_url, str(raw_img).strip())

            category = self._classify_category(title, full_text)
            extra: Dict[str, Any] = {"organizer": self.default_organizer}
            if category == "events":
                extra.update(
                    {
                        "requires_registration": False,
                        "ticket_info": "依駁二官網活動頁公告",
                        "target_audience": "藝文與親子族群",
                    }
                )

            items.append(
                ScrapedItem(
                    category=category,  # type: ignore[arg-type]
                    name=title,
                    source_name=self.source_name,
                    source_url=href,
                    raw_city=self.venue_city,
                    district=self.venue_district,
                    location_name=self.venue_name,
                    address=self.venue_address,
                    latitude=self.venue_lat,
                    longitude=self.venue_lon,
                    raw_description=full_text,
                    tags=["#文創手作", "#室內備案"],
                    image_url=image_url,
                    start_date=start_dt,
                    end_date=end_dt,
                    extra=extra,
                )
            )

        return items
