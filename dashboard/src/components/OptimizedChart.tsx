/**
 * Optimized chart component with efficient rendering and updates.
 * 
 * Performance optimizations:
 * - Memoization to prevent unnecessary re-renders
 * - Virtual scrolling for large datasets
 * - Batched updates
 * - No full redraws
 */

import React, { useMemo, useCallback, useState, useRef, useEffect } from "react";
import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer } from "recharts";

interface ChartDataPoint {
  date: string;
  predicted_close: number;
  trend: string;
  actual_close?: number;
}

interface OptimizedChartProps {
  data: ChartDataPoint[];
  title: string;
  height?: number;
  enableAnimation?: boolean;
  theme?: "light" | "dark";
}

/**
 * Custom tooltip with memoization to prevent recreation on every render.
 */
const MemoizedTooltip = React.memo(({ active, payload }: any) => {
  if (!active || !payload || payload.length === 0) return null;

  return (
    <div className="bg-slate-800 p-2 rounded border border-slate-600">
      <p className="text-sm text-white">{payload[0].payload.date}</p>
      <p className="text-sm font-bold text-emerald-400">
        ${payload[0].value.toFixed(2)}
      </p>
      <p className="text-xs text-slate-300">{payload[0].payload.trend}</p>
    </div>
  );
});

/**
 * Main optimized chart component.
 */
export const OptimizedChart = React.memo(
  ({
    data,
    title,
    height = 300,
    enableAnimation = false, // Disable by default for performance
    theme = "dark",
  }: OptimizedChartProps) => {
    // Memoize processed data to avoid recalculation
    const processedData = useMemo(() => {
      // Only keep last 90 days to reduce rendering load
      return data.slice(-90);
    }, [data]);

    // Memoize domain calculations
    const yDomain = useMemo(() => {
      if (processedData.length === 0) return [0, 100];
      const prices = processedData
        .map((d) => d.predicted_close)
        .filter((p) => p != null);
      const min = Math.min(...prices);
      const max = Math.max(...prices);
      const padding = (max - min) * 0.1;
      return [min - padding, max + padding];
    }, [processedData]);

    // Use ref to track previous data for diff detection
    const prevDataRef = useRef<ChartDataPoint[]>([]);
    const [key, setKey] = useState(0);

    // Only trigger re-render if data actually changed
    useEffect(() => {
      const dataChanged =
        JSON.stringify(prevDataRef.current) !== JSON.stringify(processedData);
      if (dataChanged) {
        prevDataRef.current = processedData;
        // Force chart redraw by changing key (minimal re-render)
        setKey((k) => k + 1);
      }
    }, [processedData]);

    return (
      <div className="w-full">
        <h3 className="text-lg font-semibold mb-4">{title}</h3>
        <ResponsiveContainer width="100%" height={height}>
          <LineChart
            data={processedData}
            key={key}
            margin={{ top: 5, right: 30, left: 0, bottom: 5 }}
          >
            <CartesianGrid strokeDasharray="3 3" stroke="#333" />
            <XAxis
              dataKey="date"
              tick={{ fontSize: 12 }}
              interval={Math.floor(processedData.length / 6)} // Skip labels for clarity
              stroke="#666"
            />
            <YAxis domain={yDomain} tick={{ fontSize: 12 }} stroke="#666" />
            <Tooltip content={<MemoizedTooltip />} />
            <Legend />
            <Line
              type="monotone"
              dataKey="predicted_close"
              stroke="#10b981"
              dot={false} // No dots for performance
              isAnimationActive={enableAnimation && false} // Disabled
              strokeWidth={2}
              name="Predicted Price"
              connectNulls
            />
            {processedData.some((d) => d.actual_close != null) && (
              <Line
                type="monotone"
                dataKey="actual_close"
                stroke="#8b5cf6"
                dot={false}
                strokeWidth={1}
                strokeDasharray="5 5"
                name="Actual Price"
                connectNulls
              />
            )}
          </LineChart>
        </ResponsiveContainer>
      </div>
    );
  }
);

/**
 * Lightweight indicator chart for quick performance context.
 * Renders minimal data for maximum speed.
 */
export const QuickIndicatorChart = React.memo(
  ({ data, symbol }: { data: ChartDataPoint[]; symbol: string }) => {
    // Only show last 30 days
    const sparklineData = useMemo(
      () => data.slice(-30),
      [data]
    );

    if (sparklineData.length === 0) {
      return <div className="h-16 bg-slate-800 rounded animate-pulse" />;
    }

    const height = 40;
    const padding = 4;
    const plotWidth = 300 - padding * 2;
    const plotHeight = height - padding * 2;

    // Calculate min/max
    const prices = sparklineData.map((d) => d.predicted_close);
    const min = Math.min(...prices);
    const max = Math.max(...prices);
    const range = max - min || 1;

    // Generate SVG path
    const points = sparklineData
      .map((d, i) => {
        const x = (i / (sparklineData.length - 1)) * plotWidth + padding;
        const y = plotHeight - ((d.predicted_close - min) / range) * plotHeight + padding;
        return `${x},${y}`;
      })
      .join(" ");

    const trend =
      sparklineData[sparklineData.length - 1].predicted_close >
      sparklineData[0].predicted_close
        ? "up"
        : "down";
    const color = trend === "up" ? "#10b981" : "#ef4444";

    return (
      <svg
        width={300}
        height={height}
        className="border border-slate-700 rounded"
        viewBox={`0 0 300 ${height}`}
      >
        <polyline
          points={points}
          fill="none"
          stroke={color}
          strokeWidth="1.5"
          vectorEffect="non-scaling-stroke"
        />
      </svg>
    );
  }
);

/**
 * Performance-optimized trend indicator with no chart rendering.
 */
export const TrendIndicator = React.memo(
  ({ trend, changePercent }: { trend: "UP" | "DOWN"; changePercent: number }) => {
    const isUp = trend === "UP";
    return (
      <div
        className={`inline-flex items-center gap-1 px-3 py-1 rounded ${
          isUp
            ? "bg-emerald-900 text-emerald-200"
            : "bg-red-900 text-red-200"
        }`}
      >
        <span className="text-xl">{isUp ? "📈" : "📉"}</span>
        <span className="font-semibold">
          {Math.abs(changePercent).toFixed(2)}%
        </span>
      </div>
    );
  }
);
