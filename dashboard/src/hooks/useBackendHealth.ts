/**
 * useBackendHealth
 *
 * Periodically pings GET /health to surface backend connectivity issues
 * in the UI (e.g. a "Backend offline" banner).
 *
 * Returns:
 *  - isOnline: true when /health responds OK
 *  - availableSymbols: list of symbols with data files on the server
 *  - error: last error message if backend is unreachable
 */

import { useState, useEffect, useRef } from "react";
import { stockApi } from "@/services/api";

const HEALTH_CHECK_INTERVAL_MS = 30_000; // every 30 s

export function useBackendHealth() {
  const [isOnline, setIsOnline] = useState<boolean | null>(null); // null = unknown
  const [availableSymbols, setAvailableSymbols] = useState<string[]>([]);
  const [error, setError] = useState<string | null>(null);
  const timerRef = useRef<ReturnType<typeof setInterval> | null>(null);

  const check = async () => {
    try {
      const res = await stockApi.healthCheck();
      setIsOnline(res.status === "ok");
      setAvailableSymbols(res.available_symbols ?? []);
      setError(null);
    } catch (err) {
      setIsOnline(false);
      setError(
        err instanceof Error
          ? err.message
          : "Backend unreachable — start FastAPI first."
      );
    }
  };

  useEffect(() => {
    check(); // immediate check on mount
    timerRef.current = setInterval(check, HEALTH_CHECK_INTERVAL_MS);
    return () => {
      if (timerRef.current) clearInterval(timerRef.current);
    };
  }, []);

  return { isOnline, availableSymbols, error };
}
