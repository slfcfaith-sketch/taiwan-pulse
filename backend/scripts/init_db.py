"""初始化 Taiwan Pulse 資料庫並驗證所有資料表與索引是否正確建立。

支援兩種執行模式：
1. 若已安裝 SQLAlchemy：使用 ORM (`Base.metadata.create_all`) 初始化。
2. 若尚未安裝套件：自動改用 Python 內建 `sqlite3` 執行 `app/db/schema.sql`。
"""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.config import settings  # noqa: E402


def _inspect_sqlite(db_path: Path) -> None:
    conn = sqlite3.connect(db_path)
    try:
        tables = [
            row[0]
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
            ).fetchall()
        ]
        indexes = conn.execute(
            "SELECT tbl_name, name FROM sqlite_master WHERE type='index' AND name NOT LIKE 'sqlite_autoindex_%' ORDER BY tbl_name, name"
        ).fetchall()
    finally:
        conn.close()

    print(f"✅ 資料庫位置：{db_path}")
    print(f"📋 已建立資料表 ({len(tables)} 張)：{', '.join(tables)}")
    print(f"⚡ 已建立索引 ({len(indexes)} 個)：")
    for tbl, idx in indexes:
        print(f"   - {tbl}: {idx}")


def main() -> None:
    db_url = settings.database_url
    try:
        from app.db.base import init_db

        init_db()
        print("🔧 已透過 SQLAlchemy ORM 初始化資料庫。")
    except ImportError:
        if not db_url.startswith("sqlite:///"):
            raise RuntimeError("非 SQLite 資料庫必須先安裝 SQLAlchemy 與對應驅動程式。")
        db_path = Path(db_url[len("sqlite:///") :])
        db_path.parent.mkdir(parents=True, exist_ok=True)
        schema_sql = (BACKEND_DIR / "app" / "db" / "schema.sql").read_text(
            encoding="utf-8"
        )
        conn = sqlite3.connect(db_path)
        try:
            conn.executescript(schema_sql)
            conn.commit()
        finally:
            conn.close()
        print("🔧 尚未安裝 SQLAlchemy，已透過內建 sqlite3 執行 schema.sql 初始化資料庫。")

    if db_url.startswith("sqlite:///"):
        _inspect_sqlite(Path(db_url[len("sqlite:///") :]))


if __name__ == "__main__":
    main()
