"use client";

import React, { useEffect, useMemo, useRef } from "react";
import L from "leaflet";
import { LocateFixed, MapPin } from "lucide-react";
import {
  DEFAULT_MAP_VIEW,
  TAIWAN_REGIONS,
  getMapViewForRegion,
  type RegionName,
} from "@/constants/regions";
import { CATEGORY_THEMES, formatDateRange } from "@/constants/ui";
import type { PulseItem } from "@/lib/api";

interface TaiwanPulseMapProps {
  items: PulseItem[];
  selectedRegion: RegionName | "全部";
  selectedCities: string[];
  selectedItem: PulseItem | null;
  onSelectItem: (item: PulseItem) => void;
  onOpenDetail: (item: PulseItem) => void;
}

function escapeHtml(text: string): string {
  return text
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}

function createPinIcon(hex: string, isSelected: boolean): L.DivIcon {
  const size = isSelected ? 22 : 15;
  const ringHtml = isSelected
    ? `<span class="radar-ping" style="position:absolute;inset:-6px;border-radius:9999px;background:${hex};opacity:0.45;"></span>`
    : "";

  return L.divIcon({
    className: "taiwan-pulse-pin",
    html: `
      <div style="position:relative;width:${size}px;height:${size}px;display:flex;align-items:center;justify-content:center;">
        ${ringHtml}
        <span style="
          position:relative;
          display:block;
          width:${size}px;
          height:${size}px;
          border-radius:9999px;
          background:${hex};
          border:2.5px solid #ffffff;
          box-shadow:0 3px 10px rgba(28,25,23,0.32);
        "></span>
      </div>
    `,
    iconSize: [size, size],
    iconAnchor: [size / 2, size / 2],
    popupAnchor: [0, -size / 2 - 4],
  });
}

