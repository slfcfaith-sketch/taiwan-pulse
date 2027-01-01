"""Taiwan Pulse 資料蒐集管線執行腳本。

用法範例：
  # 執行全部來源（政府辦公日曆 + TDX V2.0 + 文化部 iCulture + 華山/駁二市集原型）
  backend/.venv/bin/python backend/scripts/run_pipeline.py --mode all

  # 僅執行每日來源（市集、活動、iCulture）
  backend/.venv/bin/python backend/scripts/run_pipeline.py --mode daily

  # 僅執行每週來源（景點、親子飯店、餐廳）
  backend/.venv/bin/python backend/scripts/run_pipeline.py --mode weekly
"""

from __future__ import annotations

import argparse
import logging
import sys
from datetime import date
from pathlib import Path
from typing import List

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from sqlalchemy import func, select  # noqa: E402

from app.db.base import SessionLocal, init_db  # noqa: E402
from app.db.models import (  # noqa: E402
    Attraction,
    Campground,
    Event,
    FamilyHotel,
    HolidayCalendar,
    Market,
    Restaurant,
)
from app.scrapers import (  # noqa: E402
    BaseScraper,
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
from app.services.pipeline import DataPipelineRunner  # noqa: E402


def build_scrapers(mode: str, limit: int) -> List[BaseScraper]:
    daily_scrapers: List[BaseScraper] = [
        TDXActivityScraper(top=limit),
        ICultureScraper(max_items_per_category=min(limit, 80)),
        Huashan1914Scraper(max_items=min(limit, 30)),
        Pier2Scraper(max_items=min(limit, 30)),
    ]
    weekly_scrapers: List[BaseScraper] = [
        TDXScenicSpotScraper(top=limit),
        TDXHotelScraper(top=limit, only_family_friendly=False),
        TDXRestaurantScraper(top=limit),
        TaiwanCampgroundScraper(max_items=max(limit, 120)),
    ]

    if mode == "daily":
        return daily_scrapers
    if mode == "weekly":
        return weekly_scrapers
    if mode == "iculture":
        return [ICultureScraper(max_items_per_category=min(limit, 80))]
    if mode == "campgrounds":
        return [TaiwanCampgroundScraper(max_items=max(limit, 120))]
    if mode == "tdx":
        return [
            TDXActivityScraper(top=limit),
            TDXScenicSpotScraper(top=limit),
            TDXHotelScraper(top=limit, only_family_friendly=False),
            TDXRestaurantScraper(top=limit),
        ]
    if mode == "markets":
        return [
            Huashan1914Scraper(max_items=min(limit, 30)),
            Pier2Scraper(max_items=min(limit, 30)),
        ]
    if mode == "calendar":
        return []
    return daily_scrapers + weekly_scrapers


def main() -> None:
    parser = argparse.ArgumentParser(description="執行 Taiwan Pulse 資料蒐集管線")
    parser.add_argument(
        "--mode",
        choices=[
            "all",
            "daily",
            "weekly",
            "iculture",
            "tdx",
            "markets",
            "campgrounds",
            "calendar",
        ],
        default="all",
        help="要執行的資料來源群組（預設：all）",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=60,
        help="單一來源抓取上限筆數（預設：60）",
    )
    parser.add_argument(
        "--year",
        type=int,
        default=date.today().year,
        help="辦公日曆表同步年份（預設：今年）",
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="顯示詳細執行日誌",
    )
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )

    init_db()
    db = SessionLocal()
    try:
        reports = []

        if args.mode in ("all", "daily", "calendar"):
            cal_scraper = TaiwanHolidayCalendarScraper(year=args.year)
            reports.append(cal_scraper.sync_to_db(db, allow_fallback=True))

        scrapers = build_scrapers(args.mode, args.limit)
        if scrapers:
            runner = DataPipelineRunner(db)
            reports.extend(runner.run_all(scrapers))

        print("\n================ 管線執行報表 ================")
        for rep in reports:
            note = f" | 備註: {rep.error_message}" if rep.error_message else ""
            print(
                f"- {rep.source_name:<22} | {rep.status:<7} | "
                f"抓取 {rep.items_fetched:>4} | 新增 {rep.items_inserted:>4} | "
                f"更新 {rep.items_updated:>4}{note}"
            )

        print("\n================ 資料庫統計 ================")
        counts = {
            "markets (active)": db.scalar(
                select(func.count(Market.id)).where(Market.is_active.is_(True))
            ),
            "events (active)": db.scalar(
                select(func.count(Event.id)).where(Event.is_active.is_(True))
            ),
            "attractions (active)": db.scalar(
                select(func.count(Attraction.id)).where(Attraction.is_active.is_(True))
            ),
            "family_hotels (active)": db.scalar(
                select(func.count(FamilyHotel.id)).where(
                    FamilyHotel.is_active.is_(True)
                )
            ),
            "restaurants (active)": db.scalar(
                select(func.count(Restaurant.id)).where(Restaurant.is_active.is_(True))
            ),
            "campgrounds (active)": db.scalar(
                select(func.count(Campground.id)).where(Campground.is_active.is_(True))
            ),
            "holiday_calendar (days)": db.scalar(
                select(func.count(HolidayCalendar.calendar_date))
            ),
        }
        for label, count in counts.items():
            print(f"  * {label:<26}: {count}")
    finally:
        db.close()


if __name__ == "__main__":
    main()
