const WS_BASE_URL = (import.meta.env.VITE_API_URL || 'http://localhost:8000')
  .replace(/^http/, 'ws');

export interface PriceTick {
  symbol: string;
  price: number;
  change: number;
  changePercent: number;
  volume: number;
  timestamp: number;
}

type TickHandler = (tick: PriceTick) => void;

class WebSocketService {
  private ws: WebSocket | null = null;
  private listeners = new Set<TickHandler>();
  private subscribedSymbols = new Set<string>();
  private reconnectTimer: ReturnType<typeof setTimeout> | null = null;
  private reconnectDelay = 1000;
  private maxReconnectDelay = 30000;
  private isIntentionallyClosed = false;

  connect() {
    if (this.ws?.readyState === WebSocket.OPEN) return;
    this.isIntentionallyClosed = false;

    try {
      this.ws = new WebSocket(`${WS_BASE_URL}/ws/prices`);

      this.ws.onopen = () => {
        this.reconnectDelay = 1000;
        // Re-subscribe to all symbols
        if (this.subscribedSymbols.size > 0) {
          this.ws?.send(JSON.stringify({
            type: 'subscribe',
            symbols: Array.from(this.subscribedSymbols),
          }));
        }
      };

      this.ws.onmessage = (event) => {
        try {
          const data = JSON.parse(event.data);
          if (data.type === 'price_update') {
            const tick: PriceTick = data.payload;
            this.listeners.forEach((fn) => fn(tick));
          }
        } catch { /* ignore malformed */ }
      };

      this.ws.onclose = () => {
        if (!this.isIntentionallyClosed) this.scheduleReconnect();
      };

      this.ws.onerror = () => {
        this.ws?.close();
      };
    } catch {
      this.scheduleReconnect();
    }
  }

  private scheduleReconnect() {
    if (this.reconnectTimer) return;
    this.reconnectTimer = setTimeout(() => {
      this.reconnectTimer = null;
      this.reconnectDelay = Math.min(this.reconnectDelay * 2, this.maxReconnectDelay);
      this.connect();
    }, this.reconnectDelay);
  }

  disconnect() {
    this.isIntentionallyClosed = true;
    if (this.reconnectTimer) {
      clearTimeout(this.reconnectTimer);
      this.reconnectTimer = null;
    }
    this.ws?.close();
    this.ws = null;
  }

  subscribe(symbols: string[]) {
    symbols.forEach((s) => this.subscribedSymbols.add(s));
    if (this.ws?.readyState === WebSocket.OPEN) {
      this.ws.send(JSON.stringify({ type: 'subscribe', symbols }));
    }
  }

  unsubscribe(symbols: string[]) {
    symbols.forEach((s) => this.subscribedSymbols.delete(s));
    if (this.ws?.readyState === WebSocket.OPEN) {
      this.ws.send(JSON.stringify({ type: 'unsubscribe', symbols }));
    }
  }

  onTick(handler: TickHandler) {
    this.listeners.add(handler);
    return () => this.listeners.delete(handler);
  }

  get connected() {
    return this.ws?.readyState === WebSocket.OPEN;
  }
}

export const wsService = new WebSocketService();
