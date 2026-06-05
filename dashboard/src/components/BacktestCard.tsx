import React from 'react';
import { useQuery } from '@tanstack/react-query';
import { FlaskConical, TrendingUp, TrendingDown, Info } from 'lucide-react';
import { stockApi, type BacktestResult } from '@/services/api';
import { useStore } from '@/store/useStore';

interface Props {
  days?: number;
}

/**
 * BacktestCard
 *
 * Displays a trust-building summary of the model's historical performance:
 *   "Model correctly predicted direction X% of the time over the last N days."
 *
 * ⚠️ This is a paper simulation — no real money is committed.
 */
const BacktestCard: React.FC<Props> = ({ days = 180 }) => {
  const selectedSymbol = useStore((s) => s.selectedSymbol);

  const { data, isLoading, isError, error } = useQuery<BacktestResult, Error>({
    queryKey: ['backtest', selectedSymbol, days],
    queryFn: () => stockApi.getBacktest(selectedSymbol, days),
    staleTime: 5 * 60_000,   // 5 minutes
    retry: 1,
  });

  const returnPct = data ? (data.cumulative_return * 100).toFixed(1) : null;
  const accuracyPct = data ? (data.directional_accuracy * 100).toFixed(0) : null;
  const isPositive = data ? data.cumulative_return >= 0 : null;

  return (
    <div className="bg-card border border-border rounded-lg p-5 space-y-3">
      {/* Header */}
      <div className="flex items-center gap-2">
        <FlaskConical className="h-4 w-4 text-primary" />
        <h3 className="text-sm font-semibold text-foreground">Model Backtest</h3>
        <span className="text-xs text-muted-foreground ml-auto">Last {days} days</span>
      </div>

      {/* Body */}
      {isLoading && (
        <div className="animate-pulse space-y-2">
          <div className="h-6 bg-secondary rounded w-1/2" />
          <div className="h-4 bg-secondary rounded w-3/4" />
        </div>
      )}

      {isError && (
        <p className="text-xs text-muted-foreground italic">
          {(error as Error)?.message?.includes('No trained model')
            ? 'Train a model first to see backtest results.'
            : 'Backtest unavailable.'}
        </p>
      )}

      {data && (
        <div className="space-y-2">
          {/* Cumulative return */}
          <div className="flex items-baseline gap-1">
            {isPositive ? (
              <TrendingUp className="h-4 w-4 text-gain shrink-0" />
            ) : (
              <TrendingDown className="h-4 w-4 text-loss shrink-0" />
            )}
            <span
              className={`text-2xl font-mono font-bold ${
                isPositive ? 'text-gain' : 'text-loss'
              }`}
            >
              {isPositive ? '+' : ''}{returnPct}%
            </span>
            <span className="text-xs text-muted-foreground">simulated return</span>
          </div>

          {/* Directional accuracy */}
          <div className="flex items-center gap-2">
            <div className="flex-1 h-1.5 bg-secondary rounded-full overflow-hidden">
              <div
                className="h-full bg-primary rounded-full transition-all"
                style={{ width: `${accuracyPct}%` }}
              />
            </div>
            <span className="text-xs font-mono font-semibold">{accuracyPct}%</span>
            <span className="text-xs text-muted-foreground">directional accuracy</span>
          </div>

          <p className="text-xs text-muted-foreground">
            {data.correct_predictions} / {data.days_tested} correct predictions
          </p>
        </div>
      )}

      {/* Disclaimer */}
      <div className="flex items-start gap-1.5 pt-1 border-t border-border/50">
        <Info className="h-3 w-3 text-muted-foreground shrink-0 mt-0.5" />
        <p className="text-xs text-muted-foreground leading-snug">
          Paper simulation only. Past model performance does not guarantee future results.
        </p>
      </div>
    </div>
  );
};

export default BacktestCard;
