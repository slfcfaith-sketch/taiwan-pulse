"use client";

import React, { useEffect, useMemo, useRef, useState } from "react";
import L from "leaflet";
import { Layers, LocateFixed, MapPin } from "lucide-react";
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

// 台灣全境嚴格鎖定邊界（涵蓋台灣本島、澎湖、金門、馬祖、蘭嶼、綠島、小琉球）
const TAIWAN_BOUNDS = L.latLngBounds(
  L.latLng(21.65, 118.05),
  L.latLng(26.48, 122.25)
);
const TAIWAN_MIN_ZOOM = 7;
const TAIWAN_MAX_ZOOM = 18;

type BasemapId = "nlsc" | "osm";

const BASEMAPS: Record<
  BasemapId,
  { label: string; url: string; attribution: string }
> = {
  nlsc: {
    label: "台灣電子地圖",
    url: "https://wmts.nlsc.gov.tw/wmts/EMAP/default/GoogleMapsCompatible/{z}/{y}/{x}",
    attribution: "&copy; 內政部國土測繪中心 NLSC",
  },
  osm: {
    label: "OSM 街道圖",
    url: "https://tile.openstreetmap.org/{z}/{x}/{y}.png",
    attribution:
      '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>',
  },
};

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
          box-shadow:0 4px 12px rgba(24,24,27,0.35);
        "></span>
      </div>
    `,
    iconSize: [size, size],
    iconAnchor: [size / 2, size / 2],
    popupAnchor: [0, -size / 2 - 4],
  });
}

function createClusterIcon(count: number): L.DivIcon {
  const size = count >= 100 ? 40 : count >= 30 ? 34 : 28;
  const bg = count >= 100 ? "#18181B" : count >= 30 ? "#3F6212" : "#B45309";
  return L.divIcon({
    className: "taiwan-pulse-cluster",
    html: `
      <div style="
        width:${size}px;
        height:${size}px;
        border-radius:9999px;
        background:${bg};
        color:#ffffff;
        border:2.5px solid #ffffff;
        box-shadow:0 4px 12px rgba(24,24,27,0.28);
        display:flex;
        align-items:center;
        justify-content:center;
        font-size:${count >= 100 ? 12 : 11}px;
        font-weight:700;
        font-variant-numeric:tabular-nums;
      ">${count}</div>
    `,
    iconSize: [size, size],
    iconAnchor: [size / 2, size / 2],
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
  const tileLayerRef = useRef<L.TileLayer | null>(null);
  const canvasRendererRef = useRef<L.Canvas | null>(null);
  const markersLayerRef = useRef<L.LayerGroup | null>(null);
  const highlightLayerRef = useRef<L.LayerGroup | null>(null);

  const [basemap, setBasemap] = useState<BasemapId>("nlsc");
  const [currentZoom, setCurrentZoom] = useState<number>(DEFAULT_MAP_VIEW.zoom);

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
    duration = 0.65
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

  // 初始化純台灣範圍鎖定 Leaflet 地圖（預設內政部國土測繪中心 NLSC 台灣通用電子地圖）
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

    const cfg = BASEMAPS.nlsc;
    const tileLayer = L.tileLayer(cfg.url, {
      attribution: cfg.attribution,
      minZoom: TAIWAN_MIN_ZOOM,
      maxZoom: TAIWAN_MAX_ZOOM,
      noWrap: true,
      bounds: TAIWAN_BOUNDS,
    }).addTo(map);

    const markersLayer = L.layerGroup().addTo(map);
    const highlightLayer = L.layerGroup().addTo(map);

    map.on("zoomend", () => {
      setCurrentZoom(map.getZoom());
    });

    mapRef.current = map;
    tileLayerRef.current = tileLayer;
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
      tileLayerRef.current = null;
      canvasRendererRef.current = null;
      markersLayerRef.current = null;
      highlightLayerRef.current = null;
    };
  }, []);

  // 切換底圖（NLSC 台灣電子地圖 / OSM 街道圖）
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;

    if (tileLayerRef.current) {
      map.removeLayer(tileLayerRef.current);
    }
    const cfg = BASEMAPS[basemap];
    tileLayerRef.current = L.tileLayer(cfg.url, {
      attribution: cfg.attribution,
      minZoom: TAIWAN_MIN_ZOOM,
      maxZoom: TAIWAN_MAX_ZOOM,
      noWrap: true,
      bounds: TAIWAN_BOUNDS,
    }).addTo(map);
  }, [basemap]);

  // 切換區域或單選縣市時，在台灣境內自動縮放至對應區域視野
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

  // 依縮放層級自動切換「清爽數字聚合」或「精準彩色單點」，絕不讓點位蓋滿整個台灣島
  useEffect(() => {
    const map = mapRef.current;
    const layer = markersLayerRef.current;
    const renderer = canvasRendererRef.current;
    if (!map || !layer || !renderer) return;

    layer.clearLayers();

    const shouldCluster = currentZoom <= 9 && mappableItems.length > 80;

    if (shouldCluster) {
      const gridDeg = currentZoom <= 7 ? 0.36 : currentZoom === 8 ? 0.22 : 0.12;
      const buckets = new Map<
        string,
        { latSum: number; lngSum: number; items: PulseItem[] }
      >();

      for (const item of mappableItems) {
        const lat = item.latitude!;
        const lng = item.longitude!;
        const key = `${Math.floor(lat / gridDeg)}_${Math.floor(lng / gridDeg)}`;
        const bucket = buckets.get(key);
        if (bucket) {
          bucket.latSum += lat;
          bucket.lngSum += lng;
          bucket.items.push(item);
        } else {
          buckets.set(key, { latSum: lat, lngSum: lng, items: [item] });
        }
      }

      for (const bucket of buckets.values()) {
        const count = bucket.items.length;
        const avgLat = bucket.latSum / count;
        const avgLng = bucket.lngSum / count;

        if (count === 1) {
          const single = bucket.items[0];
          const theme = CATEGORY_THEMES[single.category];
          const dot = L.circleMarker([avgLat, avgLng], {
            renderer,
            radius: 6.5,
            fillColor: theme.hex,
            fillOpacity: 0.92,
            color: "#ffffff",
            weight: 1.8,
          });
          dot.bindPopup(
            () => buildPopupElement(single, (it) => onOpenDetailRef.current(it)),
            { maxWidth: 280 }
          );
          dot.on("click", () => onSelectRef.current(single));
          dot.addTo(layer);
        } else {
          const clusterMarker = L.marker([avgLat, avgLng], {
            icon: createClusterIcon(count),
          });
          clusterMarker.on("click", () => {
            safeMoveTo(map, [avgLat, avgLng], Math.min(currentZoom + 2, 12), 0.55);
          });
          clusterMarker.addTo(layer);
        }
      }
      return;
    }

    // 放大至 zoom >= 10 或點位 <= 80 時，完整展開每顆精準分類彩色座標
    for (const item of mappableItems) {
      const theme = CATEGORY_THEMES[item.category];
      const circle = L.circleMarker([item.latitude!, item.longitude!], {
        renderer,
        radius: 6.5,
        fillColor: theme.hex,
        fillOpacity: 0.92,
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
  }, [mappableItems, currentZoom]);

  // 選中點位時於高亮層疊加雷達脈衝標記並開啟 Popup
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
    <div className="relative h-full w-full overflow-hidden rounded-2xl border border-zinc-200 bg-[#d7e8f4]">
      <div ref={containerRef} className="h-full w-full" />

      {/* 左上角純台灣點位統計與分類圖例 */}
      <div className="pointer-events-none absolute left-3 top-3 z-[400] flex flex-col gap-1.5">
        <div className="pointer-events-auto inline-flex items-center gap-2 rounded-full border border-zinc-200/90 bg-white/95 px-3 py-1.5 text-xs font-semibold text-zinc-800 shadow-sm backdrop-blur-sm">
          <MapPin className="h-3.5 w-3.5 text-zinc-900" />
          <span className="tabular-nums">
            台灣境內 <strong>{mappableItems.length}</strong> 處
            {currentZoom <= 9 && mappableItems.length > 80
              ? "・點擊數字放大展開"
              : ""}
          </span>
        </div>

        <div className="pointer-events-auto hidden flex-wrap items-center gap-2.5 rounded-full border border-zinc-200/80 bg-white/92 px-3 py-1 text-[11px] font-medium text-zinc-600 shadow-sm backdrop-blur-sm sm:inline-flex">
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

      {/* 右上角：底圖切換 + 回台灣視野 */}
      <div className="absolute right-3 top-3 z-[400] flex items-center gap-1.5">
        <button
          type="button"
          onClick={() => setBasemap((prev) => (prev === "nlsc" ? "osm" : "nlsc"))}
          className="inline-flex items-center gap-1 rounded-full border border-zinc-200 bg-white/95 px-2.5 py-1.5 text-[11px] font-semibold text-zinc-700 shadow-sm transition-colors hover:bg-zinc-900 hover:text-white"
          title="切換地圖樣式"
        >
          <Layers className="h-3 w-3" />
          {basemap === "nlsc" ? "台灣電子圖" : "OSM"}
        </button>

        <button
          type="button"
          onClick={handleResetView}
          className="inline-flex items-center gap-1 rounded-full border border-zinc-200 bg-white/95 px-3 py-1.5 text-xs font-semibold text-zinc-800 shadow-sm transition-colors hover:bg-zinc-900 hover:text-white"
          title="重設為台灣視野"
        >
          <LocateFixed className="h-3.5 w-3.5" />
          {selectedRegion === "全部" ? "全台" : selectedRegion}
        </button>
      </div>
    </div>
  );
}
