"use client";

import React, { useState } from "react";
import {
  ArrowUpRight,
  Calendar,
  MapPin,
  ShieldCheck,
  Sparkles,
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
  const [imgFailed, setImgFailed] = useState(false);
  const theme = CATEGORY_THEMES[item.category];
  const dateLabel = formatDateRange(item.start_date, item.end_date);
  const hasCoords =
    typeof item.latitude === "number" && typeof item.longitude === "number";
  const showPhoto = Boolean(item.image_url && !imgFailed);

  const metaNote =
    dateLabel ||
    item.details.price_range ||
    item.details.cuisine_type ||
    item.details.opening_hours ||
    null;

  return (
    <article
      onClick={() => onSelect(item)}
      className={`group flex min-w-0 cursor-pointer flex-col overflow-hidden rounded-2xl border bg-white transition-all duration-300 ${
        isSelected
          ? "border-zinc-900 ring-1 ring-zinc-900 shadow-card-hover"
          : "border-zinc-200/90 hover:-translate-y-0.5 hover:border-zinc-400 hover:shadow-card-hover"
      }`}
    >
      {/* 16:10 日系畫報封面區 */}
      <div
        className="relative aspect-[16/10] w-full overflow-hidden bg-zinc-100"
        style={!showPhoto ? { background: theme.coverGradient } : undefined}
      >
        {showPhoto ? (
          <img
            src={item.image_url!}
            alt={item.name}
            loading="lazy"
            onError={() => setImgFailed(true)}
            className="h-full w-full object-cover transition-transform duration-500 group-hover:scale-[1.04]"
          />
        ) : (
          <div className="flex h-full w-full flex-col justify-between p-4 text-white/90">
            <span className="text-[10px] font-bold tracking-[0.22em] text-white/70">
              {theme.enLabel} · TAIWAN
            </span>
            <div className="font-serif text-lg font-bold leading-snug text-white/95 line-clamp-2">
              {item.city}
              {item.district ? `・${item.district}` : ""}
            </div>
          </div>
        )}

        {/* 柔和底部壓黑漸層讓徽章清楚 */}
        <div className="pointer-events-none absolute inset-x-0 bottom-0 h-16 bg-gradient-to-t from-black/55 via-black/15 to-transparent" />

        {/* 左上／左下極簡雜誌標籤 */}
        <div className="absolute left-3 top-3 flex flex-wrap items-center gap-1.5">
          <span className="inline-flex items-center gap-1.5 rounded-full bg-white/95 px-2.5 py-0.5 text-[11px] font-bold text-zinc-900 shadow-sm backdrop-blur-sm">
            <span
              className="h-1.5 w-1.5 rounded-full"
              style={{ backgroundColor: theme.hex }}
            />
            {theme.shortLabel}
          </span>

          {item.category === "campgrounds" &&
            item.details.legal_status?.includes("符合") && (
              <span className="inline-flex items-center gap-1 rounded-full bg-lime-900/90 px-2 py-0.5 text-[10px] font-semibold text-lime-50 backdrop-blur-sm">
                <ShieldCheck className="h-3 w-3" />
                合法營地
              </span>
            )}

          {item.is_weekend_holiday && (
            <span className="inline-flex items-center gap-1 rounded-full bg-amber-700/90 px-2 py-0.5 text-[10px] font-semibold text-amber-50 backdrop-blur-sm">
              <Sparkles className="h-2.5 w-2.5" />
              週末推薦
            </span>
          )}
        </div>

        {/* 右下角來源微標 */}
        <span className="absolute bottom-2.5 right-3 text-[10px] font-medium tracking-wide text-white/85">
          {formatSourceLabel(item.source_name)}
        </span>
      </div>

      {/* 下半部留白文字區 */}
      <div className="flex flex-1 flex-col justify-between p-4">
        <div className="min-w-0">
          <div className="mb-1.5 flex items-center justify-between gap-2 text-[11px] font-medium text-zinc-500">
            <span className="inline-flex min-w-0 items-center gap-1 truncate">
              <MapPin className="h-3 w-3 shrink-0 text-zinc-400" />
              <span className="truncate">
                {item.city}
                {item.district ? `・${item.district}` : ""}
              </span>
            </span>
            {dateLabel && (
              <span className="inline-flex shrink-0 items-center gap-1 font-semibold tabular-nums text-amber-800">
                <Calendar className="h-3 w-3" />
                {dateLabel}
              </span>
            )}
          </div>

          <h3 className="font-serif line-clamp-2 break-words text-[16px] font-bold leading-snug text-zinc-900 transition-colors group-hover:text-amber-800">
            {item.name}
          </h3>

          {item.summary && (
            <p className="mt-1.5 line-clamp-2 break-words text-xs leading-relaxed text-zinc-500">
              {item.summary}
            </p>
          )}
        </div>

        {/* 底部細線動作列 */}
        <div className="mt-3.5 flex items-center justify-between gap-2 border-t border-zinc-100 pt-2.5">
          <span className="truncate text-[11px] text-zinc-500">
            {!dateLabel && metaNote
              ? metaNote
              : item.tags.slice(0, 2).join("  ")}
          </span>

          <div className="flex shrink-0 items-center gap-2">
            {hasCoords && onFocusMap && (
              <button
                type="button"
                onClick={(e) => {
                  e.stopPropagation();
                  onFocusMap(item);
                }}
                className="text-[11px] font-semibold text-zinc-600 underline decoration-zinc-300 underline-offset-4 transition-colors hover:text-zinc-900 hover:decoration-zinc-900"
              >
                地圖定位
              </button>
            )}
            <span className="inline-flex h-6 w-6 items-center justify-center rounded-full bg-zinc-100 text-zinc-700 transition-colors group-hover:bg-zinc-900 group-hover:text-white">
              <ArrowUpRight className="h-3.5 w-3.5" />
            </span>
          </div>
        </div>
      </div>
    </article>
  );
}