export default function TaiwanPulseMap({
  items,
  selectedRegion,
  selectedCities,
  selectedItem,
  onSelectItem,
  onOpenDetail,
}: TaiwanPulseMapProps) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<L.Map | null>(null);
  const markersLayerRef = useRef<L.LayerGroup | null>(null);
  const markerByKeyRef = useRef<Map<string, L.Marker>>(new Map());
  const onSelectRef = useRef(onSelectItem);
  const onOpenDetailRef = useRef(onOpenDetail);

  onSelectRef.current = onSelectItem;
  onOpenDetailRef.current = onOpenDetail;

  const mappableItems = useMemo(
    () =>
      items.filter(
        (item) =>
          typeof item.latitude === "number" &&
          typeof item.longitude === "number" &&
          Number.isFinite(item.latitude) &&
          Number.isFinite(item.longitude) &&
          item.latitude >= -90 &&
          item.latitude <= 90 &&
          item.longitude >= -180 &&
          item.longitude <= 180
      ),
    [items]
  );

  const safeMoveTo = (
    map: L.Map,
    center: [number, number],
    zoom: number,
    duration = 0.75
  ) => {
    const [lat, lng] = center;
    if (!Number.isFinite(lat) || !Number.isFinite(lng) || !Number.isFinite(zoom)) {
      return;
    }
    const size = map.getSize();
    // 容器隱藏（例如手機版在列表分頁時 display:none -> 0x0）不可呼叫 flyTo，否則 Leaflet 動畫計算會產生 NaN
    if (!size || size.x <= 0 || size.y <= 0) {
      map.setView([lat, lng], zoom, { animate: false });
      return;
    }
    try {
      map.flyTo([lat, lng], zoom, { duration });
    } catch {
      map.setView([lat, lng], zoom, { animate: false });
    }
  };

  const selectedRegionRef = useRef(selectedRegion);
  selectedRegionRef.current = selectedRegion;

  // 初始化 Leaflet 地圖實例（OpenStreetMap 圖磚）
  useEffect(() => {
    if (!containerRef.current || mapRef.current) return;

    const el = containerRef.current;
    const map = L.map(el, {
      center: DEFAULT_MAP_VIEW.center,
      zoom: DEFAULT_MAP_VIEW.zoom,
      zoomControl: false,
      scrollWheelZoom: true,
    });

    L.control.zoom({ position: "bottomright" }).addTo(map);

    L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
      attribution:
        '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
      maxZoom: 18,
    }).addTo(map);

    const layerGroup = L.layerGroup().addTo(map);
    mapRef.current = map;
    markersLayerRef.current = layerGroup;

    // 確保在 RWD 切換尺寸後正確重繪，避免隱藏容器（0x0）轉可見時圖磚偏移或 NaN
    let wasHidden = el.clientWidth === 0 || el.clientHeight === 0;
    const resizeObserver = new ResizeObserver((entries) => {
      const rect = entries[0]?.contentRect;
      if (rect && rect.width > 0 && rect.height > 0) {
        map.invalidateSize({ animate: false });
        if (wasHidden) {
          wasHidden = false;
          const view = getMapViewForRegion(selectedRegionRef.current);
          map.setView(view.center, view.zoom, { animate: false });
        }
      } else {
        wasHidden = true;
      }
    });
    resizeObserver.observe(el);

    return () => {
      resizeObserver.disconnect();
      map.remove();
      mapRef.current = null;
      markersLayerRef.current = null;
      markerByKeyRef.current.clear();
    };
  }, []);

  // 切換區域或單選縣市時，自動平滑縮放至對應區域視野
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;

    if (selectedCities.length === 1) {
      const targetCityName = selectedCities[0];
      for (const region of TAIWAN_REGIONS) {
        const found = region.cities.find((c) => c.name === targetCityName);
        if (found) {
          safeMoveTo(map, found.center, 11, 0.75);
          return;
        }
      }
    }

    const view = getMapViewForRegion(selectedRegion);
    safeMoveTo(map, view.center, view.zoom, 0.75);
  }, [selectedRegion, selectedCities]);

  // 渲染標記並綁定 Popup
  useEffect(() => {
    const layer = markersLayerRef.current;
    if (!layer) return;

    layer.clearLayers();
    markerByKeyRef.current.clear();

    for (const item of mappableItems) {
      const key = `${item.category}-${item.id}`;
      const isSelected =
        selectedItem?.category === item.category && selectedItem?.id === item.id;
      const theme = CATEGORY_THEMES[item.category];
      const dateStr = formatDateRange(item.start_date, item.end_date);

      const marker = L.marker([item.latitude!, item.longitude!], {
        icon: createPinIcon(theme.hex, isSelected),
        zIndexOffset: isSelected ? 800 : 0,
      });

      const popupEl = document.createElement("div");
      popupEl.className = "p-3.5 text-ink-900";
      popupEl.innerHTML = `
        <div style="display:flex;align-items:center;gap:6px;margin-bottom:6px;">
          <span style="display:inline-block;width:8px;height:8px;border-radius:9999px;background:${theme.hex};"></span>
          <span style="font-size:11px;font-weight:700;color:${theme.hex};">${escapeHtml(theme.shortLabel)}</span>
          <span style="font-size:11px;color:#78716C;">${escapeHtml(item.city)}${item.district ? "・" + escapeHtml(item.district) : ""}</span>
        </div>
        <div style="font-size:14px;font-weight:700;line-height:1.35;margin-bottom:4px;color:#1C1917;">
          ${escapeHtml(item.name)}
        </div>
        ${
          dateStr
            ? `<div style="font-size:11px;color:#EA580C;font-weight:600;margin-bottom:4px;">📅 ${escapeHtml(dateStr)}</div>`
            : ""
        }
        ${
          item.summary
            ? `<p style="font-size:12px;line-height:1.45;color:#57534E;margin:0 0 10px 0;">${escapeHtml(item.summary)}</p>`
            : ""
        }
        <button type="button" data-open-detail="1" style="
          width:100%;
          border:none;
          border-radius:10px;
          background:#0F766E;
          color:#ffffff;
          font-size:12px;
          font-weight:600;
          padding:7px 10px;
          cursor:pointer;
        ">查看完整情報</button>
      `;

      const btn = popupEl.querySelector("[data-open-detail='1']");
      if (btn) {
        btn.addEventListener("click", () => {
          onOpenDetailRef.current(item);
        });
      }

      marker.bindPopup(popupEl, { maxWidth: 280 });
      marker.on("click", () => {
        onSelectRef.current(item);
      });

      marker.addTo(layer);
      markerByKeyRef.current.set(key, marker);
    }
  }, [mappableItems, selectedItem]);

  // 當從左側列表點擊「地圖定位」或卡片時，平滑飛移並開啟 Popup
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !selectedItem) return;
    if (
      typeof selectedItem.latitude !== "number" ||
      typeof selectedItem.longitude !== "number"
    ) {
      return;
    }

    const key = `${selectedItem.category}-${selectedItem.id}`;
    const targetZoom = Math.max(map.getZoom() || DEFAULT_MAP_VIEW.zoom, 13);
    safeMoveTo(map, [selectedItem.latitude, selectedItem.longitude], targetZoom, 0.6);

    const marker = markerByKeyRef.current.get(key);
    if (marker) {
      marker.openPopup();
    }
  }, [selectedItem]);

  const handleResetView = () => {
    const map = mapRef.current;
    if (!map) return;
    const view = getMapViewForRegion(selectedRegion);
    safeMoveTo(map, view.center, view.zoom, 0.65);
  };

  return (
    <div className="relative h-full w-full overflow-hidden rounded-2xl border border-paper-300 bg-paper-200 shadow-card">
      <div ref={containerRef} className="h-full w-full" />

      {/* 左上角即時點位統計與圖例 */}
      <div className="pointer-events-none absolute left-3 top-3 z-[400] flex flex-col gap-2">
        <div className="pointer-events-auto inline-flex items-center gap-2 rounded-full bg-white/95 px-3 py-1.5 text-xs font-semibold text-ink-900 shadow-md ring-1 ring-paper-300/90 backdrop-blur-sm">
          <MapPin className="h-3.5 w-3.5 text-formosa-700" />
          <span className="tabular-nums">
            地圖顯示 <strong>{mappableItems.length}</strong> 個座標點位
          </span>
        </div>

        <div className="pointer-events-auto hidden flex-wrap items-center gap-2 rounded-xl bg-white/90 px-2.5 py-1.5 text-[11px] font-medium text-ink-700 shadow-sm ring-1 ring-paper-300/80 backdrop-blur-sm sm:inline-flex">
          {Object.values(CATEGORY_THEMES).map((theme) => (
            <span key={theme.id} className="inline-flex items-center gap-1">
              <span
                className="h-2 w-2 rounded-full"
                style={{ backgroundColor: theme.hex }}
              />
              {theme.shortLabel}
            </span>
          ))}
        </div>
      </div>

      {/* 右上角回區域視野按鈕 */}
      <button
        type="button"
        onClick={handleResetView}
        className="absolute right-3 top-3 z-[400] inline-flex items-center gap-1.5 rounded-full bg-white/95 px-3 py-1.5 text-xs font-semibold text-ink-700 shadow-md ring-1 ring-paper-300 transition-colors hover:bg-formosa-50 hover:text-formosa-800"
        title="重設為目前區域視野"
      >
        <LocateFixed className="h-3.5 w-3.5 text-formosa-700" />
        {selectedRegion === "全部" ? "全台視野" : `${selectedRegion}視野`}
      </button>
    </div>
  );
}
