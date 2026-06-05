import React from 'react';
import { TrendingUp, TrendingDown, Minus } from 'lucide-react';
import { useStore } from '@/store/useStore';
import { formatCurrency, formatPercent } from '@/utils/format';

interface Props {
  symbol: string;
  showDetails?: boolean;
}

const LivePriceIndicator: React.FC<Props> = ({ symbol, showDetails = false }) => {
  const livePrice = useStore((s) => s.livePrices[symbol]);

  if (!livePrice) return null;

  const isUp = livePrice.changePercent > 0;
  const isDown = livePrice.changePercent < 0;

  return (
    <div className="flex items-center gap-2">
      <div className="relative flex items-center gap-1">
        <span className="h-2 w-2 rounded-full bg-primary animate-pulse" title="Live" />
        <span className="font-mono font-semibold text-foreground">
          {formatCurrency(livePrice.price)}
        </span>
      </div>
      <span
        className={`flex items-center gap-0.5 text-xs font-medium font-mono ${
          isUp ? 'text-[hsl(var(--gain))]' : isDown ? 'text-[hsl(var(--loss))]' : 'text-muted-foreground'
        }`}
      >
        {isUp ? <TrendingUp className="h-3 w-3" /> : isDown ? <TrendingDown className="h-3 w-3" /> : <Minus className="h-3 w-3" />}
        {formatPercent(livePrice.changePercent)}
      </span>
      {showDetails && (
        <span className="text-xs text-muted-foreground">
          Vol: {(livePrice.volume / 1_000_000).toFixed(1)}M
        </span>
      )}
    </div>
  );
};

export default React.memo(LivePriceIndicator);
