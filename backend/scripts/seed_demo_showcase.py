"""選用展示種子腳本：補齊 TDX 金鑰啟用前的全台五大區域示範資料（標記 source_name='demo_seed'）。

用途：
- 當專案根目錄 `.env` 尚未配置 `TDX_CLIENT_ID` / `TDX_CLIENT_SECRET` 時，
  可執行本腳本補齊「風景景點、親子飯店、餐廳美食、各區特色市集」示範資料（涵蓋北、中、南、東、離島），
  讓前端地圖探索與兩層式區域篩選能完整體驗。
- 日後填入 TDX 金鑰執行 `run_pipeline.py --mode tdx` 後，可執行 `--clear` 一鍵移除所有 `demo_seed` 紀錄。
"""

from __future__ import annotations

import argparse
import sys
from datetime import date, timedelta
from pathlib import Path
from typing import List

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from sqlalchemy import delete  # noqa: E402

from app.db.base import SessionLocal, init_db  # noqa: E402
from app.db.models import (  # noqa: E402
    Attraction,
    Event,
    FamilyHotel,
    Market,
    Restaurant,
)
from app.scrapers.types import ScrapedItem  # noqa: E402
from app.services.pipeline import DataPipelineRunner  # noqa: E402

DEMO_SOURCE_NAME = "demo_seed"


