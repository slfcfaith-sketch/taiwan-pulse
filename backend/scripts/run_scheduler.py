"""獨立啟動 APScheduler 背景排程器（每日市集活動 + 每週景點飯店美食 + 週五 LINE 預留）。"""

from __future__ import annotations

import logging
import signal
import sys
import time
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.db.base import init_db  # noqa: E402
from app.scheduler import scheduler_manager  # noqa: E402


def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    init_db()
    scheduler_manager.start()

    print("🕒 Taiwan Pulse 排程器運行中，已註冊排程任務：")
    for job in scheduler_manager.list_jobs():
        print(f"  - [{job['id']}] {job['name']} | 下次執行：{job['next_run_time']}")

    stop_flag = {"stop": False}

    def _handle_stop(_signum, _frame) -> None:
        stop_flag["stop"] = True

    signal.signal(signal.SIGINT, _handle_stop)
    signal.signal(signal.SIGTERM, _handle_stop)

    try:
        while not stop_flag["stop"]:
            time.sleep(1.0)
    finally:
        scheduler_manager.shutdown()


if __name__ == "__main__":
    main()
