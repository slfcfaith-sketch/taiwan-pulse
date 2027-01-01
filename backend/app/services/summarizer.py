"""內容摘要與特色標籤處理模組。

MVP 階段採規則式處理（前 50 字摘要 + 關鍵字比對標籤），
並透過 BaseContentProcessor 介面預留 Gemini LLM 擴充點，
日後填入 GEMINI_API_KEY 與 ENABLE_AI_SUMMARIZER=true 即可無痛切換。
"""

from __future__ import annotations

import logging
import re
from abc import ABC, abstractmethod
from typing import Dict, Iterable, List, Optional, Tuple

from bs4 import BeautifulSoup

from app.config import settings

logger = logging.getLogger(__name__)

# 關鍵字 -> 標準特色標籤對照表
KEYWORD_TAG_RULES: List[Tuple[str, Tuple[str, ...]]] = [
    (
        "#親子友善",
        (
            "親子",
            "兒童",
            "小孩",
            "幼童",
            "寶寶",
            "溜滑梯",
            "球池",
            "沙坑",
            "遊戲室",
            "育兒",
            "繪本",
            "說故事",
            "DIY",
            "手作體驗",
        ),
    ),
    (
        "#室內備案",
        (
            "室內",
            "館內",
            "展覽館",
            "美術館",
            "博物館",
            "文化中心",
            "百貨",
            "商場",
            "購物中心",
            "書局",
            "圖書館",
            "雨天",
            "展廳",
            "倉庫",
            "文創園區",
        ),
    ),
    (
        "#免費入場",
        ("免費", "免門票", "自由入場", "無須購票", "免收門票", "免費參加", "免費參觀"),
    ),
    (
        "#寵物友善",
        ("寵物", "毛孩", "毛小孩", "狗狗", "貓咪", "寵物友善"),
    ),
    (
        "#文創手作",
        ("文創", "手作", "市集", "選物", "插畫", "工藝", "獨立品牌", "職人工藝", "攤位"),
    ),
    (
        "#在地美食",
        ("小吃", "美食", "甜點", "咖啡", "老店", "古早味", "早午餐", "伴手禮", "夜市", "特色料理"),
    ),
    (
        "#自然景觀",
        (
            "步道",
            "瀑布",
            "海灘",
            "森林",
            "國家公園",
            "秘境",
            "賞花",
            "櫻花",
            "落羽松",
            "生態",
            "濕地",
            "山景",
            "日出",
            "夕陽",
        ),
    ),
    (
        "#夜遊推薦",
        ("夜景", "夜間", "燈會", "光雕", "點燈", "星空", "夜市", "晚間"),
    ),
    (
        "#戲水泡湯",
        ("泳池", "戲水", "溫泉", "泡湯", "冷泉", "水上", "SPA"),
    ),
    (
        "#期間限定",
        ("快閃", "期間限定", "限定", "聯名", "特展", "主題展"),
    ),
    (
        "#戶外露營",
        ("露營", "營區", "營地", "帳篷", "露營車", "豪華露營", "免裝備", "星空露營"),
    ),
]

# 親子飯店專屬設施關鍵字
HOTEL_FACILITY_RULES: List[Tuple[str, Tuple[str, ...]]] = [
    ("#兒童遊戲室", ("遊戲室", "球池", "溜滑梯", "賽車道", "積木", "攀岩", "親子館")),
    ("#戲水泳池", ("泳池", "戲水池", "溫水泳池", "兒童池", "滑水道", "玩水")),
    ("#溫泉泡湯", ("溫泉", "湯屋", "大眾池", "冷泉", "泡湯")),
    ("#親子主題房", ("主題房", "親子房", "家庭房", "上下舖", "帳篷房", "溜滑梯房")),
    ("#嬰兒友善備品", ("嬰兒床", "澡盆", "消毒鍋", "床圍", "嬰兒備品")),
    ("#戶外放電空間", ("草皮", "沙坑", "生態園區", "農場", "動物園", "腳踏車")),
    ("#手作DIY活動", ("DIY", "手作", "烘焙", "營隊", "說故事")),
]

CATEGORY_DEFAULT_TAGS: Dict[str, str] = {
    "markets": "#特色市集",
    "events": "#活動快閃",
    "attractions": "#風景景點",
    "family_hotels": "#親子住宿",
    "restaurants": "#台灣美食",
    "campgrounds": "#戶外露營",
}

_WHITESPACE_RE = re.compile(r"\s+")


