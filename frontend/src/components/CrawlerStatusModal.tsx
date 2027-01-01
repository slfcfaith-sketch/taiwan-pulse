"use client";

import React from "react";
import { Activity, AlertCircle, CheckCircle2, Clock, MinusCircle, X } from "lucide-react";
import { formatSourceLabel } from "@/constants/ui";
import type { CrawlerLogItem } from "@/lib/api";

interface CrawlerStatusModalProps {
  open: boolean;
  logs: CrawlerLogItem[];
  onClose: () => void;
}

export function CrawlerStatusModal({
  open,
  logs,
  onClose,
}: CrawlerStatusModalProps) {
  if (!open) return null;

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-ink-900/45 p-4 backdrop-blur-[2px]"
      onClick={onClose}
    >
      <div
        className="flex max-h-[82vh] w-full max-w-2xl flex-col overflow-hidden rounded-2xl bg-paper-50 shadow-2xl ring-1 ring-paper-300"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-center justify-between border-b border-paper-300 bg-white px-5 py-4">
          <div className="flex items-center gap-2">
            <Activity className="h-5 w-5 text-formosa-700" />
            <div>
              <h2 className="text-base font-bold text-ink-900">
                資料雷達更新紀錄（crawler_logs）
              </h2>
              <p className="text-xs text-ink-500">
                每個來源採獨立故障隔離執行；TDX 來源於配置 .env 金鑰後自動啟用
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="inline-flex h-8 w-8 items-center justify-center rounded-full bg-paper-200 text-ink-700 hover:bg-paper-300"
            aria-label="關閉視窗"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="flex-1 overflow-y-auto p-4">
          {logs.length === 0 ? (
            <div className="py-12 text-center text-sm text-ink-500">
              尚無爬蟲執行紀錄。
            </div>
          ) : (
            <div className="space-y-2.5">
              {logs.map((log) => {
                const statusBadge =
                  log.status === "success" ? (
                    <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-2 py-0.5 text-[11px] font-semibold text-emerald-700 ring-1 ring-emerald-200">
                      <CheckCircle2 className="h-3 w-3" />
                      成功
                    </span>
                  ) : log.status === "skipped" ? (
                    <span className="inline-flex items-center gap-1 rounded-full bg-amber-50 px-2 py-0.5 text-[11px] font-semibold text-amber-800 ring-1 ring-amber-200">
                      <MinusCircle className="h-3 w-3" />
                      略過
                    </span>
                  ) : (
                    <span className="inline-flex items-center gap-1 rounded-full bg-rose-50 px-2 py-0.5 text-[11px] font-semibold text-rose-700 ring-1 ring-rose-200">
                      <AlertCircle className="h-3 w-3" />
                      失敗
                    </span>
                  );

                return (
                  <div
                    key={log.id}
                    className="rounded-xl border border-paper-300/80 bg-white p-3.5"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex items-center gap-2">
                        <span className="text-sm font-bold text-ink-900">
                          {formatSourceLabel(log.source_name)}
                        </span>
                        <code className="rounded bg-paper-100 px-1.5 py-0.5 text-[11px] text-ink-500">
                          {log.source_name}
                        </code>
                        {statusBadge}
                      </div>
                      <span className="inline-flex items-center gap-1 text-[11px] tabular-nums text-ink-400">
                        <Clock className="h-3 w-3" />
                        {new Date(log.executed_at).toLocaleString("zh-TW")}
                      </span>
                    </div>

                    <div className="mt-2 flex flex-wrap gap-4 text-xs tabular-nums text-ink-600">
                      <span>抓取：{log.items_fetched} 筆</span>
                      <span>新增：{log.items_inserted} 筆</span>
                      <span>更新：{log.items_updated} 筆</span>
                    </div>

                    {log.error_message && (
                      <p className="mt-2 rounded-lg bg-paper-100 px-2.5 py-1.5 text-xs text-ink-600">
                        {log.error_message}
                      </p>
                    )}
                  </div>
                );
              })}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
