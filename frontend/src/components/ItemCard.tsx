"use client";

import React from "react";
import {
  Calendar,
  Clock,
  ExternalLink,
  MapPin,
  ShieldCheck,
  Sparkles,
  Tag,
  Ticket,
  Utensils,
} from "lucide-react";
import {
  CATEGORY_THEMES,
  formatDateRange,
  formatSourceLabel,
} from "@/constants/ui";
import type { PulseItem } from "@/lib/api";

interface ItemCardProps {
  item: PulseItem;
  isSelected?: boolean;
  onSelect: (item: PulseItem) => void;
  onFocusMap?: (item: PulseItem) => void;
}

export function ItemCard({
  item,
  isSelected = false,
  onSelect,
  onFocusMap,
}: ItemCardProps) {
  const theme = CATEGORY_THEMES[item.category];
  const dateLabel = formatDateRange(item.start_date, item.end_date);
  const hasCoords =
    typeof item.latitude === "number" && typeof item.longitude === "number";

  const displayTags = [
    ...(item.details.family_facility_tags || []),
    ...item.tags,
  ]
    .filter((tag, idx, arr) => arr.indexOf(tag) === idx)
    .slice(0, 4);

  return (
    <article
      onClick={() => onSelect(item)}
      className={`group relative min-w-0 cursor-pointer overflow-hidden rounded-2xl border bg-white p-4 transition-all duration-200 ${
        isSelected
          ? "border-formosa-600 ring-2 ring-formosa-500/20 shadow-card-hover"
          : "border-paper-300/90 shadow-card hover:-translate-y-0.5 hover:border-formosa-500/50 hover:shadow-card-hover"
      }`}
    >
      {/* 頂部徽章列 */}
      <div className="mb-2.5 flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-1.5">
          <span
            className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-xs font-semibold ${theme.badgeClass}`}
          >
            <span className={`h-1.5 w-1.5 rounded-full ${theme.dotClass}`} />
            {theme.shortLabel}
          </span>
          {item.is_weekend_holiday && (
            <span className="inline-flex items-center gap-1 rounded-full bg-sunset-50 px-2 py-0.5 text-[11px] font-semibold text-sunset-700 ring-1 ring-sunset-200/80">
              <Sparkles className="h-3 w-3" />
              週末／連假
            </span>
          )}
          {item.category === "campgrounds" &&
            item.details.legal_status?.includes("符合") && (
              <span className="inline-flex items-center gap-1 rounded-full bg-green-50 px-2 py-0.5 text-[11px] font-semibold text-green-800 ring-1 ring-green-200">
                <ShieldCheck className="h-3 w-3" />
                合法營地
              </span>
            )}
        </div>
        <span className="text-[11px] font-medium text-ink-400">
          {formatSourceLabel(item.source_name)}
        </span>
      </div>

      {/* 標題 */}
      <h3 className="mb-1.5 line-clamp-2 break-words text-[15px] font-bold leading-snug text-ink-900 transition-colors group-hover:text-formosa-700">
        {item.name}
      </h3>

      {/* 地區與時間核心資訊 */}
      <div className="mb-2.5 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-ink-500">
        <span className="inline-flex items-center gap-1 font-medium text-ink-700">
          <MapPin className="h-3.5 w-3.5 shrink-0 text-formosa-600" />
          {item.city}
          {item.district ? `・${item.district}` : ""}
        </span>

        {dateLabel && (
          <span className="inline-flex items-center gap-1 tabular-nums">
            <Calendar className="h-3.5 w-3.5 shrink-0 text-sunset-600" />
            {dateLabel}
            {item.time_info ? ` (${item.time_info})` : ""}
          </span>
        )}

        {!dateLabel && item.details.opening_hours && (
          <span className="inline-flex max-w-[220px] items-center gap-1 truncate">
            <Clock className="h-3.5 w-3.5 shrink-0 text-ink-400" />
            {item.details.opening_hours}
          </span>
        )}

        {item.details.cuisine_type && (
          <span className="inline-flex items-center gap-1 text-amber-700">
            <Utensils className="h-3.5 w-3.5 shrink-0" />
            {item.details.cuisine_type}
          </span>
        )}

        {item.details.price_range && (
          <span className="inline-flex items-center gap-1 font-medium text-pink-700">
            <Ticket className="h-3.5 w-3.5 shrink-0" />
            {item.details.price_range}
          </span>
        )}
      </div>

      {/* 規則式 50 字摘要 */}
      {item.summary && (
        <p className="mb-3 line-clamp-2 break-words text-[13px] leading-relaxed text-ink-500">
          {item.summary}
        </p>
      )}

      {/* 特色標籤與快捷動作 */}
      <div className="flex items-end justify-between gap-2 pt-1">
        <div className="flex flex-wrap gap-1.5">
          {displayTags.map((tag) => (
            <span
              key={tag}
              className="inline-flex items-center gap-0.5 rounded-md bg-paper-100 px-2 py-0.5 text-[11px] font-medium text-ink-700"
            >
              <Tag className="h-2.5 w-2.5 text-ink-400" />
              {tag.replace(/^#/, "")}
            </span>
          ))}
        </div>

        <div className="flex shrink-0 items-center gap-1">
          {hasCoords && onFocusMap && (
            <button
              type="button"
              onClick={(e) => {
                e.stopPropagation();
                onFocusMap(item);
              }}
              className="rounded-lg border border-paper-300 bg-paper-50 px-2 py-1 text-[11px] font-semibold text-formosa-700 transition-colors hover:border-formosa-500 hover:bg-formosa-50"
              title="在地圖上定位"
            >
              地圖定位
            </button>
          )}
          {item.source_url && (
            <a
              href={item.source_url}
              target="_blank"
              rel="noopener noreferrer"
              onClick={(e) => e.stopPropagation()}
              className="inline-flex h-7 w-7 items-center justify-center rounded-lg text-ink-400 transition-colors hover:bg-paper-100 hover:text-ink-900"
              title="開啟官方來源連結"
            >
              <ExternalLink className="h-3.5 w-3.5" />
            </a>
          )}
        </div>
      </div>
    </article>
  );
}