def clean_plain_text(raw_text: Optional[str]) -> str:
    """移除 HTML 標籤與多餘換行空白，回傳乾淨純文字。"""
    if not raw_text:
        return ""
    text = raw_text
    if "<" in text and ">" in text:
        try:
            text = BeautifulSoup(text, "html.parser").get_text(separator=" ")
        except Exception:
            text = re.sub(r"<[^>]+>", " ", text)
    text = text.replace("\u3000", " ").replace("\xa0", " ")
    text = _WHITESPACE_RE.sub(" ", text).strip()
    return text


def _normalize_tag(tag: str) -> Optional[str]:
    cleaned = tag.strip().replace("臺", "台")
    if not cleaned:
        return None
    if not cleaned.startswith("#"):
        cleaned = f"#{cleaned}"
    return cleaned


class BaseContentProcessor(ABC):
    """摘要與標籤處理器統一介面（支援規則式與未來 LLM 切換）。"""

    @abstractmethod
    def summarize(self, text: Optional[str], max_length: int = 50) -> Optional[str]:
        """產生簡短亮點摘要（預設 50 字以內）。"""

    @abstractmethod
    def extract_tags(
        self,
        text: Optional[str],
        *,
        existing_tags: Optional[Iterable[str]] = None,
        category: Optional[str] = None,
    ) -> List[str]:
        """產出標準化特色標籤清單（皆附帶 `#` 前綴並去重）。"""


class RuleBasedContentProcessor(BaseContentProcessor):
    """MVP 規則式處理器：純文字截斷前 50 字 + 關鍵字比對標籤。"""

    def summarize(self, text: Optional[str], max_length: int = 50) -> Optional[str]:
        cleaned = clean_plain_text(text)
        if not cleaned:
            return None
        if len(cleaned) <= max_length:
            return cleaned
        return f"{cleaned[:max_length].rstrip()}…"

    def extract_tags(
        self,
        text: Optional[str],
        *,
        existing_tags: Optional[Iterable[str]] = None,
        category: Optional[str] = None,
    ) -> List[str]:
        cleaned = clean_plain_text(text).replace("臺", "台")
        lowered = cleaned.lower()

        ordered_tags: List[str] = []
        seen = set()

        def _add(tag_value: str) -> None:
            normalized = _normalize_tag(tag_value)
            if normalized and normalized not in seen:
                seen.add(normalized)
                ordered_tags.append(normalized)

        if existing_tags:
            for tag in existing_tags:
                _add(tag)

        for tag_label, keywords in KEYWORD_TAG_RULES:
            for kw in keywords:
                if kw.lower() in lowered:
                    _add(tag_label)
                    break

        if not ordered_tags and category and category in CATEGORY_DEFAULT_TAGS:
            _add(CATEGORY_DEFAULT_TAGS[category])

        return ordered_tags

    def extract_hotel_facility_tags(
        self,
        text: Optional[str],
        *,
        existing_tags: Optional[Iterable[str]] = None,
    ) -> List[str]:
        """針對親子飯店萃取出專屬親子設施標籤。"""
        cleaned = clean_plain_text(text).replace("臺", "台")
        lowered = cleaned.lower()

        ordered_tags: List[str] = []
        seen = set()

        def _add(tag_value: str) -> None:
            normalized = _normalize_tag(tag_value)
            if normalized and normalized not in seen:
                seen.add(normalized)
                ordered_tags.append(normalized)

        if existing_tags:
            for tag in existing_tags:
                _add(tag)

        for tag_label, keywords in HOTEL_FACILITY_RULES:
            for kw in keywords:
                if kw.lower() in lowered:
                    _add(tag_label)
                    break

        return ordered_tags


class GeminiContentProcessor(RuleBasedContentProcessor):
    """預留 Gemini AI 摘要與智慧標籤處理器。

    當環境變數設定 `GEMINI_API_KEY` 且 `ENABLE_AI_SUMMARIZER=true` 時啟用。
    目前 MVP 階段預設維持規則式回退，完整接入步驟見 Phase 4 擴充說明。
    """

    def __init__(self, api_key: str, model: str = "gemini-2.5-flash") -> None:
        self.api_key = api_key
        self.model = model

    def summarize(self, text: Optional[str], max_length: int = 50) -> Optional[str]:
        # 預留：Phase 4 說明將示範改由 google-genai SDK 呼叫 Gemini 產出摘要
        if not self.api_key:
            return super().summarize(text, max_length=max_length)
        logger.info("GeminiContentProcessor 尚未接入實際呼叫，目前使用規則式摘要。")
        return super().summarize(text, max_length=max_length)


def get_content_processor() -> BaseContentProcessor:
    """依據環境變數回傳對應的摘要與標籤處理器。"""
    if settings.enable_ai_summarizer and settings.gemini_api_key:
        return GeminiContentProcessor(
            api_key=settings.gemini_api_key,
            model=settings.gemini_model,
        )
    return RuleBasedContentProcessor()
