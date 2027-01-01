import { normalizeTaiChar, type CategoryId } from "@/constants/regions";

export const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL || "http://localhost:8000";

const IS_STATIC_MODE = process.env.NEXT_PUBLIC_STATIC_MODE === "true";
const BASE_PATH = process.env.NEXT_PUBLIC_BASE_PATH || "";

export type TimeRangeFilter = "all" | "this_weekend" | "this_month" | "upcoming";

export interface PulseItem {
  id: number;
  category: CategoryId;
  name: string;
  region: string;
  city: string;
  district?: string | null;
  location_name?: string | null;
  address?: string | null;
  latitude?: number | null;
  longitude?: number | null;
  summary?: string | null;
  tags: string[];
  image_url?: string | null;
  source_name: string;
  source_url?: string | null;
  is_active: boolean;
  start_date?: string | null;
  end_date?: string | null;
  time_info?: string | null;
  is_weekend_holiday: boolean;
  details: {
    organizer?: string | null;
    requires_registration?: boolean;
    ticket_info?: string | null;
    target_audience?: string | null;
    opening_hours?: string | null;
    seasonal_highlights?: string | null;
    notes?: string | null;
    family_facility_tags?: string[];
    price_range?: string | null;
    min_price?: number | null;
    max_price?: number | null;
    booking_url?: string | null;
    cuisine_type?: string | null;
    signature_dishes?: string[];
    operating_status?: string | null;
    legal_status?: string | null;
    in_indigenous_area?: boolean;
    established_info?: string | null;
    map_url?: string | null;
    phone?: string | null;
  };
  updated_at?: string | null;
}

export interface ItemsListResponse {
  total: number;
  items: PulseItem[];
  category_counts: Record<CategoryId, number>;
  available_tags: string[];
}

export interface WeekendWindowInfo {
  label: string;
  start_date: string;
  end_date: string;
  holiday_names: string[];
}

export interface WeekendPicksResponse {
  window: WeekendWindowInfo;
  total: number;
  items: PulseItem[];
}

export interface HealthResponse {
  status: string;
  counts: Record<CategoryId, number>;
  total_active_items: number;
  last_crawl_at?: string | null;
}

export interface CrawlerLogItem {
  id: number;
  source_name: string;
  status: "success" | "failed" | "skipped";
  items_fetched: number;
  items_inserted: number;
  items_updated: number;
  error_message?: string | null;
  executed_at: string;
}

export interface FetchItemsParams {
  category?: CategoryId | "all";
  region?: string | null;
  cities?: string[];
  timeRange?: TimeRangeFilter;
  tags?: string[];
  q?: string;
  limit?: number;
}

interface StaticSnapshot {
  generated_at: string;
  health: HealthResponse;
  weekend_picks: WeekendPicksResponse;
  items: PulseItem[];
  category_counts: Record<CategoryId, number>;
  available_tags: string[];
  crawler_logs: CrawlerLogItem[];
}

let cachedSnapshotPromise: Promise<StaticSnapshot> | null = null;

async function loadStaticSnapshot(): Promise<StaticSnapshot> {
  if (!cachedSnapshotPromise) {
    const snapshotUrl = `${BASE_PATH}/data/pulse-snapshot.json`;
    cachedSnapshotPromise = fetch(snapshotUrl, { cache: "no-store" }).then(
      (res) => {
        if (!res.ok) {
          throw new Error(`無法載入靜態快照 (${res.status})`);
        }
        return res.json() as Promise<StaticSnapshot>;
      }
    );
  }
  return cachedSnapshotPromise;
}

