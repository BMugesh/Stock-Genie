import { useQuery } from '@tanstack/react-query';
import { useStore } from '@/store/useStore';
import { stockApi } from '@/services/api';

const PREDICTION_DAYS = 7;

export function usePredictions() {
  const selectedSymbol = useStore((s) => s.selectedSymbol);

  const query = useQuery({
    queryKey: ['predictions', selectedSymbol],
    queryFn: () => stockApi.getDailyPredictions(selectedSymbol, PREDICTION_DAYS),
    staleTime: 60_000, // 1 minute fresh
    enabled: !!selectedSymbol,
  });

  return {
    data: query.data || [],
    loading: query.isLoading,
    error: query.error ? query.error.message : null,
    refresh: query.refetch,
    dataUpdatedAt: query.dataUpdatedAt
  };
}
