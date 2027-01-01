"use client";

import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import dynamic from "next/dynamic";
import {
  Activity,
  Baby,
  Calendar,
  ChevronLeft,
  ChevronRight,
  Columns2,
  Compass,
  LayoutGrid,
  Map as MapIcon,
  MapPin,
  Mountain,
  Radar,
  Search,
  Sparkles,
  Store,
  Tent,
  Utensils,
  X,
} from "lucide-react";
import {
  CATEGORIES,
  type CategoryId,
  type RegionName,
} from "@/constants/regions";
import { CATEGORY_THEMES, formatDateRange } from "@/constants/ui";
import {
  fetchCrawlerLogs,
  fetchHealth,
  fetchItems,
  fetchWeekendPicks,
  type CrawlerLogItem,
  type HealthResponse,
  type PulseItem,
  type TimeRangeFilter,
  type WeekendPicksResponse,
} from "@/lib/api";
import { CrawlerStatusModal } from "@/components/CrawlerStatusModal";
import { DetailDrawer } from "@/components/DetailDrawer";
import { ItemCard } from "@/components/ItemCard";
import { RegionFilterBar } from "@/components/RegionFilterBar";

const TaiwanPulseMap = dynamic(() => import("@/components/TaiwanPulseMap"), {
  ssr: false,
  loading: () => (
    <div className="flex h-full w-full items-center justify-center rounded-2xl border border-paper-300 bg-paper-200/70 text-sm font-medium text-ink-500">
      正在載入台灣互動探索地圖…
    </div>
  ),
});

type ViewMode = "split" | "list" | "map";

const PAGE_SIZE = 30;

const CATEGORY_ICONS: Record<CategoryId, React.ReactNode> = {
  markets: <Store className="h-5 w-5" />,
  events: <Sparkles className="h-5 w-5" />,
  attractions: <Mountain className="h-5 w-5" />,
  family_hotels: <Baby className="h-5 w-5" />,
  restaurants: <Utensils className="h-5 w-5" />,
  campgrounds: <Tent className="h-5 w-5" />,
};

