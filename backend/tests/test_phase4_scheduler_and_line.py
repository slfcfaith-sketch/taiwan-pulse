"""Phase 4 測試：APScheduler 排程註冊與 LINE Bot 每週五精選組裝。"""

from __future__ import annotations

import sys
import unittest
from datetime import date
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.db.base import Base  # noqa: E402
from app.db.models import LineSubscription  # noqa: E402
from app.scheduler.jobs import PulseSchedulerManager  # noqa: E402
from app.scrapers.types import ScrapedItem  # noqa: E402
from app.services.line_push import LinePushService  # noqa: E402
from app.services.pipeline import DataPipelineRunner  # noqa: E402


class TestPhase4SchedulerAndLineReserve(unittest.TestCase):
    def test_scheduler_registers_all_three_cron_jobs(self) -> None:
        mgr = PulseSchedulerManager()
        mgr.start()
        try:
            jobs = mgr.list_jobs()
            job_ids = {j["id"] for j in jobs}
            self.assertEqual(
                job_ids,
                {
                    "daily_markets_and_events",
                    "weekly_spots_hotels_restaurants",
                    "friday_line_weekend_push",
                },
            )
            for job in jobs:
                self.assertIsNotNone(job["next_run_time"])
        finally:
            mgr.shutdown()

    def test_line_push_digest_respects_subscribed_regions_and_skips_when_disabled(
        self,
    ) -> None:
        engine = create_engine("sqlite:///:memory:", future=True)
        Base.metadata.create_all(bind=engine)
        Session = sessionmaker(bind=engine, future=True)
        db = Session()
        try:
            runner = DataPipelineRunner(db, reference_date=date(2027, 1, 1))
            runner.ingest_items(
                [
                    ScrapedItem(
                        category="markets",
                        name="台北週末文創市集",
                        source_name="test",
                        source_url="https://example.tw/taipei",
                        raw_city="台北市",
                        raw_description="本週末於華山登場的親子手作市集。",
                        start_date=date(2027, 1, 1),
                        end_date=date(2027, 1, 3),
                    ),
                    ScrapedItem(
                        category="markets",
                        name="高雄港濱市集",
                        source_name="test",
                        source_url="https://example.tw/kh",
                        raw_city="高雄市",
                        raw_description="駁二週末市集。",
                        start_date=date(2027, 1, 1),
                        end_date=date(2027, 1, 3),
                    ),
                ]
            )

            sub = LineSubscription(
                line_user_id="U_TEST_001",
                subscribed_regions=["北部"],
                subscribed_cities=[],
                is_active=True,
            )
            db.add(sub)
            db.commit()

            service = LinePushService(db)
            msg = service.build_digest_message(sub)
            self.assertIn("台北週末文創市集", msg)
            self.assertNotIn("高雄港濱市集", msg)

            # MVP 預設關閉時安全略過
            result = service.broadcast_weekend_digest()
            self.assertEqual(result["status"], "skipped")
        finally:
            db.close()
            engine.dispose()


if __name__ == "__main__":
    unittest.main()
