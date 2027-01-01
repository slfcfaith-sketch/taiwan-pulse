"""預留模組：LINE Bot 每週五「本週末精選」自動推播服務。

目前 MVP 階段預設關閉（`ENABLE_LINE_BOT=false`），
已完成資料庫訂閱查詢 (`line_subscriptions`) 與 Flex/文字推播訊息組裝介面，
日後於 `.env` 填入 `LINE_CHANNEL_ACCESS_TOKEN`、`LINE_CHANNEL_SECRET`
並設定 `ENABLE_LINE_BOT=true` 後即可直接啟用。
"""

from __future__ import annotations

import logging
from datetime import date
from typing import Any, Dict, List

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.routes import _fetch_filtered_items, resolve_next_weekend_window
from app.config import settings
from app.db.models import LineSubscription

logger = logging.getLogger(__name__)

LINE_PUSH_API_URL = "https://api.line.me/v2/bot/message/push"


class LinePushService:
    """LINE Messaging API 週五週末精選推播服務（預留實作）。"""

    def __init__(self, db: Session) -> None:
        self.db = db

    def build_digest_message(
        self,
        subscription: LineSubscription,
        *,
        max_items: int = 5,
    ) -> str:
        """依訂閱者偏好區域／縣市組裝繁體中文週末精選推播文字。"""
        window = resolve_next_weekend_window(self.db, today=date.today())
        regions: List[str] = list(subscription.subscribed_regions or [])
        cities: List[str] = list(subscription.subscribed_cities or [])

        # 若未指定特定縣市且僅選單一區域，直接以該區域篩選
        target_region = regions[0] if (len(regions) == 1 and not cities) else None
        items, _, _ = _fetch_filtered_items(
            self.db,
            category="all",
            region=target_region,
            cities=cities,
            time_range="this_weekend",
        )
        if len(regions) > 1 and not cities:
            items = [i for i in items if i.region in regions]

        picks = items[:max_items]
        header = (
            f"📡 Taiwan Pulse｜{window.label}精選 "
            f"({window.start_date.strftime('%m/%d')}–{window.end_date.strftime('%m/%d')})"
        )
        if not picks:
            return f"{header}\n\n本週末您追蹤的地區暫無新增限定活動，歡迎開啟網站探索全台灣景點與美食！"

        lines = [header, ""]
        for idx, item in enumerate(picks, start=1):
            loc = f"{item.city}{item.district or ''}"
            lines.append(f"{idx}. 【{loc}】{item.name}")
            if item.summary:
                lines.append(f"   {item.summary}")
            if item.source_url:
                lines.append(f"   👉 {item.source_url}")
        return "\n".join(lines)

    def broadcast_weekend_digest(self) -> Dict[str, Any]:
        """針對所有活躍訂閱者推播週末精選（需配置有效 LINE_CHANNEL_ACCESS_TOKEN）。"""
        token = settings.line_channel_access_token.strip()
        if not settings.enable_line_bot or not token:
            return {
                "status": "skipped",
                "sent": 0,
                "reason": "LINE_CHANNEL_ACCESS_TOKEN 未設定或 ENABLE_LINE_BOT=false",
            }

        subscribers = (
            self.db.execute(
                select(LineSubscription).where(LineSubscription.is_active.is_(True))
            )
            .scalars()
            .all()
        )
        sent = 0
        failed = 0

        with httpx.Client(timeout=15.0) as client:
            for sub in subscribers:
                text = self.build_digest_message(sub)
                try:
                    resp = client.post(
                        LINE_PUSH_API_URL,
                        headers={
                            "Authorization": f"Bearer {token}",
                            "Content-Type": "application/json",
                        },
                        json={
                            "to": sub.line_user_id,
                            "messages": [{"type": "text", "text": text}],
                        },
                    )
                    resp.raise_for_status()
                    sent += 1
                except Exception as exc:
                    failed += 1
                    logger.error(
                        "[LinePushService] 推播給 %s 失敗：%s",
                        sub.line_user_id,
                        exc,
                    )

        return {"status": "success", "sent": sent, "failed": failed}
