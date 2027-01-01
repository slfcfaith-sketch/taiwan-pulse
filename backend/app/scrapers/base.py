"""統一爬蟲基底類別 BaseScraper。

強制實作：
1. 合規性原則：請求前檢查目標網域 robots.txt（遵守 Disallow 與 Crawl-delay），
   僅存取無須登入的公開頁面。
2. 防封鎖與禮貌抓取：同一網域單線程循序抓取（Concurrency = 1）、每次請求間
   2~5 秒隨機延遲（Random Jitter）、標準 User-Agent、Accept-Language: zh-TW,zh;q=0.9、
   Timeout = 15 秒，採用 httpx + BeautifulSoup。
3. 錯誤重試與故障隔離：以 tenacity 實作指數退避重試（上限 3 次），僅對暫時性錯誤
   （429 / 500 / 502 / 503 / 504 / 網路逾時）重試；遇 403 / 404 立即中止重試。
"""

from __future__ import annotations

import logging
import random
import threading
import time
from abc import ABC, abstractmethod
from typing import Any, Callable, Dict, List, Optional, Tuple
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser

import httpx
from bs4 import BeautifulSoup
from tenacity import (
    Retrying,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential_jitter,
)

from app.config import settings
from app.scrapers.types import (
    PermanentHTTPError,
    RetryableHTTPError,
    RobotsDisallowedError,
    ScrapedItem,
)

logger = logging.getLogger(__name__)

RETRYABLE_STATUS_CODES = frozenset({429, 500, 502, 503, 504})
PERMANENT_ABORT_STATUS_CODES = frozenset({400, 401, 403, 404, 405, 410, 422})


