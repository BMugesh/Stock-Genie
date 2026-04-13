# 🎯 Quick Reference: Performance Optimizations

## Backend Endpoints

### Ultra-Fast Predictions

```bash
# Latest prediction (<20ms latency)
GET /predict_latest_fast?symbol=AAPL

# Daily predictions (<50ms latency)
GET /daily_predictions_fast?symbol=AAPL&days=30

# Hourly predictions (<30ms latency)
GET /hourly_predictions_fast?symbol=AAPL
```

## Frontend Hooks

### Basic Usage

```typescript
import {
  usePredictionLatest,
  usePredictionsDaily,
} from "@/hooks/usePredictionsOptimized";

// Fast latest prediction
const { data, isLoading } = usePredictionLatest("AAPL");

// Daily predictions with caching
const { data: dailyPreds } = usePredictionsDaily("AAPL", 30);
```

### With Prefetching

```typescript
import { usePrefetchNextPredictions } from "@/hooks/usePredictionsOptimized"

const { prefetchNextDays, prefetchNextSymbol } = usePrefetchNextPredictions("AAPL", 30)

// Prefetch on hover
<button onMouseEnter={() => prefetchNextDays(60)}>30 Days</button>

// Prefetch on selection
<select onChange={(e) => prefetchNextSymbol(e.target.value)}>
```

## Components

### Memoized Chart

```typescript
import { OptimizedChart, TrendIndicator } from "@/components/OptimizedChart"

<OptimizedChart
  data={predictions}
  title="30-Day Forecast"
  height={300}
  enableAnimation={false}
/>

<TrendIndicator trend="UP" changePercent={2.5} />
```

## Configuration

### Cache Settings

- **Frontend TTL**: 5 minutes (staleTime)
- **Frontend Deduplication**: 1 second window
- **Backend TTL**: 300 seconds per prediction
- **Max Cache Size**: 10,000 entries
- **Eviction Policy**: LRU (least recently used)

### Query Client

```typescript
// Already configured in lib/queryClient.ts
// Key settings:
staleTime: 1000 * 60 * 5        // 5 minutes
gcTime: 1000 * 60 * 10          // 10 minutes keep time
refetchOnWindowFocus: false     // Don't refetch on focus
queryKeyHashFn: smart deduplication
```

## Monitoring

### Cache Statistics

```bash
curl http://localhost:8000/cache_stats

# Response:
{
  "prediction_cache": {
    "size": 145,
    "hit_rate_percent": 82.5,
    "hits": 1650,
    "misses": 350
  }
}
```

### React Query DevTools

```bash
npm install @tanstack/react-query-devtools

# In App.tsx:
import { ReactQueryDevtools } from "@tanstack/react-query-devtools"
<ReactQueryDevtools initialIsOpen={false} />
```

## Troubleshooting

| Issue                | Fix                                                                                 |
| -------------------- | ----------------------------------------------------------------------------------- |
| Slow predictions     | Check `/cache_stats` hit rate                                                       |
| Cache misses > 50%   | Increase TTL or disable app refocus                                                 |
| Outdated data        | Call `useInvalidatePredictionCache("AAPL")` or `POST /cache_invalidate?symbol=AAPL` |
| Prefetch not working | Check `onMouseEnter` handlers connected                                             |
| Charts lag           | Verify OptimizedChart is memoized with React.memo                                   |

## Performance Checklist

- [ ] Using `/predict_latest_fast` endpoint? (not `/predict_latest`)
- [ ] React Query configured with <5min cache?
- [ ] Components wrapped with React.memo?
- [ ] Using useMemo for expensive calculations?
- [ ] Options.enableAnimation = false in charts?
- [ ] Prefetching on hover/focus?
- [ ] Batch requests for multiple symbols?

## Common Patterns

### Dashboard with multiple symbols

```typescript
const symbols = ["AAPL", "MSFT", "GOOGL"];

// Option 1: Batch hook
const { data: predictions } = usePredictionsBatch(symbols);

// Option 2: Multiple hooks (deduped automatically)
const pred1 = usePredictionLatest("AAPL");
const pred2 = usePredictionLatest("MSFT");
const pred3 = usePredictionLatest("GOOGL");
```

### Symbol switcher with prefetch

```typescript
const { prefetchNextSymbol } = usePrefetchNextPredictions()

const handleSelect = (symbol) => {
  setSymbol(symbol)
  prefetchNextSymbol("NEXT_SYMBOL") // Pre-load alternative
}

return (
  <select onChange={(e) => handleSelect(e.target.value)}
          onMouseEnter={(e) => prefetchNextSymbol(e.target.value)}>
    {/* options */}
  </select>
)
```

### Timeframe selector with prefetch

```typescript
const { prefetchNextDays } = usePrefetchNextPredictions()

[5, 30, 90, 365].map(days => (
  <button
    key={days}
    onClick={() => setDays(days)}
    onMouseEnter={() => prefetchNextDays(days * 2)}>
    {days}d
  </button>
))
```

## Files Location

```
Backend:
  api/services/prediction_optimizer.py
  api/services/cache_manager.py
  api/routes/optimized_predictions.py

Frontend:
  src/lib/queryClient.ts
  src/hooks/usePredictionsOptimized.ts
  src/components/OptimizedChart.tsx
  src/pages/OptimizedDashboard.tsx

Docs:
  PERFORMANCE_OPTIMIZATION_GUIDE.md
  INTEGRATION_CHECKLIST.md
  PERFORMANCE_SUMMARY.md
  QUICK_REFERENCE.md (this file)
```

## API Response Times

### Expected Latencies

**Backend**:

- Cache hit: 1-5ms
- Cache miss: 15-20ms
- First request: 20-30ms

**Frontend**:

- Dedup hit: <1ms
- Cache hit: 5-10ms
- Network: 10-40ms
- Render: 20-50ms
- **Total**: <100ms perceived

## Pro Tips

1. **Prefetch on hover** - Users read while data loads
2. **Batch symbols** - Load multiple at once for dashboards
3. **Monitor hit rates** - Adjust TTL if <60%
4. **Invalidate strategically** - Only after model retraining
5. **Use DevTools** - React Query panel shows all cached data
6. **Track metrics** - Use `/cache_stats` to verify optimization

## Migration from Old System

### Old Hook → New Hook

```typescript
// ❌ OLD
import { usePredictions } from "@/hooks/usePredictions";

// ✅ NEW
import { usePredictionLatest } from "@/hooks/usePredictionsOptimized";
```

### Old Component → New Component

```typescript
// ❌ OLD
import { Chart } from "@/components/Chart";

// ✅ NEW
import { OptimizedChart } from "@/components/OptimizedChart";
```

### Old Query → New Query

```typescript
// ❌ OLD
const data = await fetch(`/predict_latest?symbol=AAPL`);

// ✅ NEW
const { data } = usePredictionLatest("AAPL"); // Auto-deduped, cached
```

---

Keep it fast! ⚡
