"""資料庫連線引擎與 Session 管理。

初期使用本機 SQLite（自動啟用 WAL 與外鍵約束），
同時完整相容 PostgreSQL / Supabase 連線字串切換。
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Generator, Optional

from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import settings


class Base(DeclarativeBase):
    """所有 ORM 模型的共用基底類別。"""


def _prepare_sqlite_directory(database_url: str) -> None:
    if database_url.startswith("sqlite:///") and not database_url.endswith(":memory:"):
        db_file = Path(database_url[len("sqlite:///") :])
        db_file.parent.mkdir(parents=True, exist_ok=True)


def create_db_engine(database_url: Optional[str] = None):
    url = database_url or settings.database_url
    _prepare_sqlite_directory(url)

    engine_kwargs: Dict[str, Any] = {
        "future": True,
        "pool_pre_ping": True,
    }
    if url.startswith("sqlite"):
        engine_kwargs["connect_args"] = {"check_same_thread": False}

    db_engine = create_engine(url, **engine_kwargs)

    if url.startswith("sqlite"):

        @event.listens_for(db_engine, "connect")
        def _set_sqlite_pragma(dbapi_connection: Any, _connection_record: Any) -> None:
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.execute("PRAGMA journal_mode=WAL")
            cursor.close()

    return db_engine


engine = create_db_engine()
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)


def get_db() -> Generator[Session, None, None]:
    """FastAPI 依賴注入用資料庫 Session。"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db(target_engine=None) -> None:
    """建立所有資料表與索引（冪等操作）。"""
    # 確保所有 Model 皆已註冊於 Base.metadata
    from app.db import models  # noqa: F401

    Base.metadata.create_all(bind=target_engine or engine)
