"""應用程式設定模組：由專案根目錄 `.env` 載入環境變數。"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import List

try:
    from dotenv import load_dotenv
except ImportError:  # pragma: no cover - 允許在尚未安裝第三方套件時仍可執行基礎腳本
    load_dotenv = None

PROJECT_ROOT = Path(__file__).resolve().parents[2]
ENV_FILE = PROJECT_ROOT / ".env"

if load_dotenv is not None and ENV_FILE.exists():
    load_dotenv(dotenv_path=ENV_FILE, override=False)


def _as_bool(value: str, default: bool = False) -> bool:
    if not value:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _resolve_database_url(raw_url: str) -> str:
    """若為相對路徑 SQLite URL，自動解析至專案根目錄下。"""
    if raw_url.startswith("sqlite:///./"):
        rel_path = raw_url[len("sqlite:///./") :]
        abs_path = (PROJECT_ROOT / rel_path).resolve()
        return f"sqlite:///{abs_path}"
    return raw_url


@dataclass(frozen=True)
class Settings:
    # TDX V2.0 API (MVP Phase 2)
    tdx_client_id: str = field(default_factory=lambda: os.getenv("TDX_CLIENT_ID", ""))
    tdx_client_secret: str = field(
        default_factory=lambda: os.getenv("TDX_CLIENT_SECRET", "")
    )

    # Database (SQLite MVP; compatible with PostgreSQL / Supabase)
    database_url: str = field(
        default_factory=lambda: _resolve_database_url(
            os.getenv("DATABASE_URL", "sqlite:///./data/taiwan_pulse.db")
        )
    )

    # App
    app_env: str = field(default_factory=lambda: os.getenv("APP_ENV", "development"))
    app_host: str = field(default_factory=lambda: os.getenv("APP_HOST", "0.0.0.0"))
    app_port: int = field(default_factory=lambda: int(os.getenv("APP_PORT", "8000")))
    cors_origins: List[str] = field(
        default_factory=lambda: [
            o.strip()
            for o in os.getenv("CORS_ORIGINS", "http://localhost:3000").split(",")
            if o.strip()
        ]
    )
    timezone: str = field(default_factory=lambda: os.getenv("TIMEZONE", "Asia/Taipei"))

    # Scraper compliance & rate limiting
    scraper_user_agent: str = field(
        default_factory=lambda: os.getenv(
            "SCRAPER_USER_AGENT",
            "TaiwanPulseBot/1.0 (+https://taiwanpulse.local/bot; contact=admin@taiwanpulse.local)",
        )
    )
    scraper_timeout_seconds: float = field(
        default_factory=lambda: float(os.getenv("SCRAPER_TIMEOUT_SECONDS", "15"))
    )
    scraper_min_delay_seconds: float = field(
        default_factory=lambda: float(os.getenv("SCRAPER_MIN_DELAY_SECONDS", "2.0"))
    )
    scraper_max_delay_seconds: float = field(
        default_factory=lambda: float(os.getenv("SCRAPER_MAX_DELAY_SECONDS", "5.0"))
    )
    scraper_max_retries: int = field(
        default_factory=lambda: int(os.getenv("SCRAPER_MAX_RETRIES", "3"))
    )

    # Scheduler (Phase 4)
    scheduler_enabled: bool = field(
        default_factory=lambda: _as_bool(os.getenv("SCHEDULER_ENABLED", "false"))
    )
    daily_crawl_cron: str = field(
        default_factory=lambda: os.getenv("DAILY_CRAWL_CRON", "0 6 * * *")
    )
    weekly_crawl_cron: str = field(
        default_factory=lambda: os.getenv("WEEKLY_CRAWL_CRON", "0 4 * * 1")
    )

    # Reserved: Gemini AI
    gemini_api_key: str = field(default_factory=lambda: os.getenv("GEMINI_API_KEY", ""))
    gemini_model: str = field(
        default_factory=lambda: os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
    )
    enable_ai_summarizer: bool = field(
        default_factory=lambda: _as_bool(os.getenv("ENABLE_AI_SUMMARIZER", "false"))
    )

    # Reserved: LINE Bot
    line_channel_access_token: str = field(
        default_factory=lambda: os.getenv("LINE_CHANNEL_ACCESS_TOKEN", "")
    )
    line_channel_secret: str = field(
        default_factory=lambda: os.getenv("LINE_CHANNEL_SECRET", "")
    )
    enable_line_bot: bool = field(
        default_factory=lambda: _as_bool(os.getenv("ENABLE_LINE_BOT", "false"))
    )
    line_weekly_push_cron: str = field(
        default_factory=lambda: os.getenv("LINE_WEEKLY_PUSH_CRON", "0 18 * * 5")
    )


settings = Settings()
