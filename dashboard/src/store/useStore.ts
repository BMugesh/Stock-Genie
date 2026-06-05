import { create } from 'zustand';
import type { TrainingStatus, ModelMetrics } from '@/services/api';

export interface LivePrice {
  price: number;
  change: number;
  changePercent: number;
  volume: number;
  timestamp: number;
}

interface AppState {
  selectedSymbol: string;
  setSelectedSymbol: (symbol: string) => void;

  symbols: string[];
  setSymbols: (symbols: string[]) => void;

  trainingStatus: TrainingStatus;
  setTrainingStatus: (status: TrainingStatus) => void;

  activeTrainingSymbol: string | null;
  setActiveTrainingSymbol: (symbol: string | null) => void;

  timeframe: string;
  setTimeframe: (tf: string) => void;

  errors: Record<string, string | null>;
  setError: (key: string, error: string | null) => void;

  // Live prices
  livePrices: Record<string, LivePrice>;
  updateLivePrice: (symbol: string, data: LivePrice) => void;

  // Watchlist
  watchlist: string[];
  addToWatchlist: (symbol: string) => void;
  removeFromWatchlist: (symbol: string) => void;

  // Model Metrics
  metrics: Record<string, ModelMetrics>;
  setMetrics: (symbol: string, metrics: ModelMetrics) => void;
}

export const useStore = create<AppState>((set) => ({
  selectedSymbol: 'AAPL',
  setSelectedSymbol: (symbol) => set({ selectedSymbol: symbol }),

  symbols: [],
  setSymbols: (symbols) => set({ symbols }),

  trainingStatus: { status: 'idle', progress: 0 },
  setTrainingStatus: (status) => set({ trainingStatus: status }),

  activeTrainingSymbol: localStorage.getItem('sg-training-symbol'),
  setActiveTrainingSymbol: (symbol) => set(() => {
    if (symbol) {
      localStorage.setItem('sg-training-symbol', symbol);
    } else {
      localStorage.removeItem('sg-training-symbol');
    }
    return { activeTrainingSymbol: symbol };
  }),

  timeframe: '3M',
  setTimeframe: (tf) => set({ timeframe: tf }),

  errors: {},
  setError: (key, error) =>
    set((s) => ({ errors: { ...s.errors, [key]: error } })),

  // Live prices
  livePrices: {},
  updateLivePrice: (symbol, data) =>
    set((s) => ({ livePrices: { ...s.livePrices, [symbol]: data } })),

  // Watchlist (persisted in localStorage)
  watchlist: JSON.parse(localStorage.getItem('sg-watchlist') || '["AAPL","GOOGL","MSFT"]'),
  addToWatchlist: (symbol) =>
    set((s) => {
      const next = [...s.watchlist, symbol];
      localStorage.setItem('sg-watchlist', JSON.stringify(next));
      return { watchlist: next };
    }),
  removeFromWatchlist: (symbol) =>
    set((s) => {
      const next = s.watchlist.filter((w) => w !== symbol);
      localStorage.setItem('sg-watchlist', JSON.stringify(next));
      return { watchlist: next };
    }),

  // Model Metrics
  metrics: {},
  setMetrics: (symbol, metrics) =>
    set((s) => ({
      metrics: { ...s.metrics, [symbol]: metrics },
    })),
}));
