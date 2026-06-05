/**
 * Error Logging Hook
 * React hook for easy error logging in components
 */

import { useEffect, useCallback } from "react";
import { getErrorLogger } from "@/services/errorLogger";

export interface UseErrorLoggerOptions {
  componentName?: string;
  enabled?: boolean;
  apiUrl?: string;
}

/**
 * Hook to integrate error logging in React components
 *
 * Usage:
 * ```tsx
 * const { logError, logWarning } = useErrorLogger({ componentName: "Dashboard" });
 *
 * try {
 *   // ... some operation
 * } catch (error) {
 *   logError("Failed to load data", error, { userId: "123" });
 * }
 * ```
 */
export function useErrorLogger(options?: UseErrorLoggerOptions) {
  const { componentName, enabled = true, apiUrl = "/api" } = options || {};

  // Initialize error logger
  const errorLogger = getErrorLogger();

  useEffect(() => {
    // Initialize on mount
    return () => {
      // Cleanup on unmount
    };
  }, []);

  /**
   * Log an error with component context
   */
  const logError = useCallback(
    (message: string, error: any, context?: Record<string, any>) => {
      if (!enabled) return;

      const fullContext = {
        ...context,
        component: componentName,
        timestamp: new Date().toISOString(),
      };

      errorLogger.logComponentError(componentName || "Unknown", message, error, fullContext);
    },
    [componentName, enabled]
  );

  /**
   * Log a warning
   */
  const logWarning = useCallback(
    (message: string, context?: Record<string, any>) => {
      if (!enabled) return;

      const fullContext = {
        ...context,
        component: componentName,
        timestamp: new Date().toISOString(),
      };

      errorLogger.logWarning(message, fullContext);
    },
    [componentName, enabled]
  );

  /**
   * Log info message
   */
  const logInfo = useCallback(
    (message: string, context?: Record<string, any>) => {
      if (!enabled) return;

      const fullContext = {
        ...context,
        component: componentName,
        timestamp: new Date().toISOString(),
      };

      errorLogger.logInfo(message, fullContext);
    },
    [componentName, enabled]
  );

  /**
   * Log API error
   */
  const logAPIError = useCallback(
    (method: string, endpoint: string, status: number, error: any, context?: Record<string, any>) => {
      if (!enabled) return;

      const fullContext = {
        ...context,
        component: componentName,
      };

      errorLogger.logAPIError(method, endpoint, status, error, fullContext);
    },
    [componentName, enabled]
  );

  /**
   * Log training error
   */
  const logTrainingError = useCallback(
    (symbol: string, epoch: number, error: any, context?: Record<string, any>) => {
      if (!enabled) return;

      const fullContext = {
        ...context,
        component: componentName,
      };

      errorLogger.logTrainingError(symbol, epoch, error, fullContext);
    },
    [componentName, enabled]
  );

  /**
   * Wrap async function with error logging
   */
  const withErrorHandling = useCallback(
    async <T,>(
      fn: () => Promise<T>,
      operationName: string,
      context?: Record<string, any>
    ): Promise<T | null> => {
      try {
        return await fn();
      } catch (error) {
        logError(`Failed: ${operationName}`, error, context);
        throw error;
      }
    },
    [logError]
  );

  /**
   * Wrap sync function with error logging
   */
  const withErrorHandlingSync = useCallback(
    <T,>(
      fn: () => T,
      operationName: string,
      context?: Record<string, any>
    ): T | null => {
      try {
        return fn();
      } catch (error) {
        logError(`Failed: ${operationName}`, error, context);
        throw error;
      }
    },
    [logError]
  );

  /**
   * Wrap event handler with error logging
   */
  const withEventErrorHandling = useCallback(
    (handler: (event: any) => void, eventName: string) => {
      return (event: any) => {
        try {
          handler(event);
        } catch (error) {
          logError(`Event handler error (${eventName})`, error);
        }
      };
    },
    [logError]
  );

  /**
   * Get current logger info
   */
  const getLoggerInfo = useCallback(() => {
    return {
      enabled,
      componentName,
      errorCount: errorLogger.getErrorCount(),
      sessionId: errorLogger["sessionId"],
    };
  }, [enabled, componentName, errorLogger]);

  return {
    logError,
    logWarning,
    logInfo,
    logAPIError,
    logTrainingError,
    withErrorHandling,
    withErrorHandlingSync,
    withEventErrorHandling,
    getLoggerInfo,
  };
}

/**
 * Higher-order component for class components
 */
export function withErrorLogging<P extends object>(
  Component: React.ComponentType<P & { errorLogger: ReturnType<typeof useErrorLogger> }>,
  displayName?: string
) {
  const Wrapped = (props: P) => {
    const errorLogger = useErrorLogger({
      componentName: displayName || Component.displayName || Component.name,
    });

    return <Component {...props} errorLogger={errorLogger} />;
  };

  Wrapped.displayName = `withErrorLogging(${displayName || Component.displayName || Component.name})`;

  return Wrapped;
}

export default useErrorLogger;
