"""Phase 2 完整測試：BaseScraper 合規與重試、TDX V2.0、iCulture、市集原型、摘要標籤與去重入庫。"""

from __future__ import annotations

import json
import sys
import unittest
from datetime import date
from pathlib import Path
from typing import Any, List

import httpx
from bs4 import BeautifulSoup
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.db.base import Base  # noqa: E402
from app.db.models import (  # noqa: E402
    Attraction,
    CrawlerLog,
    Event,
    FamilyHotel,
    HolidayCalendar,
    Market,
    Restaurant,
)
from app.scrapers.base import BaseScraper  # noqa: E402
from app.scrapers.campgrounds import TaiwanCampgroundScraper  # noqa: E402
from app.scrapers.holiday_calendar import TaiwanHolidayCalendarScraper  # noqa: E402
from app.scrapers.iculture import ICultureScraper  # noqa: E402
from app.scrapers.markets import (  # noqa: E402
    Huashan1914Scraper,
    Pier2Scraper,
    parse_taiwan_date_range,
)
from app.scrapers.tdx import (  # noqa: E402
    TDXActivityScraper,
    TDXBaseScraper,
    TDXHotelScraper,
    TDXRestaurantScraper,
    TDXScenicSpotScraper,
)
from app.scrapers.types import (  # noqa: E402
    PermanentHTTPError,
    RobotsDisallowedError,
    ScrapedItem,
)
from app.services.pipeline import DataPipelineRunner, deactivate_expired_items  # noqa: E402
from app.services.summarizer import RuleBasedContentProcessor  # noqa: E402


class DummyScraper(BaseScraper):
    source_name = "dummy_source"

    def fetch(self) -> List[ScrapedItem]:
        return []


class FailingScraper(BaseScraper):
    source_name = "broken_source"

    def fetch(self) -> List[ScrapedItem]:
        raise RuntimeError("模擬上游端點故障")


