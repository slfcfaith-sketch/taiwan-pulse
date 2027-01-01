"use client";

import React, { useState } from "react";
import { RotateCcw, SlidersHorizontal, X } from "lucide-react";
import {
  CATEGORIES,
  TAIWAN_REGIONS,
  type CategoryId,
  type RegionName,
} from "@/constants/regions";
import { CATEGORY_THEMES } from "@/constants/ui";
import type { TimeRangeFilter } from "@/lib/api";

const TIME_RANGE_OPTIONS: { id: TimeRangeFilter; label: string }[] = [
  { id: "all", label: "全部時間" },
  { id: "this_weekend", label: "本週末・連假" },
  { id: "this_month", label: "本月" },
  { id: "upcoming", label: "近期登場" },
];

const FEATURED_TAGS = [
  "#親子友善",
  "#室內備案",
  "#免費入場",
  "#戶外露營",
  "#合法露營場",
  "#文創手作",
  "#自然景觀",
  "#在地美食",
  "#期間限定",
];

interface RegionFilterBarProps {
  selectedCategory: CategoryId | "all";
  categoryCounts: Record<CategoryId, number>;
  selectedRegion: RegionName | "全部";
  selectedCities: string[];
  timeRange: TimeRangeFilter;
  selectedTags: string[];
  availableTags: string[];
  totalCount: number;
  hasActiveFilters: boolean;
  onSelectCategory: (cat: CategoryId | "all") => void;
  onSelectRegion: (region: RegionName | "全部") => void;
  onToggleCity: (city: string) => void;
  onClearCities: () => void;
  onSelectTimeRange: (range: TimeRangeFilter) => void;
  onToggleTag: (tag: string) => void;
  onResetAll: () => void;
}

