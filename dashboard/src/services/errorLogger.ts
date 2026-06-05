/**
 * Error Logging Service
 * Captures and reports errors from frontend to backend
 */

export interface ErrorLog {
  id: string;
  timestamp: string;
  level: "error" | "warning" | "info";
  message: string;
  stack?: string;
  context?: Record<string, any>;
  userAgent?: string;
  url?: string;
  component?: string;
  userId?: string;
}

export interface ErrorReport {
  errors: ErrorLog[];
  batchId: string;
  timestamp: string;
  sessionId: string;
}

class ErrorLoggerService {
  private errors: ErrorLog[] = [];
  private batchSize = 10;
  private flushInterval = 30000; // 30 seconds
  private sessionId: string;
  private apiUrl: string;
  private flushTimer: NodeJS.Timeout | null = null;
  private isOnline = navigator.onLine;

  constructor(apiUrl: string = "/api") {
    this.apiUrl = apiUrl;
    this.sessionId = this.generateSessionId();
    this.setupEventListeners();
    this.setupGlobalErrorHandler();
    this.startFlushTimer();
  }

  private generateSessionId(): string {
    return `session_${Date.now()}_${Math.random().toString(36).substr(2, 9)}`;
  }

  private setupEventListeners() {
    // Handle online/offline status
    window.addEventListener("online", () => {
      this.isOnline = true;
      this.flush();
    });
    
    window.addEventListener("offline", () => {
      this.isOnline = false;
    });

    // Handle unhandled promise rejections
    window.addEventListener("unhandledrejection", (event) => {
      this.log("error", "Unhandled Promise Rejection", {
        reason: event.reason,
        promise: event.promise,
      });
    });
  }

  private setupGlobalErrorHandler() {
    // Capture global errors
    window.addEventListener("error", (event) => {
      this.log("error", event.message, {
        filename: event.filename,
        lineno: event.lineno,
        colno: event.colno,
        stack: event.error?.stack,
      });
    });
  }

  private startFlushTimer() {
    this.flushTimer = setInterval(() => {
      if (this.errors.length > 0) {
        this.flush();
      }
    }, this.flushInterval);
  }

  /**
   * Log an error
   */
  logError(message: string, error: any, context?: Record<string, any>) {
    this.log("error", message, {
      ...context,
      stack: error?.stack,
      errorName: error?.name,
      errorMessage: error?.message,
    });
  }

  /**
   * Log a warning
   */
  logWarning(message: string, context?: Record<string, any>) {
    this.log("warning", message, context);
  }

  /**
   * Log info message
   */
  logInfo(message: string, context?: Record<string, any>) {
    this.log("info", message, context);
  }

  /**
   * Log a component error
   */
  logComponentError(
    component: string,
    message: string,
    error: any,
    context?: Record<string, any>
  ) {
    this.log("error", message, {
      component,
      ...context,
      stack: error?.stack,
    });
  }

  /**
   * Log training error
   */
  logTrainingError(
    symbol: string,
    epoch: number,
    error: any,
    context?: Record<string, any>
  ) {
    this.log("error", `Training error for ${symbol} at epoch ${epoch}`, {
      symbol,
      epoch,
      ...context,
      stack: error?.stack,
    });
  }

  /**
   * Log API error
   */
  logAPIError(
    method: string,
    endpoint: string,
    status: number,
    error: any,
    context?: Record<string, any>
  ) {
    this.log("error", `API error: ${method} ${endpoint}`, {
      method,
      endpoint,
      status,
      ...context,
      stack: error?.stack,
    });
  }

  /**
   * Internal log function
   */
  private log(
    level: "error" | "warning" | "info",
    message: string,
    context?: Record<string, any>
  ) {
    const errorLog: ErrorLog = {
      id: `${Date.now()}_${Math.random()}`,
      timestamp: new Date().toISOString(),
      level,
      message,
      context,
      userAgent: navigator.userAgent,
      url: window.location.href,
    };

    this.errors.push(errorLog);

    // Console log for debugging
    console[level](message, context);

    // Flush if batch size reached
    if (this.errors.length >= this.batchSize) {
      this.flush();
    }
  }

  /**
   * Send logs to backend
   */
  async flush() {
    if (this.errors.length === 0 || !this.isOnline) {
      return;
    }

    const batch = this.errors.splice(0, this.batchSize);
    const report: ErrorReport = {
      errors: batch,
      batchId: `batch_${Date.now()}`,
      timestamp: new Date().toISOString(),
      sessionId: this.sessionId,
    };

    try {
      const response = await fetch(`${this.apiUrl}/logs/errors`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify(report),
      });

      if (!response.ok) {
        // Re-queue errors if backend failed
        this.errors.unshift(...batch);
      }
    } catch (error) {
      // Network error - re-queue errors
      this.errors.unshift(...batch);
      console.warn("Failed to send error logs to backend");
    }
  }

  /**
   * Get current error count
   */
  getErrorCount(): number {
    return this.errors.length;
  }

  /**
   * Get all logged errors
   */
  getErrors(): ErrorLog[] {
    return [...this.errors];
  }

  /**
   * Clear logged errors
   */
  clear() {
    this.errors = [];
  }

  /**
   * Destroy logger and cleanup
   */
  destroy() {
    if (this.flushTimer) {
      clearInterval(this.flushTimer);
    }
    this.flush();
  }
}

// Create singleton instance
let errorLoggerInstance: ErrorLoggerService | null = null;

export function initializeErrorLogger(apiUrl?: string): ErrorLoggerService {
  if (!errorLoggerInstance) {
    errorLoggerInstance = new ErrorLoggerService(apiUrl);
  }
  return errorLoggerInstance;
}

export function getErrorLogger(): ErrorLoggerService {
  if (!errorLoggerInstance) {
    errorLoggerInstance = new ErrorLoggerService();
  }
  return errorLoggerInstance;
}

export default ErrorLoggerService;
