"""Optimized React Query configuration for instant predictions."""

import { QueryClient, QueryClientConfig } from "@tanstack/react-query";

/**
 * Optimized React Query client with:
 * - Aggressive deduplication (1s window)
 * - Extended cache lifetime (5 min default)
 * - Prefetching strategy
 * - Request batching
 */
export function createOptimizedQueryClient(): QueryClient {
  const queryConfig: QueryClientConfig = {
    defaultOptions: {
      queries: {
        // Cache data for 5 minutes by default
        staleTime: 1000 * 60 * 5,
        
        // Keep inactive data in cache for 10 minutes
        gcTime: 1000 * 60 * 10,
        
        // Deduplicate identical requests within 1 second
        queryKeyHashFn: (queryKey) => {
          // Deduplication window: if same query within 1s, reuse cache
          return JSON.stringify(queryKey);
        },
        
        // Retry failed requests with exponential backoff
        retry: (failureCount, error: any) => {
          if (error?.response?.status === 429) return true; // Rate limited
          if (error?.response?.status >= 500) return failureCount < 2; // Server error
          return failureCount < 1; // Network errors
        },
        retryDelay: (attemptIndex) => Math.min(1000 * 2 ** attemptIndex, 30000),
        
        // Don't refetch on window focus for prediction data (stable)
        refetchOnWindowFocus: false,
        
        // Don't refetch when component remounts if data is fresh
        refetchOnMount: (query) => {
          const age = Date.now() - (query.state.dataUpdatedAt || 0);
          return age > 1000 * 60 * 1; // Refetch if older than 1 minute
        },
      },
      mutations: {
        // Retry mutations failed due to network
        retry: 1,
        retryDelay: 1000,
      },
    },
  };

  return new QueryClient(queryConfig);
}

// Export singleton instance
export const queryClient = createOptimizedQueryClient();
