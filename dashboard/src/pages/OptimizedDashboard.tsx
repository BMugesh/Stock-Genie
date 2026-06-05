/**
 * Example usage of all optimizations integrated together.
 * Shows how to build ultra-fast prediction dashboard.
 */

import React, { useEffect, useState, useCallback } from "react";
import {
  usePredictionLatest,
  usePredictionsDaily,
  usePrefetchNextPredictions,
  useCacheStats,
  useInvalidatePredictionCache,
} from "@/hooks/usePredictionsOptimized";
import {
  OptimizedChart,
  QuickIndicatorChart,
  TrendIndicator,
} from "@/components/OptimizedChart";

export const OptimizedPredictionDashboard = ({ symbol = "AAPL" }) => {
  const [selectedDays, setSelectedDays] = useState(30);
  const [selectedSymbol, setSelectedSymbol] = useState(symbol);

  // ────────────────────────────────────────────────────────────────────
  // HOOKS: Ultra-fast data fetching with automatic deduplication
  // ────────────────────────────────────────────────────────────────────

  // Latest prediction: <20ms latency
  const { data: latestPred, isLoading: latestLoading } =
    usePredictionLatest(selectedSymbol);

  // Daily predictions with caching
  const { data: dailyPreds, isLoading: dailyLoading } = usePredictionsDaily(
    selectedSymbol,
    selectedDays
  );

  // Prefetching for instant switching
  const { prefetchNextDays, prefetchNextSymbol } = usePrefetchNextPredictions(
    selectedSymbol,
    selectedDays
  );

  // Cache statistics for monitoring
  const { data: cacheStats } = useCacheStats();

  // Manual invalidation hook
  const invalidateCache = useInvalidatePredictionCache();

  // ────────────────────────────────────────────────────────────────────
  // EVENT HANDLERS: Trigger prefetching on user interaction
  // ────────────────────────────────────────────────────────────────────

  const handleDaysChange = useCallback((days: number) => {
    setSelectedDays(days);
    // Prefetch the next timeframe for instant switching
    if (days < 365) {
      prefetchNextDays(days * 2);
    }
  }, [prefetchNextDays]);

  const handleSymbolChange = useCallback((newSymbol: string) => {
    setSelectedSymbol(newSymbol);
    // Prefetch predictions for next symbol
    prefetchNextSymbol(newSymbol);
  }, [prefetchNextSymbol]);

  // ────────────────────────────────────────────────────────────────────
  // PRELOAD: On mount, warm up cache for common operations
  // ────────────────────────────────────────────────────────────────────

  useEffect(() => {
    // Prefetch hourly and extended data on load
    prefetchNextDays(90);
    prefetchNextSymbol("MSFT"); // Common secondary stock
  }, []);

  // ────────────────────────────────────────────────────────────────────
  // RENDERING
  // ────────────────────────────────────────────────────────────────────

  return (
    <div className="space-y-6 p-6 bg-slate-950">
      {/* ─────────────────────────────────────────────────────────────── */}
      {/* HEADER: Symbol and timeframe controls */}
      {/* ─────────────────────────────────────────────────────────────── */}

      <div className="flex items-center justify-between">
        <h1 className="text-3xl font-bold">
          🚀 {selectedSymbol} Stock Predictions
        </h1>
        <div className="text-sm text-slate-400">
          Cache Hit Rate: {cacheStats?.prediction_cache?.hit_rate_percent}%
        </div>
      </div>

      {/* ─────────────────────────────────────────────────────────────── */}
      {/* CONTROLS: Symbol and timeframe selectors */}
      {/* ─────────────────────────────────────────────────────────────── */}

      <div className="flex gap-4 flex-wrap">
        {/* Symbol selector - prefetches on hover */}
        <select
          value={selectedSymbol}
          onChange={(e) => handleSymbolChange(e.target.value)}
          onMouseEnter={(e) =>
            prefetchNextSymbol((e.target as HTMLSelectElement).value)
          }
          className="px-4 py-2 bg-slate-800 border border-slate-600 rounded text-white"
        >
          {["AAPL", "MSFT", "GOOGL", "TSLA", "AMZN"].map((s) => (
            <option key={s} value={s}>
              {s}
            </option>
          ))}
        </select>

        {/* Timeframe buttons */}
        <div className="flex gap-2">
          {[5, 30, 90, 365].map((days) => (
            <button
              key={days}
              onClick={() => handleDaysChange(days)}
              onMouseEnter={() => prefetchNextDays(days)}
              className={`px-3 py-2 rounded ${
                selectedDays === days
                  ? "bg-emerald-600 text-white"
                  : "bg-slate-800 border border-slate-600 text-slate-300 hover:border-slate-500"
              }`}
            >
              {days}d
            </button>
          ))}
        </div>

        {/* Cache invalidation button */}
        <button
          onClick={() => invalidateCache(selectedSymbol)}
          className="px-4 py-2 bg-slate-700 border border-slate-600 rounded text-slate-200 hover:bg-slate-600"
        >
          Refresh Cache
        </button>
      </div>

      {/* ─────────────────────────────────────────────────────────────── */}
      {/* LATEST PREDICTION: <20ms display */}
      {/* ─────────────────────────────────────────────────────────────── */}

      {latestLoading ? (
        <div className="h-24 bg-slate-800 rounded animate-pulse" />
      ) : latestPred ? (
        <div className="bg-slate-800 border border-slate-700 rounded-lg p-6">
          <div className="grid grid-cols-4 gap-4">
            <div>
              <p className="text-sm text-slate-400">Current Price</p>
              <p className="text-2xl font-bold text-white">
                ${latestPred.current_price}
              </p>
            </div>
            <div>
              <p className="text-sm text-slate-400">Predicted Next</p>
              <p className="text-2xl font-bold text-emerald-400">
                ${latestPred.next_price}
              </p>
            </div>
            <div>
              <p className="text-sm text-slate-400">Change</p>
              <TrendIndicator
                trend={latestPred.trend as "UP" | "DOWN"}
                changePercent={latestPred.price_change_pct}
              />
            </div>
            <div>
              <p className="text-sm text-slate-400">Signal</p>
              <p className="text-lg font-bold text-blue-400">
                {latestPred.signal}
              </p>
            </div>
          </div>
        </div>
      ) : null}

      {/* ─────────────────────────────────────────────────────────────── */}
      {/* CHARTS: Optimized rendering with memoization */}
      {/* ─────────────────────────────────────────────────────────────── */}

      <div className="grid grid-cols-2 gap-6">
        {/* Main prediction chart */}
        <div className="bg-slate-800 border border-slate-700 rounded-lg p-4">
          {dailyLoading ? (
            <div className="h-64 bg-slate-700 rounded animate-pulse" />
          ) : dailyPreds ? (
            <OptimizedChart
              data={dailyPreds.predictions.map((p: any) => ({
                ...p,
                date: new Date(p.date).toLocaleDateString("en-US", {
                  month: "short",
                  day: "numeric",
                }),
              }))}
              title={`${selectedDays}-Day Predictions`}
              height={280}
              enableAnimation={false}
            />
          ) : null}
        </div>

        {/* Quick sparkline indicator */}
        <div className="bg-slate-800 border border-slate-700 rounded-lg p-4 flex flex-col justify-between">
          <div>
            <h3 className="text-lg font-semibold mb-4">Trend Sparkline</h3>
            {dailyPreds ? (
              <QuickIndicatorChart
                data={dailyPreds.predictions}
                symbol={selectedSymbol}
              />
            ) : null}
          </div>

          {/* Performance stats */}
          <div className="mt-4 p-3 bg-slate-700 rounded text-sm space-y-1">
            <p>✅ Latest: {latestPred?.latency_ms || "<20ms"}</p>
            <p>📊 Cache Hit Rate: {cacheStats?.prediction_cache?.hit_rate_percent}%</p>
            <p>💾 Cached Entries: {cacheStats?.prediction_cache?.size}</p>
          </div>
        </div>
      </div>

      {/* ─────────────────────────────────────────────────────────────── */}
      {/* PREDICTIONS TABLE: Lightweight data display */}
      {/* ─────────────────────────────────────────────────────────────── */}

      <div className="bg-slate-800 border border-slate-700 rounded-lg p-4">
        <h3 className="text-lg font-semibold mb-4">Detailed Predictions</h3>
        <div className="grid grid-cols-3 gap-4 max-h-64 overflow-y-auto">
          {dailyPreds?.predictions.slice(0, 10).map((pred: any, idx: number) => (
            <div
              key={idx}
              className="p-2 bg-slate-700 rounded text-sm border border-slate-600"
            >
              <p className="text-slate-400">{pred.date}</p>
              <p className="text-lg font-bold text-emerald-400">
                ${pred.predicted_close}
              </p>
              <p className={pred.trend === "UP" ? "text-green-400" : "text-red-400"}>
                {pred.trend}
              </p>
            </div>
          ))}
        </div>
      </div>

      {/* ─────────────────────────────────────────────────────────────── */}
      {/* PERFORMANCE METRICS: System health */}
      {/* ─────────────────────────────────────────────────────────────── */}

      <div className="bg-slate-900 border border-slate-700 rounded-lg p-4 text-sm">
        <h3 className="font-semibold mb-3">⚡ Performance Metrics</h3>
        <div className="grid grid-cols-4 gap-4">
          <div>
            <p className="text-slate-400">Requests</p>
            <p className="text-xl font-bold">{cacheStats?.prediction_cache?.total_requests}</p>
          </div>
          <div>
            <p className="text-slate-400">Hit Rate</p>
            <p className="text-xl font-bold text-emerald-400">
              {cacheStats?.prediction_cache?.hit_rate_percent}%
            </p>
          </div>
          <div>
            <p className="text-slate-400">Cache Size</p>
            <p className="text-xl font-bold">{cacheStats?.prediction_cache?.size}</p>
          </div>
          <div>
            <p className="text-slate-400">TTL</p>
            <p className="text-xl font-bold">5 min</p>
          </div>
        </div>
      </div>
    </div>
  );
};

export default OptimizedPredictionDashboard;
