"""匯出前端靜態部署用資料快照 (`frontend/public/data/pulse-snapshot.json`)。

支援：
- 全量匯出資料庫所有有效情報（採精簡 JSON 縮小體積以加速手機端載入）。
- `--merge-existing`：當雲端排程環境未配置 TDX 金鑰時，自動保留既有快照內的
  TDX 來源資料（`tdx_v2_*`），同時以本次最新抓取的文化部、市集、露營場與辦公日曆覆蓋，
  並自動移除已過期活動，確保每日自動更新不會遺失 TDX 景點資料。
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

BACKEND_DIR = Path(__file__).resolve().parents[1]
PROJECT_ROOT = BACKEND_DIR.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.api.routes import (  # noqa: E402
    CATEGORY_MODELS,
    _fetch_filtered_items,
    get_crawler_logs,
    get_weekend_picks,
)
from app.db.base import SessionLocal, init_db  # noqa: E402


def _build_snapshot_from_db(db) -> Dict[str, Any]:
    weekend = get_weekend_picks(region=None, limit=12, db=db).model_dump(mode="json")
    all_items, category_counts, available_tags = _fetch_filtered_items(
        db,
        category="all",
        region=None,
        cities=None,
        time_range="all",
        tags=None,
        q=None,
    )
    serialized_items = [item.model_dump(mode="json") for item in all_items]
    logs = [log.model_dump(mode="json") for log in get_crawler_logs(limit=20, db=db)]

    health = {
        "status": "ok",
        "counts": {k: category_counts.get(k, 0) for k in CATEGORY_MODELS.keys()},
        "total_active_items": len(serialized_items),
        "last_crawl_at": logs[0]["executed_at"] if logs else None,
    }

    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "health": health,
        "weekend_picks": weekend,
        "items": serialized_items,
        "category_counts": health["counts"],
        "available_tags": available_tags,
        "crawler_logs": logs,
    }


def _merge_with_existing(
    fresh: Dict[str, Any],
    existing_path: Path,
) -> Dict[str, Any]:
    if not existing_path.exists():
        return fresh

    try:
        old_snap = json.loads(existing_path.read_text(encoding="utf-8"))
    except Exception:
        return fresh

    fresh_sources = {item["source_name"] for item in fresh["items"]}
    today_iso = date.today().isoformat()

    merged_items: List[Dict[str, Any]] = list(fresh["items"])
    seen_keys = {
        (item["category"], item["name"], item.get("city"), item.get("start_date"))
        for item in merged_items
    }

    # 若本次執行缺少 TDX 來源（例如雲端未設定 TDX Secrets），保留舊快照內尚未過期的 TDX 資料
    preserved_count = 0
    for old_item in old_snap.get("items", []):
        src = old_item.get("source_name", "")
        if src in fresh_sources or src == "demo_seed":
            continue
        if old_item.get("category") in ("markets", "events"):
            end_d = old_item.get("end_date")
            if end_d and end_d < today_iso:
                continue
        key = (
            old_item.get("category"),
            old_item.get("name"),
            old_item.get("city"),
            old_item.get("start_date"),
        )
        if key in seen_keys:
            continue
        seen_keys.add(key)
        merged_items.append(old_item)
        preserved_count += 1

    if preserved_count == 0:
        return fresh

    # 重新統計分類筆數與熱門標籤
    counts = {k: 0 for k in CATEGORY_MODELS.keys()}
    tag_counter: Counter = Counter()
    for item in merged_items:
        cat = item.get("category")
        if cat in counts:
            counts[cat] += 1
        for tag in item.get("tags") or []:
            tag_counter[tag] += 1
        for ft in (item.get("details") or {}).get("family_facility_tags") or []:
            tag_counter[ft] += 1

    fresh["items"] = merged_items
    fresh["category_counts"] = counts
    fresh["health"]["counts"] = counts
    fresh["health"]["total_active_items"] = len(merged_items)
    fresh["available_tags"] = [t for t, _ in tag_counter.most_common(16)]
    print(f"♻️ 已自動保留既有快照內 {preserved_count} 筆其他來源有效資料。")
    return fresh


def main() -> None:
    parser = argparse.ArgumentParser(description="匯出 Taiwan Pulse 前端靜態資料快照")
    parser.add_argument(
        "--merge-existing",
        action="store_true",
        help="保留既有快照中本次未抓取的來源資料（如雲端未配置 TDX 金鑰時保留既有 TDX 景點）",
    )
    args = parser.parse_args()

    init_db()
    db = SessionLocal()
    try:
        out_path = PROJECT_ROOT / "frontend" / "public" / "data" / "pulse-snapshot.json"
        out_path.parent.mkdir(parents=True, exist_ok=True)

        snapshot = _build_snapshot_from_db(db)
        if args.merge_existing:
            snapshot = _merge_with_existing(snapshot, out_path)

        # 使用緊湊 JSON 輸出，減少約 40% 檔案體積加速手機端載入
        out_path.write_text(
            json.dumps(snapshot, ensure_ascii=False, separators=(",", ":")),
            encoding="utf-8",
        )
        size_kb = out_path.stat().st_size / 1024
        print(
            f"📦 已匯出靜態快照至 {out_path}（共 {len(snapshot['items'])} 筆有效情報，{size_kb:.1f} KB）"
        )
    finally:
        db.close()


if __name__ == "__main__":
    main()
