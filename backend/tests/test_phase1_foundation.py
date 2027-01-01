"""Phase 1 基礎驗證測試：區域常數正規化與資料庫 Schema / 索引完整性。"""

from __future__ import annotations

import sqlite3
import sys
import unittest
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.constants.regions import (  # noqa: E402
    ALL_CITIES,
    ALL_REGIONS,
    CITY_TO_REGION,
    REGION_TO_CITIES,
    extract_district,
    normalize_city,
    normalize_tai_char,
    resolve_region_and_city,
)


class TestTaiwanRegions(unittest.TestCase):
    def test_regions_and_cities_completeness(self) -> None:
        self.assertEqual(ALL_REGIONS, ["北部", "中部", "南部", "東部", "離島"])
        self.assertEqual(len(ALL_CITIES), 22)
        self.assertEqual(len(CITY_TO_REGION), 22)
        self.assertEqual(
            REGION_TO_CITIES["北部"],
            ["台北市", "新北市", "基隆市", "桃園市", "新竹市", "新竹縣"],
        )
        self.assertEqual(
            REGION_TO_CITIES["中部"],
            ["苗栗縣", "台中市", "彰化縣", "南投縣", "雲林縣"],
        )
        self.assertEqual(
            REGION_TO_CITIES["南部"],
            ["嘉義市", "嘉義縣", "台南市", "高雄市", "屏東縣"],
        )
        self.assertEqual(
            REGION_TO_CITIES["東部"],
            ["宜蘭縣", "花蓮縣", "台東縣"],
        )
        self.assertEqual(
            REGION_TO_CITIES["離島"],
            ["澎湖縣", "金門縣", "連江縣"],
        )

    def test_tai_character_normalization_and_region_resolution(self) -> None:
        self.assertEqual(normalize_tai_char("臺北市信義區"), "台北市信義區")
        self.assertEqual(resolve_region_and_city("臺北市"), ("北部", "台北市"))
        self.assertEqual(resolve_region_and_city("臺中市"), ("中部", "台中市"))
        self.assertEqual(resolve_region_and_city("臺南市"), ("南部", "台南市"))
        self.assertEqual(resolve_region_and_city("臺東縣"), ("東部", "台東縣"))
        self.assertEqual(resolve_region_and_city("馬祖"), ("離島", "連江縣"))

    def test_tdx_city_codes(self) -> None:
        self.assertEqual(resolve_region_and_city("Taipei"), ("北部", "台北市"))
        self.assertEqual(resolve_region_and_city("NewTaipei"), ("北部", "新北市"))
        self.assertEqual(resolve_region_and_city("Taichung"), ("中部", "台中市"))
        self.assertEqual(resolve_region_and_city("Kaohsiung"), ("南部", "高雄市"))
        self.assertEqual(resolve_region_and_city("LienchiangCounty"), ("離島", "連江縣"))

    def test_address_fallback_and_district_extraction(self) -> None:
        region, city = resolve_region_and_city(
            raw_city=None, address="700 臺南市中西區中正路1號"
        )
        self.assertEqual((region, city), ("南部", "台南市"))
        self.assertEqual(extract_district("700 臺南市中西區中正路1號", city), "中西區")

        self.assertEqual(
            normalize_city(address="100 台北市中正區八德路一段1號"), "台北市"
        )
        self.assertEqual(
            extract_district("100 台北市中正區八德路一段1號", "台北市"), "中正區"
        )
        self.assertEqual(
            extract_district("265宜蘭縣羅東鎮公正路100號", "宜蘭縣"), "羅東鎮"
        )


class TestDatabaseSchema(unittest.TestCase):
    def setUp(self) -> None:
        schema_sql = (BACKEND_DIR / "app" / "db" / "schema.sql").read_text(
            encoding="utf-8"
        )
        self.conn = sqlite3.connect(":memory:")
        self.conn.executescript(schema_sql)

    def tearDown(self) -> None:
        self.conn.close()

    def test_all_tables_and_composite_indexes_exist(self) -> None:
        tables = {
            row[0]
            for row in self.conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()
        }
        expected_tables = {
            "markets",
            "events",
            "attractions",
            "family_hotels",
            "restaurants",
            "line_subscriptions",
            "crawler_logs",
            "holiday_calendar",
        }
        self.assertTrue(expected_tables.issubset(tables))

        indexes = {
            row[0]
            for row in self.conn.execute(
                "SELECT name FROM sqlite_master WHERE type='index'"
            ).fetchall()
        }
        for content_table in [
            "markets",
            "events",
            "attractions",
            "family_hotels",
            "restaurants",
        ]:
            self.assertIn(f"idx_{content_table}_region_city_active", indexes)

    def test_crawler_logs_status_constraint(self) -> None:
        self.conn.execute(
            "INSERT INTO crawler_logs (source_name, status, items_fetched) VALUES (?, ?, ?)",
            ("tdx_activity", "success", 10),
        )
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute(
                "INSERT INTO crawler_logs (source_name, status, items_fetched) VALUES (?, ?, ?)",
                ("tdx_activity", "unknown_status", 0),
            )

    def test_content_hash_uniqueness(self) -> None:
        self.conn.execute(
            """
            INSERT INTO markets (name, region, city, source_name, content_hash)
            VALUES ('華山週末市集', '北部', '台北市', 'huashan1914', 'hash_abc_123')
            """
        )
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute(
                """
                INSERT INTO markets (name, region, city, source_name, content_hash)
                VALUES ('華山週末市集', '北部', '台北市', 'huashan1914', 'hash_abc_123')
                """
            )


if __name__ == "__main__":
    unittest.main()
