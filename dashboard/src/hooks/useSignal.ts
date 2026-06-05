/**
 * useSignal Hook
 * React hook for fetching and managing trading signals
 */

import { useState, useCallback, useEffect } from "react";
import { useErrorLogger } from "./useErrorLogger";

export interface SignalRequest {
  symbol: string;
  predicted_price: number;
  current_price: number;
  prediction_confidence: number;
  volatility: number;
  historical_volatility_pct?: number;
}

export interface TradingSignalData {
  symbol: string;
  signal: {
    signal: "buy" | "sell" | "hold" | "neutral";
    confidence: number;
    strength: number;
    predicted_return: number;
    reason: string;
  };
  risk: {
    volatility_risk: number;
    prediction_uncertainty: number;
    overall_risk: number;
    risk_level: "very_low" | "low" | "medium" | "high" | "very_high";
  };
  quality: number;
  action: string;
  position_size: number;
  stop_loss_pct: number;
  take_profit_pct: number;
  timestamp: string;
}

export interface SignalMetrics {
  total_signals: number;
  win_rate: number;
  avg_return: number;
  max_drawdown: number;
  sharpe_ratio: number;
}

export interface UseSignalOptions {
  autoFetch?: boolean;
  cacheTime?: number;
  onError?: (error: Error) => void;
  apiUrl?: string;
}

export interface UseSignalReturn {
  // State
  signal: TradingSignalData | null;
  signals: TradingSignalData[];
  metrics: SignalMetrics | null;
  loading: boolean;
  error: Error | null;

  // Methods
  generateSignal: (request: SignalRequest) => Promise<TradingSignalData | null>;
  generateBatch: (requests: SignalRequest[]) => Promise<TradingSignalData[]>;
  evaluateSignals: (symbol: string, days?: number) => Promise<SignalMetrics | null>;
  getDecisionFramework: () => Promise<any>;
  getRecommendations: () => Promise<any>;
  clearCache: () => void;

  // Utilities
  isHighQuality: (signal: TradingSignalData | null) => boolean;
  shouldExecute: (signal: TradingSignalData | null) => boolean;
  getRiskDescription: (riskLevel: string) => string;
}

const SIGNAL_CACHE_TIME = 60000; // 1 minute

/**
 * Hook for managing trading signals
 *
 * Usage:
 * ```tsx
 * const { generateSignal, signal, loading } = useSignal();
 *
 * const handleGenerateSignal = async () => {
 *   const result = await generateSignal({
 *     symbol: "AAPL",
 *     predicted_price: 150.5,
 *     current_price: 145.0,
 *     prediction_confidence: 0.85,
 *     volatility: 0.018
 *   });
 *
 *   if (result) {
 *     console.log("Signal:", result.action);
 *   }
 * };
 * ```
 */
