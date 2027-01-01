"""Phase 3 FastAPI 端點驗證測試。"""

from __future__ import annotations

import sys
import unittest
from datetime import date
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.db.base import Base, get_db  # noqa: E402
from app.main import create_app  # noqa: E402
from app.scrapers.types import ScrapedItem  # noqa: E402
from app.services.pipeline import DataPipelineRunner  # noqa: E402


class TestFastAPIEndpoints(unittest.TestCase):
    def setUp(self) -> None:
        self.engine = create_engine(
            "sqlite:///:memory:",
            future=True,
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        Base.metadata.create_all(bind=self.engine)
        self.Session = sessionmaker(bind=self.engine, future=True)

        db = self.Session()
        runner = DataPipelineRunner(db, reference_date=date(2027, 1, 1))
        runner.ingest_items(
            [
                ScrapedItem(
                    category="markets",
                    name="華山週末市集",
                    source_name="test",
                    raw_city="臺北市",
                    address="臺北市中正區八德路一段1號",
                    latitude=25.0441,
                    longitude=121.5294,
                    raw_description="親子手作市集免費入場。",
                    start_date=date(2027, 1, 1),
                    end_date=date(2027, 1, 3),
                ),
                ScrapedItem(
                    category="restaurants",
                    name="台南古早味碗粿",
                    source_name="test",
                    raw_city="臺南市",
                    address="臺南市中西區民族路三段11號",
                    latitude=22.9974,
                    longitude=120.1997,
                    raw_description="在地必吃古早味小吃。",
                    extra={"cuisine_type": "古早味小吃", "signature_dishes": ["碗粿"]},
                ),
                ScrapedItem(
                    category="attractions",
                    name="澎湖跨海大橋",
                    source_name="test",
                    raw_city="澎湖縣",
                    address="澎湖縣白沙鄉通梁村",
                    latitude=23.6509,
                    longitude=119.5558,
                    raw_description="離島自然海景地標。",
                ),
            ]
        )
        db.close()

        app = create_app()

        def _override_db():
            session = self.Session()
            try:
                yield session
            finally:
                session.close()

        app.dependency_overrides[get_db] = _override_db
        self.client = TestClient(app)

    def tearDown(self) -> None:
        self.engine.dispose()

    def test_health_and_regions_meta(self) -> None:
        res = self.client.get("/api/health")
        self.assertEqual(res.status_code, 200)
        body = res.json()
        self.assertEqual(body["status"], "ok")
        self.assertEqual(body["total_active_items"], 3)

        meta = self.client.get("/api/meta/regions")
        self.assertEqual(meta.status_code, 200)
        self.assertEqual(len(meta.json()["regions"]), 5)

    def test_multi_filter_items_and_weekend_picks(self) -> None:
        # 依區域篩選（北部）
        r_north = self.client.get("/api/items", params={"region": "北部"})
        self.assertEqual(r_north.status_code, 200)
        self.assertEqual(r_north.json()["total"], 1)
        self.assertEqual(r_north.json()["items"][0]["city"], "台北市")

        # 依多選縣市篩選
        r_cities = self.client.get(
            "/api/items", params={"cities": "台南市,澎湖縣"}
        )
        self.assertEqual(r_cities.status_code, 200)
        self.assertEqual(r_cities.json()["total"], 2)

        # 依標籤篩選
        r_tags = self.client.get("/api/items", params={"tags": "#親子友善"})
        self.assertEqual(r_tags.status_code, 200)
        self.assertEqual(r_tags.json()["total"], 1)

        # 本週末精選
        r_weekend = self.client.get("/api/weekend-picks")
        self.assertEqual(r_weekend.status_code, 200)
        self.assertGreaterEqual(r_weekend.json()["total"], 1)


if __name__ == "__main__":
    unittest.main()