class StaticItemsScraper(BaseScraper):
    source_name = "static_source"

    def __init__(self, items: List[ScrapedItem], **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self._items = items

    def fetch(self) -> List[ScrapedItem]:
        return self._items


class TestBaseScraperComplianceAndRetry(unittest.TestCase):
    def setUp(self) -> None:
        BaseScraper.reset_domain_state()

    def test_robots_disallow_blocks_request(self) -> None:
        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/robots.txt":
                return httpx.Response(
                    200, text="User-agent: *\nDisallow: /private/\nCrawl-delay: 3\n"
                )
            return httpx.Response(200, text="secret")

        client = httpx.Client(transport=httpx.MockTransport(handler))
        sleeps: List[float] = []
        scraper = DummyScraper(
            client=client,
            min_delay_seconds=2.0,
            max_delay_seconds=5.0,
            sleep_fn=sleeps.append,
        )
        with scraper:
            with self.assertRaises(RobotsDisallowedError):
                scraper.request("GET", "https://example.tw/private/data")

    def test_polite_delay_and_crawl_delay_and_headers(self) -> None:
        captured_headers: List[dict] = []

        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/robots.txt":
                return httpx.Response(200, text="User-agent: *\nCrawl-delay: 4\n")
            captured_headers.append(dict(request.headers))
            return httpx.Response(200, json={"ok": True})

        client = httpx.Client(transport=httpx.MockTransport(handler))
        sleeps: List[float] = []
        scraper = DummyScraper(
            client=client,
            min_delay_seconds=2.0,
            max_delay_seconds=3.0,
            sleep_fn=sleeps.append,
        )
        with scraper:
            scraper.request("GET", "https://polite.tw/page1")
            scraper.request("GET", "https://polite.tw/page2")

        self.assertEqual(len(captured_headers), 2)
        self.assertIn("zh-TW", captured_headers[0]["accept-language"])
        self.assertIn("TaiwanPulseBot", captured_headers[0]["user-agent"])
        # 第二次請求必須遵守至少 Crawl-delay=4 秒的等待
        self.assertEqual(len(sleeps), 1)
        self.assertGreaterEqual(sleeps[0], 3.9)

    def test_retry_on_429_and_503_up_to_3_times(self) -> None:
        calls = {"count": 0}

        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/robots.txt":
                return httpx.Response(404)
            calls["count"] += 1
            if calls["count"] == 1:
                return httpx.Response(429, text="Too Many Requests")
            if calls["count"] == 2:
                return httpx.Response(503, text="Service Unavailable")
            return httpx.Response(200, json={"recovered": True})

        client = httpx.Client(transport=httpx.MockTransport(handler))
        scraper = DummyScraper(
            client=client,
            min_delay_seconds=0.0,
            max_delay_seconds=0.0,
            max_retries=3,
            sleep_fn=lambda _: None,
        )
        with scraper:
            data = scraper.fetch_json("https://retry.tw/api")
        self.assertEqual(calls["count"], 3)
        self.assertEqual(data, {"recovered": True})

    def test_abort_immediately_on_403_and_404_without_retry(self) -> None:
        for status_code in (403, 404):
            BaseScraper.reset_domain_state()
            calls = {"count": 0}

            def handler(request: httpx.Request, code: int = status_code) -> httpx.Response:
                if request.url.path == "/robots.txt":
                    return httpx.Response(404)
                calls["count"] += 1
                return httpx.Response(code, text="denied or missing")

            client = httpx.Client(transport=httpx.MockTransport(handler))
            scraper = DummyScraper(
                client=client,
                min_delay_seconds=0.0,
                max_delay_seconds=0.0,
                max_retries=3,
                sleep_fn=lambda _: None,
            )
            with scraper:
                with self.assertRaises(PermanentHTTPError) as ctx:
                    scraper.request("GET", f"https://abort-{status_code}.tw/item")
            self.assertEqual(ctx.exception.status_code, status_code)
            self.assertEqual(calls["count"], 1)


class TestSummarizerAndScrapers(unittest.TestCase):
    def setUp(self) -> None:
        BaseScraper.reset_domain_state()
        TDXBaseScraper.reset_token_cache()

    def test_rule_based_summarizer_and_tags(self) -> None:
        processor = RuleBasedContentProcessor()
        long_html = (
            "<p>週末親子免費參觀！本館設有室內展覽館與兒童遊戲室，適合全家大小雨天備案前來體驗文創手作市集與在地美食甜點，快來一起玩樂吧！</p>"
        )
        summary = processor.summarize(long_html, max_length=50)
        assert summary is not None
        self.assertTrue(summary.endswith("…"))
        self.assertLessEqual(len(summary), 51)
        self.assertNotIn("<p>", summary)

        tags = processor.extract_tags(long_html, category="events")
        self.assertIn("#親子友善", tags)
        self.assertIn("#室內備案", tags)
        self.assertIn("#免費入場", tags)
        self.assertIn("#文創手作", tags)

    def test_tdx_v2_oauth_and_normalization(self) -> None:
        def handler(request: httpx.Request) -> httpx.Response:
            if "openid-connect/token" in str(request.url):
                return httpx.Response(
                    200, json={"access_token": "mock-token", "expires_in": 3600}
                )
            assert request.headers.get("authorization") == "Bearer mock-token"
            if "/Tourism/Event" in str(request.url):
                return httpx.Response(
                    200,
                    json={
                        "value": [
                            {
                                "EventID": "ACT-001",
                                "EventName": "臺南府城文創市集",
                                "PostalAddress": {
                                    "City": "臺南市",
                                    "Town": "中西區",
                                    "StreetAddress": "中正路1號",
                                },
                                "StartDateTime": "2027-01-09T10:00:00+08:00",
                                "EndDateTime": "2027-01-10T18:00:00+08:00",
                                "Description": "集合南台灣特色手作攤位與親子免費DIY體驗活動，歡迎毛孩同行。",
                                "PositionLat": 22.9908,
                                "PositionLon": 120.2005,
                                "WebsiteUrl": "https://tainan.example/market",
                            }
                        ]
                    },
                )
            if "/Tourism/Attraction" in str(request.url):
                return httpx.Response(
                    200,
                    json={
                        "value": [
                            {
                                "AttractionID": "SPOT-001",
                                "AttractionName": "臺北市陽明山國家公園",
                                "PostalAddress": {
                                    "City": "臺北市",
                                    "Town": "北投區",
                                    "StreetAddress": "竹子湖路1-20號",
                                },
                                "ServiceTimeInfo": "全天開放",
                                "Description": "春季可賞櫻花與海芋花海，適合親子步道踏青。",
                                "PositionLat": 25.1942,
                                "PositionLon": 121.5609,
                            }
                        ]
                    },
                )
            if "/Tourism/Hotel" in str(request.url):
                return httpx.Response(
                    200,
                    json={
                        "value": [
                            {
                                "HotelID": "HTL-001",
                                "HotelName": "蘭城親子溫泉渡假飯店",
                                "PostalAddress": {
                                    "City": "宜蘭縣",
                                    "Town": "宜蘭市",
                                    "StreetAddress": "民權路二段36號",
                                },
                                "Description": "擁有大型兒童遊戲室、溫水戲水泳池與嬰兒床備品。",
                                "LowestPrice": 6800,
                                "CeilingPrice": 12000,
                                "PositionLat": 24.754,
                                "PositionLon": 121.75,
                            }
                        ]
                    },
                )
            if "/Tourism/Restaurant" in str(request.url):
                return httpx.Response(
                    200,
                    json={
                        "value": [
                            {
                                "RestaurantID": "RES-001",
                                "RestaurantName": "府城古早味小吃",
                                "PostalAddress": {
                                    "City": "臺南市",
                                    "Town": "中西區",
                                    "StreetAddress": "國華街二段10號",
                                },
                                "ServiceTimeInfo": "10:00-19:00",
                                "Description": "百年老店招牌碗粿與虱目魚湯。",
                                "PositionLat": 22.992,
                                "PositionLon": 120.197,
                            }
                        ]
                    },
                )
            return httpx.Response(404)

        client = httpx.Client(transport=httpx.MockTransport(handler))
        common_kwargs = {
            "client_id": "test-id",
            "client_secret": "test-secret",
            "client": client,
            "min_delay_seconds": 0.0,
            "max_delay_seconds": 0.0,
            "sleep_fn": lambda _: None,
        }

        act_items = TDXActivityScraper(**common_kwargs).fetch()
        spot_items = TDXScenicSpotScraper(**common_kwargs).fetch()
        hotel_items = TDXHotelScraper(**common_kwargs).fetch()
        rest_items = TDXRestaurantScraper(**common_kwargs).fetch()

        self.assertEqual(len(act_items), 1)
        self.assertEqual(act_items[0].category, "markets")
        self.assertEqual(len(spot_items), 1)
        self.assertIn("櫻花", spot_items[0].extra["seasonal_highlights"] or "")
        self.assertEqual(len(hotel_items), 1)
        self.assertEqual(len(rest_items), 1)
        self.assertIn("google.com/maps", rest_items[0].extra["map_url"])

    def test_iculture_and_market_html_parsing(self) -> None:
        mock_iculture = [
            {
                "UID": "IC-100",
                "title": "國立臺灣美術館親子互動特展",
                "descriptionFilterHtml": "<p>適合兒童與家長的室內免費藝術展覽。</p>",
                "masterUnit": ["國立臺灣美術館"],
                "sourceWebPromote": "https://ntmofa.example/exhibition",
                "showInfo": [
                    {
                        "time": "2027/01/02 09:00:00",
                        "endTime": "2027/03/31 17:00:00",
                        "location": "臺中市西區五權西路一段2號",
                        "locationName": "國立臺灣美術館",
                        "onSales": "N",
                        "price": "免費",
                        "latitude": "24.1408",
                        "longitude": "120.6636",
                    }
                ],
            }
        ]

        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/robots.txt":
                return httpx.Response(404)
            return httpx.Response(200, text=json.dumps(mock_iculture))

        client = httpx.Client(transport=httpx.MockTransport(handler))
        scraper = ICultureScraper(
            categories=(("4", "親子活動"),),
            reference_date=date(2027, 1, 1),
            client=client,
            min_delay_seconds=0.0,
            max_delay_seconds=0.0,
            sleep_fn=lambda _: None,
        )
        items = scraper.fetch()
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0].category, "events")
        self.assertIn("#親子友善", items[0].tags)

        # 驗證華山與駁二 HTML 解析與台灣日期解析
        self.assertEqual(
            parse_taiwan_date_range("2027/01/09 - 01/10"),
            (date(2027, 1, 9), date(2027, 1, 10)),
        )
        huashan_html = """
        <ul class="event-list">
          <li class="item-static">
            <a href="/w/huashan1914/exhibition_detail?id=1">
              <div class="card-text-name">華山週末手作市集</div>
              <p>2027/01/09 - 2027/01/10 免費入場</p>
            </a>
          </li>
        </ul>
        """
        huashan_items = Huashan1914Scraper().parse_listing(
            BeautifulSoup(huashan_html, "html.parser"),
            Huashan1914Scraper.listing_url,
        )
        self.assertEqual(len(huashan_items), 1)
        self.assertEqual(huashan_items[0].category, "markets")
        self.assertEqual(huashan_items[0].start_date, date(2027, 1, 9))

        pier2_html = """
        <div class="exhibition-item">
          <a href="/exhibition/info/999/">
            <h3>駁二藝術特區當代設計展</h3>
            <span>2027.01.01 ~ 2027.02.28</span>
          </a>
        </div>
        """
        pier2_items = Pier2Scraper().parse_listing(
            BeautifulSoup(pier2_html, "html.parser"),
            Pier2Scraper.listing_url,
        )
        self.assertEqual(len(pier2_items), 1)
        self.assertEqual(pier2_items[0].category, "events")
        self.assertEqual(pier2_items[0].end_date, date(2027, 2, 28))

    def test_campground_csv_parsing_and_legal_filtering(self) -> None:
        sample_csv = (
            "露營場名稱,縣市別,縣市代碼,鄉/鎮/市/區,營業狀態,經度,緯度,地址,電話,手機,網站,"
            "符合相關法規露營場／違反相關法規露營場,違反相關法規,是否有在原民區,露營場設置時間\n"
            "稻庄休閒農場,宜蘭縣,10002,三星鄉,營業中,121.628,24.669,宜蘭縣三星鄉福和路71巷16號,03-9892809,,https://example.tw/camp1,符合相關法規露營場,,否,合法登記\n"
            "違規示範營區,臺中市,66000,和平區,營業中,120.9,24.2,臺中市和平區山路1號,,,https://example.tw/bad,違反相關法規露營場,農地違規,是,\n"
            "暫停營業營區,南投縣,10008,仁愛鄉,停業,121.1,24.0,南投縣仁愛鄉2號,,,,符合相關法規露營場,,是,\n"
            "武陵山林露營區,臺中市,66000,和平區,營業中,121.31,24.35,臺中市和平區武陵路3號,04-25901259,,wuling-farm.com.tw,符合相關法規露營場,,是,森林遊樂區\n"
        )
        scraper = TaiwanCampgroundScraper(max_items=10)
        items = scraper.parse_csv_text(sample_csv)
        self.assertEqual(len(items), 2)
        names = {it.name for it in items}
        self.assertEqual(names, {"稻庄休閒農場", "武陵山林露營區"})
        wuling = next(it for it in items if it.name == "武陵山林露營區")
        self.assertEqual(wuling.source_url, "https://wuling-farm.com.tw")
        self.assertTrue(wuling.extra["in_indigenous_area"])
        self.assertIn("#合法露營場", wuling.tags)


