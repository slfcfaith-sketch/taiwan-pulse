"""Taiwan Pulse APScheduler 自動化排程模組（Phase 4）。

排程策略：
- 每日更新（預設每天 06:00 Asia/Taipei）：
  政府辦公日曆表 + TDX V2.0 活動 + 文化部 iCulture + 華山/駁二市集爬蟲 + 自動下架過期活動
- 每週更新（預設每週一 04:00 Asia/Taipei）：
  TDX V2.0 風景景點 + 親子飯店 + 餐廳及小吃美食
- 預留每週五推播（預設每週五 18:00 Asia/Taipei，需啟用 ENABLE_LINE_BOT=true）：
  呼叫 LinePushService 針對活躍訂閱者推播訂閱區域／縣市的本週末精選情報
"""

from __future__ import annotations

import logging
from datetime import date
from typing import Any, Dict, List, Optional

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger

from app.config import settings
from app.db.base import SessionLocal, init_db
from app.scrapers import (
    Huashan1914Scraper,
    ICultureScraper,
    Pier2Scraper,
    TDXActivityScraper,
    TDXHotelScraper,
    TDXRestaurantScraper,
    TDXScenicSpotScraper,
    TaiwanCampgroundScraper,
    TaiwanHolidayCalendarScraper,
)
from app.services.line_push import LinePushService
from app.services.pipeline import DataPipelineRunner, deactivate_expired_items

logger = logging.getLogger(__name__)


def _parse_cron_trigger(cron_expr: str, tz: str) -> CronTrigger:
    """解析標準 5 欄 Cron 表達式（分 時 日 月 週）。"""
    return CronTrigger.from_crontab(cron_expr, timezone=tz)


def run_daily_crawl_job() -> List[Dict[str, Any]]:
    """每日排程任務：更新市集、臨時活動、文化部藝文與政府辦公日曆，並下架過期活動。"""
    logger.info("🕒 [Scheduler] 開始執行每日資料更新（市集／活動／辦公日曆）")
    init_db()
    db = SessionLocal()
    try:
        results = []
        cal_report = TaiwanHolidayCalendarScraper(year=date.today().year).sync_to_db(
            db, allow_fallback=True
        )
        results.append(cal_report.__dict__)

        runner = DataPipelineRunner(db)
        reports = runner.run_all(
            [
                TDXActivityScraper(top=150),
                ICultureScraper(max_items_per_category=100),
                Huashan1914Scraper(max_items=40),
                Pier2Scraper(max_items=40),
            ]
        )
        results.extend(r.__dict__ for r in reports)
        logger.info("✅ [Scheduler] 每日資料更新完成，共執行 %d 個來源。", len(results))
        return results
    finally:
        db.close()


def run_weekly_crawl_job() -> List[Dict[str, Any]]:
    """每週排程任務：更新風景景點、親子飯店與餐廳美食。"""
    logger.info("🕒 [Scheduler] 開始執行每週資料更新（景點／親子飯店／美食）")
    init_db()
    db = SessionLocal()
    try:
        runner = DataPipelineRunner(db)
        reports = runner.run_all(
            [
                TDXScenicSpotScraper(top=200),
                TDXHotelScraper(top=200, only_family_friendly=False),
                TDXRestaurantScraper(top=200),
                TaiwanCampgroundScraper(max_items=200),
            ]
        )
        deactivate_expired_items(db)
        logger.info("✅ [Scheduler] 每週資料更新完成，共執行 %d 個來源。", len(reports))
        return [r.__dict__ for r in reports]
    finally:
        db.close()


def run_friday_line_push_job() -> Dict[str, Any]:
    """預留每週五 LINE Bot 推播任務（MVP 預設關閉，啟用後自動發送）。"""
    if not settings.enable_line_bot:
        logger.info("⏭️ [Scheduler] LINE Bot 推播未啟用（ENABLE_LINE_BOT=false），略過執行。")
        return {"status": "skipped", "reason": "ENABLE_LINE_BOT is false"}

    db = SessionLocal()
    try:
        service = LinePushService(db)
        return service.broadcast_weekend_digest()
    finally:
        db.close()


class PulseSchedulerManager:
    """管理 APScheduler 背景排程生命週期（掛載於 FastAPI lifespan 或獨立執行）。"""

    def __init__(self) -> None:
        self.scheduler: Optional[BackgroundScheduler] = None

    def start(self) -> BackgroundScheduler:
        if self.scheduler is not None and self.scheduler.running:
            return self.scheduler

        tz = settings.timezone
        scheduler = BackgroundScheduler(timezone=tz)

        scheduler.add_job(
            run_daily_crawl_job,
            trigger=_parse_cron_trigger(settings.daily_crawl_cron, tz),
            id="daily_markets_and_events",
            name="每日市集與活動更新",
            replace_existing=True,
            max_instances=1,
            coalesce=True,
        )
        scheduler.add_job(
            run_weekly_crawl_job,
            trigger=_parse_cron_trigger(settings.weekly_crawl_cron, tz),
            id="weekly_spots_hotels_restaurants",
            name="每週景點／親子飯店／美食更新",
            replace_existing=True,
            max_instances=1,
            coalesce=True,
        )
        scheduler.add_job(
            run_friday_line_push_job,
            trigger=_parse_cron_trigger(settings.line_weekly_push_cron, tz),
            id="friday_line_weekend_push",
            name="每週五 LINE Bot 本週末精選推播（預留）",
            replace_existing=True,
            max_instances=1,
            coalesce=True,
        )

        scheduler.start()
        self.scheduler = scheduler
        logger.info(
            "🚀 APScheduler 排程器已啟動（daily='%s', weekly='%s', line_push='%s'）",
            settings.daily_crawl_cron,
            settings.weekly_crawl_cron,
            settings.line_weekly_push_cron,
        )
        return scheduler

    def shutdown(self) -> None:
        if self.scheduler is not None and self.scheduler.running:
            self.scheduler.shutdown(wait=False)
            logger.info("🛑 APScheduler 排程器已停止。")

    def list_jobs(self) -> List[Dict[str, Any]]:
        if self.scheduler is None:
            return []
        return [
            {
                "id": job.id,
                "name": job.name,
                "next_run_time": job.next_run_time.isoformat()
                if job.next_run_time
                else None,
            }
            for job in self.scheduler.get_jobs()
        ]


scheduler_manager = PulseSchedulerManager()
