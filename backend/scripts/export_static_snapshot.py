"""匯出前端靜態部署用資料快照 (`frontend/public/data/pulse-snapshot.json`)。

讓網站於 GitHub Pages 等純靜態託管環境下，無需啟動後端伺服器也能完整提供：
- 首頁儀表板（本週末精選 + 五大分類統計）
- 兩層式區域 / 縣市複選 + 時間範圍 + 特色標籤交叉篩選
- Leaflet + OpenStreetMap 互動探索地圖與詳情面板
- 爬蟲執行紀錄檢視
"""

from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
PROJECT_ROOT = BACKEND_DIR.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.api.routes import (  # noqa: E402
    get_crawler_logs,
    get_health,
    get_weekend_picks,
    list_items,
)
from app.db.base import SessionLocal, init_db  # noqa: E402


def main() -> None:
    init_db()
    db = SessionLocal()
    try:
        health = get_health(db=db).model_dump(mode="json")
        weekend = get_weekend_picks(region=None, limit=12, db=db).model_dump(
            mode="json"
        )
        items_res = list_items(
            category="all",
            region=None,
            cities=None,
            time_range="all",
            tags=None,
            q=None,
            limit=1000,
            offset=0,
            db=db,
        ).model_dump(mode="json")
        logs = [
            log.model_dump(mode="json")
            for log in get_crawler_logs(limit=20, db=db)
        ]

        snapshot = {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "health": health,
            "weekend_picks": weekend,
            "items": items_res["items"],
            "category_counts": items_res["category_counts"],
            "available_tags": items_res["available_tags"],
            "crawler_logs": logs,
        }

        out_path = PROJECT_ROOT / "frontend" / "public" / "data" / "pulse-snapshot.json"
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(
            json.dumps(snapshot, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        print(
            f"📦 已匯出靜態快照至 {out_path}（共 {len(snapshot['items'])} 筆有效情報）"
        )
    finally:
        db.close()


if __name__ == "__main__":
    main()