class TestPipelineDeduplicationAndIsolation(unittest.TestCase):
    def setUp(self) -> None:
        BaseScraper.reset_domain_state()
        self.engine = create_engine("sqlite:///:memory:", future=True)
        Base.metadata.create_all(bind=self.engine)
        self.Session = sessionmaker(bind=self.engine, future=True)
        self.db = self.Session()

    def tearDown(self) -> None:
        self.db.close()
        self.engine.dispose()

    def test_normalization_deduplication_expiry_and_fault_isolation(self) -> None:
        # 1. 先同步保底辦公日曆表（不連網）
        cal = TaiwanHolidayCalendarScraper(
            year=2027,
            client=httpx.Client(
                transport=httpx.MockTransport(lambda _: httpx.Response(503))
            ),
            min_delay_seconds=0.0,
            max_delay_seconds=0.0,
            max_retries=1,
            sleep_fn=lambda _: None,
        )
        cal_report = cal.sync_to_db(self.db, allow_fallback=True)
        self.assertEqual(cal_report.status, "success")
        self.assertEqual(
            self.db.query(HolidayCalendar).count(),
            365,
        )

        # 2. 建立測試資料（含「臺」字、過期活動與重複資料）
        sample_items = [
            ScrapedItem(
                category="markets",
                name="臺北市週末文創市集",
                source_name="static_source",
                source_url="https://example.tw/m1",
                raw_city="臺北市",
                address="臺北市中正區八德路一段1號",
                location_name="華山文創園區",
                raw_description="超熱鬧的親子手作市集，免費入場且有室內備案場地。",
                start_date=date(2027, 1, 9),
                end_date=date(2027, 1, 10),
            ),
            ScrapedItem(
                category="events",
                name="已結束快閃店",
                source_name="static_source",
                source_url="https://example.tw/e_old",
                raw_city="臺南市",
                address="臺南市中西區中正路1號",
                location_name="林百貨",
                raw_description="去年結束的快閃活動。",
                start_date=date(2026, 12, 1),
                end_date=date(2026, 12, 20),
            ),
            ScrapedItem(
                category="family_hotels",
                name="蘭城親子渡假飯店",
                source_name="static_source",
                source_url="https://example.tw/h1",
                raw_city="宜蘭縣",
                address="宜蘭縣宜蘭市民權路二段36號",
                raw_description="附設大型兒童遊戲室、溫水泳池與嬰兒床。",
            ),
        ]

        runner = DataPipelineRunner(self.db, reference_date=date(2027, 1, 1))

        # 3. 混合「正常來源 + 故障來源 + 無金鑰略過來源」，驗證故障隔離
        reports = runner.run_all(
            [
                FailingScraper(min_delay_seconds=0.0, max_delay_seconds=0.0),
                TDXActivityScraper(
                    client_id="",
                    client_secret="",
                    min_delay_seconds=0.0,
                    max_delay_seconds=0.0,
                ),
                StaticItemsScraper(
                    sample_items, min_delay_seconds=0.0, max_delay_seconds=0.0
                ),
            ]
        )

        self.assertEqual([r.status for r in reports], ["failed", "skipped", "success"])
        self.assertEqual(reports[2].items_inserted, 3)

        # 驗證「臺→台」正規化與區域對應
        market = self.db.execute(select(Market)).scalar_one()
        self.assertEqual(market.region, "北部")
        self.assertEqual(market.city, "台北市")
        self.assertEqual(market.district, "中正區")
        self.assertEqual(market.name, "台北市週末文創市集")
        self.assertTrue(market.is_weekend_holiday)
        self.assertTrue(market.is_active)
        self.assertIn("#親子友善", market.tags)

        # 驗證過期活動已自動下架
        old_event = self.db.execute(select(Event)).scalar_one()
        self.assertEqual(old_event.region, "南部")
        self.assertEqual(old_event.city, "台南市")
        self.assertFalse(old_event.is_active)

        # 驗證親子飯店設施標籤
        hotel = self.db.execute(select(FamilyHotel)).scalar_one()
        self.assertEqual(hotel.region, "東部")
        self.assertIn("#兒童遊戲室", hotel.family_facility_tags)
        self.assertIn("#戲水泳池", hotel.family_facility_tags)

        # 4. 再次寫入完全相同資料（即使「臺/台」不同），驗證 content_hash 去重不重複新增
        dup_item = [
            ScrapedItem(
                category="markets",
                name="台北市週末文創市集",
                source_name="static_source",
                source_url="https://example.tw/m1",
                raw_city="台北市",
                address="台北市中正區八德路一段1號",
                location_name="華山文創園區",
                raw_description="更新後的描述文字。",
                start_date=date(2027, 1, 9),
                end_date=date(2027, 1, 10),
            )
        ]
        second_report = runner.run_scraper(
            StaticItemsScraper(dup_item, min_delay_seconds=0.0, max_delay_seconds=0.0)
        )
        self.assertEqual(second_report.items_inserted, 0)
        self.assertEqual(second_report.items_updated, 1)
        self.assertEqual(self.db.query(Market).count(), 1)

        # 5. 驗證 deactivate_expired_items 針對未來參考日能下架過期市集
        deactivated = deactivate_expired_items(self.db, reference_date=date(2027, 1, 15))
        self.assertEqual(deactivated["markets"], 1)
        self.db.refresh(market)
        self.assertFalse(market.is_active)

        # 6. 驗證 crawler_logs 完整留存（1 calendar + 3 run_all + 1 second_report = 5 筆）
        logs = self.db.execute(select(CrawlerLog)).scalars().all()
        self.assertEqual(len(logs), 5)


if __name__ == "__main__":
    unittest.main()
