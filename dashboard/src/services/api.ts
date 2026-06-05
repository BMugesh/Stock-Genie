/**
 * ─── StockGenie API Service ─────────────────────────────────────────────────
 *
 * Single source of truth for all backend communication.
 *
 * Architecture decisions:
 *  - Axios instance with base URL, timeout, and exponential-backoff retry.
 *  - Request/response interceptors for logging and normalised error handling.
 *  - All public methods are typed end-to-end — no `any` leaks.
 *  - Backend response envelopes (e.g. {symbol, historical: [...]}) are
 *    unwrapped here so callers always receive clean domain objects.
 */

import axios, {
  type AxiosError,
  type AxiosInstance,
  type AxiosRequestConfig,
  type InternalAxiosRequestConfig,
} from "axios";

// ─── Environment ──────────────────────────────────────────────────────────────
const API_BASE_URL =
  import.meta.env.VITE_API_URL || "http://localhost:8000";

// ─── Domain Types ─────────────────────────────────────────────────────────────

/** One OHLCV candle returned by GET /historical */
export interface OHLCVData {
  date: string;
  open: number;
  high: number;
  low: number;
  close: number;
  volume: number;
}

/** One daily price forecast returned by GET /daily_predictions */
export interface Prediction {
  day: number;
  date: string;
  predicted_price: number;
  message?: string;
  confidence?: number;
  trend: "UP" | "DOWN";
}

export interface PredictionData {
  symbol: string;
  next_price: number;
  trend: "UP" | "DOWN";
  message?: string;
  confidence?: number;
  current_price: number;
  price_change_pct: number;
  signal?: {
    action: "BUY" | "SELL" | "HOLD";
    reason: string;
    color_theme: "gain" | "loss" | "info";
  };
}

/**
 * Training status polled from GET /training_status.
 *
 * The backend stores a free-text string per symbol; we normalise it into a
 * structured object here so the UI can drive off well-typed state.
 */
export interface TrainingStatus {
  status: "idle" | "training" | "completed" | "error";
  progress: number; // 0–100
  epoch?: number;
  total_epochs?: number;
  loss?: number;
  logs?: Array<{ epoch: number; loss: number }>;
  message?: string;
  rawMessage?: string; // original backend string for debugging
}

export interface ModelMetrics {
  rmse: number;
  mae: number;
  directional_accuracy: number;
  history?: Array<{ date: string; rmse: number; mae: number }>;
}

export interface BacktestResult {
  symbol: string;
  days_tested: number;
  correct_predictions: number;
  directional_accuracy: number; // 0-1
  cumulative_return: number;    // e.g. 0.12 = +12%
}

// ─── Internal: Backend response envelope shapes ───────────────────────────────
// These mirror the Pydantic models in api/app.py exactly.

interface BackendHistoricalPoint {
  date: string;
  close: number;
  high: number;
  low: number;
  volume: number;
}

interface BackendHistoricalResponse {
  symbol: string;
  historical: BackendHistoricalPoint[];
}

interface BackendDailyPredictionPoint {
  date: string;
  predicted_close: number;
  trend: "UP" | "DOWN";
  message?: string;
  confidence?: number;
}

interface BackendDailyPredictionResponse {
  symbol: string;
  predictions: BackendDailyPredictionPoint[];
}

interface BackendSupportedSymbolsResponse {
  symbols: string[];
}

interface BackendTrainingStatusResponse {
  symbol: string;
  status: string; // free-text e.g. "Training epoch 5/50...", "Complete", "Error: ..."
  message: string;
}

// ─── Axios Instance ────────────────────────────────────────────────────────────

const api: AxiosInstance = axios.create({
  baseURL: API_BASE_URL,
  timeout: 60_000, // 60 s — training calls can take a moment to acknowledge
  headers: { "Content-Type": "application/json" },
});

