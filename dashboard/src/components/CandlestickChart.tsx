import React, { useEffect, useRef } from 'react';
import { createChart, CandlestickSeries, HistogramSeries, type IChartApi, ColorType } from 'lightweight-charts';
import type { OHLCVData } from '@/services/api';

interface Props {
  data: OHLCVData[];
}

const CandlestickChart: React.FC<Props> = ({ data }) => {
  const containerRef = useRef<HTMLDivElement>(null);
  const chartRef = useRef<IChartApi | null>(null);

  useEffect(() => {
    if (!containerRef.current || data.length === 0) return;

    if (chartRef.current) {
      chartRef.current.remove();
    }

    const chart = createChart(containerRef.current, {
      layout: {
        background: { type: ColorType.Solid, color: 'transparent' },
        textColor: 'hsl(215, 12%, 48%)',
        fontFamily: 'Inter, system-ui, sans-serif',
        fontSize: 11,
      },
      grid: {
        vertLines: { color: 'hsl(220, 14%, 11%)' },
        horzLines: { color: 'hsl(220, 14%, 11%)' },
      },
      crosshair: {
        vertLine: { color: 'hsl(160, 84%, 39%)', width: 1, style: 3 },
        horzLine: { color: 'hsl(160, 84%, 39%)', width: 1, style: 3 },
      },
      rightPriceScale: {
        borderColor: 'hsl(220, 14%, 14%)',
      },
      timeScale: {
        borderColor: 'hsl(220, 14%, 14%)',
        timeVisible: true,
      },
      handleScroll: { vertTouchDrag: false },
    });

    const candleSeries = chart.addSeries(CandlestickSeries, {
      upColor: 'hsl(160, 84%, 39%)',
      downColor: 'hsl(0, 72%, 51%)',
      borderUpColor: 'hsl(160, 84%, 39%)',
      borderDownColor: 'hsl(0, 72%, 51%)',
      wickUpColor: 'hsl(160, 84%, 39%)',
      wickDownColor: 'hsl(0, 72%, 51%)',
    });

    const volumeSeries = chart.addSeries(HistogramSeries, {
      priceFormat: { type: 'volume' },
      priceScaleId: 'volume',
    });

    chart.priceScale('volume').applyOptions({
      scaleMargins: { top: 0.8, bottom: 0 },
    });

    const candleData = data.map((d) => ({
      time: d.date as string,
      open: d.open,
      high: d.high,
      low: d.low,
      close: d.close,
    }));

    const volumeData = data.map((d) => ({
      time: d.date as string,
      value: d.volume,
      color: d.close >= d.open ? 'hsla(160, 84%, 39%, 0.2)' : 'hsla(0, 72%, 51%, 0.2)',
    }));

    candleSeries.setData(candleData as any);
    volumeSeries.setData(volumeData as any);
    chart.timeScale().fitContent();

    chartRef.current = chart;

    let rafId: number;
    const ro = new ResizeObserver(() => {
      if (containerRef.current) {
        cancelAnimationFrame(rafId);
        rafId = requestAnimationFrame(() => {
          if (containerRef.current) {
            chart.applyOptions({
              width: containerRef.current.clientWidth,
              height: containerRef.current.clientHeight,
            });
          }
        });
      }
    });
    ro.observe(containerRef.current);

    return () => {
      ro.disconnect();
      cancelAnimationFrame(rafId);
      chart.remove();
      chartRef.current = null;
    };
  }, [data]);

  if (data.length === 0) {
    return (
      <div className="h-[400px] flex items-center justify-center">
        <div className="text-muted-foreground text-sm">No chart data available</div>
      </div>
    );
  }

  return <div ref={containerRef} className="h-[400px] w-full" />;
};

export default React.memo(CandlestickChart);
