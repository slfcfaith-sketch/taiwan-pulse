import type { CategoryId } from "@/constants/regions";

export interface CategoryTheme {
  id: CategoryId;
  label: string;
  shortLabel: string;
  description: string;
  hex: string;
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
    description: "週末手作・文創・小農市集",
    hex: "#EA580C",
    badgeClass: "bg-orange-50 text-orange-700 ring-1 ring-orange-200/80",
    softBgClass: "bg-orange-50/70 hover:bg-orange-100/70",
    borderClass: "border-orange-200",
    dotClass: "bg-orange-500",
  },
  events: {
    id: "events",
    label: "臨時活動 / 快閃店",
    shortLabel: "活動快閃",
    description: "展覽・親子劇場・期間限定",
    hex: "#4F46E5",
    badgeClass: "bg-indigo-50 text-indigo-700 ring-1 ring-indigo-200/80",
    softBgClass: "bg-indigo-50/70 hover:bg-indigo-100/70",
    borderClass: "border-indigo-200",
    dotClass: "bg-indigo-600",
  },
  attractions: {
    id: "attractions",
    label: "風景景點",
    shortLabel: "景點",
    description: "自然步道・季節花海・秘境",
    hex: "#059669",
    badgeClass: "bg-emerald-50 text-emerald-700 ring-1 ring-emerald-200/80",
    softBgClass: "bg-emerald-50/70 hover:bg-emerald-100/70",
    borderClass: "border-emerald-200",
    dotClass: "bg-emerald-600",
  },
  family_hotels: {
    id: "family_hotels",
    label: "親子飯店",
    shortLabel: "親子飯店",
    description: "遊戲室・戲水泳池・放電旅宿",
    hex: "#DB2777",
    badgeClass: "bg-pink-50 text-pink-700 ring-1 ring-pink-200/80",
    softBgClass: "bg-pink-50/70 hover:bg-pink-100/70",
    borderClass: "border-pink-200",
    dotClass: "bg-pink-600",
  },
  restaurants: {
    id: "restaurants",
    label: "餐廳及小吃美食",
    shortLabel: "美食",
    description: "在地老店・早點・必吃推薦",
    hex: "#D97706",
    badgeClass: "bg-amber-50 text-amber-800 ring-1 ring-amber-200/80",
    softBgClass: "bg-amber-50/70 hover:bg-amber-100/70",
    borderClass: "border-amber-200",
    dotClass: "bg-amber-600",
  },
  campgrounds: {
    id: "campgrounds",
    label: "露營營區",
    shortLabel: "露營營區",
    description: "合法營地・山林星空・戶外放電",
    hex: "#15803D",
    badgeClass: "bg-green-50 text-green-800 ring-1 ring-green-200/90",
    softBgClass: "bg-green-50/70 hover:bg-green-100/70",
    borderClass: "border-green-200",
    dotClass: "bg-green-700",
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