export function useSignal(options?: UseSignalOptions): UseSignalReturn {
  const {
    autoFetch = false,
    cacheTime = SIGNAL_CACHE_TIME,
    onError,
    apiUrl = "/api",
  } = options || {};

  const { logError } = useErrorLogger({ componentName: "useSignal" });

  // State
  const [signal, setSignal] = useState<TradingSignalData | null>(null);
  const [signals, setSignals] = useState<TradingSignalData[]>([]);
  const [metrics, setMetrics] = useState<SignalMetrics | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<Error | null>(null);

  // Cache
  const [cache, setCache] = useState<Map<string, { data: any; timestamp: number }>>(
    new Map()
  );

  /**
   * Check if cache is valid
   */
  const isCacheValid = useCallback(
    (key: string): boolean => {
      const cached = cache.get(key);
      if (!cached) return false;

      const age = Date.now() - cached.timestamp;
      return age < cacheTime;
    },
    [cache, cacheTime]
  );

  /**
   * Get cached data
   */
  const getCached = useCallback(
    (key: string): any | null => {
      if (isCacheValid(key)) {
        return cache.get(key)?.data;
      }
      return null;
    },
    [cache, isCacheValid]
  );

  /**
   * Set cache
   */
  const setCached = useCallback((key: string, data: any) => {
    setCache((prev) => {
      const newCache = new Map(prev);
      newCache.set(key, { data, timestamp: Date.now() });
      return newCache;
    });
  }, []);

  /**
   * Generate single signal
   */
  const generateSignal = useCallback(
    async (request: SignalRequest): Promise<TradingSignalData | null> => {
      const cacheKey = `signal_${request.symbol}`;
      const cached = getCached(cacheKey);

      if (cached) {
        setSignal(cached);
        return cached;
      }

      setLoading(true);
      setError(null);

      try {
        const response = await fetch(`${apiUrl}/signal/generate`, {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
          },
          body: JSON.stringify(request),
        });

        if (!response.ok) {
          throw new Error(`Signal generation failed: ${response.statusText}`);
        }

        const data: TradingSignalData = await response.json();
        setSignal(data);
        setCached(cacheKey, data);

        return data;
      } catch (err) {
        const error = err instanceof Error ? err : new Error(String(err));
        setError(error);
        logError("Failed to generate signal", err as Error, { symbol: request.symbol });
        onError?.(error);
        return null;
      } finally {
        setLoading(false);
      }
    },
    [apiUrl, getCached, setCached, logError, onError]
  );

  /**
   * Generate multiple signals in batch
   */
  const generateBatch = useCallback(
    async (requests: SignalRequest[]): Promise<TradingSignalData[]> => {
      setLoading(true);
      setError(null);

      try {
        const response = await fetch(`${apiUrl}/signal/batch`, {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
          },
          body: JSON.stringify(requests),
        });

        if (!response.ok) {
          throw new Error(`Batch signal generation failed: ${response.statusText}`);
        }

        const result = await response.json();
        const signalList = result.signals || [];

        setSignals(signalList);
        setCached("signals_batch", signalList);

        return signalList;
      } catch (err) {
        const error = err instanceof Error ? err : new Error(String(err));
        setError(error);
        logError("Failed to generate batch signals", err as Error, {
          count: requests.length,
        });
        onError?.(error);
        return [];
      } finally {
        setLoading(false);
      }
    },
    [apiUrl, setCached, logError, onError]
  );

  /**
   * Evaluate signal performance
   */
  const evaluateSignals = useCallback(
    async (symbol: string, days: number = 30): Promise<SignalMetrics | null> => {
      const cacheKey = `metrics_${symbol}_${days}d`;
      const cached = getCached(cacheKey);

      if (cached) {
        setMetrics(cached);
        return cached;
      }

      setLoading(true);
      setError(null);

      try {
        const response = await fetch(
          `${apiUrl}/signal/evaluate?symbol=${symbol}&days=${days}`
        );

        if (!response.ok) {
          throw new Error(`Signal evaluation failed: ${response.statusText}`);
        }

        const data: SignalMetrics = await response.json();
        setMetrics(data);
        setCached(cacheKey, data);

        return data;
      } catch (err) {
        const error = err instanceof Error ? err : new Error(String(err));
        setError(error);
        logError("Failed to evaluate signals", err as Error, { symbol, days });
        onError?.(error);
        return null;
      } finally {
        setLoading(false);
      }
    },
    [apiUrl, getCached, setCached, logError, onError]
  );

  /**
   * Get decision framework
   */
  const getDecisionFramework = useCallback(async () => {
    const cacheKey = "decision_framework";
    const cached = getCached(cacheKey);

    if (cached) return cached;

    try {
      const response = await fetch(`${apiUrl}/signal/decision-framework`);

      if (!response.ok) {
        throw new Error("Failed to fetch decision framework");
      }

      const data = await response.json();
      setCached(cacheKey, data);
      return data;
    } catch (err) {
      logError("Failed to get decision framework", err as Error);
      return null;
    }
  }, [apiUrl, getCached, setCached, logError]);

  /**
   * Get recommendation logic
   */
  const getRecommendations = useCallback(async () => {
    const cacheKey = "recommendations";
    const cached = getCached(cacheKey);

    if (cached) return cached;

    try {
      const response = await fetch(`${apiUrl}/signal/recommendation`);

      if (!response.ok) {
        throw new Error("Failed to fetch recommendations");
      }

      const data = await response.json();
      setCached(cacheKey, data);
      return data;
    } catch (err) {
      logError("Failed to get recommendations", err as Error);
      return null;
    }
  }, [apiUrl, getCached, setCached, logError]);

  /**
   * Clear all cached data
   */
  const clearCache = useCallback(() => {
    setCache(new Map());
    setSignal(null);
    setSignals([]);
    setMetrics(null);
  }, []);

  /**
   * Utility: Check if signal quality is high
   */
  const isHighQuality = useCallback((sig: TradingSignalData | null): boolean => {
    return sig ? sig.quality > 0.75 : false;
  }, []);

  /**
   * Utility: Check if should execute signal
   */
  const shouldExecute = useCallback((sig: TradingSignalData | null): boolean => {
    if (!sig) return false;
    return sig.quality > 0.5 && sig.risk.overall_risk < 80;
  }, []);

  /**
   * Utility: Get risk description
   */
  const getRiskDescription = useCallback((riskLevel: string): string => {
    const descriptions = {
      very_low: "Very low risk - Safe to trade",
      low: "Low risk - Favorable conditions",
      medium: "Medium risk - Proceed with caution",
      high: "High risk - Consider reducing position",
      very_high: "Very high risk - Avoid trading",
    };

    return descriptions[riskLevel as keyof typeof descriptions] || "Unknown risk level";
  }, []);

  return {
    // State
    signal,
    signals,
    metrics,
    loading,
    error,

    // Methods
    generateSignal,
    generateBatch,
    evaluateSignals,
    getDecisionFramework,
    getRecommendations,
    clearCache,

    // Utilities
    isHighQuality,
    shouldExecute,
    getRiskDescription,
  };
}

export default useSignal;
