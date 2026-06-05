import { useQuery } from "@tanstack/react-query";
import { stockApi } from "@/services/api";
import { useStore } from "@/store/useStore";

export function useLatestPrediction() {
  const { selectedSymbol } = useStore();

  const { data, isLoading, error, refetch, dataUpdatedAt } = useQuery({
    queryKey: ["latest_prediction", selectedSymbol],
    queryFn: () => stockApi.getLatestPrediction(selectedSymbol),
    staleTime: 60 * 1000,
    gcTime: 5 * 60 * 1000,
    retry: 1,
  });

  return {
    data: data || null,
    isLoading,
    error: error instanceof Error ? error.message : null,
    refresh: refetch,
    dataUpdatedAt,
  };
}