export function TaiwanPulseApp() {
  // 篩選條件狀態
  const [selectedCategory, setSelectedCategory] = useState<CategoryId | "all">(
    "all"
  );
  const [selectedRegion, setSelectedRegion] = useState<RegionName | "全部">(
    "全部"
  );
  const [selectedCities, setSelectedCities] = useState<string[]>([]);
  const [timeRange, setTimeRange] = useState<TimeRangeFilter>("all");
  const [selectedTags, setSelectedTags] = useState<string[]>([]);
  const [searchInput, setSearchInput] = useState("");
  const [debouncedQuery, setDebouncedQuery] = useState("");

  // 介面顯示狀態
  const [viewMode, setViewMode] = useState<ViewMode>("split");
  const [mobilePane, setMobilePane] = useState<"list" | "map">("list");
  const [visibleCount, setVisibleCount] = useState<number>(PAGE_SIZE);
  const [weekendPage, setWeekendPage] = useState<number>(0);
  const [selectedMapItem, setSelectedMapItem] = useState<PulseItem | null>(null);
  const [drawerItem, setDrawerItem] = useState<PulseItem | null>(null);
  const [statusModalOpen, setStatusModalOpen] = useState(false);

  // API 資料狀態
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [weekendPicks, setWeekendPicks] = useState<WeekendPicksResponse | null>(
    null
  );
  const [items, setItems] = useState<PulseItem[]>([]);
  const [totalCount, setTotalCount] = useState(0);
  const [categoryCounts, setCategoryCounts] = useState<
    Record<CategoryId, number>
  >({
    markets: 0,
    events: 0,
    attractions: 0,
    family_hotels: 0,
    restaurants: 0,
    campgrounds: 0,
  });
  const [availableTags, setAvailableTags] = useState<string[]>([]);
  const [crawlerLogs, setCrawlerLogs] = useState<CrawlerLogItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const explorerSectionRef = useRef<HTMLDivElement | null>(null);

  // 關鍵字搜尋防抖
  useEffect(() => {
    const timer = setTimeout(() => {
      setDebouncedQuery(searchInput.trim());
    }, 260);
    return () => clearTimeout(timer);
  }, [searchInput]);

  // 載入初始健康度、本週末精選與爬蟲狀態
  useEffect(() => {
    let active = true;
    Promise.all([fetchHealth(), fetchWeekendPicks(), fetchCrawlerLogs()])
      .then(([healthData, weekendData, logsData]) => {
        if (!active) return;
        setHealth(healthData);
        setWeekendPicks(weekendData);
        setCrawlerLogs(logsData);
      })
      .catch((err) => {
        if (!active) return;
        setErrorMsg(
          `無法連線至後端 API（${err instanceof Error ? err.message : "未知錯誤"}），請確認 FastAPI 服務已啟動。`
        );
      });
    return () => {
      active = false;
    };
  }, []);

  // 依據篩選條件查詢主清單與地圖點位
  useEffect(() => {
    let active = true;
    setLoading(true);
    setErrorMsg(null);

    fetchItems({
      category: selectedCategory,
      region: selectedRegion,
      cities: selectedCities,
      timeRange,
      tags: selectedTags,
      q: debouncedQuery,
      limit: 3000,
    })
      .then((res) => {
        if (!active) return;
        setItems(res.items);
        setTotalCount(res.total);
        setCategoryCounts(res.category_counts);
        setAvailableTags(res.available_tags);
        setVisibleCount(PAGE_SIZE);
      })
      .catch((err) => {
        if (!active) return;
        setErrorMsg(
          `資料載入失敗：${err instanceof Error ? err.message : "請確認後端 API 運行狀態"}`
        );
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [
    selectedCategory,
    selectedRegion,
    selectedCities,
    timeRange,
    selectedTags,
    debouncedQuery,
  ]);

  const handleSelectRegion = useCallback((region: RegionName | "全部") => {
    setSelectedRegion(region);
    setSelectedCities([]);
    setSelectedMapItem(null);
  }, []);

  const handleToggleCity = useCallback((city: string) => {
    setSelectedCities((prev) =>
      prev.includes(city) ? prev.filter((c) => c !== city) : [...prev, city]
    );
  }, []);

  const handleToggleTag = useCallback((tag: string) => {
    setSelectedTags((prev) =>
      prev.includes(tag) ? prev.filter((t) => t !== tag) : [...prev, tag]
    );
  }, []);

  const handleResetAll = useCallback(() => {
    setSelectedCategory("all");
    setSelectedRegion("全部");
    setSelectedCities([]);
    setTimeRange("all");
    setSelectedTags([]);
    setSearchInput("");
    setDebouncedQuery("");
    setSelectedMapItem(null);
  }, []);

  const handleQuickCategory = useCallback((cat: CategoryId | "all") => {
    setSelectedCategory(cat);
    explorerSectionRef.current?.scrollIntoView({
      behavior: "smooth",
      block: "start",
    });
  }, []);

  const handleFocusOnMap = useCallback((item: PulseItem) => {
    setSelectedMapItem(item);
    setMobilePane("map");
    if (viewMode === "list") {
      setViewMode("split");
    }
  }, [viewMode]);

  const hasActiveFilters = useMemo(
    () =>
      selectedCategory !== "all" ||
      selectedRegion !== "全部" ||
      selectedCities.length > 0 ||
      timeRange !== "all" ||
      selectedTags.length > 0 ||
      debouncedQuery.length > 0,
    [
      selectedCategory,
      selectedRegion,
      selectedCities,
      timeRange,
      selectedTags,
      debouncedQuery,
    ]
  );

  const weekendWindowLabel = weekendPicks
    ? `${weekendPicks.window.label} ${formatDateRange(
        weekendPicks.window.start_date,
        weekendPicks.window.end_date
      )}`
    : "本週末精選";

  return (
    <div className="min-h-screen bg-paper-100 pb-20 md:pb-12">
      {/* 頂部導覽列 */}
      <header className="sticky top-0 z-40 h-[60px] border-b border-paper-300/90 bg-white/95 backdrop-blur-md">
        <div className="mx-auto flex h-full max-w-[1440px] items-center justify-between gap-3 px-4 sm:px-6">
          {/* Brand */}
          <button
            type="button"
            onClick={handleResetAll}
            className="flex items-center gap-2.5 text-left"
          >
            <div className="relative flex h-9 w-9 items-center justify-center rounded-xl bg-formosa-700 text-white shadow-sm">
              <Radar className="h-5 w-5" />
              <span className="radar-ping absolute -right-0.5 -top-0.5 h-2.5 w-2.5 rounded-full bg-sunset-500" />
              <span className="absolute -right-0.5 -top-0.5 h-2.5 w-2.5 rounded-full bg-sunset-500 ring-2 ring-white" />
            </div>
            <div>
              <div className="flex items-baseline gap-1.5">
                <span className="text-[15px] font-extrabold tracking-tight text-ink-900 sm:text-base">
                  Taiwan Pulse
                </span>
                <span className="hidden rounded-md bg-formosa-50 px-1.5 py-0.5 text-[10px] font-bold text-formosa-800 sm:inline">
                  MVP
                </span>
              </div>
              <p className="text-[11px] font-medium text-ink-500">
                台灣即時玩樂雷達
              </p>
            </div>
          </button>

          {/* 中央關鍵字搜尋 */}
          <div className="relative hidden max-w-md flex-1 md:block">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-400" />
            <input
              type="text"
              value={searchInput}
              onChange={(e) => setSearchInput(e.target.value)}
              placeholder="搜尋市集、展覽、景點、親子飯店、美食、露營營區或縣市…"
              className="w-full rounded-full border border-paper-300 bg-paper-100/80 py-1.5 pl-9 pr-8 text-sm text-ink-900 placeholder:text-ink-400 focus:border-formosa-600 focus:bg-white focus:outline-none focus:ring-2 focus:ring-formosa-500/20"
            />
            {searchInput && (
              <button
                type="button"
                onClick={() => setSearchInput("")}
                className="absolute right-2.5 top-1/2 -translate-y-1/2 text-ink-400 hover:text-ink-700"
                aria-label="清除搜尋"
              >
                <X className="h-3.5 w-3.5" />
              </button>
            )}
          </div>

          {/* 右側控制：檢視模式 + 爬蟲狀態 */}
          <div className="flex items-center gap-2">
            <div className="hidden items-center rounded-full border border-paper-300 bg-paper-100 p-0.5 lg:flex">
              {(
                [
                  { id: "split", label: "雙欄探索", icon: Columns2 },
                  { id: "list", label: "卡片列表", icon: LayoutGrid },
                  { id: "map", label: "地圖模式", icon: MapIcon },
                ] as const
              ).map(({ id, label, icon: Icon }) => (
                <button
                  key={id}
                  type="button"
                  onClick={() => setViewMode(id)}
                  className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-semibold transition-all ${
                    viewMode === id
                      ? "bg-white text-formosa-800 shadow-sm"
                      : "text-ink-500 hover:text-ink-900"
                  }`}
                >
                  <Icon className="h-3.5 w-3.5" />
                  {label}
                </button>
              ))}
            </div>

            <button
              type="button"
              onClick={() => setStatusModalOpen(true)}
              className="inline-flex items-center gap-1.5 rounded-full border border-paper-300 bg-white px-3 py-1.5 text-xs font-semibold text-ink-700 transition-colors hover:border-formosa-500 hover:bg-formosa-50/60"
            >
              <span className="h-2 w-2 rounded-full bg-emerald-500" />
              <Activity className="h-3.5 w-3.5 text-formosa-700" />
              <span className="hidden sm:inline">雷達狀態</span>
            </button>
          </div>
        </div>
      </header>

      {/* 手機版搜尋列 */}
      <div className="border-b border-paper-300/70 bg-paper-50 px-4 py-2.5 md:hidden">
        <div className="relative">
          <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-400" />
          <input
            type="text"
            value={searchInput}
            onChange={(e) => setSearchInput(e.target.value)}
            placeholder="搜尋全台市集、活動、景點、飯店、美食、露營…"
            className="w-full rounded-full border border-paper-300 bg-white py-2 pl-9 pr-8 text-sm text-ink-900 placeholder:text-ink-400 focus:border-formosa-600 focus:outline-none"
          />
          {searchInput && (
            <button
              type="button"
              onClick={() => setSearchInput("")}
              className="absolute right-3 top-1/2 -translate-y-1/2 text-ink-400"
            >
              <X className="h-4 w-4" />
            </button>
          )}
        </div>
      </div>

      {/* 首頁儀表板 Hero：本週末精選 + 五大分類快速入口 */}
      <section className="relative overflow-hidden bg-gradient-to-b from-formosa-50/65 via-paper-100 to-paper-100">
        <div className="mx-auto max-w-[1440px] px-4 pb-6 pt-6 sm:px-6 sm:pt-8">
          {/* 頂部主標語與統計 */}
          <div className="flex flex-col justify-between gap-4 md:flex-row md:items-end">
            <div>
              <div className="mb-2 inline-flex items-center gap-1.5 rounded-full bg-sunset-50 px-3 py-1 text-xs font-bold text-sunset-700 ring-1 ring-sunset-200/90">
                <Sparkles className="h-3.5 w-3.5" />
                {weekendWindowLabel}・即時追蹤中
              </div>
              <h1 className="text-2xl font-extrabold tracking-tight text-ink-900 sm:text-3xl">
                全台週末去哪玩？一站掃描即時玩樂情報
              </h1>
              <p className="mt-1.5 max-w-2xl text-sm text-ink-500">
                自動匯整文化部藝文親子活動、TDX 觀光資訊與文創園區市集，依 5 大區域 × 22 縣市與互動地圖即時探索。
              </p>
            </div>

            {health && (
              <div className="flex items-center gap-3 rounded-2xl border border-paper-300 bg-white/90 px-4 py-2.5 shadow-sm">
                <div>
                  <div className="text-[11px] font-medium text-ink-500">
                    全台有效情報
                  </div>
                  <div className="text-xl font-extrabold tabular-nums text-formosa-800">
                    {health.total_active_items}
                    <span className="ml-1 text-xs font-semibold text-ink-500">
                      筆
                    </span>
                  </div>
                </div>
                <div className="h-8 w-px bg-paper-300" />
                <div>
                  <div className="text-[11px] font-medium text-ink-500">
                    涵蓋範圍
                  </div>
                  <div className="text-sm font-bold text-ink-900">
                    5 大區域・22 縣市
                  </div>
                </div>
              </div>
            )}
          </div>

          {/* 六大分類快速入口 */}
          <div className="mt-5 grid grid-cols-2 gap-2.5 sm:grid-cols-4 lg:grid-cols-7">
            <button
              type="button"
              onClick={() => handleQuickCategory("all")}
              className={`flex flex-col justify-between rounded-2xl border p-3.5 text-left transition-all ${
                selectedCategory === "all"
                  ? "border-formosa-700 bg-formosa-700 text-white shadow-card-hover"
                  : "border-paper-300 bg-white text-ink-900 shadow-card hover:border-formosa-500"
              }`}
            >
              <div className="flex items-center justify-between">
                <span
                  className={`inline-flex h-9 w-9 items-center justify-center rounded-xl ${
                    selectedCategory === "all"
                      ? "bg-white/15 text-white"
                      : "bg-formosa-50 text-formosa-700"
                  }`}
                >
                  <Compass className="h-5 w-5" />
                </span>
                <span
                  className={`text-lg font-extrabold tabular-nums ${
                    selectedCategory === "all"
                      ? "text-white"
                      : "text-ink-900"
                  }`}
                >
                  {health?.total_active_items ?? totalCount}
                </span>
              </div>
              <div className="mt-3">
                <div className="text-sm font-bold">全部探索</div>
                <div
                  className={`text-[11px] ${
                    selectedCategory === "all"
                      ? "text-formosa-100"
                      : "text-ink-500"
                  }`}
                >
                  六大類別一次逛完
                </div>
              </div>
            </button>

            {CATEGORIES.map((cat) => {
              const theme = CATEGORY_THEMES[cat.id];
              const isActive = selectedCategory === cat.id;
              const count =
                health?.counts[cat.id] ?? categoryCounts[cat.id] ?? 0;

              return (
                <button
                  key={cat.id}
                  type="button"
                  onClick={() => handleQuickCategory(cat.id)}
                  className={`flex flex-col justify-between rounded-2xl border p-3.5 text-left transition-all ${
                    isActive
                      ? "border-ink-900 bg-ink-900 text-white shadow-card-hover"
                      : "border-paper-300 bg-white text-ink-900 shadow-card hover:-translate-y-0.5 hover:border-formosa-500/60"
                  }`}
                >
                  <div className="flex items-center justify-between">
                    <span
                      className="inline-flex h-9 w-9 items-center justify-center rounded-xl"
                      style={{
                        backgroundColor: isActive
                          ? "rgba(255,255,255,0.14)"
                          : `${theme.hex}14`,
                        color: isActive ? "#ffffff" : theme.hex,
                      }}
                    >
                      {CATEGORY_ICONS[cat.id]}
                    </span>
                    <span
                      className={`text-lg font-extrabold tabular-nums ${
                        isActive ? "text-white" : "text-ink-900"
                      }`}
                    >
                      {count}
                    </span>
                  </div>
                  <div className="mt-3">
                    <div className="text-sm font-bold">{theme.shortLabel}</div>
                    <div
                      className={`line-clamp-1 text-[11px] ${
                        isActive ? "text-paper-300" : "text-ink-500"
                      }`}
                    >
                      {theme.description}
                    </div>
                  </div>
                </button>
              );
            })}
          </div>

          {/* 本週末精選（完整網格分頁，避免橫向裁切破版） */}
          {weekendPicks && weekendPicks.items.length > 0 && (() => {
            const perPage = 4;
            const totalPages = Math.max(
              1,
              Math.ceil(weekendPicks.items.length / perPage)
            );
            const safePage = weekendPage % totalPages;
            const visiblePicks = weekendPicks.items.slice(
              safePage * perPage,
              safePage * perPage + perPage
            );

            return (
              <div className="mt-6">
                <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <span className="inline-flex h-6 w-6 items-center justify-center rounded-lg bg-sunset-600 text-white">
                      <Calendar className="h-3.5 w-3.5" />
                    </span>
                    <h2 className="text-base font-extrabold text-ink-900">
                      本週末精選
                    </h2>
                    <span className="text-xs font-medium text-ink-500">
                      （{weekendWindowLabel}）
                    </span>
                  </div>

                  <div className="flex items-center gap-2.5">
                    {totalPages > 1 && (
                      <div className="inline-flex items-center gap-1 rounded-full border border-paper-300 bg-white px-1.5 py-0.5 shadow-sm">
                        <button
                          type="button"
                          onClick={() =>
                            setWeekendPage(
                              (prev) => (prev - 1 + totalPages) % totalPages
                            )
                          }
                          className="inline-flex h-6 w-6 items-center justify-center rounded-full text-ink-600 transition-colors hover:bg-paper-100 hover:text-ink-900"
                          aria-label="上一批週末精選"
                        >
                          <ChevronLeft className="h-3.5 w-3.5" />
                        </button>
                        <span className="px-1 text-[11px] font-semibold tabular-nums text-ink-500">
                          {safePage + 1} / {totalPages}
                        </span>
                        <button
                          type="button"
                          onClick={() =>
                            setWeekendPage((prev) => (prev + 1) % totalPages)
                          }
                          className="inline-flex h-6 w-6 items-center justify-center rounded-full text-ink-600 transition-colors hover:bg-paper-100 hover:text-ink-900"
                          aria-label="下一批週末精選"
                        >
                          <ChevronRight className="h-3.5 w-3.5" />
                        </button>
                      </div>
                    )}

                    <button
                      type="button"
                      onClick={() => {
                        setTimeRange("this_weekend");
                        setSelectedCategory("all");
                        explorerSectionRef.current?.scrollIntoView({
                          behavior: "smooth",
                        });
                      }}
                      className="text-xs font-bold text-formosa-700 hover:text-formosa-900"
                    >
                      看全部週末活動 →
                    </button>
                  </div>
                </div>

                <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
                  {visiblePicks.map((pick) => {
                    const theme = CATEGORY_THEMES[pick.category];
                    const dateLabel = formatDateRange(
                      pick.start_date,
                      pick.end_date
                    );
                    return (
                      <button
                        key={`wk-${pick.category}-${pick.id}`}
                        type="button"
                        onClick={() => setDrawerItem(pick)}
                        className="group flex min-w-0 w-full flex-col justify-between overflow-hidden rounded-2xl border border-paper-300/90 bg-white p-4 text-left shadow-card transition-all hover:-translate-y-0.5 hover:border-sunset-500/70 hover:shadow-card-hover"
                      >
                        <div className="w-full min-w-0">
                          <div className="mb-2 flex items-center justify-between gap-2">
                            <span
                              className={`inline-flex shrink-0 items-center gap-1 rounded-full px-2 py-0.5 text-[11px] font-semibold ${theme.badgeClass}`}
                            >
                              <span
                                className={`h-1.5 w-1.5 rounded-full ${theme.dotClass}`}
                              />
                              {theme.shortLabel}
                            </span>
                            {dateLabel && (
                              <span className="truncate text-[11px] font-bold tabular-nums text-sunset-600">
                                {dateLabel}
                              </span>
                            )}
                          </div>
                          <h3 className="line-clamp-2 break-words text-sm font-bold text-ink-900 group-hover:text-formosa-700">
                            {pick.name}
                          </h3>
                          {pick.summary && (
                            <p className="mt-1 line-clamp-2 break-words text-xs leading-relaxed text-ink-500">
                              {pick.summary}
                            </p>
                          )}
                        </div>
                        <div className="mt-3 flex w-full items-center justify-between gap-2 border-t border-paper-200/80 pt-2.5 text-[11px] font-medium text-ink-500">
                          <span className="inline-flex min-w-0 items-center gap-1 truncate text-ink-700">
                            <MapPin className="h-3 w-3 shrink-0 text-formosa-600" />
                            <span className="truncate">
                              {pick.city}
                              {pick.district ? `・${pick.district}` : ""}
                            </span>
                          </span>
                          <span className="shrink-0 font-semibold text-formosa-700">
                            查看詳情
                          </span>
                        </div>
                      </button>
                    );
                  })}
                </div>
              </div>
            );
          })()}
        </div>
      </section>

      {/* 兩層式區域／縣市與時間／標籤篩選器 */}
      <div ref={explorerSectionRef}>
        <RegionFilterBar
          selectedRegion={selectedRegion}
          selectedCities={selectedCities}
          timeRange={timeRange}
          selectedTags={selectedTags}
          availableTags={availableTags}
          totalCount={totalCount}
          hasActiveFilters={hasActiveFilters}
          onSelectRegion={handleSelectRegion}
          onToggleCity={handleToggleCity}
          onClearCities={() => setSelectedCities([])}
          onSelectTimeRange={setTimeRange}
          onToggleTag={handleToggleTag}
          onResetAll={handleResetAll}
        />
      </div>

      {/* 主探索內容區：列表 × Leaflet 地圖探索模式 */}
      <main className="mx-auto max-w-[1440px] px-4 pt-5 sm:px-6">
        {/* 分類快切膠囊（在捲動到探索區時仍可快速切換五大類） */}
        <div className="no-scrollbar mb-4 flex items-center gap-1.5 overflow-x-auto pb-1">
          <button
            type="button"
            onClick={() => setSelectedCategory("all")}
            className={`shrink-0 rounded-full px-3 py-1 text-xs font-semibold transition-colors ${
              selectedCategory === "all"
                ? "bg-ink-900 text-white"
                : "bg-white text-ink-700 ring-1 ring-paper-300 hover:bg-paper-200/70"
            }`}
          >
            全部分類 (
            {Object.values(categoryCounts).reduce((a, b) => a + b, 0)})
          </button>
          {CATEGORIES.map((cat) => {
            const theme = CATEGORY_THEMES[cat.id];
            const active = selectedCategory === cat.id;
            return (
              <button
                key={`pill-${cat.id}`}
                type="button"
                onClick={() => setSelectedCategory(cat.id)}
                className={`inline-flex shrink-0 items-center gap-1.5 rounded-full px-3 py-1 text-xs font-semibold transition-colors ${
                  active
                    ? "bg-ink-900 text-white"
                    : "bg-white text-ink-700 ring-1 ring-paper-300 hover:bg-paper-200/70"
                }`}
              >
                <span
                  className="h-2 w-2 rounded-full"
                  style={{ backgroundColor: theme.hex }}
                />
                {theme.shortLabel} ({categoryCounts[cat.id] ?? 0})
              </button>
            );
          })}
        </div>

        {errorMsg && (
          <div className="mb-4 rounded-2xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800">
            {errorMsg}
          </div>
        )}

        {/* 雙欄 / 列表 / 地圖主佈局 */}
        <div
          className={`grid gap-5 ${
            viewMode === "split"
              ? "lg:grid-cols-12"
              : "grid-cols-1"
          }`}
        >
          {/* 左側（或全寬）卡片清單 */}
          {(viewMode === "split" || viewMode === "list") && (
            <div
              className={`${
                viewMode === "split" ? "lg:col-span-6 xl:col-span-6" : ""
              } ${mobilePane === "map" ? "hidden lg:block" : "block"}`}
            >
              {loading ? (
                <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                  {Array.from({ length: 6 }).map((_, idx) => (
                    <div
                      key={idx}
                      className="h-44 animate-pulse rounded-2xl border border-paper-300 bg-white/80 p-4"
                    />
                  ))}
                </div>
              ) : items.length === 0 ? (
                <div className="flex flex-col items-center justify-center rounded-2xl border border-dashed border-paper-300 bg-white/80 px-6 py-16 text-center">
                  <Compass className="mb-3 h-10 w-10 text-ink-400" />
                  <h3 className="text-base font-bold text-ink-900">
                    目前篩選條件下沒有符合的玩樂情報
                  </h3>
                  <p className="mt-1 text-sm text-ink-500">
                    試著放寬縣市複選、時間範圍或特色標籤，即可探索更多全台去處。
                  </p>
                  <button
                    type="button"
                    onClick={handleResetAll}
                    className="mt-4 rounded-full bg-formosa-700 px-4 py-2 text-xs font-semibold text-white hover:bg-formosa-800"
                  >
                    重設全部篩選條件
                  </button>
                </div>
              ) : (
                <>
                  <div
                    className={`grid gap-3.5 ${
                      viewMode === "list"
                        ? "grid-cols-1 sm:grid-cols-2 lg:grid-cols-3"
                        : "grid-cols-1 sm:grid-cols-2 lg:grid-cols-1 xl:grid-cols-2"
                    }`}
                  >
                    {items.slice(0, visibleCount).map((item) => (
                      <ItemCard
                        key={`${item.category}-${item.id}`}
                        item={item}
                        isSelected={
                          selectedMapItem?.category === item.category &&
                          selectedMapItem?.id === item.id
                        }
                        onSelect={(clicked) => setDrawerItem(clicked)}
                        onFocusMap={handleFocusOnMap}
                      />
                    ))}
                  </div>

                  {visibleCount < items.length && (
                    <div className="mt-5 flex flex-col items-center gap-2">
                      <button
                        type="button"
                        onClick={() =>
                          setVisibleCount((prev) => prev + PAGE_SIZE)
                        }
                        className="inline-flex items-center gap-2 rounded-full border border-paper-300 bg-white px-6 py-2.5 text-sm font-bold text-formosa-800 shadow-card transition-all hover:-translate-y-0.5 hover:border-formosa-600 hover:bg-formosa-50"
                      >
                        載入更多情報（尚有{" "}
                        <span className="tabular-nums">
                          {items.length - visibleCount}
                        </span>{" "}
                        筆）
                      </button>
                      <span className="text-xs tabular-nums text-ink-400">
                        已顯示 {Math.min(visibleCount, items.length)} /{" "}
                        {items.length} 筆
                      </span>
                    </div>
                  )}
                </>
              )}
            </div>
          )}

          {/* 右側（或全螢幕）Leaflet 互動探索地圖 */}
          {(viewMode === "split" || viewMode === "map") && (
            <div
              className={`${
                viewMode === "split"
                  ? "lg:col-span-6 xl:col-span-6"
                  : "col-span-1"
              } ${mobilePane === "list" && viewMode !== "map" ? "hidden lg:block" : "block"}`}
            >
              <div
                className={`${
                  viewMode === "map"
                    ? "h-[74vh] min-h-[520px]"
                    : "h-[68vh] min-h-[460px] lg:sticky lg:top-[208px] lg:h-[calc(100vh-228px)]"
                }`}
              >
                <TaiwanPulseMap
                  items={items}
                  selectedRegion={selectedRegion}
                  selectedCities={selectedCities}
                  selectedItem={selectedMapItem}
                  onSelectItem={setSelectedMapItem}
                  onOpenDetail={setDrawerItem}
                />
              </div>
            </div>
          )}
        </div>
      </main>

      {/* 手機版底部浮動「切換地圖 / 列表」切換按鈕 */}
      <div className="fixed bottom-5 left-1/2 z-40 -translate-x-1/2 lg:hidden">
        <button
          type="button"
          onClick={() =>
            setMobilePane((prev) => (prev === "list" ? "map" : "list"))
          }
          className="inline-flex items-center gap-2 rounded-full bg-ink-900 px-5 py-2.5 text-sm font-bold text-white shadow-float transition-transform active:scale-95"
        >
          {mobilePane === "list" ? (
            <>
              <MapIcon className="h-4 w-4 text-formosa-500" />
              切換地圖探索
            </>
          ) : (
            <>
              <LayoutGrid className="h-4 w-4 text-sunset-500" />
              回到情報列表 ({totalCount})
            </>
          )}
        </button>
      </div>

      {/* 詳情側滑面板與爬蟲狀態視窗 */}
      <DetailDrawer item={drawerItem} onClose={() => setDrawerItem(null)} />
      <CrawlerStatusModal
        open={statusModalOpen}
        logs={crawlerLogs}
        onClose={() => setStatusModalOpen(false)}
      />
    </div>
  );
}
