"use client";

import React, { useEffect } from "react";
import {
  Building2,
  Calendar,
  Clock,
  ExternalLink,
  Info,
  MapPin,
  Navigation,
  Phone,
  ShieldCheck,
  Sparkles,
  Tag,
  Ticket,
  Users,
  Utensils,
  X,
} from "lucide-react";
import {
  CATEGORY_THEMES,
  formatDateRange,
  formatSourceLabel,
} from "@/constants/ui";
import type { PulseItem } from "@/lib/api";

interface DetailDrawerProps {
  item: PulseItem | null;
  onClose: () => void;
}

export function DetailDrawer({ item, onClose }: DetailDrawerProps) {
  useEffect(() => {
    if (!item) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [item, onClose]);

  if (!item) return null;

  const theme = CATEGORY_THEMES[item.category];
  const dateLabel = formatDateRange(item.start_date, item.end_date);
  const hasCoords =
    typeof item.latitude === "number" && typeof item.longitude === "number";
  const googleMapsUrl =
    item.details.map_url ||
    (hasCoords
      ? `https://www.google.com/maps/search/?api=1&query=${item.latitude},${item.longitude}`
      : `https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(
          `${item.name} ${item.address || item.city}`
        )}`);

  return (
    <div
      className="fixed inset-0 z-50 flex justify-end bg-ink-900/40 backdrop-blur-[2px]"
      onClick={onClose}
    >
      <aside
        className="relative flex h-full w-full max-w-lg flex-col overflow-y-auto bg-paper-50 shadow-2xl"
        onClick={(e) => e.stopPropagation()}
      >
        {/* 頂部 Header */}
        <div className="sticky top-0 z-10 flex items-center justify-between border-b border-zinc-200 bg-white/95 px-5 py-4 backdrop-blur-sm">
          <div className="flex items-center gap-2">
            <span
              className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-xs font-semibold ${theme.badgeClass}`}
            >
              <span className={`h-1.5 w-1.5 rounded-full ${theme.dotClass}`} />
              {theme.label}
            </span>
            {item.is_weekend_holiday && (
              <span className="inline-flex items-center gap-1 rounded-full bg-sunset-50 px-2 py-0.5 text-[11px] font-semibold text-sunset-700 ring-1 ring-sunset-200">
                <Sparkles className="h-3 w-3" />
                週末／連假推薦
              </span>
            )}
          </div>
          <button
            type="button"
            onClick={onClose}
            className="inline-flex h-8 w-8 items-center justify-center rounded-full bg-paper-200/80 text-ink-700 transition-colors hover:bg-paper-300"
            aria-label="關閉詳情面板"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        {/* 內文主體 */}
        <div className="flex-1 space-y-5 p-5">
          {item.image_url && (
            <div className="overflow-hidden rounded-2xl border border-paper-300 bg-paper-200">
              <img
                src={item.image_url}
                alt={item.name}
                className="h-48 w-full object-cover"
              />
            </div>
          )}

          <div>
            <div className="mb-1 text-xs font-semibold tracking-wide text-zinc-500">
              {item.region} ・ {item.city}
              {item.district ? ` ・ ${item.district}` : ""}
            </div>
            <h2 className="font-serif text-xl font-bold leading-snug text-zinc-900">
              {item.name}
            </h2>
            {item.summary && (
              <p className="mt-2.5 rounded-xl bg-paper-100 p-3.5 text-sm leading-relaxed text-zinc-700">
                {item.summary}
              </p>
            )}
          </div>

          {/* 結構化資訊表 */}
          <div className="space-y-3 rounded-2xl bg-white p-4 ring-1 ring-paper-300/80">
            <h3 className="text-xs font-bold uppercase tracking-wider text-ink-500">
              核心資訊
            </h3>

            {dateLabel && (
              <div className="flex items-start gap-2.5 text-sm">
                <Calendar className="mt-0.5 h-4 w-4 shrink-0 text-sunset-600" />
                <div>
                  <div className="text-xs text-ink-400">活動期間</div>
                  <div className="font-semibold tabular-nums text-ink-900">
                    {dateLabel}
                    {item.time_info ? `（${item.time_info}）` : ""}
                  </div>
                </div>
              </div>
            )}

            {(item.location_name || item.address) && (
              <div className="flex items-start gap-2.5 text-sm">
                <MapPin className="mt-0.5 h-4 w-4 shrink-0 text-formosa-700" />
                <div>
                  <div className="text-xs text-ink-400">地點與地址</div>
                  {item.location_name && (
                    <div className="font-semibold text-ink-900">
                      {item.location_name}
                    </div>
                  )}
                  {item.address && (
                    <div className="text-ink-600">{item.address}</div>
                  )}
                </div>
              </div>
            )}

            {item.details.opening_hours && (
              <div className="flex items-start gap-2.5 text-sm">
                <Clock className="mt-0.5 h-4 w-4 shrink-0 text-ink-500" />
                <div>
                  <div className="text-xs text-ink-400">開放 / 營業時間</div>
                  <div className="text-ink-900">{item.details.opening_hours}</div>
                </div>
              </div>
            )}

            {item.details.organizer && (
              <div className="flex items-start gap-2.5 text-sm">
                <Building2 className="mt-0.5 h-4 w-4 shrink-0 text-ink-500" />
                <div>
                  <div className="text-xs text-ink-400">主辦單位</div>
                  <div className="text-ink-900">{item.details.organizer}</div>
                </div>
              </div>
            )}

            {item.details.ticket_info && (
              <div className="flex items-start gap-2.5 text-sm">
                <Ticket className="mt-0.5 h-4 w-4 shrink-0 text-indigo-600" />
                <div>
                  <div className="text-xs text-ink-400">
                    門票 / 報名資訊
                    {item.details.requires_registration ? "（需報名或購票）" : ""}
                  </div>
                  <div className="text-ink-900">{item.details.ticket_info}</div>
                </div>
              </div>
            )}

            {item.details.target_audience && (
              <div className="flex items-start gap-2.5 text-sm">
                <Users className="mt-0.5 h-4 w-4 shrink-0 text-ink-500" />
                <div>
                  <div className="text-xs text-ink-400">適合對象</div>
                  <div className="text-ink-900">
                    {item.details.target_audience}
                  </div>
                </div>
              </div>
            )}

            {item.details.price_range && (
              <div className="flex items-start gap-2.5 text-sm">
                <Ticket className="mt-0.5 h-4 w-4 shrink-0 text-pink-600" />
                <div>
                  <div className="text-xs text-ink-400">參考價位區間</div>
                  <div className="font-semibold text-pink-700">
                    {item.details.price_range}
                  </div>
                </div>
              </div>
            )}

            {item.details.cuisine_type && (
              <div className="flex items-start gap-2.5 text-sm">
                <Utensils className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" />
                <div>
                  <div className="text-xs text-ink-400">料理類型</div>
                  <div className="text-ink-900">{item.details.cuisine_type}</div>
                </div>
              </div>
            )}

            {item.details.signature_dishes &&
              item.details.signature_dishes.length > 0 && (
                <div className="flex items-start gap-2.5 text-sm">
                  <Sparkles className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" />
                  <div>
                    <div className="text-xs text-ink-400">必點推薦</div>
                    <div className="mt-1 flex flex-wrap gap-1.5">
                      {item.details.signature_dishes.map((dish) => (
                        <span
                          key={dish}
                          className="rounded-full bg-amber-50 px-2.5 py-0.5 text-xs font-semibold text-amber-800 ring-1 ring-amber-200"
                        >
                          {dish}
                        </span>
                      ))}
                    </div>
                  </div>
                </div>
              )}

            {item.details.seasonal_highlights && (
              <div className="flex items-start gap-2.5 text-sm">
                <Sparkles className="mt-0.5 h-4 w-4 shrink-0 text-emerald-600" />
                <div>
                  <div className="text-xs text-ink-400">季節限定特色</div>
                  <div className="text-ink-900">
                    {item.details.seasonal_highlights}
                  </div>
                </div>
              </div>
            )}

            {item.details.legal_status && (
              <div className="flex items-start gap-2.5 text-sm">
                <ShieldCheck className="mt-0.5 h-4 w-4 shrink-0 text-green-700" />
                <div>
                  <div className="text-xs text-ink-400">露營場法規與營業狀態</div>
                  <div className="font-semibold text-green-800">
                    {item.details.legal_status}
                    {item.details.operating_status
                      ? `（${item.details.operating_status}）`
                      : ""}
                  </div>
                  {item.details.in_indigenous_area && (
                    <div className="mt-0.5 text-xs text-ink-500">
                      位於原住民地區山林景觀帶
                    </div>
                  )}
                  {item.details.established_info && (
                    <div className="mt-0.5 text-xs text-ink-500">
                      {item.details.established_info}
                    </div>
                  )}
                </div>
              </div>
            )}

            {item.details.notes && (
              <div className="flex items-start gap-2.5 text-sm">
                <Info className="mt-0.5 h-4 w-4 shrink-0 text-ink-500" />
                <div>
                  <div className="text-xs text-ink-400">注意事項</div>
                  <div className="text-ink-700">{item.details.notes}</div>
                </div>
              </div>
            )}

            {item.details.phone && (
              <div className="flex items-start gap-2.5 text-sm">
                <Phone className="mt-0.5 h-4 w-4 shrink-0 text-ink-500" />
                <div>
                  <div className="text-xs text-ink-400">聯絡電話</div>
                  <div className="tabular-nums text-ink-900">
                    {item.details.phone}
                  </div>
                </div>
              </div>
            )}
          </div>

          {/* 親子設施與特色標籤 */}
          {(item.tags.length > 0 ||
            (item.details.family_facility_tags &&
              item.details.family_facility_tags.length > 0)) && (
            <div>
              <h3 className="mb-2 text-xs font-bold uppercase tracking-wider text-ink-500">
                特色標籤
              </h3>
              <div className="flex flex-wrap gap-1.5">
                {item.details.family_facility_tags?.map((tag) => (
                  <span
                    key={`fac-${tag}`}
                    className="inline-flex items-center gap-1 rounded-full bg-pink-50 px-2.5 py-1 text-xs font-semibold text-pink-700 ring-1 ring-pink-200"
                  >
                    {tag}
                  </span>
                ))}
                {item.tags.map((tag) => (
                  <span
                    key={`tag-${tag}`}
                    className="inline-flex items-center gap-1 rounded-full bg-paper-200/80 px-2.5 py-1 text-xs font-medium text-ink-700"
                  >
                    <Tag className="h-3 w-3 text-ink-400" />
                    {tag}
                  </span>
                ))}
              </div>
            </div>
          )}

          <div className="text-xs text-ink-400">
            資料來源：{formatSourceLabel(item.source_name)}（合規摘要顯示，詳情請見官方原始頁面）
          </div>
        </div>

        {/* 底部動作列 */}
        <div className="sticky bottom-0 flex gap-2.5 border-t border-zinc-200 bg-white p-4">
          <a
            href={googleMapsUrl}
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex flex-1 items-center justify-center gap-2 rounded-full border border-zinc-300 bg-white px-4 py-2.5 text-xs font-semibold text-zinc-900 transition-colors hover:border-zinc-900 hover:bg-zinc-50"
          >
            <Navigation className="h-3.5 w-3.5" />
            Google 地圖導航
          </a>
          {(item.details.booking_url || item.source_url) && (
            <a
              href={item.details.booking_url || item.source_url || "#"}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex flex-1 items-center justify-center gap-2 rounded-full bg-zinc-900 px-4 py-2.5 text-xs font-semibold text-white transition-colors hover:bg-zinc-700"
            >
              <ExternalLink className="h-3.5 w-3.5" />
              {item.category === "family_hotels" ? "官網 / 訂房連結" : "開啟原始來源"}
            </a>
          )}
        </div>
      </aside>
    </div>
  );
}
