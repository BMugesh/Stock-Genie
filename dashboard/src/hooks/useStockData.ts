import { useQuery, useQueryClient } from '@tanstack/react-query';
import { useStore } from '@/store/useStore';
import { stockApi } from '@/services/api';
import { useEffect } from 'react';

/**
 * useStockData hooks powered by React Query.
 * Replaces manual Zustand logic.
 * Provides deduplication, retries, proper loading states, and caching.
 */

// 1. Fetch available symbols
export function useSymbols() {
  const setSymbols = useStore((s) => s.setSymbols);
  
  const query = useQuery({
    queryKey: ['symbols'],
    queryFn: stockApi.getSupportedSymbols,
    staleTime: Infinity, // Symbols rarely change during a session
  });

  // Sync to Zustand just for UI convenience (StockSelector)
  useEffect(() => {
    if (query.data) {
      setSymbols(query.data);
    }
  }, [query.data, setSymbols]);

  return query;
}

// 2. Fetch historical data for a symbol/timeframe
export function useStockData() {
  const selectedSymbol = useStore((s) => s.selectedSymbol);
  const timeframe = useStore((s) => s.timeframe);

  // We depend on useSymbols just so they load, but we don't strictly need the return
  useSymbols(); 

  const query = useQuery({
    queryKey: ['historical', selectedSymbol, timeframe],
    queryFn: () => stockApi.getHistoricalData(selectedSymbol, timeframe),
    staleTime: 60_000, // 1 minute fresh
    // Only fetch if we have a symbol
    enabled: !!selectedSymbol,
  });

  return {
    data: query.data || [],
    isLoading: query.isLoading,
    error: query.error ? query.error.message : null,
    refresh: query.refetch,
    dataUpdatedAt: query.dataUpdatedAt
  };
}

// 3. Helper to prefetch a symbol (used in hover states)
export function usePrefetchStock() {
  const queryClient = useQueryClient();
  const timeframe = useStore((s) => s.timeframe);

  return (symbol: string) => {
    queryClient.prefetchQuery({
      queryKey: ['historical', symbol, timeframe],
      queryFn: () => stockApi.getHistoricalData(symbol, timeframe),
      staleTime: 60_000,
    });
    queryClient.prefetchQuery({
      queryKey: ['predictions', symbol],
      queryFn: () => stockApi.getDailyPredictions(symbol, 7),
      staleTime: 60_000,
    });
  };
}