function filterSnapshotItems(
  snapshot: StaticSnapshot,
  query: FetchItemsParams
): ItemsListResponse {
  const region =
    query.region && query.region !== "全部" ? query.region.trim() : null;
  const cities = (query.cities || []).map((c) => normalizeTaiChar(c));
  const selectedTags = (query.tags || []).map((t) =>
    t.startsWith("#") ? t : `#${t}`
  );
  const needle = query.q ? normalizeTaiChar(query.q).toLowerCase() : "";
  const timeRange = query.timeRange || "all";
  const win = snapshot.weekend_picks.window;
  const todayIso = new Date().toISOString().slice(0, 10);

  const counts: Record<CategoryId, number> = {
    markets: 0,
    events: 0,
    attractions: 0,
    family_hotels: 0,
    restaurants: 0,
    campgrounds: 0,
  };
  const tagFreq = new Map<string, number>();

  const matchedAllCategories: PulseItem[] = [];

  for (const item of snapshot.items) {
    if (region && item.region !== region) continue;
    if (cities.length > 0 && !cities.includes(item.city)) continue;

    if (timeRange !== "all") {
      if (item.category !== "markets" && item.category !== "events") {
        if (timeRange === "this_weekend") continue;
      } else {
        const start = item.start_date || item.end_date;
        const end = item.end_date || item.start_date;
        if (timeRange === "this_weekend") {
          if (!start || !end) continue;
          if (!(start <= win.end_date && end >= win.start_date)) continue;
        } else if (timeRange === "this_month" && start && end) {
          const monthPrefix = win.start_date.slice(0, 7);
          const monthEnd = `${monthPrefix}-31`;
          if (!(start <= monthEnd && end >= win.start_date)) continue;
        } else if (timeRange === "upcoming" && end) {
          if (end < todayIso) continue;
        }
      }
    }

    if (needle) {
      const hay = normalizeTaiChar(
        [
          item.name,
          item.region,
          item.city,
          item.district || "",
          item.location_name || "",
          item.address || "",
          item.summary || "",
          item.tags.join(" "),
          item.details.organizer || "",
          item.details.cuisine_type || "",
          (item.details.family_facility_tags || []).join(" "),
        ].join(" ")
      ).toLowerCase();
      if (!hay.includes(needle)) continue;
    }

    const itemTags = new Set([
      ...item.tags,
      ...(item.details.family_facility_tags || []),
    ]);
    for (const t of itemTags) {
      tagFreq.set(t, (tagFreq.get(t) || 0) + 1);
    }

    if (selectedTags.length > 0) {
      const hasAny = selectedTags.some((t) => itemTags.has(t));
      if (!hasAny) continue;
    }

    counts[item.category] = (counts[item.category] || 0) + 1;
    matchedAllCategories.push(item);
  }

  const finalItems =
    query.category && query.category !== "all"
      ? matchedAllCategories.filter((i) => i.category === query.category)
      : matchedAllCategories;

  const availableTags = Array.from(tagFreq.entries())
    .sort((a, b) => b[1] - a[1])
    .slice(0, 16)
    .map(([tag]) => tag);

  return {
    total: finalItems.length,
    items: finalItems.slice(0, query.limit ?? 200),
    category_counts: counts,
    available_tags: availableTags,
  };
}

export async function fetchHealth(): Promise<HealthResponse> {
  if (!IS_STATIC_MODE) {
    try {
      const res = await fetch(`${API_BASE_URL}/api/health`, {
        cache: "no-store",
      });
      if (res.ok) return res.json();
    } catch {
      // Fallback to bundled static snapshot
    }
  }
  const snap = await loadStaticSnapshot();
  return snap.health;
}

export async function fetchWeekendPicks(
  region?: string | null
): Promise<WeekendPicksResponse> {
  if (!IS_STATIC_MODE) {
    try {
      const params = new URLSearchParams({ limit: "10" });
      if (region && region !== "全部") params.set("region", region);
      const res = await fetch(
        `${API_BASE_URL}/api/weekend-picks?${params.toString()}`,
        { cache: "no-store" }
      );
      if (res.ok) return res.json();
    } catch {
      // Fallback to bundled static snapshot
    }
  }
  const snap = await loadStaticSnapshot();
  if (region && region !== "全部") {
    const filtered = snap.weekend_picks.items.filter(
      (i) => i.region === region
    );
    return { ...snap.weekend_picks, total: filtered.length, items: filtered };
  }
  return snap.weekend_picks;
}

export async function fetchItems(
  query: FetchItemsParams
): Promise<ItemsListResponse> {
  if (!IS_STATIC_MODE) {
    try {
      const params = new URLSearchParams();
      params.set("category", query.category || "all");
      if (query.region && query.region !== "全部") {
        params.set("region", query.region);
      }
      if (query.cities && query.cities.length > 0) {
        params.set("cities", query.cities.join(","));
      }
      if (query.timeRange && query.timeRange !== "all") {
        params.set("time_range", query.timeRange);
      }
      if (query.tags && query.tags.length > 0) {
        params.set("tags", query.tags.join(","));
      }
      if (query.q && query.q.trim()) {
        params.set("q", query.q.trim());
      }
      params.set("limit", String(query.limit ?? 150));

      const res = await fetch(`${API_BASE_URL}/api/items?${params.toString()}`, {
        cache: "no-store",
      });
      if (res.ok) return res.json();
    } catch {
      // Fallback to bundled static snapshot
    }
  }
  const snap = await loadStaticSnapshot();
  return filterSnapshotItems(snap, query);
}

export async function fetchCrawlerLogs(): Promise<CrawlerLogItem[]> {
  if (!IS_STATIC_MODE) {
    try {
      const res = await fetch(`${API_BASE_URL}/api/crawler-logs?limit=16`, {
        cache: "no-store",
      });
      if (res.ok) return res.json();
    } catch {
      // Fallback to bundled static snapshot
    }
  }
  const snap = await loadStaticSnapshot();
  return snap.crawler_logs;
}
