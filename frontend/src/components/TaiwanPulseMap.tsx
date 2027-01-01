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

// 台灣全境嚴格鎖定邊界（涵蓋台灣本島、澎湖、金門、馬祖、蘭嶼、綠島、小琉球，無法縮出世界地圖）
const TAIWAN_BOUNDS = L.latLngBounds(
  L.latLng(21.65, 118.05),
  L.latLng(26.48, 122.25)
);
const TAIWAN_MIN_ZOOM = 7;
const TAIWAN_MAX_ZOOM = 18;

// 反向遮罩多邊形：將台灣本島與澎湖、金門、馬祖完整挖空露出，柔和覆蓋周邊他國陸地，使地圖純粹聚焦台灣
const WORLD_OUTER_RING: L.LatLngExpression[] = [
  [-85, -180],
  [85, -180],
  [85, 180],
  [-85, 180],
];

const TAIWAN_MAIN_ISLAND_HOLE: L.LatLngExpression[] = [
  [25.42, 121.35],
  [25.42, 122.15],
  [24.45, 122.12],
  [22.90, 121.75],
  [21.82, 121.72],
  [21.78, 120.60],
  [22.25, 120.12],
  [23.20, 119.92],
  [24.30, 120.38],
  [25.18, 120.92],
];

const PENGHU_HOLE: L.LatLngExpression[] = [
  [23.85, 119.25],
  [23.85, 119.75],
  [23.15, 119.75],
  [23.15, 119.25],
];

const KINMEN_HOLE: L.LatLngExpression[] = [
  [24.55, 118.18],
  [24.55, 118.53],
  [24.35, 118.53],
  [24.35, 118.18],
];

const MATSU_HOLE: L.LatLngExpression[] = [
  [26.42, 119.86],
  [26.42, 120.55],
  [25.92, 120.55],
  [25.92, 119.86],
];

function escapeHtml(text: string): string {
  return text
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}

function createSelectedPinIcon(hex: string): L.DivIcon {
  const size = 22;
  return L.divIcon({
    className: "taiwan-pulse-pin-selected",
    html: `
      <div style="position:relative;width:${size}px;height:${size}px;display:flex;align-items:center;justify-content:center;">
        <span class="radar-ping" style="position:absolute;inset:-6px;border-radius:9999px;background:${hex};opacity:0.45;"></span>
        <span style="
          position:relative;
          display:block;
          width:${size}px;
          height:${size}px;
          border-radius:9999px;
          background:${hex};
          border:3px solid #ffffff;
          box-shadow:0 4px 12px rgba(24,24,27,0.34);
        "></span>
      </div>
    `,
    iconSize: [size, size],
    iconAnchor: [size / 2, size / 2],
    popupAnchor: [0, -size / 2 - 4],
  });
}

