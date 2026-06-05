import React, { useState, useMemo, useCallback, useRef, useEffect } from 'react';
import { Search, ChevronDown } from 'lucide-react';
import { useStore } from '@/store/useStore';
import { useSymbols, usePrefetchStock } from '@/hooks/useStockData';

const StockSelector: React.FC = () => {
  const { selectedSymbol, setSelectedSymbol } = useStore();
  
  // Use React Query for symbols (auto-dedupes and shares state)
  const { data: symbols = [] } = useSymbols();
  const prefetchStock = usePrefetchStock();

  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState('');
  const ref = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);

  const filtered = useMemo(() => {
    if (!query) return symbols;
    const q = query.toUpperCase();
    return symbols.filter((s) => s.includes(q));
  }, [symbols, query]);

  const handleSelect = useCallback((symbol: string) => {
    setSelectedSymbol(symbol);
    setOpen(false);
    setQuery('');
  }, [setSelectedSymbol]);

  useEffect(() => {
    if (open) inputRef.current?.focus();
  }, [open]);

  useEffect(() => {
    const handler = (e: MouseEvent) => {
      if (ref.current && !ref.current.contains(e.target as Node)) setOpen(false);
    };
    document.addEventListener('mousedown', handler);
    return () => document.removeEventListener('mousedown', handler);
  }, []);

  return (
    <div ref={ref} className="relative">
      <button
        onClick={() => setOpen(!open)}
        className="flex items-center gap-2 px-3 py-2 rounded-md bg-secondary border border-border hover:bg-secondary/80 transition-colors min-w-[140px]"
      >
        <span className="font-mono font-semibold text-sm">{selectedSymbol}</span>
        <ChevronDown className="h-4 w-4 text-muted-foreground ml-auto" />
      </button>

      {open && (
        <div className="absolute top-full mt-1 left-0 w-64 bg-popover border border-border rounded-lg shadow-xl z-50 animate-fade-in">
          <div className="p-2 border-b border-border">
            <div className="flex items-center gap-2 px-2 py-1 rounded-md bg-secondary">
              <Search className="h-4 w-4 text-muted-foreground" />
              <input
                ref={inputRef}
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="Search symbol..."
                className="bg-transparent text-sm outline-none flex-1 text-foreground placeholder:text-muted-foreground"
              />
            </div>
          </div>
          <div className="max-h-60 overflow-y-auto p-1">
            {filtered.length === 0 ? (
              <div className="px-3 py-2 text-sm text-muted-foreground">No results</div>
            ) : (
              filtered.map((symbol) => (
                <button
                  key={symbol}
                  onClick={() => handleSelect(symbol)}
                  onMouseEnter={() => prefetchStock(symbol)}
                  onFocus={() => prefetchStock(symbol)}
                  className={`w-full text-left px-3 py-2 rounded-md text-sm font-mono transition-colors ${
                    symbol === selectedSymbol
                      ? 'bg-primary/10 text-primary'
                      : 'hover:bg-secondary text-foreground'
                  }`}
                >
                  {symbol}
                </button>
              ))
            )}
          </div>
        </div>
      )}
    </div>
  );
};

export default React.memo(StockSelector);
