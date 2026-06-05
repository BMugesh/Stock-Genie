import React, { useMemo } from 'react';
import { DollarSign, TrendingUp, TrendingDown, BarChart2, Activity } from 'lucide-react';
import { DataSourceBadge } from '@/components/Trust/DataSourceBadge';
import StockSelector from '@/components/StockSelector';
import CandlestickChart from '@/components/CandlestickChart';
import TimeframeSelector from '@/components/TimeframeSelector';
import MetricCard from '@/components/MetricCard';
import LastUpdated from '@/components/LastUpdated';
import ErrorMessage from '@/components/ErrorMessage';
import LivePriceIndicator from '@/components/LivePriceIndicator';
import Watchlist from '@/components/Watchlist';
import { CardSkeleton, ChartSkeleton } from '@/components/Skeleton';
import { SignalCard } from '@/components/Decision/SignalCard';
import BacktestCard from '@/components/BacktestCard';
import { useStockData } from '@/hooks/useStockData';
import { useLatestPrediction } from '@/hooks/useLatestPrediction';
import { useRealtimePrices } from '@/hooks/useRealtimePrices';
import { useStore } from '@/store/useStore';
import { formatCurrency, formatVolume, formatPercent } from '@/utils/format';

const Dashboard: React.FC = () => {
  const { data, isLoading, error, refresh, dataUpdatedAt } = useStockData();
  const { data: predictionData, isLoading: predictionLoading } = useLatestPrediction();
  const { selectedSymbol } = useStore();

  // Subscribe to real-time prices for the selected symbol
  useRealtimePrices([selectedSymbol]);

  const metrics = useMemo(() => {
    if (data.length === 0) return null;
    const latest = data[data.length - 1];
    const prev = data.length > 1 ? data[data.length - 2] : latest;
    const change = ((latest.close - prev.close) / prev.close) * 100;
    const highs = data.map((d) => d.high);
    const lows = data.map((d) => d.low);
    const closes = data.map((d) => d.close);
    const mean = closes.reduce((a, b) => a + b, 0) / closes.length;
    const variance = closes.reduce((a, b) => a + Math.pow(b - mean, 2), 0) / closes.length;
    const volatility = (Math.sqrt(variance) / mean) * 100;

    return {
      price: latest.close,
      change,
      high: Math.max(...highs),
      low: Math.min(...lows),
      volume: latest.volume,
      volatility,
    };
  }, [data]);

  return (
    <div className="flex gap-6">
      {/* Main content */}
      <div className="flex-1 min-w-0 space-y-6">
        {/* Header */}
        <div className="flex flex-col sm:flex-row sm:items-start justify-between gap-4">
          <div className="flex items-start gap-4">
            <StockSelector />
            <div className="flex flex-col gap-1.5">
              <div className="flex items-center gap-3">
                <h1 className="text-2xl font-bold tracking-tight">{selectedSymbol}</h1>
                <LivePriceIndicator symbol={selectedSymbol} showDetails />
              </div>
              <div className="flex items-center gap-3 flex-wrap">
                <DataSourceBadge />
                <LastUpdated timestamp={dataUpdatedAt} />
              </div>
            </div>
          </div>
          <TimeframeSelector />
        </div>

        {error && <ErrorMessage message={error} onRetry={refresh} />}

        {/* Signal Card injected dynamically if prediction is available */}
        <div className="mb-4">
          <SignalCard data={predictionData} isLoading={predictionLoading} />
        </div>

        {/* Metrics */}
        <div className="grid grid-cols-2 lg:grid-cols-5 gap-3">
          {isLoading || !metrics ? (
            Array.from({ length: 5 }).map((_, i) => <CardSkeleton key={i} />)
          ) : (
            <>
              <MetricCard
                label="Price"
                value={formatCurrency(metrics.price)}
                icon={DollarSign}
                subtitle={formatPercent(metrics.change)}
                trend={metrics.change >= 0 ? 'up' : 'down'}
              />
              <MetricCard
                label="Day High"
                value={formatCurrency(metrics.high)}
                icon={TrendingUp}
                trend="up"
              />
              <MetricCard
                label="Day Low"
                value={formatCurrency(metrics.low)}
                icon={TrendingDown}
                trend="down"
              />
              <MetricCard
                label="Volume"
                value={formatVolume(metrics.volume)}
                icon={BarChart2}
              />
              <MetricCard
                label="Volatility"
                value={`${metrics.volatility.toFixed(2)}%`}
                icon={Activity}
                trend={metrics.volatility > 3 ? 'down' : 'neutral'}
              />
            </>
          )}
        </div>

        {/* Chart */}
        <div className="bg-card border border-border rounded-lg p-4">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-sm font-medium text-muted-foreground">Price Chart</h2>
            <span className="text-xs text-muted-foreground">Source: Yahoo Finance</span>
          </div>
          {isLoading ? <ChartSkeleton /> : <CandlestickChart data={data} />}
        </div>
      </div>

      {/* Watchlist sidebar */}
      <div className="hidden lg:block w-72 flex-shrink-0">
        <div className="sticky top-20 space-y-4">
          <Watchlist />
          <BacktestCard days={180} />
        </div>
      </div>
    </div>
  );
};

export default Dashboard;
