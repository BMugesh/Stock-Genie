import { useEffect, useCallback } from 'react';
import { wsService, type PriceTick } from '@/services/websocket';
import { useStore } from '@/store/useStore';

export function useRealtimePrices(symbols: string[]) {
  const updateLivePrice = useStore((s) => s.updateLivePrice);

  const handleTick = useCallback((tick: PriceTick) => {
    updateLivePrice(tick.symbol, {
      price: tick.price,
      change: tick.change,
      changePercent: tick.changePercent,
      volume: tick.volume,
      timestamp: tick.timestamp,
    });
  }, [updateLivePrice]);

  useEffect(() => {
    if (symbols.length === 0) return;

    wsService.connect();
    wsService.subscribe(symbols);
    const unsub = wsService.onTick(handleTick);

    return () => {
      unsub();
      wsService.unsubscribe(symbols);
    };
  }, [symbols.join(','), handleTick]);
}
