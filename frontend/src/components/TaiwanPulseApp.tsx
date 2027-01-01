"use client";

import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import dynamic from "next/dynamic";
import {
  Activity,
  ChevronLeft,
  ChevronRight,
  Columns2,
  Compass,
  LayoutGrid,
  Map as MapIcon,
  MapPin,
  Search,
  X,
} from "lucide-react";
import type { CategoryId, RegionName } from "@/constants/regions";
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
    <div className="flex h-full w-full items-center justify-center rounded-2xl border border-zinc-200 bg-[#e6eef2] text-sm font-medium text-zinc-500">
      正在載入台灣專屬探索地圖…
    </div>
  ),
});

type ViewMode = "split" | "editorial" | "map";

const PAGE_SIZE = 24;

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

  // 介面顯示狀態（預設「畫報＋右側台灣地圖」，可一鍵切純畫報或全螢幕台灣地圖）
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

  useEffect(() => {
    const timer = setTimeout(() => {
      setDebouncedQuery(searchInput.trim());
    }, 260);
    return () => clearTimeout(timer);
  }, [searchInput]);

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
          `無法連線至資料服務（${err instanceof Error ? err.message : "未知錯誤"}）。`
        );
      });
    return () => {
      active = false;
    };
  }, []);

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
          `資料載入失敗：${err instanceof Error ? err.message : "請稍後再試"}`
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

  const handleFocusOnMap = useCallback(
    (item: PulseItem) => {
      setSelectedMapItem(item);
      setMobilePane("map");
      if (viewMode === "editorial") {
        setViewMode("split");
      }
    },
    [viewMode]
  );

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
    <div className="min-h-screen bg-white text-zinc-900 pb-24 lg:pb-16">
      {/* 日系極簡雜誌報頭（Sticky Masthead） */}
      <header className="sticky top-0 z-40 h-16 border-b border-zinc-200 bg-white/95 backdrop-blur-md">
        <div className="mx-auto flex h-full max-w-[1400px] items-center justify-between gap-4 px-4 sm:px-8">
          {/* 報頭標誌 */}
          <button
            type="button"
            onClick={handleResetAll}
            className="flex items-baseline gap-3 text-left"
          >
            <span className="font-serif text-lg font-black tracking-tight text-zinc-900 sm:text-xl">
              TAIWAN PULSE
            </span>
            <span className="hidden text-xs font-medium tracking-wider text-zinc-400 md:inline">
              台灣慢旅與即時玩樂誌
            </span>
          </button>

          {/* 極簡底線搜尋列 */}
          <div className="relative hidden max-w-sm flex-1 md:block">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-zinc-400" />
            <input
              type="text"
              value={searchInput}
              onChange={(e) => setSearchInput(e.target.value)}
              placeholder="搜尋景點、露營、展覽、美食或縣市…"
              className="w-full rounded-full border border-zinc-200 bg-paper-100 py-1.5 pl-9 pr-8 text-xs text-zinc-900 placeholder:text-zinc-400 focus:border-zinc-900 focus:bg-white focus:outline-none"
            />
            {searchInput && (
              <button
                type="button"
                onClick={() => setSearchInput("")}
                className="absolute right-2.5 top-1/2 -translate-y-1/2 text-zinc-400 hover:text-zinc-700"
                aria-label="清除搜尋"
              >
                <X className="h-3.5 w-3.5" />
              </button>
            )}
          </div>

          {/* 右側視角切換 + 來源狀態 */}
          <div className="flex items-center gap-2">
            <div className="hidden items-center rounded-full border border-zinc-200 bg-paper-100 p-0.5 lg:flex">
              {(
                [
                  { id: "editorial", label: "純畫報", icon: LayoutGrid },
                  { id: "split", label: "畫報＋地圖", icon: Columns2 },
                  { id: "map", label: "台灣全圖", icon: MapIcon },
                ] as const
              ).map(({ id, label, icon: Icon }) => (
                <button
                  key={id}
                  type="button"
                  onClick={() => setViewMode(id)}
                  className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-semibold transition-all ${
                    viewMode === id
                      ? "bg-zinc-900 text-white"
                      : "text-zinc-500 hover:text-zinc-900"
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
              className="inline-flex items-center gap-1.5 rounded-full border border-zinc-200 px-3 py-1.5 text-xs font-medium text-zinc-600 transition-colors hover:border-zinc-900 hover:text-zinc-900"
              title="查看資料更新紀錄"
            >
              <Activity className="h-3.5 w-3.5" />
              <span className="hidden sm:inline">資料狀態</span>
            </button>
          </div>
        </div>
      </header>

      {/* 手機版搜尋列 */}
      <div className="border-b border-zinc-100 bg-white px-4 py-2.5 md:hidden">
        <div className="relative">
          <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-zinc-400" />
          <input
            type="text"
            value={searchInput}
            onChange={(e) => setSearchInput(e.target.value)}
            placeholder="搜尋全台景點、露營、市集、美食…"
            className="w-full rounded-full border border-zinc-200 bg-paper-100 py-2 pl-9 pr-8 text-sm text-zinc-900 placeholder:text-zinc-400 focus:border-zinc-900 focus:bg-white focus:outline-none"
          />
          {searchInput && (
            <button
              type="button"
              onClick={() => setSearchInput("")}
              className="absolute right-3 top-1/2 -translate-y-1/2 text-zinc-400"
            >
              <X className="h-4 w-4" />
            </button>
          )}
        </div>
      </div>

      {/* 雜誌卷首精選區塊（簡潔留白、零壓迫感；僅在未篩選或首頁時自然呈現） */}
      <section className="bg-paper-100/70">
        <div className="mx-auto max-w-[1400px] px-4 py-7 sm:px-8 sm:py-9">
          <div className="flex flex-col justify-between gap-4 border-b border-zinc-200/80 pb-5 md:flex-row md:items-end">
            <div>
              <p className="text-[11px] font-bold uppercase tracking-[0.2em] text-amber-800">
                WEEKEND ISSUE · {weekendWindowLabel}
              </p>
              <h1 className="font-serif mt-2 text-2xl font-bold tracking-tight text-zinc-900 sm:text-3xl">
                這個週末，在台灣遇見值得出發的風景。
              </h1>
            </div>
            {health && (
              <div className="flex items-center gap-5 text-xs text-zinc-500">
                <div>
                  <span className="block text-[10px] uppercase tracking-widest text-zinc-400">
                    CURATED SPOTS
                  </span>
                  <strong className="font-serif text-lg font-bold tabular-nums text-zinc-900">
                    {health.total_active_items.toLocaleString()}
                  </strong>{" "}
                  筆全台真實情報
                </div>
                <div className="h-7 w-px bg-zinc-200" />
                <div>
                  <span className="block text-[10px] uppercase tracking-widest text-zinc-400">
                    COVERAGE
                  </span>
                  <strong className="font-serif text-lg font-bold text-zinc-900">
                    22
                  </strong>{" "}
                  縣市全覆蓋
                </div>
              </div>
            )}
          </div>

          {/* 編輯精選：本週末 4 欄乾淨分頁畫報（絕不裁切破版） */}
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
                <div className="mb-3.5 flex flex-wrap items-center justify-between gap-2">
                  <h2 className="font-serif text-sm font-bold tracking-wide text-zinc-900">
                    本週末編輯精選
                  </h2>
                  <div className="flex items-center gap-3">
                    {totalPages > 1 && (
                      <div className="inline-flex items-center gap-1 rounded-full border border-zinc-200 bg-white px-1.5 py-0.5">
                        <button
                          type="button"
                          onClick={() =>
                            setWeekendPage(
                              (prev) => (prev - 1 + totalPages) % totalPages
                            )
                          }
                          className="inline-flex h-6 w-6 items-center justify-center rounded-full text-zinc-600 hover:bg-zinc-100 hover:text-zinc-900"
                          aria-label="上一批週末精選"
                        >
                          <ChevronLeft className="h-3.5 w-3.5" />
                        </button>
                        <span className="px-1 text-[11px] font-medium tabular-nums text-zinc-500">
                          {safePage + 1} / {totalPages}
                        </span>
                        <button
                          type="button"
                          onClick={() =>
                            setWeekendPage((prev) => (prev + 1) % totalPages)
                          }
                          className="inline-flex h-6 w-6 items-center justify-center rounded-full text-zinc-600 hover:bg-zinc-100 hover:text-zinc-900"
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
                      className="text-xs font-semibold text-zinc-700 underline decoration-zinc-300 underline-offset-4 hover:text-zinc-900 hover:decoration-zinc-900"
                    >
                      看全部週末活動
                    </button>
                  </div>
                </div>

                <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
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
                        className="group flex min-w-0 w-full flex-col justify-between overflow-hidden rounded-xl border border-zinc-200/90 bg-white p-4 text-left transition-all hover:-translate-y-0.5 hover:border-zinc-400 hover:shadow-card-hover"
                      >
                        <div className="w-full min-w-0">
                          <div className="mb-2 flex items-center justify-between gap-2 text-[11px]">
                            <span
                              className="inline-flex items-center gap-1.5 font-semibold"
                              style={{ color: theme.hex }}
                            >
                              <span
                                className="h-1.5 w-1.5 rounded-full"
                                style={{ backgroundColor: theme.hex }}
                              />
                              {theme.shortLabel}
                            </span>
                            {dateLabel && (
                              <span className="tabular-nums text-zinc-400">
                                {dateLabel}
                              </span>
                            )}
                          </div>
                          <h3 className="font-serif line-clamp-2 break-words text-sm font-bold leading-snug text-zinc-900 group-hover:text-amber-800">
                            {pick.name}
                          </h3>
                          {pick.summary && (
                            <p className="mt-1.5 line-clamp-2 break-words text-xs leading-relaxed text-zinc-500">
                              {pick.summary}
                            </p>
                          )}
                        </div>
                        <div className="mt-3 flex w-full items-center justify-between gap-2 border-t border-zinc-100 pt-2.5 text-[11px] text-zinc-500">
                          <span className="inline-flex min-w-0 items-center gap-1 truncate">
                            <MapPin className="h-3 w-3 shrink-0 text-zinc-400" />
                            <span className="truncate">
                              {pick.city}
                              {pick.district ? `・${pick.district}` : ""}
                            </span>
                          </span>
                          <span className="shrink-0 font-semibold text-zinc-800 group-hover:text-amber-800">
                            閱讀 →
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

      {/* 極簡分類書籤 + 兩層式區域縣市篩選列 */}
      <div ref={explorerSectionRef}>
        <RegionFilterBar
          selectedCategory={selectedCategory}
          categoryCounts={categoryCounts}
          selectedRegion={selectedRegion}
          selectedCities={selectedCities}
          timeRange={timeRange}
          selectedTags={selectedTags}
          availableTags={availableTags}
          totalCount={totalCount}
          hasActiveFilters={hasActiveFilters}
          onSelectCategory={setSelectedCategory}
          onSelectRegion={handleSelectRegion}
          onToggleCity={handleToggleCity}
          onClearCities={() => setSelectedCities([])}
          onSelectTimeRange={setTimeRange}
          onToggleTag={handleToggleTag}
          onResetAll={handleResetAll}
        />
      </div>

      {/* 主內容區：畫報卡片 × 右側純台灣鎖定地圖 */}
      <main className="mx-auto max-w-[1400px] px-4 pt-6 sm:px-8 sm:pt-8">
        {errorMsg && (
          <div className="mb-5 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800">
            {errorMsg}
          </div>
        )}

        <div
          className={`grid gap-6 ${
            viewMode === "split" ? "lg:grid-cols-12" : "grid-cols-1"
          }`}
        >
          {/* 畫報清單欄 */}
          {(viewMode === "split" || viewMode === "editorial") && (
            <div
              className={`${
                viewMode === "split" ? "lg:col-span-7" : ""
              } ${mobilePane === "map" ? "hidden lg:block" : "block"}`}
            >
              {loading ? (
                <div
                  className={`grid gap-5 ${
                    viewMode === "editorial"
                      ? "grid-cols-1 sm:grid-cols-2 lg:grid-cols-3"
                      : "grid-cols-1 sm:grid-cols-2"
                  }`}
                >
                  {Array.from({ length: 6 }).map((_, idx) => (
                    <div
                      key={idx}
                      className="h-72 animate-pulse rounded-2xl border border-zinc-200 bg-paper-100"
                    />
                  ))}
                </div>
              ) : items.length === 0 ? (
                <div className="flex flex-col items-center justify-center rounded-2xl border border-dashed border-zinc-200 bg-paper-100/50 px-6 py-20 text-center">
                  <Compass className="mb-3 h-9 w-9 text-zinc-400" />
                  <h3 className="font-serif text-base font-bold text-zinc-900">
                    目前條件下尚無收錄地點
                  </h3>
                  <p className="mt-1 text-xs text-zinc-500">
                    放寬區域、時間或標籤條件，即可繼續探索台灣 22 縣市。
                  </p>
                  <button
                    type="button"
                    onClick={handleResetAll}
                    className="mt-4 rounded-full bg-zinc-900 px-5 py-2 text-xs font-semibold text-white hover:bg-zinc-700"
                  >
                    重設全部篩選
                  </button>
                </div>
              ) : (
                <>
                  <div
                    className={`grid gap-5 ${
                      viewMode === "editorial"
                        ? "grid-cols-1 sm:grid-cols-2 lg:grid-cols-3"
                        : "grid-cols-1 sm:grid-cols-2"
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
                    <div className="mt-8 flex flex-col items-center gap-2">
                      <button
                        type="button"
                        onClick={() =>
                          setVisibleCount((prev) => prev + PAGE_SIZE)
                        }
                        className="inline-flex items-center gap-2 rounded-full border border-zinc-300 bg-white px-7 py-2.5 text-xs font-semibold tracking-wide text-zinc-900 transition-colors hover:border-zinc-900 hover:bg-zinc-900 hover:text-white"
                      >
                        閱讀更多（尚有{" "}
                        <span className="tabular-nums">
                          {items.length - visibleCount}
                        </span>{" "}
                        筆）
                      </button>
                      <span className="text-[11px] tabular-nums text-zinc-400">
                        已顯示 {Math.min(visibleCount, items.length)} /{" "}
                        {items.length}
                      </span>
                    </div>
                  )}
                </>
              )}
            </div>
          )}

          {/* 右側（或全螢幕）純台灣鎖定地圖 */}
          {(viewMode === "split" || viewMode === "map") && (
            <div
              className={`${
                viewMode === "split" ? "lg:col-span-5" : "col-span-1"
              } ${
                mobilePane === "list" && viewMode !== "map"
                  ? "hidden lg:block"
                  : "block"
              }`}
            >
              <div
                className={`${
                  viewMode === "map"
                    ? "h-[76vh] min-h-[540px]"
                    : "h-[70vh] min-h-[480px] lg:sticky lg:top-[184px] lg:h-[calc(100vh-204px)]"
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

      {/* 手機版底部極簡切換膠囊 */}
      <div className="fixed bottom-5 left-1/2 z-40 -translate-x-1/2 lg:hidden">
        <button
          type="button"
          onClick={() =>
            setMobilePane((prev) => (prev === "list" ? "map" : "list"))
          }
          className="inline-flex items-center gap-2 rounded-full bg-zinc-900 px-5 py-2.5 text-xs font-semibold tracking-wide text-white shadow-float transition-transform active:scale-95"
        >
          {mobilePane === "list" ? (
            <>
              <MapIcon className="h-3.5 w-3.5" />
              台灣地圖視角
            </>
          ) : (
            <>
              <LayoutGrid className="h-3.5 w-3.5" />
              回到畫報清單 ({totalCount})
            </>
          )}
        </button>
      </div>

      <DetailDrawer item={drawerItem} onClose={() => setDrawerItem(null)} />
      <CrawlerStatusModal
        open={statusModalOpen}
        logs={crawlerLogs}
        onClose={() => setStatusModalOpen(false)}
      />
    </div>
  );
}
