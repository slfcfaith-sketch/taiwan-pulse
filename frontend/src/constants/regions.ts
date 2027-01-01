import rawRegionsData from "../../../shared/taiwan_regions.json";

export type RegionId = "north" | "central" | "south" | "east" | "islands";

export type RegionName = "北部" | "中部" | "南部" | "東部" | "離島";

export type CategoryId =
  | "markets"
  | "events"
  | "attractions"
  | "family_hotels"
  | "restaurants"
  | "campgrounds";

export interface MapView {
  center: [number, number];
  zoom: number;
}

export interface CityInfo {
  name: string;
  tdxCode: string;
  aliases: string[];
  center: [number, number];
}

export interface RegionInfo {
  id: RegionId;
  name: RegionName;
  mapView: MapView;
  cities: CityInfo[];
}

export interface CategoryInfo {
  id: CategoryId;
  name: string;
  shortName: string;
}

export const DEFAULT_MAP_VIEW: MapView = {
  center: [
    rawRegionsData.defaultMapView.center[0],
    rawRegionsData.defaultMapView.center[1],
  ],
  zoom: rawRegionsData.defaultMapView.zoom,
};

export const TAIWAN_REGIONS: RegionInfo[] = rawRegionsData.regions as RegionInfo[];

export const CATEGORIES: CategoryInfo[] =
  rawRegionsData.categories as CategoryInfo[];

export const ALL_REGION_NAMES: RegionName[] = TAIWAN_REGIONS.map((r) => r.name);

export const REGION_TO_CITIES: Record<RegionName, string[]> =
  TAIWAN_REGIONS.reduce(
    (acc, region) => {
      acc[region.name] = region.cities.map((c) => c.name);
      return acc;
    },
    {} as Record<RegionName, string[]>
  );

export const CITY_TO_REGION: Record<string, RegionName> = TAIWAN_REGIONS.reduce(
  (acc, region) => {
    for (const city of region.cities) {
      acc[city.name] = region.name;
    }
    return acc;
  },
  {} as Record<string, RegionName>
);

export const ALL_CITIES: string[] = TAIWAN_REGIONS.flatMap((r) =>
  r.cities.map((c) => c.name)
);

/** 依所選區域取得對應 Leaflet 地圖視野；未選區域（全部）時回到全台灣視野。 */
export function getMapViewForRegion(region: RegionName | "全部" | null): MapView {
  if (!region || region === "全部") {
    return DEFAULT_MAP_VIEW;
  }
  const found = TAIWAN_REGIONS.find((r) => r.name === region);
  return found ? found.mapView : DEFAULT_MAP_VIEW;
}

/** 前端顯示前將「臺」字統一轉換為「台」。 */
export function normalizeTaiChar(value: string): string {
  return value.replaceAll("臺", "台").trim();
}
