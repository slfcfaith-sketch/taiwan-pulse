# Taiwan Pulse 擴充與自動化營運指南（Phase 4）

本文件說明如何啟用自動化排程，以及日後無痛接入 **TDX V2.0 API**、**Gemini AI 摘要與智慧標籤**、**LINE Bot 每週五自動推播** 與 **PostgreSQL / Supabase 資料庫遷移**。

---

## 1. 啟用 TDX 觀光資訊 V2.0 API

1. 複製 `.env.example` 為專案根目錄 `.env`，填入您申請的 TDX 金鑰：
   ```env
   TDX_CLIENT_ID=您的_CLIENT_ID
   TDX_CLIENT_SECRET=您的_CLIENT_SECRET
   ```
2. 執行全量抓取（景點、餐飲、旅宿、活動）並移除選用展示種子資料：
   ```bash
   backend/.venv/bin/python backend/scripts/seed_demo_showcase.py --clear
   backend/.venv/bin/python backend/scripts/run_pipeline.py --mode all --limit 150
   ```
3. 若同步使用靜態站點（GitHub Pages），再執行匯出快照並推送即可更新線上資料：
   ```bash
   backend/.venv/bin/python backend/scripts/export_static_snapshot.py
   ```

---

## 2. 自動化排程設定（APScheduler）

系統已內建於 `backend/app/scheduler/jobs.py`，支援兩種啟動方式：

- **方式 A（與 FastAPI 共同啟動）**：於 `.env` 設定：
  ```env
  SCHEDULER_ENABLED=true
  DAILY_CRAWL_CRON=0 6 * * *       # 每日 06:00 更新市集、臨時活動、文化部與辦公日曆
  WEEKLY_CRAWL_CRON=0 4 * * 1      # 每週一 04:00 更新風景景點、親子飯店、餐廳美食
  ```
- **方式 B（獨立背景排程程序，推薦用於正式環境）**：
  ```bash
  backend/.venv/bin/python backend/scripts/run_scheduler.py
  ```
- **亦可使用 GitHub Actions 定期更新靜態站點**：專案已配置 `.github/workflows/deploy-pages.yml`，支援推送時自動建置並部署至 GitHub Pages。

---

## 3. 啟用 Gemini AI 摘要與智慧標籤（預留介面）

目前 MVP 預設透過 `RuleBasedContentProcessor`（`backend/app/services/summarizer.py`）執行前 50 字規則式截斷與關鍵字標籤比對。日後啟用步驟：

1. 安裝官方最新版 Google GenAI SDK：
   ```bash
   backend/.venv/bin/pip install google-genai
   ```
2. 於 `.env` 填入 API Key 並切換開關：
   ```env
   GEMINI_API_KEY=您的_GEMINI_API_KEY
   GEMINI_MODEL=gemini-2.5-flash
   ENABLE_AI_SUMMARIZER=true
   ```
3. 於 `backend/app/services/summarizer.py` 的 `GeminiContentProcessor` 中呼叫 `google.genai.Client(api_key=self.api_key).models.generate_content(...)`，要求輸出 50 字內繁體中文亮點摘要與標準標籤 JSON 陣列；若 API 發生異常將自動降級回 `RuleBasedContentProcessor`，不影響爬蟲入庫。

---

## 4. 啟用 LINE Bot 每週五自動推播（預留介面）

資料庫已預先建立 `line_subscriptions` 表（`line_user_id`、`subscribed_regions`、`subscribed_cities`、`is_active`），且推播組裝與發送服務已完成於 `backend/app/services/line_push.py`：

1. 至 [LINE Developers Console](https://developers.line.biz/) 建立 Messaging API Channel，取得 `Channel Access Token` 與 `Channel Secret`。
2. 於 `.env` 設定：
   ```env
   LINE_CHANNEL_ACCESS_TOKEN=您的_TOKEN
   LINE_CHANNEL_SECRET=您的_SECRET
   ENABLE_LINE_BOT=true
   LINE_WEEKLY_PUSH_CRON=0 18 * * 5   # 每週五 18:00 推播本週末精選
   ```
3. 啟動排程後，每週五 18:00 會自動依每位訂閱者的 `subscribed_regions` / `subscribed_cities` 查詢該週末／連假限定活動與市集並推播。
4. 後續可於 `backend/app/api/routes.py` 新增 `/api/line/webhook` 端點接收使用者輸入「訂閱 北部」或「訂閱 台北市,宜蘭縣」寫入 `line_subscriptions`。

---

## 5. 資料庫切換至 PostgreSQL / Supabase

ORM 模型與索引皆已與 PostgreSQL 相容：
1. 安裝驅動：`backend/.venv/bin/pip install "psycopg[binary]>=3.2.0"`
2. 修改 `.env`：
   ```env
   DATABASE_URL=postgresql+psycopg://postgres:<PASSWORD>@db.<PROJECT_REF>.supabase.co:5432/postgres
   ```
3. 執行 `backend/.venv/bin/python backend/scripts/init_db.py` 即可自動建立全部 8 張資料表與複合索引。
