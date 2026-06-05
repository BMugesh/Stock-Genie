import React, { useEffect, useState } from 'react';
import { motion } from 'framer-motion';
import { BarChart3, Info, RefreshCw } from 'lucide-react';
import StockSelector from '@/components/StockSelector';
import { CardSkeleton } from '@/components/Skeleton';
import ErrorMessage from '@/components/ErrorMessage';
import { useStore } from '@/store/useStore';
import { stockApi, type ModelMetrics } from '@/services/api';

const MetricExplanation: React.FC<{ label: string; tooltip: string }> = ({ label, tooltip }) => (
  <div className="group relative inline-flex items-center gap-1">
    <span>{label}</span>
    <Info className="h-3 w-3 text-muted-foreground cursor-help" />
    <div className="absolute bottom-full left-0 mb-2 hidden group-hover:block w-48 p-2 bg-popover border border-border rounded-md text-xs text-muted-foreground z-10 shadow-lg">
      {tooltip}
    </div>
  </div>
);

const Metrics: React.FC = () => {
  const { selectedSymbol } = useStore();
  const [loading, setLoading] = useState(false);
  const [data, setData] = useState<ModelMetrics | null>(null);
  const [error, setError] = useState<string | null>(null);

  const fetchMetrics = async (sym: string) => {
    setLoading(true);
    setError(null);
    setData(null);
    try {
      const result = await stockApi.getMetrics(sym);
      setData(result);
    } catch (e: unknown) {
      const msg = (e as { response?: { data?: { detail?: string } }; message?: string })
        ?.response?.data?.detail ?? (e as { message?: string })?.message ?? 'Failed to load metrics';
      if (msg.toLowerCase().includes('train')) {
        setError(`No trained model found for ${sym}. Go to Training and train a model first.`);
      } else {
        setError(msg);
      }
    } finally {
      setLoading(false);
    }
  };

  // Always refetch on symbol change — never rely on stale Zustand cache
  useEffect(() => {
    fetchMetrics(selectedSymbol);
  }, [selectedSymbol]);

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <BarChart3 className="h-6 w-6 text-primary" />
          <h1 className="text-2xl font-bold tracking-tight">Model Metrics</h1>
          {data && (
            <span className="text-xs px-2 py-0.5 rounded-full border border-border text-muted-foreground capitalize">
              {(data as ModelMetrics & { model_type?: string }).model_type ?? 'hybrid'}
            </span>
          )}
        </div>
        <div className="flex items-center gap-2">
          <button
            onClick={() => fetchMetrics(selectedSymbol)}
            disabled={loading}
            className="p-2 rounded-md border border-border hover:bg-secondary transition-colors disabled:opacity-50"
            title="Refresh metrics"
          >
            <RefreshCw className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} />
          </button>
          <StockSelector />
        </div>
      </div>

      {error && <ErrorMessage message={error} onRetry={() => fetchMetrics(selectedSymbol)} />}

      {loading ? (
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          {Array.from({ length: 3 }).map((_, i) => <CardSkeleton key={i} />)}
        </div>
      ) : data && !error ? (
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          className="space-y-4"
        >
          {/* Source indicator */}
          {(data as ModelMetrics & { source?: string }).source === 'live_eval' && (
            <p className="text-xs text-muted-foreground italic">
              ℹ️ Metrics computed live over last 90 days (model was trained before metrics storage was added).
              Retrain to store metrics permanently.
            </p>
          )}
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <div className="bg-card border border-border rounded-lg p-5 space-y-2">
              <MetricExplanation label="RMSE" tooltip="Root Mean Square Error — lower is better. Measures average prediction error magnitude." />
              <p className="text-2xl font-mono font-bold text-foreground">
                {data.rmse < 0 ? 'N/A' : data.rmse.toFixed(4)}
              </p>
              <p className="text-xs text-muted-foreground">
                {data.rmse < 0 ? 'Not available for Transformer (scaled output)' : 'Lower = more accurate'}
              </p>
            </div>
            <div className="bg-card border border-border rounded-lg p-5 space-y-2">
              <MetricExplanation label="MAE" tooltip="Mean Absolute Error — average absolute difference between predicted and actual values." />
              <p className="text-2xl font-mono font-bold text-foreground">
                {data.mae < 0 ? 'N/A' : data.mae.toFixed(4)}
              </p>
              <p className="text-xs text-muted-foreground">
                {data.mae < 0 ? 'Not available for Transformer (scaled output)' : 'Average prediction error'}
              </p>
            </div>
            <div className="bg-card border border-border rounded-lg p-5 space-y-2">
              <MetricExplanation label="Directional Accuracy" tooltip="Percentage of times the model correctly predicted the price direction (up or down)." />
              <p className={`text-2xl font-mono font-bold ${data.directional_accuracy >= 0.55 ? 'text-gain' : data.directional_accuracy >= 0.5 ? 'text-foreground' : 'text-loss'}`}>
                {(data.directional_accuracy * 100).toFixed(1)}%
              </p>
              <p className="text-xs text-muted-foreground">
                {data.directional_accuracy >= 0.55 ? 'Strong — above baseline' : data.directional_accuracy >= 0.5 ? 'At baseline (50%)' : 'Below baseline'}
              </p>
            </div>
          </div>
        </motion.div>
      ) : !error ? (
        <div className="text-center text-muted-foreground py-10 text-sm">
          Select a symbol with a trained model to view metrics.
        </div>
      ) : null}
    </div>
  );
};

export default Metrics;
