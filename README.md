# Taiwan Pulse（台灣即時玩樂雷達）

自動化追蹤與匯整全台灣「市集即時資訊、臨時活動／快閃店、風景景點、親子飯店、餐廳及小吃美食」的資訊雷達系統，提供 RWD 網頁探索與 Leaflet 地圖聯動介面，並預留 LINE Bot 每週五自動推播與 Gemini AI 摘要擴充模組。

## 快速啟動（本機開發）

```bash
# 1. 複製環境變數並填入 TDX 金鑰（可選）
cp .env.example .env

# 2. 執行資料抓取（文化部 iCulture、華山 1914、政府辦公日曆表、TDX V2.0）
backend/.venv/bin/python backend/scripts/run_pipeline.py --mode all

# 3. 一鍵啟動 FastAPI (http://localhost:8000) 與 Next.js (http://localhost:3000)
./scripts/dev.sh
```

## 專案架構

```text
taiwan-pulse/
├── .env.example                     # 環境變數範本（TDX + 預留 LINE / Gemini）
├── .github/workflows/               # GitHub Pages 自動建置部署流程
├── docs/EXTENSION_GUIDE.md          # Phase 4 排程與 LINE Bot / Gemini / Supabase 接入指南
├── scripts/dev.sh                   # 一鍵啟動前後端開發環境
├── shared/taiwan_regions.json       # 前後端共用：5 大區域 × 22 縣市標準對照表與地圖視野
├── backend/                         # FastAPI + SQLAlchemy 2.0 + APScheduler
│   ├── app/constants/regions.py     # 區域常數與「臺→台」正規化
│   ├── app/db/                      # 8 張資料表 ORM、schema.sql 與複合索引
│   ├── app/scrapers/                # BaseScraper、TDX V2.0、iCulture、辦公日曆、華山/駁二原型
│   ├── app/services/                # 規則式摘要/標籤（預留 Gemini）、去重入庫、LINE 預留
│   ├── app/api/                     # FastAPI REST Endpoints
│   └── app/scheduler/               # APScheduler 每日／每週／週五推播排程
└── frontend/                        # Next.js 15 + Tailwind CSS + Leaflet
    └── src/                         # 首頁儀表板、兩層式區域縣市篩選、地圖聯動與詳情抽屜
```

## 全階段完成清單

- [x] **Phase 1：架構與資料庫設計**（目錄結構、共用區域常數、資料庫 Schema 與索引、`.env.example`）
- [x] **Phase 2：資料蒐集管線原型**（`BaseScraper` 合規延遲重試、TDX V2.0、iCulture、辦公日曆、市集原型、規則式摘要與去重入庫）
- [x] **Phase 3：前端介面與地圖整合**（FastAPI + Next.js RWD、本週末精選、兩層式區域／縣市篩選、Leaflet 互動地圖聯動）
- [x] **Phase 4：排程自動化與擴充預留**（APScheduler 定時任務、LINE Bot 每週五推播與 Gemini AI 接入指南）
