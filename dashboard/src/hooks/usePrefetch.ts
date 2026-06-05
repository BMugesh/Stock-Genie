import { useQueryClient } from "@tanstack/react-query";
import { useCallback } from "react";
import api, { stockApi } from "@/services/api";

export function usePrefetch() {
  const queryClient = useQueryClient();

  const prefetchHistorical = useCallback(
    (symbol: string, timeframe: string) => {
      queryClient.prefetchQuery({
        queryKey: ["historical", symbol, timeframe],
        queryFn: () => stockApi.getHistoricalData(symbol, timeframe),
        staleTime: 5 * 60 * 1000, // 5 mins fresh for prefetched
      });
    },
    [queryClient]
  );

  const prefetchPredictions = useCallback(
    (symbol: string) => {
      queryClient.prefetchQuery({
        queryKey: ["predictions", symbol],
        queryFn: () => stockApi.getDailyPredictions(symbol),
        staleTime: 10 * 60 * 1000, 
      });
    },
    [queryClient]
  );

  const prefetchSymbol = useCallback(
    (symbol: string, currentTimeframe = "3M") => {
      // Prefetch standard data
      prefetchHistorical(symbol, currentTimeframe);
      prefetchPredictions(symbol);
      
      // Opt: Prefetch health/status just in case
      queryClient.prefetchQuery({
        queryKey: ["trainingStatus", symbol],
        queryFn: () => stockApi.getTrainingStatus(symbol),
        staleTime: 30 * 1000, 
      });
    },
    [prefetchHistorical, prefetchPredictions, queryClient]
  );

  return { prefetchHistorical, prefetchPredictions, prefetchSymbol };
}
