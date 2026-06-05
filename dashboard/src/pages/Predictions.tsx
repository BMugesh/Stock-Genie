import React, { useMemo } from "react";
import { motion } from "framer-motion";
import { TrendingUp, TrendingDown, Sparkles, RefreshCw } from "lucide-react";
import { DataSourceBadge } from "@/components/Trust/DataSourceBadge";
import { ConfidenceTooltip } from "@/components/Trust/ConfidenceTooltip";
import StockSelector from "@/components/StockSelector";
import LastUpdated from "@/components/LastUpdated";
import ErrorMessage from "@/components/ErrorMessage";
import { TableSkeleton } from "@/components/Skeleton";
import { useStore } from "@/store/useStore";
import { usePredictions } from "@/hooks/usePredictions";
import { formatCurrency } from "@/utils/format";

const Predictions: React.FC = () => {
  const { selectedSymbol } = useStore();
  const { data, loading, error, refresh, dataUpdatedAt } = usePredictions();

  // Summary stats — best/worst day, average confidence
  const summary = useMemo(() => {
    if (data.length === 0) return null;
    const upDays = data.filter((d) => d.trend === "UP").length;
    const avgConfidence =
      0;
    const prices = data.map((d) => d.predicted_price);
    return {
      upDays,
      downDays: data.length - upDays,
      avgConfidence,
      maxPrice: Math.max(...prices),
      minPrice: Math.min(...prices),
    };
  }, [data]);

  

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <Sparkles className="h-6 w-6 text-primary" />
          <div>
            <h1 className="text-2xl font-bold tracking-tight">Predictions</h1>
            <div className="flex items-center gap-3 flex-wrap mt-1">
              <DataSourceBadge />
              <LastUpdated timestamp={dataUpdatedAt} />
            </div>
          </div>
        </div>
        <div className="flex items-center gap-3">
          <StockSelector />
          <button
            id="refresh-predictions-btn"
            onClick={() => { void refresh(); }}
            disabled={loading}
            className="p-2 rounded-md border border-border hover:bg-secondary transition-colors disabled:opacity-50"
            title="Refresh predictions"
          >
            <RefreshCw className={`h-4 w-4 ${loading ? "animate-spin" : ""}`} />
          </button>
        </div>
      </div>

      {/* Error */}
      {error && <ErrorMessage message={error} onRetry={refresh} />}

      {/* Summary Cards */}
      {summary && !loading && (
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
          <div className="bg-card border border-border rounded-lg p-3 text-center">
            <p className="text-xs text-muted-foreground mb-1">↑ Bull Days</p>
            <p className="text-2xl font-bold text-gain">{summary.upDays}</p>
          </div>
          <div className="bg-card border border-border rounded-lg p-3 text-center">
            <p className="text-xs text-muted-foreground mb-1">↓ Bear Days</p>
            <p className="text-2xl font-bold text-loss">{summary.downDays}</p>
          </div>
          <div className="bg-card border border-border rounded-lg p-3 text-center">
            <p className="text-xs text-muted-foreground mb-1">Peak Price</p>
            <p className="text-lg font-bold">{formatCurrency(summary.maxPrice)}</p>
          </div>
          <div className="bg-card border border-border rounded-lg p-3 text-center">
            <p className="text-xs text-muted-foreground mb-1">Directional Ratio</p>
            <p className="text-lg font-bold">
              {summary.upDays}/{data.length}
            </p>
            <p className="text-xs text-muted-foreground">UP days of total</p>
          </div>
        </div>
      )}

      {/* Table */}
      {loading ? (
        <TableSkeleton />
      ) : data.length === 0 ? (
        <div className="bg-card border border-border rounded-lg p-8 text-center text-muted-foreground">
          <Sparkles className="h-12 w-12 mx-auto mb-3 opacity-20" />
          <p className="font-medium">No predictions available</p>
          <p className="text-sm mt-1">Train a model first, then come back here.</p>
        </div>
      ) : (
        <motion.div
          initial={{ opacity: 0, y: 8 }}
          animate={{ opacity: 1, y: 0 }}
          className="bg-card border border-border rounded-lg overflow-hidden"
        >
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-border text-left bg-secondary/30">
                  <th className="px-4 py-3 font-medium text-muted-foreground">Day</th>
                  <th className="px-4 py-3 font-medium text-muted-foreground">Date</th>
                  <th className="px-4 py-3 font-medium text-muted-foreground">Predicted Price</th>
                  <th className="px-4 py-3 font-medium text-muted-foreground">Trend</th>
                  <th className="px-4 py-3 font-medium text-muted-foreground">
                    Signal
                    <span className="ml-1 text-xs text-muted-foreground/60 font-normal">(Experimental)</span>
                  </th>
                </tr>
              </thead>
              <tbody>
                {data.map((pred, i) => (
                  <motion.tr
                    key={pred.day}
                    initial={{ opacity: 0, x: -8 }}
                    animate={{ opacity: 1, x: 0 }}
                    transition={{ delay: i * 0.04 }}
                    className="border-b border-border/50 hover:bg-secondary/50 transition-colors"
                  >
                    <td className="px-4 py-3 font-mono text-muted-foreground">
                      {pred.day}
                    </td>
                    <td className="px-4 py-3 font-mono">{pred.date}</td>
                    <td className="px-4 py-3 font-mono font-semibold">
                      {formatCurrency(pred.predicted_price)}
                    </td>
                    <td className="px-4 py-3">
                      <span
                        className={`inline-flex items-center gap-1 text-xs font-medium px-2 py-0.5 rounded ${
                          pred.trend === "UP"
                            ? "bg-gain/10 text-gain"
                            : "bg-loss/10 text-loss"
                        }`}
                      >
                        {pred.trend === "UP" ? (
                          <TrendingUp className="h-3 w-3" />
                        ) : (
                          <TrendingDown className="h-3 w-3" />
                        )}
                        {pred.trend}
                      </span>
                    </td>
                    <td className="px-4 py-3">
                      <span className="text-xs text-muted-foreground italic">
                        {pred.trend === "UP" ? "Bullish signal" : "Bearish signal"}
                      </span>
                    </td>
                  </motion.tr>
                ))}
              </tbody>
            </table>
          </div>
        </motion.div>
      )}
    </div>
  );
};

export default Predictions;