// ─── Request Interceptor — attach correlation ID for debugging ─────────────────
api.interceptors.request.use((config: InternalAxiosRequestConfig) => {
  if (import.meta.env.DEV) {
    console.debug(`[API] → ${config.method?.toUpperCase()} ${config.url}`, {
      params: config.params,
      data: config.data,
    });
  }
  return config;
});

// ─── Response Interceptor — exponential-backoff retry on 5xx / network error ───
api.interceptors.response.use(
  (response) => {
    if (import.meta.env.DEV) {
      console.debug(
        `[API] ← ${response.status} ${response.config.url}`,
        response.data
      );
    }
    return response;
  },
  async (error: AxiosError) => {
    const config = error.config as AxiosRequestConfig & {
      _retryCount?: number;
    };

    if (!config) return Promise.reject(error);
    if (!config._retryCount) config._retryCount = 0;

    const isRetryable =
      !error.response || // network error
      error.response.status >= 500; // server error

    if (config._retryCount < 3 && isRetryable) {
      config._retryCount++;
      // Exponential backoff with jitter: 2^retry * 1000ms + random 0-500ms
      const delay = Math.pow(2, config._retryCount - 1) * 1000 + Math.random() * 500;
      console.warn(
        `[API] Retry ${config._retryCount}/3 for ${config.url} in ${Math.round(delay)}ms`
      );
      await new Promise((r) => setTimeout(r, delay));
      return api(config);
    }

    // Normalise error message for UI consumption
    let message = "An unexpected error occurred.";
    if (error.code === 'ECONNABORTED') {
      message = "Request timed out. The server might be busy.";
    } else if (!error.response) {
      message = "Network error — no connection to the backend.";
    } else {
      const serverDetail = (error.response.data as { detail?: string | any[] })?.detail;
      if (typeof serverDetail === 'string') {
        message = serverDetail;
      } else if (Array.isArray(serverDetail)) {
        // Validation errors from FastAPI
        message = serverDetail.map(e => e.msg).join(", ") || `Server error ${error.response.status}`;
      } else {
        message = `Server error ${error.response.status}`;
      }
    }

    return Promise.reject(new Error(message));
  }
);

// ─── Helpers ──────────────────────────────────────────────────────────────────

/**
 * Convert a timeframe string (used by the UI) into an integer number of days
 * accepted by GET /historical?days=<N>.
 */
function timeframeToDays(period?: string): number {
  const map: Record<string, number> = {
    "1W": 7,
    "1M": 30,
    "3M": 90,
    "6M": 180,
    "1Y": 365,
    "3Y": 365, // cap at 1 year of OHLCV data
  };
  return period && map[period] ? map[period] : 90;
}

/**
 * Normalise the backend's free-text training status string into the typed
 * `TrainingStatus` shape the UI expects.
 *
 * Backend status transitions:
 *  "Starting..." → "Fetching data..." → "Training epoch N/M..." →
 *  "Validating epoch N/M..." → "Complete" | "Error: <msg>"
 */
export function normaliseTrainingStatus(raw: { 
  status: string; 
  message: string; 
  current_epoch?: number; 
  total_epochs?: number; 
  loss?: number; 
}): TrainingStatus {
  const { status, message, current_epoch, total_epochs, loss } = raw;

  if (status === "completed") {
    return { status: "completed", progress: 100, rawMessage: message };
  }

  if (status === "failed") {
    return {
      status: "error",
      progress: 0,
      message: message.replace(/^Error:\s*/, ""),
      rawMessage: message,
    };
  }

  if (status === "Not started") {
    return { status: "idle", progress: 0, rawMessage: message };
  }

  if (current_epoch !== undefined && total_epochs !== undefined) {
    const progress = Math.round((current_epoch / total_epochs) * 100);
    return {
      status: "training",
      progress,
      epoch: current_epoch,
      total_epochs: total_epochs,
      loss: loss,
      message: message,
      rawMessage: message,
    };
  }

  // Generic in-progress (Starting, Fetching data, Building model, etc.)
  return {
    status: "training",
    progress: 5,
    message: message,
    rawMessage: message,
  };
}

