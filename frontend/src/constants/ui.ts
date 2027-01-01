import type { CategoryId } from "@/constants/regions";

export interface CategoryTheme {
  id: CategoryId;
  label: string;
  shortLabel: string;
  enLabel: string;
  description: string;
  hex: string;
  coverGradient: string;
  badgeClass: string;
  softBgClass: string;
  borderClass: string;
  dotClass: string;
}

export const CATEGORY_THEMES: Record<CategoryId, CategoryTheme> = {
  markets: {
    id: "markets",
    label: "市集即時資訊",
    shortLabel: "市集",
    enLabel: "MARKET",
    description: "週末手作・文創・小農市集",
    hex: "#C2410C",
    coverGradient: "linear-gradient(135deg, #7C2D12 0%, #C2410C 55%, #EA580C 100%)",
    badgeClass: "bg-orange-50 text-orange-800 ring-1 ring-orange-200/80",
    softBgClass: "bg-orange-50/60 hover:bg-orange-100/60",
    borderClass: "border-orange-200",
    dotClass: "bg-orange-700",
  },
  events: {
    id: "events",
    label: "臨時活動 / 快閃店",
    shortLabel: "活動快閃",
    enLabel: "EXHIBITION",
    description: "展覽・親子劇場・期間限定",
    hex: "#4338CA",
    coverGradient: "linear-gradient(135deg, #1E1B4B 0%, #3730A3 55%, #6366F1 100%)",
    badgeClass: "bg-indigo-50 text-indigo-800 ring-1 ring-indigo-200/80",
    softBgClass: "bg-indigo-50/60 hover:bg-indigo-100/60",
    borderClass: "border-indigo-200",
    dotClass: "bg-indigo-700",
  },
  attractions: {
    id: "attractions",
    label: "風景景點",
    shortLabel: "風景景點",
    enLabel: "SCENIC",
    description: "自然步道・季節花海・秘境",
    hex: "#0F766E",
    coverGradient: "linear-gradient(135deg, #134E4A 0%, #0F766E 55%, #14B8A6 100%)",
    badgeClass: "bg-teal-50 text-teal-800 ring-1 ring-teal-200/80",
    softBgClass: "bg-teal-50/60 hover:bg-teal-100/60",
    borderClass: "border-teal-200",
    dotClass: "bg-teal-700",
  },
  family_hotels: {
    id: "family_hotels",
    label: "親子飯店",
    shortLabel: "親子飯店",
    enLabel: "STAY",
    description: "遊戲室・戲水泳池・旅宿",
    hex: "#BE185D",
    coverGradient: "linear-gradient(135deg, #500724 0%, #9D174D 55%, #DB2777 100%)",
    badgeClass: "bg-pink-50 text-pink-800 ring-1 ring-pink-200/80",
    softBgClass: "bg-pink-50/60 hover:bg-pink-100/60",
    borderClass: "border-pink-200",
    dotClass: "bg-pink-700",
  },
  restaurants: {
    id: "restaurants",
    label: "餐廳及小吃美食",
    shortLabel: "在地美食",
    enLabel: "DINING",
    description: "在地老店・早點・必吃推薦",
    hex: "#B45309",
    coverGradient: "linear-gradient(135deg, #451A03 0%, #92400E 55%, #D97706 100%)",
    badgeClass: "bg-amber-50 text-amber-900 ring-1 ring-amber-200/80",
    softBgClass: "bg-amber-50/60 hover:bg-amber-100/60",
    borderClass: "border-amber-200",
    dotClass: "bg-amber-700",
  },
  campgrounds: {
    id: "campgrounds",
    label: "露營營區",
    shortLabel: "露營營區",
    enLabel: "CAMPING",
    description: "合法營地・山林星空・戶外",
    hex: "#3F6212",
    coverGradient: "linear-gradient(135deg, #1A2E05 0%, #3F6212 55%, #65A30D 100%)",
    badgeClass: "bg-lime-50 text-lime-900 ring-1 ring-lime-300/80",
    softBgClass: "bg-lime-50/60 hover:bg-lime-100/60",
    borderClass: "border-lime-200",
    dotClass: "bg-lime-800",
  },
};

export const SOURCE_LABELS: Record<string, string> = {
  iculture_opendata: "文化部 iCulture",
  market_huashan1914: "華山 1914 官網",
  market_pier2: "駁二藝術特區",
  tdx_v2_activity: "TDX V2.0 活動",
  tdx_v2_scenic_spot: "TDX V2.0 景點",
  tdx_v2_family_hotel: "TDX V2.0 旅宿",
  tdx_v2_restaurant: "TDX V2.0 餐飲",
  gov_holiday_calendar: "政府辦公日曆表",
  gov_campgrounds: "觀光署合法露營場",
  demo_seed: "精選展示資料",
};

export function formatSourceLabel(sourceName: string): string {
  return SOURCE_LABELS[sourceName] || sourceName;
}

export function formatDateRange(
  startDate?: string | null,
  endDate?: string | null
): string | null {
  if (!startDate && !endDate) return null;
  const fmt = (iso: string) => {
    const parts = iso.split("-");
    if (parts.length !== 3) return iso;
    return `${Number(parts[1])}/${Number(parts[2])}`;
  };
  if (startDate && endDate && startDate !== endDate) {
    return `${fmt(startDate)} – ${fmt(endDate)}`;
  }
  return fmt(startDate || endDate || "");
}
