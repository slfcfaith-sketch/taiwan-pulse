"""台灣 5 大區域 × 22 縣市標準對照表與正規化工具。

從專案根目錄 `shared/taiwan_regions.json` 載入，確保後端與前端共用同一份標準定義。
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

_PROJECT_ROOT = Path(__file__).resolve().parents[3]
_SHARED_REGIONS_FILE = _PROJECT_ROOT / "shared" / "taiwan_regions.json"

with _SHARED_REGIONS_FILE.open("r", encoding="utf-8") as _fp:
    _RAW_DATA: Dict[str, Any] = json.load(_fp)

DEFAULT_MAP_VIEW: Dict[str, Any] = _RAW_DATA["defaultMapView"]
REGIONS_DATA: List[Dict[str, Any]] = _RAW_DATA["regions"]
CATEGORIES: List[Dict[str, str]] = _RAW_DATA["categories"]

ALL_REGIONS: List[str] = [r["name"] for r in REGIONS_DATA]
REGION_TO_CITIES: Dict[str, List[str]] = {
    r["name"]: [c["name"] for c in r["cities"]] for r in REGIONS_DATA
}
REGION_MAP_VIEWS: Dict[str, Dict[str, Any]] = {
    r["name"]: r["mapView"] for r in REGIONS_DATA
}

ALL_CITIES: List[str] = []
CITY_TO_REGION: Dict[str, str] = {}
CITY_TO_TDX_CODE: Dict[str, str] = {}
TDX_CITY_CODE_TO_CITY: Dict[str, str] = {}
CITY_CENTER_MAP: Dict[str, Tuple[float, float]] = {}
_ALIAS_TO_CITY: Dict[str, str] = {}

for _region in REGIONS_DATA:
    _region_name = _region["name"]
    for _city in _region["cities"]:
        _city_name = _city["name"]
        _tdx_code = _city["tdxCode"]
        ALL_CITIES.append(_city_name)
        CITY_TO_REGION[_city_name] = _region_name
        CITY_TO_TDX_CODE[_city_name] = _tdx_code
        TDX_CITY_CODE_TO_CITY[_tdx_code.lower()] = _city_name
        CITY_CENTER_MAP[_city_name] = (
            float(_city["center"][0]),
            float(_city["center"][1]),
        )

        # 建立別名索引（包含標準名與將「臺」轉為「台」後的版本）
        _ALIAS_TO_CITY[_city_name] = _city_name
        _ALIAS_TO_CITY[_tdx_code.lower()] = _city_name
        for _alias in _city.get("aliases", []):
            _ALIAS_TO_CITY[_alias] = _city_name
            _ALIAS_TO_CITY[_alias.replace("臺", "台")] = _city_name

# 行政區擷取正規表達式（支援區、鄉、鎮、市；排除縣市本身前綴後匹配）
_DISTRICT_PATTERN = re.compile(
    r"^(?:[\d\s\-]{3,6})?(?:.{2,3}[市縣])?([^\s\d,，、]{1,4}?(?:區|鄉|鎮|市))"
)


def normalize_tai_char(text: Optional[str]) -> str:
    """將字串中的「臺」統一正規化為「台」。"""
    if not text:
        return ""
    return text.replace("臺", "台").strip()


def normalize_city(
    raw_city: Optional[str] = None,
    address: Optional[str] = None,
) -> Optional[str]:
    """將原始縣市名稱或地址正規化為 22 標準縣市名稱（使用「台」）。

    比對順序：
    1. 直接比對 `raw_city`（含 TDX 英文代碼、繁體「臺」字、常見簡稱與舊縣市名）。
    2. 從 `raw_city` 中掃描是否包含標準 22 縣市名稱。
    3. 從 `address` 中掃描標準 22 縣市名稱或別名（優先比對完整 3 字縣市名）。
    """
    candidates = [raw_city, address]
    for idx, candidate in enumerate(candidates):
        if not candidate:
            continue
        cleaned = normalize_tai_char(candidate)
        if not cleaned:
            continue

        # 僅對 raw_city 欄位執行完整精確匹配（含英文代碼與簡稱）
        if idx == 0:
            if cleaned in _ALIAS_TO_CITY:
                return _ALIAS_TO_CITY[cleaned]
            lowered = cleaned.lower()
            if lowered in _ALIAS_TO_CITY:
                return _ALIAS_TO_CITY[lowered]

        # 優先比對完整標準縣市名稱（避免「新竹」誤判市/縣）
        for standard_city in ALL_CITIES:
            if standard_city in cleaned:
                return standard_city

        # 處理郵遞區號後接舊縣市名稱或馬祖等別名（僅檢查長度 >= 2 的別名，避免誤配）
        for alias, standard_city in _ALIAS_TO_CITY.items():
            if len(alias) >= 2 and alias.isascii() is False and alias in cleaned:
                # 排除「台北」「台中」等 2 字簡稱被誤用在路名（例如「台中港路」仍在台中市，「台北街」可能在其他縣市）
                # 因此 2 字簡稱僅接受出現在字串開頭（略過郵遞區號後）
                stripped_zip = re.sub(r"^\d{3,6}\s*", "", cleaned)
                if len(alias) >= 3 or stripped_zip.startswith(alias):
                    return standard_city

    return None


def resolve_region(city: Optional[str]) -> Optional[str]:
    """依據標準縣市名稱（或原始縣市字串）回傳所屬台灣 5 大區域。"""
    if not city:
        return None
    normalized = normalize_city(raw_city=city)
    if not normalized:
        return None
    return CITY_TO_REGION.get(normalized)


def resolve_region_and_city(
    raw_city: Optional[str] = None,
    address: Optional[str] = None,
) -> Tuple[Optional[str], Optional[str]]:
    """一次完成縣市正規化與所屬區域對應，回傳 `(region, normalized_city)`。"""
    normalized_city = normalize_city(raw_city=raw_city, address=address)
    if not normalized_city:
        return None, None
    return CITY_TO_REGION.get(normalized_city), normalized_city


def extract_district(
    address: Optional[str],
    city: Optional[str] = None,
) -> Optional[str]:
    """從台灣地址中嘗試擷取行政區（例如「信義區」、「羅東鎮」、「竹北市」）。"""
    if not address:
        return None
    cleaned = normalize_tai_char(address)
    # 去除開頭郵遞區號與國名
    cleaned = re.sub(r"^(?:台灣|中華民國)?\s*\d{3,6}\s*", "", cleaned)
    if city:
        normalized_city = normalize_tai_char(city)
        if cleaned.startswith(normalized_city):
            cleaned = cleaned[len(normalized_city) :].lstrip()
    else:
        for standard_city in ALL_CITIES:
            if cleaned.startswith(standard_city):
                cleaned = cleaned[len(standard_city) :].lstrip()
                break

    match = re.match(r"^([^\s\d,，、路街段巷弄號樓]{1,3}?(?:區|鄉|鎮|市))", cleaned)
    if match:
        candidate = match.group(1)
        if candidate not in ALL_CITIES:
            return candidate
    return None
