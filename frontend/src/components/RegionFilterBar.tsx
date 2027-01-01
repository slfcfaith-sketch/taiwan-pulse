"use client";

import React from "react";
import { CalendarDays, Compass, RotateCcw, SlidersHorizontal, X } from "lucide-react";
import {
  TAIWAN_REGIONS,
  type RegionName,
} from "@/constants/regions";
import type { TimeRangeFilter } from "@/lib/api";

const TIME_RANGE_OPTIONS: { id: TimeRangeFilter; label: string }[] = [
  { id: "all", label: "全部時間" },
  { id: "this_weekend", label: "本週末・連假" },
  { id: "this_month", label: "本月精選" },
  { id: "upcoming", label: "近期登場" },
];

const DEFAULT_FEATURED_TAGS = [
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
  selectedRegion: RegionName | "全部";
  selectedCities: string[];
  timeRange: TimeRangeFilter;
  selectedTags: string[];
  availableTags: string[];
  totalCount: number;
  hasActiveFilters: boolean;
  onSelectRegion: (region: RegionName | "全部") => void;
  onToggleCity: (city: string) => void;
  onClearCities: () => void;
  onSelectTimeRange: (range: TimeRangeFilter) => void;
  onToggleTag: (tag: string) => void;
  onResetAll: () => void;
}

export function RegionFilterBar({
  selectedRegion,
  selectedCities,
  timeRange,
  selectedTags,
  availableTags,
  totalCount,
  hasActiveFilters,
  onSelectRegion,
  onToggleCity,
  onClearCities,
  onSelectTimeRange,
  onToggleTag,
  onResetAll,
}: RegionFilterBarProps) {
  const activeRegionObj =
    selectedRegion === "全部"
      ? null
      : TAIWAN_REGIONS.find((r) => r.name === selectedRegion) || null;

  const displayTags = Array.from(
    new Set([...DEFAULT_FEATURED_TAGS, ...availableTags])
  ).slice(0, 12);

  return (
    <section
      aria-label="區域與條件篩選器"
      className="sticky top-[60px] z-30 border-y border-paper-300/90 bg-paper-50/95 backdrop-blur-md"
    >
      <div className="mx-auto max-w-[1440px] px-4 py-3 sm:px-6">
        {/* 第一層：全台灣 5 大區域頁籤 */}
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="no-scrollbar flex items-center gap-1.5 overflow-x-auto pb-0.5">
            <span className="mr-1 hidden items-center gap-1 text-xs font-semibold text-ink-500 sm:inline-flex">
              <Compass className="h-3.5 w-3.5 text-formosa-700" />
              區域
            </span>
            {(["全部", "北部", "中部", "南部", "東部", "離島"] as const).map(
              (regionName) => {
                const isActive = selectedRegion === regionName;
                return (
                  <button
                    key={regionName}
                    type="button"
                    onClick={() => onSelectRegion(regionName)}
                    className={`shrink-0 rounded-full px-3.5 py-1.5 text-xs font-semibold transition-all sm:text-[13px] ${
                      isActive
                        ? "bg-formosa-700 text-white shadow-sm"
                        : "bg-white text-ink-700 ring-1 ring-paper-300 hover:bg-paper-200/70"
                    }`}
                  >
                    {regionName}
                  </button>
                );
              }
            )}
          </div>

          <div className="flex items-center gap-2 text-xs text-ink-500">
            <span className="tabular-nums font-medium">
              共 <strong className="text-ink-900">{totalCount}</strong> 筆情報
            </span>
            {hasActiveFilters && (
              <button
                type="button"
                onClick={onResetAll}
                className="inline-flex items-center gap-1 rounded-full bg-paper-200 px-2.5 py-1 text-[11px] font-semibold text-ink-700 transition-colors hover:bg-paper-300"
              >
                <RotateCcw className="h-3 w-3" />
                重設篩選
              </button>
            )}
          </div>
        </div>

        {/* 第一層展開：所選區域之縣市晶片（支援複選） */}
        {activeRegionObj && (
          <div className="mt-2.5 flex flex-wrap items-center gap-1.5 rounded-xl bg-formosa-50/70 px-3 py-2 ring-1 ring-formosa-500/20">
            <span className="mr-1 text-[11px] font-bold text-formosa-800">
              {activeRegionObj.name}縣市（可複選）
            </span>
            <button
              type="button"
              onClick={onClearCities}
              className={`rounded-full px-2.5 py-1 text-xs font-semibold transition-all ${
                selectedCities.length === 0
                  ? "bg-formosa-700 text-white"
                  : "bg-white text-ink-700 ring-1 ring-formosa-500/25 hover:bg-formosa-100/60"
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
                  className={`inline-flex items-center gap-1 rounded-full px-2.5 py-1 text-xs font-semibold transition-all ${
                    checked
                      ? "bg-sunset-600 text-white shadow-sm"
                      : "bg-white text-ink-700 ring-1 ring-paper-300 hover:border-formosa-500 hover:bg-white"
                  }`}
                >
                  {city.name}
                  {checked && <X className="h-3 w-3" />}
                </button>
              );
            })}
          </div>
        )}

        {/* 第二層：時間範圍 + 特色標籤交叉篩選 */}
        <div className="mt-2.5 flex flex-col gap-2 md:flex-row md:items-center md:justify-between">
          {/* 時間範圍 */}
          <div className="no-scrollbar flex items-center gap-1.5 overflow-x-auto">
            <span className="mr-0.5 inline-flex shrink-0 items-center gap-1 text-xs font-semibold text-ink-500">
              <CalendarDays className="h-3.5 w-3.5 text-sunset-600" />
              時間
            </span>
            {TIME_RANGE_OPTIONS.map((opt) => {
              const active = timeRange === opt.id;
              return (
                <button
                  key={opt.id}
                  type="button"
                  onClick={() => onSelectTimeRange(opt.id)}
                  className={`shrink-0 rounded-lg px-2.5 py-1 text-xs font-semibold transition-colors ${
                    active
                      ? "bg-sunset-600 text-white"
                      : "bg-paper-200/70 text-ink-700 hover:bg-paper-200"
                  }`}
                >
                  {opt.label}
                </button>
              );
            })}
          </div>

          {/* 特色標籤多選晶片 */}
          <div className="no-scrollbar flex items-center gap-1.5 overflow-x-auto">
            <span className="mr-0.5 inline-flex shrink-0 items-center gap-1 text-xs font-semibold text-ink-500">
              <SlidersHorizontal className="h-3.5 w-3.5 text-ink-500" />
              標籤
            </span>
            {displayTags.map((tag) => {
              const active = selectedTags.includes(tag);
              return (
                <button
                  key={tag}
                  type="button"
                  onClick={() => onToggleTag(tag)}
                  className={`shrink-0 rounded-full px-2.5 py-1 text-[11px] font-semibold transition-all ${
                    active
                      ? "bg-ink-900 text-white"
                      : "bg-white text-ink-700 ring-1 ring-paper-300 hover:bg-paper-200/60"
                  }`}
                >
                  {tag}
                </button>
              );
            })}
          </div>
        </div>
      </div>
    </section>
  );
}
