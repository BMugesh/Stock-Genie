import React, { useState, useMemo } from 'react';
import { Plus, X, Star, TrendingUp, TrendingDown, Minus, Search } from 'lucide-react';
import { useStore } from '@/store/useStore';
import { useRealtimePrices } from '@/hooks/useRealtimePrices';
import { formatCurrency, formatPercent } from '@/utils/format';
import { usePrefetch } from '@/hooks/usePrefetch';

const Watchlist: React.FC = () => {
  const {
    watchlist, addToWatchlist, removeFromWatchlist,
    symbols, selectedSymbol, setSelectedSymbol, livePrices, timeframe
  } = useStore();

  const { prefetchSymbol } = usePrefetch();

  const [showAdd, setShowAdd] = useState(false);
  const [query, setQuery] = useState('');

  // Subscribe to live prices for all watchlist symbols
  useRealtimePrices(watchlist);

  const availableSymbols = useMemo(() => {
    const q = query.toUpperCase();
    return symbols
      .filter((s) => !watchlist.includes(s))
      .filter((s) => !q || s.includes(q));
  }, [symbols, watchlist, query]);

  const handleAdd = (symbol: string) => {
    addToWatchlist(symbol);
    setQuery('');
    setShowAdd(false);
  };

  return (
    <div className="bg-card border border-border rounded-lg overflow-hidden">
      {/* Header */}
      <div className="flex items-center justify-between px-4 py-3 border-b border-border">
        <div className="flex items-center gap-2">
          <Star className="h-4 w-4 text-[hsl(var(--warning))]" />
          <h3 className="text-sm font-semibold">Watchlist</h3>
          <span className="text-xs text-muted-foreground">({watchlist.length})</span>
        </div>
        <button
          onClick={() => setShowAdd(!showAdd)}
          className="p-1 rounded-md hover:bg-secondary transition-colors text-muted-foreground hover:text-foreground"
        >
          <Plus className="h-4 w-4" />
        </button>
      </div>

      {/* Add symbol search */}
      {showAdd && (
        <div className="p-2 border-b border-border">
          <div className="flex items-center gap-2 px-2 py-1.5 rounded-md bg-secondary">
            <Search className="h-3.5 w-3.5 text-muted-foreground" />
            <input
              autoFocus
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Add symbol..."
              className="bg-transparent text-sm outline-none flex-1 text-foreground placeholder:text-muted-foreground"
            />
          </div>
          {query && (
            <div className="max-h-32 overflow-y-auto mt-1">
              {availableSymbols.slice(0, 8).map((s) => (
                <button
                  key={s}
                  onClick={() => handleAdd(s)}
                  className="w-full text-left px-3 py-1.5 rounded-md text-sm font-mono hover:bg-secondary transition-colors"
                >
                  {s}
                </button>
              ))}
              {availableSymbols.length === 0 && (
                <p className="px-3 py-1.5 text-xs text-muted-foreground">No results</p>
              )}
            </div>
          )}
        </div>
      )}

      {/* Watchlist items */}
      <div className="divide-y divide-border">
        {watchlist.length === 0 ? (
          <div className="px-4 py-6 text-center">
            <p className="text-sm text-muted-foreground">No stocks in watchlist</p>
            <p className="text-xs text-muted-foreground mt-1">Click + to add symbols</p>
          </div>
        ) : (
          watchlist.map((symbol) => {
            const live = livePrices[symbol];
            const isSelected = symbol === selectedSymbol;
            const isUp = live && live.changePercent > 0;
            const isDown = live && live.changePercent < 0;

            return (
              <div
                key={symbol}
                className={`flex items-center justify-between px-4 py-2.5 cursor-pointer transition-colors group ${
                  isSelected ? 'bg-primary/5 border-l-2 border-l-primary' : 'hover:bg-secondary/50 border-l-2 border-l-transparent'
                }`}
                onClick={() => setSelectedSymbol(symbol)}
                onMouseEnter={() => prefetchSymbol(symbol, timeframe)}
              >
                <div className="flex items-center gap-3">
                  <span className="font-mono font-semibold text-sm">{symbol}</span>
                  {live && (
                    <span className="flex items-center gap-0.5">
                      {isUp ? (
                        <TrendingUp className="h-3 w-3 text-[hsl(var(--gain))]" />
                      ) : isDown ? (
                        <TrendingDown className="h-3 w-3 text-[hsl(var(--loss))]" />
                      ) : (
                        <Minus className="h-3 w-3 text-muted-foreground" />
                      )}
                    </span>
                  )}
                </div>
                <div className="flex items-center gap-3">
                  {live ? (
                    <div className="text-right">
                      <p className="text-sm font-mono font-medium">{formatCurrency(live.price)}</p>
                      <p
                        className={`text-xs font-mono ${
                          isUp ? 'text-[hsl(var(--gain))]' : isDown ? 'text-[hsl(var(--loss))]' : 'text-muted-foreground'
                        }`}
                      >
                        {formatPercent(live.changePercent)}
                      </p>
                    </div>
                  ) : (
                    <span className="text-xs text-muted-foreground">--</span>
                  )}
                  <button
                    onClick={(e) => {
                      e.stopPropagation();
                      removeFromWatchlist(symbol);
                    }}
                    className="p-0.5 rounded opacity-0 group-hover:opacity-100 hover:bg-destructive/10 text-muted-foreground hover:text-destructive transition-all"
                  >
                    <X className="h-3.5 w-3.5" />
                  </button>
                </div>
              </div>
            );
          })
        )}
      </div>
    </div>
  );
};

export default React.memo(Watchlist);