// ─── Public API ───────────────────────────────────────────────────────────────

export const stockApi = {
  /**
   * GET /supported_symbols → string[]
   * Returns a flat array of ticker symbols.
   */
  getSupportedSymbols: async (): Promise<string[]> => {
    const res = await api.get<BackendSupportedSymbolsResponse>(
      "/supported_symbols"
    );
    return res.data.symbols;
  },

  /**
   * GET /predict_latest?symbol=AAPL → PredictionData
   */
  getLatestPrediction: async (symbol: string): Promise<PredictionData> => {
    const res = await api.get<PredictionData>("/predict_latest", {
      params: { symbol },
    });
    return res.data;
  },

  /**
   * GET /historical?symbol=AAPL&days=90 → OHLCVData[]
   *
   * Shape note: backend returns {symbol, historical: [...]} with fields
   * {date, close, high, low, volume} — no "open" field. We map "close"
   * to both "close" and "open" for the candlestick chart's open fallback.
   */
  getHistoricalData: async (
    symbol: string,
    period?: string
  ): Promise<OHLCVData[]> => {
    const days = timeframeToDays(period);
    const res = await api.get<BackendHistoricalResponse>("/historical", {
      params: { symbol, days },
    });
    return res.data.historical.map((p) => ({
      date: p.date,
      open: p.close, // backend doesn't expose open; use close as fallback
      high: p.high,
      low: p.low,
      close: p.close,
      volume: p.volume,
    }));
  },

  /**
   * GET /daily_predictions?symbol=AAPL&days=5 → Prediction[]
   *
   * Backend field is "predicted_close"; we expose it as "predicted_price"
   * to match the existing UI expectations.
   */
  getDailyPredictions: async (
    symbol: string,
    days = 7
  ): Promise<Prediction[]> => {
    const res = await api.get<BackendDailyPredictionResponse>(
      "/daily_predictions",
      { params: { symbol, days } }
    );
    return res.data.predictions.map((p, i) => ({
      day: i + 1,
      date: p.date,
      predicted_price: p.predicted_close,
      message: p.message,
      trend: p.trend,
    }));
  },

  /**
   * POST /train_model?symbol=AAPL
   *
   * NOTE: The backend accepts `symbol` as a **query parameter** (not a JSON
   * body). Training runs in a background task; the response is immediate.
   */
  trainModel: async (symbol: string): Promise<{ status: string; message: string }> => {
    const res = await api.post("/train_model", null, { params: { symbol } });
    return res.data;
  },

  /**
   * GET /training_status?symbol=AAPL → TrainingStatus
   *
   * The raw backend response is a free-text status string. We normalise it
   * into strongly-typed TrainingStatus here.
   */
  getTrainingStatus: async (symbol: string): Promise<TrainingStatus> => {
    const res = await api.get<BackendTrainingStatusResponse>(
      "/training_status",
      { params: { symbol } }
    );
    return normaliseTrainingStatus(res.data);
  },

  /**
   * GET /metrics?symbol=AAPL → ModelMetrics
   */
  getMetrics: async (symbol: string): Promise<ModelMetrics> => {
    const res = await api.get<ModelMetrics>("/metrics", { params: { symbol } });
    return res.data;
  },

  /** GET /health → backend health check (useful for a connection-status banner) */
  healthCheck: async (): Promise<{ status: string; available_symbols: string[] }> => {
    const res = await api.get("/health");
    return res.data;
  },

  /** GET /backtest?symbol=AAPL&days=180 → BacktestResult */
  getBacktest: async (symbol: string, days = 180): Promise<BacktestResult> => {
    const res = await api.get<BacktestResult>("/backtest", { params: { symbol, days } });
    return res.data;
  },
};

export default api;