export function RegionFilterBar({
  selectedCategory,
  categoryCounts,
  selectedRegion,
  selectedCities,
  timeRange,
  selectedTags,
  availableTags,
  totalCount,
  hasActiveFilters,
  onSelectCategory,
  onSelectRegion,
  onToggleCity,
  onClearCities,
  onSelectTimeRange,
  onToggleTag,
  onResetAll,
}: RegionFilterBarProps) {
  const [tagsOpen, setTagsOpen] = useState(false);

  const activeRegionObj =
    selectedRegion === "全部"
      ? null
      : TAIWAN_REGIONS.find((r) => r.name === selectedRegion) || null;

  const allCategoryTotal = Object.values(categoryCounts).reduce(
    (a, b) => a + b,
    0
  );

  const displayTags = Array.from(
    new Set([...FEATURED_TAGS, ...availableTags])
  ).slice(0, 14);

  return (
    <section
      aria-label="雜誌導覽與篩選列"
      className="sticky top-[64px] z-30 border-y border-zinc-200 bg-white/95 backdrop-blur-md"
    >
      <div className="mx-auto max-w-[1400px] px-4 sm:px-8">
        {/* 第一行：極簡日系分類底線書籤 */}
        <div className="no-scrollbar flex items-center justify-between gap-4 overflow-x-auto border-b border-zinc-100">
          <nav className="flex items-center gap-6" aria-label="內容分類">
            <button
              type="button"
              onClick={() => onSelectCategory("all")}
              className={`relative shrink-0 py-3.5 text-[13px] font-semibold transition-colors ${
                selectedCategory === "all"
                  ? "text-zinc-900 after:absolute after:inset-x-0 after:bottom-0 after:h-[2px] after:bg-zinc-900"
                  : "text-zinc-500 hover:text-zinc-900"
              }`}
            >
              全部
              <span className="ml-1 text-[11px] font-normal tabular-nums text-zinc-400">
                {allCategoryTotal}
              </span>
            </button>

            {CATEGORIES.map((cat) => {
              const theme = CATEGORY_THEMES[cat.id];
              const active = selectedCategory === cat.id;
              return (
                <button
                  key={cat.id}
                  type="button"
                  onClick={() => onSelectCategory(cat.id)}
                  className={`relative shrink-0 py-3.5 text-[13px] font-semibold transition-colors ${
                    active
                      ? "text-zinc-900 after:absolute after:inset-x-0 after:bottom-0 after:h-[2px] after:bg-zinc-900"
                      : "text-zinc-500 hover:text-zinc-900"
                  }`}
                >
                  {theme.shortLabel}
                  <span className="ml-1 text-[11px] font-normal tabular-nums text-zinc-400">
                    {categoryCounts[cat.id] ?? 0}
                  </span>
                </button>
              );
            })}
          </nav>

          <div className="hidden shrink-0 items-center gap-3 text-xs text-zinc-500 lg:flex">
            <span className="tabular-nums">
              共 <strong className="text-zinc-900">{totalCount}</strong> 筆
            </span>
            {hasActiveFilters && (
              <button
                type="button"
                onClick={onResetAll}
                className="inline-flex items-center gap-1 text-zinc-600 underline decoration-zinc-300 underline-offset-4 hover:text-zinc-900"
              >
                <RotateCcw className="h-3 w-3" />
                重設
              </button>
            )}
          </div>
        </div>

        {/* 第二行：單行清爽區域切換 + 時間 + 收折式特色標籤 */}
        <div className="flex flex-wrap items-center justify-between gap-3 py-2.5">
          {/* 5 大區域頁籤 */}
          <div className="no-scrollbar flex items-center gap-1 overflow-x-auto">
            {(["全部", "北部", "中部", "南部", "東部", "離島"] as const).map(
              (regionName) => {
                const active = selectedRegion === regionName;
                return (
                  <button
                    key={regionName}
                    type="button"
                    onClick={() => onSelectRegion(regionName)}
                    className={`shrink-0 rounded-full px-3 py-1 text-xs font-semibold transition-all ${
                      active
                        ? "bg-zinc-900 text-white"
                        : "text-zinc-600 hover:bg-zinc-100 hover:text-zinc-900"
                    }`}
                  >
                    {regionName === "全部" ? "全台" : regionName}
                  </button>
                );
              }
            )}
          </div>

          {/* 右側：時間下拉 + 標籤篩選展開鈕 */}
          <div className="flex items-center gap-2">
            <select
              aria-label="時間範圍"
              value={timeRange}
              onChange={(e) =>
                onSelectTimeRange(e.target.value as TimeRangeFilter)
              }
              className="rounded-full border border-zinc-200 bg-paper-100 px-3 py-1 text-xs font-semibold text-zinc-700 focus:border-zinc-900 focus:outline-none"
            >
              {TIME_RANGE_OPTIONS.map((opt) => (
                <option key={opt.id} value={opt.id}>
                  {opt.label}
                </option>
              ))}
            </select>

            <button
              type="button"
              onClick={() => setTagsOpen((prev) => !prev)}
              className={`inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-semibold transition-colors ${
                tagsOpen || selectedTags.length > 0
                  ? "border-zinc-900 bg-zinc-900 text-white"
                  : "border-zinc-200 bg-white text-zinc-700 hover:border-zinc-400"
              }`}
            >
              <SlidersHorizontal className="h-3 w-3" />
              標籤
              {selectedTags.length > 0 && (
                <span className="ml-0.5 rounded-full bg-white/20 px-1.5 text-[10px]">
                  {selectedTags.length}
                </span>
              )}
            </button>

            {hasActiveFilters && (
              <button
                type="button"
                onClick={onResetAll}
                className="inline-flex items-center gap-1 rounded-full border border-zinc-200 px-2.5 py-1 text-xs font-medium text-zinc-600 hover:bg-zinc-100 lg:hidden"
              >
                <RotateCcw className="h-3 w-3" />
                重設
              </button>
            )}
          </div>
        </div>

        {/* 兩層式展開：點選區域後展開縣市複選晶片 */}
        {activeRegionObj && (
          <div className="flex flex-wrap items-center gap-1.5 border-t border-zinc-100 py-2.5">
            <span className="mr-1 text-[11px] font-semibold tracking-wide text-zinc-400">
              {activeRegionObj.name}縣市
            </span>
            <button
              type="button"
              onClick={onClearCities}
              className={`rounded-full px-2.5 py-0.5 text-xs font-semibold transition-colors ${
                selectedCities.length === 0
                  ? "bg-zinc-900 text-white"
                  : "bg-zinc-100 text-zinc-600 hover:bg-zinc-200"
              }`}
            >
              全{activeRegionObj.name}
            </button>
            {activeRegionObj.cities.map((city) => {
              const checked = selectedCities.includes(city.name);
              return (
                <button
                  key={city.name}
                  type="button"
                  onClick={() => onToggleCity(city.name)}
                  className={`inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-xs font-semibold transition-colors ${
                    checked
                      ? "bg-amber-700 text-white"
                      : "border border-zinc-200 bg-white text-zinc-700 hover:border-zinc-400"
                  }`}
                >
                  {city.name}
                  {checked && <X className="h-3 w-3" />}
                </button>
              );
            })}
          </div>
        )}

        {/* 收折式特色標籤篩選列（點擊「標籤」才展開，平時維持極簡留白） */}
        {(tagsOpen || selectedTags.length > 0) && (
          <div className="flex flex-wrap items-center gap-1.5 border-t border-zinc-100 py-2.5">
            <span className="mr-1 text-[11px] font-semibold tracking-wide text-zinc-400">
              特色主題
            </span>
            {displayTags.map((tag) => {
              const active = selectedTags.includes(tag);
              return (
                <button
                  key={tag}
                  type="button"
                  onClick={() => onToggleTag(tag)}
                  className={`rounded-full px-2.5 py-0.5 text-xs font-medium transition-colors ${
                    active
                      ? "bg-zinc-900 text-white"
                      : "border border-zinc-200 bg-white text-zinc-600 hover:border-zinc-400"
                  }`}
                >
                  {tag}
                </button>
              );
            })}
          </div>
        )}
      </div>
    </section>
  );
}