def build_demo_items(today: date) -> List[ScrapedItem]:
    next_sat = today + timedelta(days=(5 - today.weekday()) % 7)
    next_sun = next_sat + timedelta(days=1)

    return [
        # --- 特色市集（跨區示範） ---
        ScrapedItem(
            category="markets",
            name="審計新村暮暮市集",
            source_name=DEMO_SOURCE_NAME,
            source_url="https://travel.taichung.gov.tw/",
            raw_city="臺中市",
            address="臺中市西區民生路368巷",
            location_name="審計新村文創聚落",
            latitude=24.1449,
            longitude=120.6626,
            raw_description="老宿舍群聚落每日開張的質感文創手作市集，匯聚插畫、甜點、植栽與獨立設計品牌，週末更有街頭演出。",
            tags=["#文創手作", "#寵物友善", "#免費入場"],
            start_date=today,
            end_date=next_sun + timedelta(days=14),
            time_info="11:00 - 19:00",
            extra={"organizer": "審計368新創聚落"},
        ),
        ScrapedItem(
            category="markets",
            name="駁二港濱職人手作市集",
            source_name=DEMO_SOURCE_NAME,
            source_url="https://pier2.khcc.gov.tw/",
            raw_city="高雄市",
            address="高雄市鹽埕區大勇路1號",
            location_name="駁二大義倉庫群",
            latitude=22.6199,
            longitude=120.2816,
            raw_description="吹著高雄港海風逛週末限定職人市集，結合手作選物、咖啡餐車與親子繪本角落，免門票自由入場。",
            tags=["#文創手作", "#親子友善", "#免費入場"],
            start_date=next_sat,
            end_date=next_sun,
            time_info="14:00 - 20:00",
            extra={"organizer": "駁二藝術特區"},
        ),
        ScrapedItem(
            category="markets",
            name="鐵花新聚落微光慢市集",
            source_name=DEMO_SOURCE_NAME,
            source_url="https://tour.taitung.gov.tw/",
            raw_city="臺東縣",
            address="臺東縣臺東市新生路135巷26號",
            location_name="鐵花新聚落草皮",
            latitude=22.7524,
            longitude=121.1494,
            raw_description="台東夜色下的彩繪熱氣球燈海與原民手作市集，集結在地農產、編織工藝與現場不插電音樂。",
            tags=["#夜遊推薦", "#文創手作", "#免費入場"],
            start_date=next_sat,
            end_date=next_sun + timedelta(days=7),
            time_info="17:00 - 22:00",
            extra={"organizer": "台東鐵花新聚落"},
        ),
        # --- 風景景點（北、中、南、東、離島全覆蓋） ---
        ScrapedItem(
            category="attractions",
            name="淡水漁人碼頭與情人橋",
            source_name=DEMO_SOURCE_NAME,
            source_url="https://newtaipei.travel/",
            raw_city="新北市",
            address="新北市淡水區觀海路199號",
            location_name="淡水漁人碼頭",
            latitude=25.1835,
            longitude=121.4106,
            raw_description="北台灣經典夕陽海景木棧道，適合親子騎單車、搭渡輪與欣賞夜間情人橋光雕秀。",
            tags=["#自然景觀", "#夜遊推薦", "#免費入場"],
            extra={
                "opening_hours": "全天開放（光雕秀 17:00 - 22:00）",
                "ticket_info": "免費入園",
                "seasonal_highlights": "秋冬夕陽清晰、夏季有仲夏繽紛樂煙火秀",
                "notes": "海風較大，傍晚建議攜帶薄外套。",
            },
        ),
        ScrapedItem(
            category="attractions",
            name="日月潭向山眺望平台與環湖自行車道",
            source_name=DEMO_SOURCE_NAME,
            source_url="https://www.sunmoonlake.gov.tw/",
            raw_city="南投縣",
            address="南投縣魚池鄉中山路599號",
            location_name="向山遊客中心",
            latitude=23.8519,
            longitude=120.9022,
            raw_description="清水模建築與湖光山色交織，平坦好騎的環湖自行車道非常適合親子同遊與攝影打卡。",
            tags=["#自然景觀", "#親子友善", "#免費入場"],
            extra={
                "opening_hours": "09:00 - 17:00（戶外全天開放）",
                "ticket_info": "免費參觀，自行車租借另計",
                "seasonal_highlights": "秋冬落羽松轉紅、春季櫻花盛開",
                "notes": "假日停車場容易客滿，建議上午 10 點前抵達。",
            },
        ),
        ScrapedItem(
            category="attractions",
            name="奇美博物館與台南都會公園",
            source_name=DEMO_SOURCE_NAME,
            source_url="https://www.chimeimuseum.org/",
            raw_city="臺南市",
            address="臺南市仁德區文華路二段66號",
            location_name="奇美博物館",
            latitude=22.9347,
            longitude=120.2261,
            raw_description="純白歐式宮殿建築與廣闊草坪湖畔，館內典藏豐富西洋藝術、樂器與動物標本，是絕佳室內雨天備案。",
            tags=["#室內備案", "#親子友善", "#打卡熱點"],
            extra={
                "opening_hours": "09:30 - 17:30（週三休館）",
                "ticket_info": "常設展全票 200 元；戶外園區免費",
                "seasonal_highlights": "冬季聖誕週末派對與戶外市集",
                "notes": "建議線上預約特展時段以省去排隊時間。",
            },
        ),
        ScrapedItem(
            category="attractions",
            name="清水斷崖匯德景觀步道",
            source_name=DEMO_SOURCE_NAME,
            source_url="https://tour-hualien.hl.gov.tw/",
            raw_city="花蓮縣",
            address="花蓮縣秀林鄉蘇花公路匯德休憩區",
            location_name="匯德景觀步道",
            latitude=24.2121,
            longitude=121.6819,
            raw_description="平緩好走的海岸觀景步道，近距離俯瞰太平洋漸層湛藍海水與雄偉斷崖峭壁。",
            tags=["#自然景觀", "#免費入場"],
            extra={
                "opening_hours": "全天開放",
                "ticket_info": "免費參觀",
                "seasonal_highlights": "夏季海水湛藍清澈、適合清晨賞日出",
                "notes": "出發前請確認蘇花公路即時路況與天候。",
            },
        ),
        ScrapedItem(
            category="attractions",
            name="澎湖跨海大橋與通梁古榕",
            source_name=DEMO_SOURCE_NAME,
            source_url="https://www.penghu-nsa.gov.tw/",
            raw_city="澎湖縣",
            address="澎湖縣白沙鄉通梁村",
            location_name="澎湖跨海大橋",
            latitude=23.6509,
            longitude=119.5558,
            raw_description="連結白沙與西嶼的經典地標，漫步拱門拍照後可在百年古榕樹蔭下品嚐仙人掌冰。",
            tags=["#自然景觀", "#免費入場", "#在地美食"],
            extra={
                "opening_hours": "全天開放",
                "ticket_info": "免費參觀",
                "seasonal_highlights": "4–6 月可順遊澎湖國際海上花火節",
                "notes": "橋上風勢強勁且日照強，請做好防曬與防風。",
            },
        ),
        ScrapedItem(
            category="attractions",
            name="金門建功嶼摩西分海步道",
            source_name=DEMO_SOURCE_NAME,
            source_url="https://kinmen.travel/",
            raw_city="金門縣",
            address="金門縣金城鎮建功嶼",
            location_name="建功嶼",
            latitude=24.4265,
            longitude=118.3054,
            raw_description="退潮時浮現的石板步道與牡蠣人裝置藝術，結合濕地潮間帶生態與絕美夕陽海景。",
            tags=["#自然景觀", "#免費入場"],
            extra={
                "opening_hours": "每日退潮前後約 2 小時開放通行",
                "ticket_info": "免費參觀",
                "seasonal_highlights": "退潮夕陽時分最為壯麗",
                "notes": "務必先查詢當日金門潮汐表，漲潮前須離開步道。",
            },
        ),
        ScrapedItem(
            category="attractions",
            name="馬祖芹壁聚落海景石屋",
            source_name=DEMO_SOURCE_NAME,
            source_url="https://www.matsu-nsa.gov.tw/",
            raw_city="連江縣",
            address="連江縣北竿鄉芹壁村",
            location_name="芹壁聚落",
            latitude=26.2248,
            longitude=119.9813,
            raw_description="保存完整的閩東花崗岩古厝群面海而建，被譽為馬祖地中海，適合慢步喝咖啡看海。",
            tags=["#自然景觀", "#免費入場"],
            extra={
                "opening_hours": "全天開放",
                "ticket_info": "免費參觀",
                "seasonal_highlights": "4–6 月藍眼淚好發季節",
                "notes": "石階坡度較多，建議穿著防滑好走的鞋子。",
            },
        ),
        # --- 親子飯店 ---
        ScrapedItem(
            category="family_hotels",
            name="蘭城晶英酒店（芬朵奇堡親子主題樓層）",
            source_name=DEMO_SOURCE_NAME,
            source_url="https://www.silksplace-yilan.com.tw/",
            raw_city="宜蘭縣",
            address="宜蘭縣宜蘭市民權路二段36號",
            location_name="蘭城晶英酒店",
            latitude=24.7541,
            longitude=121.7501,
            raw_description="超人氣親子飯店代表，擁有露天兒童賽車道、大型氣墊溜滑梯、兒童遊戲室與溫水泳池，房內可預約帳篷與嬰兒床備品。",
            tags=["#親子友善", "#室內備案"],
            extra={
                "price_range": "NT$ 8,800 – 14,500 / 晚",
                "min_price": 8800,
                "max_price": 14500,
                "booking_url": "https://www.silksplace-yilan.com.tw/",
                "phone": "03-935-1000",
            },
        ),
        ScrapedItem(
            category="family_hotels",
            name="煙波大飯店新竹湖濱館（卡樂次元星球）",
            source_name=DEMO_SOURCE_NAME,
            source_url="https://hsinchu.lakeshore.com.tw/",
            raw_city="新竹市",
            address="新竹市東區明湖路773號",
            location_name="煙波新竹湖濱館",
            latitude=24.7736,
            longitude=120.9685,
            raw_description="佔地 2,300 坪室內親子樂園卡樂次元，包含球池、賽車跑道、兒童戲水泳池與親子主題房，下雨天也能玩一整天。",
            tags=["#親子友善", "#室內備案"],
            extra={
                "price_range": "NT$ 4,600 – 8,200 / 晚",
                "min_price": 4600,
                "max_price": 8200,
                "booking_url": "https://hsinchu.lakeshore.com.tw/",
                "phone": "03-520-3181",
            },
        ),
        ScrapedItem(
            category="family_hotels",
            name="和逸飯店・台南西門館（卡通頻道聯名親子旅宿）",
            source_name=DEMO_SOURCE_NAME,
            source_url="https://hotelcozzi.com/tainanximen",
            raw_city="臺南市",
            address="臺南市中西區西門路一段658之2號",
            location_name="和逸飯店台南西門館",
            latitude=22.9873,
            longitude=120.1977,
            raw_description="500 坪戶外奇趣操場設有小火車、電動車、戲水池與沙坑，並提供兒童遊戲室與嬰兒澡盆消毒鍋等完整親子備品。",
            tags=["#親子友善", "#室內備案"],
            extra={
                "price_range": "NT$ 4,200 – 7,800 / 晚",
                "min_price": 4200,
                "max_price": 7800,
                "booking_url": "https://hotelcozzi.com/tainanximen",
                "phone": "06-702-6699",
            },
        ),
        ScrapedItem(
            category="family_hotels",
            name="麗寶福容大飯店（樂園主題親子渡假村）",
            source_name=DEMO_SOURCE_NAME,
            source_url="https://www.fullon-hotels.com.tw/ym/",
            raw_city="臺中市",
            address="臺中市后里區福容路88號",
            location_name="麗寶福容大飯店",
            latitude=24.3243,
            longitude=120.6991,
            raw_description="緊鄰探索世界與 Outlet Mall，設有兒童遊戲室、戶外泳池、手作 DIY 課程與寬敞家庭主題房。",
            tags=["#親子友善", "#戲水泡湯"],
            extra={
                "price_range": "NT$ 5,800 – 9,800 / 晚",
                "min_price": 5800,
                "max_price": 9800,
                "booking_url": "https://www.fullon-hotels.com.tw/ym/",
                "phone": "04-2559-2888",
            },
        ),
        # --- 餐廳及小吃美食 ---
        ScrapedItem(
            category="restaurants",
            name="阜杭豆漿（華山市場經典早點）",
            source_name=DEMO_SOURCE_NAME,
            source_url="https://www.google.com/maps/search/?api=1&query=25.0442,121.5248",
            raw_city="臺北市",
            address="臺北市中正區忠孝東路一段108號2樓",
            location_name="華山市場二樓",
            latitude=25.0442,
            longitude=121.5248,
            raw_description="米其林必比登推薦傳統中式早餐名店，現烤炭香厚燒餅夾油條與溫潤鹹豆漿深受在地人與旅人喜愛。",
            tags=["#在地美食"],
            extra={
                "cuisine_type": "傳統台式早點",
                "opening_hours": "05:30 - 12:30（週一公休）",
                "signature_dishes": ["厚餅夾蛋", "鹹豆漿", "焦糖甜餅"],
                "map_url": "https://www.google.com/maps/search/?api=1&query=25.0442,121.5248",
                "phone": "02-2392-2175",
            },
        ),
        ScrapedItem(
            category="restaurants",
            name="宮原眼科冰淇淋與日出茶點",
            source_name=DEMO_SOURCE_NAME,
            source_url="https://www.miyahara.com.tw/",
            raw_city="臺中市",
            address="臺中市中區中山路20號",
            location_name="宮原眼科",
            latitude=24.1378,
            longitude=120.6836,
            raw_description="日治時期紅磚老建築改造的奇幻甜點空間，提供超過五十種台灣茶與水果口味冰淇淋及精緻伴手禮。",
            tags=["#在地美食", "#室內備案"],
            extra={
                "cuisine_type": "甜點・冰品・伴手禮",
                "opening_hours": "10:00 - 21:00",
                "signature_dishes": ["東方美人茶冰淇淋", "土鳳梨酥", "半夢半醒之間聖代"],
                "map_url": "https://www.google.com/maps/search/?api=1&query=24.1378,120.6836",
                "phone": "04-2227-1927",
            },
        ),
        ScrapedItem(
            category="restaurants",
            name="國華街富盛號碗粿與魚羹",
            source_name=DEMO_SOURCE_NAME,
            source_url="https://www.google.com/maps/search/?api=1&query=22.9974,120.1997",
            raw_city="臺南市",
            address="臺南市中西區民族路三段11號",
            location_name="永樂市場周邊",
            latitude=22.9974,
            longitude=120.1997,
            raw_description="傳承七十餘年的府城古早味小吃，使用在來米與火燒蝦、香菇、溫體豬肉蒸製，搭配鮮甜手工魚羹堪稱一絕。",
            tags=["#在地美食"],
            extra={
                "cuisine_type": "府城古早味小吃",
                "opening_hours": "07:00 - 17:00（週四公休）",
                "signature_dishes": ["古早味碗粿", "虱目魚羹"],
                "map_url": "https://www.google.com/maps/search/?api=1&query=22.9974,120.1997",
                "phone": "06-227-4101",
            },
        ),
        ScrapedItem(
            category="restaurants",
            name="台東榕樹下米苔目",
            source_name=DEMO_SOURCE_NAME,
            source_url="https://www.google.com/maps/search/?api=1&query=22.7556,121.1489",
            raw_city="臺東縣",
            address="臺東縣臺東市中華路一段362號",
            location_name="台東市區",
            latitude=22.7556,
            longitude=121.1489,
            raw_description="撒滿跳舞柴魚片與古早味肉燥的 Q 彈手工米苔目，搭配涼拌松花蛋與初鹿鮮奶茶是在地必吃名店。",
            tags=["#在地美食"],
            extra={
                "cuisine_type": "東台灣在地小吃",
                "opening_hours": "09:30 - 14:30、17:00 - 19:30（週三公休）",
                "signature_dishes": ["乾米苔目", "太和拼盤", "初鹿鮮奶茶"],
                "map_url": "https://www.google.com/maps/search/?api=1&query=22.7556,121.1489",
                "phone": "089-339-759",
            },
        ),
    ]


def main() -> None:
    parser = argparse.ArgumentParser(description="管理 Taiwan Pulse 展示示範資料 (demo_seed)")
    parser.add_argument(
        "--clear",
        action="store_true",
        help="移除所有 source_name='demo_seed' 的示範資料",
    )
    args = parser.parse_args()

    init_db()
    db = SessionLocal()
    try:
        if args.clear:
            removed = 0
            for model_cls in (Market, Event, Attraction, FamilyHotel, Restaurant):
                res = db.execute(
                    delete(model_cls).where(model_cls.source_name == DEMO_SOURCE_NAME)
                )
                removed += int(res.rowcount or 0)
            db.commit()
            print(f"🧹 已清除 {removed} 筆 demo_seed 示範資料。")
            return

        runner = DataPipelineRunner(db)
        stats = runner.ingest_items(build_demo_items(date.today()))
        print(
            f"✨ 示範資料載入完成：處理 {stats['fetched']} 筆，"
            f"新增 {stats['inserted']} 筆，更新 {stats['updated']} 筆。"
        )
    finally:
        db.close()


if __name__ == "__main__":
    main()