function buildPopupElement(
  item: PulseItem,
  onOpenDetail: (item: PulseItem) => void
): HTMLDivElement {
  const theme = CATEGORY_THEMES[item.category];
  const dateStr = formatDateRange(item.start_date, item.end_date);
  const popupEl = document.createElement("div");
  popupEl.className = "p-4 text-zinc-900";
  popupEl.innerHTML = `
    <div style="display:flex;align-items:center;gap:6px;margin-bottom:6px;">
      <span style="display:inline-block;width:7px;height:7px;border-radius:9999px;background:${theme.hex};"></span>
      <span style="font-size:11px;font-weight:700;letter-spacing:0.03em;color:${theme.hex};">${escapeHtml(theme.shortLabel)}</span>
      <span style="font-size:11px;color:#71717A;">${escapeHtml(item.city)}${item.district ? "・" + escapeHtml(item.district) : ""}</span>
    </div>
    <div style="font-size:14px;font-weight:700;line-height:1.4;margin-bottom:4px;color:#18181B;">
      ${escapeHtml(item.name)}
    </div>
    ${
      dateStr
        ? `<div style="font-size:11px;color:#B45309;font-weight:600;margin-bottom:5px;">${escapeHtml(dateStr)}</div>`
        : ""
    }
    ${
      item.summary
        ? `<p style="font-size:12px;line-height:1.5;color:#52525B;margin:0 0 11px 0;">${escapeHtml(item.summary)}</p>`
        : ""
    }
    <button type="button" data-open-detail="1" style="
      width:100%;
      border:none;
      border-radius:9999px;
      background:#18181B;
      color:#ffffff;
      font-size:12px;
      font-weight:600;
      padding:7px 12px;
      cursor:pointer;
    ">閱讀完整介紹</button>
  `;

  const btn = popupEl.querySelector("[data-open-detail='1']");
  if (btn) {
    btn.addEventListener("click", () => onOpenDetail(item));
  }
  return popupEl;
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
  const canvasRendererRef = useRef<L.Canvas | null>(null);
  const markersLayerRef = useRef<L.LayerGroup | null>(null);
  const highlightLayerRef = useRef<L.LayerGroup | null>(null);
  const onSelectRef = useRef(onSelectItem);
  const onOpenDetailRef = useRef(onOpenDetail);
  const selectedRegionRef = useRef(selectedRegion);

  onSelectRef.current = onSelectItem;
  onOpenDetailRef.current = onOpenDetail;
  selectedRegionRef.current = selectedRegion;

  const mappableItems = useMemo(
    () =>
      items.filter(
        (item) =>
          typeof item.latitude === "number" &&
          typeof item.longitude === "number" &&
          Number.isFinite(item.latitude) &&
          Number.isFinite(item.longitude) &&
          item.latitude >= 21.5 &&
          item.latitude <= 26.6 &&
          item.longitude >= 117.9 &&
          item.longitude <= 122.4
      ),
    [items]
  );

  const safeMoveTo = (
    map: L.Map,
    center: [number, number],
    zoom: number,
    duration = 0.7
  ) => {
    const [lat, lng] = center;
    if (!Number.isFinite(lat) || !Number.isFinite(lng) || !Number.isFinite(zoom)) {
      return;
    }
    const clampedZoom = Math.max(TAIWAN_MIN_ZOOM, Math.min(TAIWAN_MAX_ZOOM, zoom));
    const size = map.getSize();
    if (!size || size.x <= 0 || size.y <= 0) {
      map.setView([lat, lng], clampedZoom, { animate: false });
      return;
    }
    try {
      map.flyTo([lat, lng], clampedZoom, { duration });
    } catch {
      map.setView([lat, lng], clampedZoom, { animate: false });
    }
  };

  // 初始化純台灣鎖定範圍 Leaflet 地圖（CartoDB Positron 日系極簡底圖 + 周邊他國柔化遮罩）
  useEffect(() => {
    if (!containerRef.current || mapRef.current) return;

    const el = containerRef.current;
    const canvasRenderer = L.canvas({ padding: 0.5 });
    const map = L.map(el, {
      center: DEFAULT_MAP_VIEW.center,
      zoom: DEFAULT_MAP_VIEW.zoom,
      minZoom: TAIWAN_MIN_ZOOM,
      maxZoom: TAIWAN_MAX_ZOOM,
      maxBounds: TAIWAN_BOUNDS,
      maxBoundsViscosity: 1.0,
      zoomControl: false,
      scrollWheelZoom: true,
      preferCanvas: true,
      renderer: canvasRenderer,
    });

    L.control.zoom({ position: "bottomright" }).addTo(map);

    L.tileLayer(
      "https://{s}.basemaps.cartocdn.com/light_all/{z}/{x}/{y}{r}.png",
      {
        attribution:
          '&copy; <a href="https://www.openstreetmap.org/copyright">OSM</a> &copy; <a href="https://carto.com/">CARTO</a>',
        subdomains: "abcd",
        minZoom: TAIWAN_MIN_ZOOM,
        maxZoom: TAIWAN_MAX_ZOOM,
        noWrap: true,
        bounds: TAIWAN_BOUNDS,
      }
    ).addTo(map);

    // 柔和遮蔽台灣本島與離島以外的他國陸地，使畫面純粹聚焦於台灣
    L.polygon(
      [
        WORLD_OUTER_RING,
        TAIWAN_MAIN_ISLAND_HOLE,
        PENGHU_HOLE,
        KINMEN_HOLE,
        MATSU_HOLE,
      ],
      {
        stroke: false,
        fillColor: "#e6eef2",
        fillOpacity: 0.94,
        interactive: false,
      }
    ).addTo(map);

    const markersLayer = L.layerGroup().addTo(map);
    const highlightLayer = L.layerGroup().addTo(map);

    mapRef.current = map;
    canvasRendererRef.current = canvasRenderer;
    markersLayerRef.current = markersLayer;
    highlightLayerRef.current = highlightLayer;

    let wasHidden = el.clientWidth === 0 || el.clientHeight === 0;
    const resizeObserver = new ResizeObserver((entries) => {
      const rect = entries[0]?.contentRect;
      if (rect && rect.width > 0 && rect.height > 0) {
        map.invalidateSize({ animate: false });
        if (wasHidden) {
          wasHidden = false;
          const view = getMapViewForRegion(selectedRegionRef.current);
          map.setView(view.center, Math.max(TAIWAN_MIN_ZOOM, view.zoom), {
            animate: false,
          });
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
      canvasRendererRef.current = null;
      markersLayerRef.current = null;
      highlightLayerRef.current = null;
    };
  }, []);

  // 切換區域或單選縣市時，在台灣範圍內平滑縮放至對應區域視野
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;

    if (selectedCities.length === 1) {
      const targetCityName = selectedCities[0];
      for (const region of TAIWAN_REGIONS) {
        const found = region.cities.find((c) => c.name === targetCityName);
        if (found) {
          safeMoveTo(map, found.center, 11, 0.7);
          return;
        }
      }
    }

    const view = getMapViewForRegion(selectedRegion);
    safeMoveTo(map, view.center, view.zoom, 0.7);
  }, [selectedRegion, selectedCities]);

  // Canvas CircleMarker 高效繪製全部台灣點位
  useEffect(() => {
    const layer = markersLayerRef.current;
    const renderer = canvasRendererRef.current;
    if (!layer || !renderer) return;

    layer.clearLayers();
    const radius = mappableItems.length > 600 ? 5.5 : 7;

    for (const item of mappableItems) {
      const theme = CATEGORY_THEMES[item.category];
      const circle = L.circleMarker([item.latitude!, item.longitude!], {
        renderer,
        radius,
        fillColor: theme.hex,
        fillOpacity: 0.9,
        color: "#ffffff",
        weight: 1.8,
      });

      circle.bindPopup(
        () => buildPopupElement(item, (it) => onOpenDetailRef.current(it)),
        { maxWidth: 280 }
      );
      circle.on("click", () => {
        onSelectRef.current(item);
      });
      circle.addTo(layer);
    }
  }, [mappableItems]);

  // 選中點位時高亮並開啟 Popup
  useEffect(() => {
    const map = mapRef.current;
    const highlightLayer = highlightLayerRef.current;
    if (!map || !highlightLayer) return;

    highlightLayer.clearLayers();
    if (
      !selectedItem ||
      typeof selectedItem.latitude !== "number" ||
      typeof selectedItem.longitude !== "number"
    ) {
      return;
    }

    const theme = CATEGORY_THEMES[selectedItem.category];
    const pulseMarker = L.marker(
      [selectedItem.latitude, selectedItem.longitude],
      {
        icon: createSelectedPinIcon(theme.hex),
        zIndexOffset: 900,
      }
    );
    pulseMarker.bindPopup(
      () => buildPopupElement(selectedItem, (it) => onOpenDetailRef.current(it)),
      { maxWidth: 280 }
    );
    pulseMarker.addTo(highlightLayer);

    const targetZoom = Math.max(map.getZoom() || DEFAULT_MAP_VIEW.zoom, 13);
    safeMoveTo(map, [selectedItem.latitude, selectedItem.longitude], targetZoom, 0.6);
    pulseMarker.openPopup();
  }, [selectedItem]);

  const handleResetView = () => {
    const map = mapRef.current;
    if (!map) return;
    const view = getMapViewForRegion(selectedRegion);
    safeMoveTo(map, view.center, view.zoom, 0.65);
  };

  return (
    <div className="relative h-full w-full overflow-hidden rounded-2xl border border-zinc-200 bg-[#e6eef2]">
      <div ref={containerRef} className="h-full w-full" />

      {/* 左上角純台灣極簡資訊條 */}
      <div className="pointer-events-none absolute left-3 top-3 z-[400] flex flex-col gap-1.5">
        <div className="pointer-events-auto inline-flex items-center gap-2 rounded-full border border-zinc-200/90 bg-white/95 px-3 py-1.5 text-xs font-semibold text-zinc-800 shadow-sm backdrop-blur-sm">
          <MapPin className="h-3.5 w-3.5 text-zinc-900" />
          <span className="tabular-nums">
            台灣境內 <strong>{mappableItems.length}</strong> 處座標
          </span>
        </div>

        <div className="pointer-events-auto hidden flex-wrap items-center gap-2.5 rounded-full border border-zinc-200/80 bg-white/90 px-3 py-1 text-[11px] font-medium text-zinc-600 shadow-sm backdrop-blur-sm sm:inline-flex">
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

      {/* 右上角回台灣視野按鈕 */}
      <button
        type="button"
        onClick={handleResetView}
        className="absolute right-3 top-3 z-[400] inline-flex items-center gap-1.5 rounded-full border border-zinc-200 bg-white/95 px-3 py-1.5 text-xs font-semibold text-zinc-800 shadow-sm transition-colors hover:bg-zinc-900 hover:text-white"
        title="重設為台灣區域視野"
      >
        <LocateFixed className="h-3.5 w-3.5" />
        {selectedRegion === "全部" ? "全台視野" : `${selectedRegion}視野`}
      </button>
    </div>
  );
}
