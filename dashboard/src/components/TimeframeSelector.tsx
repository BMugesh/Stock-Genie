import React from 'react';
import { useStore } from '@/store/useStore';

const timeframes = ['1D', '1M', '3M', '6M', '1Y', 'MAX'];

const TimeframeSelector: React.FC = () => {
  const { timeframe, setTimeframe } = useStore();

  return (
    <div className="flex items-center gap-1 bg-secondary rounded-md p-0.5">
      {timeframes.map((tf) => (
        <button
          key={tf}
          onClick={() => setTimeframe(tf)}
          className={`px-3 py-1 text-xs font-medium rounded transition-colors ${
            tf === timeframe
              ? 'bg-primary text-primary-foreground'
              : 'text-muted-foreground hover:text-foreground'
          }`}
        >
          {tf}
        </button>
      ))}
    </div>
  );
};

export default React.memo(TimeframeSelector);