class BaseScraper(ABC):
    """所有外部 API 與網頁爬蟲必須繼承的基底類別。"""

    source_name: str = "base"
    respect_robots: bool = True

    # 類別層級的每網域鎖與上次請求時間戳（確保同網域 Concurrency = 1）
    _global_lock = threading.Lock()
    _domain_locks: Dict[str, threading.Lock] = {}
    _domain_last_request_ts: Dict[str, float] = {}
    _robots_cache: Dict[str, Tuple[Optional[RobotFileParser], Optional[float]]] = {}

    def __init__(
        self,
        *,
        user_agent: Optional[str] = None,
        timeout_seconds: Optional[float] = None,
        min_delay_seconds: Optional[float] = None,
        max_delay_seconds: Optional[float] = None,
        max_retries: Optional[int] = None,
        client: Optional[httpx.Client] = None,
        sleep_fn: Callable[[float], None] = time.sleep,
        respect_robots: Optional[bool] = None,
    ) -> None:
        self.user_agent = user_agent or settings.scraper_user_agent
        self.timeout_seconds = (
            timeout_seconds
            if timeout_seconds is not None
            else settings.scraper_timeout_seconds
        )
        self.min_delay_seconds = (
            min_delay_seconds
            if min_delay_seconds is not None
            else settings.scraper_min_delay_seconds
        )
        self.max_delay_seconds = (
            max_delay_seconds
            if max_delay_seconds is not None
            else settings.scraper_max_delay_seconds
        )
        self.max_retries = (
            max_retries if max_retries is not None else settings.scraper_max_retries
        )
        if respect_robots is not None:
            self.respect_robots = respect_robots
        self._sleep_fn = sleep_fn
        self._owns_client = client is None
        self._client = client or httpx.Client(
            timeout=httpx.Timeout(self.timeout_seconds),
            follow_redirects=True,
            headers=self._default_headers(),
        )

    def _default_headers(self) -> Dict[str, str]:
        return {
            "User-Agent": self.user_agent,
            "Accept-Language": "zh-TW,zh;q=0.9,en;q=0.5",
            "Accept": "application/json, text/html,application/xhtml+xml;q=0.9,*/*;q=0.8",
        }

    def close(self) -> None:
        if self._owns_client:
            self._client.close()

    def __enter__(self) -> "BaseScraper":
        return self

    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        self.close()

    @classmethod
    def _get_domain_lock(cls, domain: str) -> threading.Lock:
        with cls._global_lock:
            lock = cls._domain_locks.get(domain)
            if lock is None:
                lock = threading.Lock()
                cls._domain_locks[domain] = lock
            return lock

    @classmethod
    def reset_domain_state(cls) -> None:
        """重置網域快取與節流狀態（主要供測試環境隔離使用）。"""
        with cls._global_lock:
            cls._domain_locks.clear()
            cls._domain_last_request_ts.clear()
            cls._robots_cache.clear()

    def _load_robots_parser(
        self, scheme: str, netloc: str
    ) -> Tuple[Optional[RobotFileParser], Optional[float]]:
        """下載並快取目標網域的 robots.txt 規則與 Crawl-delay。"""
        cache_key = f"{scheme}://{netloc}"
        with self._global_lock:
            if cache_key in self._robots_cache:
                return self._robots_cache[cache_key]

        robots_url = f"{cache_key}/robots.txt"
        parser: Optional[RobotFileParser] = None
        crawl_delay: Optional[float] = None

        try:
            resp = self._client.get(
                robots_url,
                headers=self._default_headers(),
                timeout=self.timeout_seconds,
            )
            if resp.status_code == 200:
                rp = RobotFileParser()
                rp.set_url(robots_url)
                rp.parse(resp.text.splitlines())
                parser = rp
                raw_delay = rp.crawl_delay(self.user_agent)
                if raw_delay is None:
                    raw_delay = rp.crawl_delay("*")
                if raw_delay is not None:
                    try:
                        crawl_delay = float(raw_delay)
                    except (TypeError, ValueError):
                        crawl_delay = None
            elif resp.status_code in (401, 403):
                # 網域明確拒絕存取 robots.txt，保守視為不允許爬取
                rp = RobotFileParser()
                rp.set_url(robots_url)
                rp.parse(["User-agent: *", "Disallow: /"])
                parser = rp
            else:
                # 404/410 或無 robots.txt 視為允許公開讀取
                parser = None
        except httpx.HTTPError as exc:
            logger.warning(
                "[%s] 無法取得 %s（%s），將依預設禮貌延遲規則繼續。",
                self.source_name,
                robots_url,
                exc,
            )
            parser = None

        with self._global_lock:
            self._robots_cache[cache_key] = (parser, crawl_delay)
        return parser, crawl_delay

    def _ensure_robots_allowed(self, url: str) -> Optional[float]:
        """驗證目標 URL 是否符合 robots.txt，並回傳 Crawl-delay（秒）。"""
        if not self.respect_robots:
            return None

        parsed = urlparse(url)
        if not parsed.scheme or not parsed.netloc:
            return None

        parser, crawl_delay = self._load_robots_parser(parsed.scheme, parsed.netloc)
        if parser is not None and not parser.can_fetch(self.user_agent, url):
            raise RobotsDisallowedError(url)
        return crawl_delay

    def _polite_wait(self, domain: str, crawl_delay: Optional[float] = None) -> None:
        """在同網域請求間插入 2~5 秒隨機延遲（或遵守較長的 Crawl-delay）。"""
        last_ts = self._domain_last_request_ts.get(domain)
        if last_ts is None:
            return

        jitter_delay = random.uniform(self.min_delay_seconds, self.max_delay_seconds)
        required_delay = max(jitter_delay, crawl_delay or 0.0)
        elapsed = time.monotonic() - last_ts
        remaining = required_delay - elapsed
        if remaining > 0:
            logger.debug(
                "[%s] 禮貌延遲 %.2f 秒（網域：%s）",
                self.source_name,
                remaining,
                domain,
            )
            self._sleep_fn(remaining)

    def request(
        self,
        method: str,
        url: str,
        *,
        params: Optional[Dict[str, Any]] = None,
        data: Optional[Dict[str, Any]] = None,
        json_body: Optional[Any] = None,
        headers: Optional[Dict[str, str]] = None,
        skip_robots: bool = False,
    ) -> httpx.Response:
        """送出受 robots.txt、同網域單線程節流與 tenacity 指數退避保護的 HTTP 請求。"""
        parsed = urlparse(url)
        domain = parsed.netloc.lower()
        domain_lock = self._get_domain_lock(domain)

        merged_headers = self._default_headers()
        if headers:
            merged_headers.update(headers)

        with domain_lock:
            crawl_delay = None if skip_robots else self._ensure_robots_allowed(url)

            def _do_single_request() -> httpx.Response:
                self._polite_wait(domain, crawl_delay=crawl_delay)
                try:
                    response = self._client.request(
                        method=method.upper(),
                        url=url,
                        params=params,
                        data=data,
                        json=json_body,
                        headers=merged_headers,
                        timeout=self.timeout_seconds,
                    )
                finally:
                    self._domain_last_request_ts[domain] = time.monotonic()

                status = response.status_code
                if status in RETRYABLE_STATUS_CODES:
                    raise RetryableHTTPError(
                        status_code=status,
                        url=url,
                        message=f"HTTP {status} from {url}",
                    )
                if status in PERMANENT_ABORT_STATUS_CODES or (
                    400 <= status < 500 and status != 429
                ):
                    raise PermanentHTTPError(
                        status_code=status,
                        url=url,
                        message=f"HTTP {status} from {url}",
                    )
                if status >= 500:
                    raise RetryableHTTPError(
                        status_code=status,
                        url=url,
                        message=f"HTTP {status} from {url}",
                    )
                return response

            retryer = Retrying(
                stop=stop_after_attempt(self.max_retries),
                wait=wait_exponential_jitter(initial=1.0, max=16.0, jitter=1.5),
                retry=retry_if_exception_type(
                    (
                        RetryableHTTPError,
                        httpx.TimeoutException,
                        httpx.NetworkError,
                        httpx.RemoteProtocolError,
                    )
                ),
                reraise=True,
                sleep=self._sleep_fn,
            )
            return retryer(_do_single_request)

    def fetch_json(
        self,
        url: str,
        *,
        params: Optional[Dict[str, Any]] = None,
        headers: Optional[Dict[str, str]] = None,
        skip_robots: bool = False,
    ) -> Any:
        response = self.request(
            "GET",
            url,
            params=params,
            headers=headers,
            skip_robots=skip_robots,
        )
        return response.json()

    def fetch_soup(
        self,
        url: str,
        *,
        params: Optional[Dict[str, Any]] = None,
        headers: Optional[Dict[str, str]] = None,
    ) -> BeautifulSoup:
        response = self.request("GET", url, params=params, headers=headers)
        try:
            return BeautifulSoup(response.text, "lxml")
        except Exception:
            return BeautifulSoup(response.text, "html.parser")

    @abstractmethod
    def fetch(self) -> List[ScrapedItem]:
        """抓取並回傳標準化的 ScrapedItem 清單。"""
