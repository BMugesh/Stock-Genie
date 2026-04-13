# 🚀 Signal System Quick Reference

One-page cheat sheet for developers using the StockGenie trading signal system.

---

## Python Backend Quick Start

### Generate a Signal

```python
from api.services.signal_generator import SignalGenerator

signal = SignalGenerator.generate_signal(
    symbol="AAPL",
    predicted_price=150.5,
    current_price=145.0,
    prediction_confidence=0.85,
    volatility=0.018,
    historical_volatility_pct=18.5
)

print(signal.action)            # BUY, SELL, HOLD, or NEUTRAL
print(signal.position_size)     # 0.65 (65% of capital)
print(signal.signal_quality)    # 0.82 (quality score 0-1)
print(signal.stop_loss_pct)     # -3.6
print(signal.take_profit_pct)   # 7.35
```

### Batch Processing

```python
signals = SignalGenerator.generate_signal(
    symbol="BATCH",
    predictions=[
        {"symbol": "AAPL", "predicted_price": 150.5, ...},
        {"symbol": "MSFT", "predicted_price": 320.0, ...},
        {"symbol": "NVDA", "predicted_price": 875.0, ...}
    ]
)
```

### Evaluate Historical Performance

```python
from api.services.signal_generator import SignalEvaluator

metrics = SignalEvaluator.evaluate_signal_series(signals, returns)
print(f"Win Rate: {metrics.win_rate:.1f}%")
print(f"Sharpe Ratio: {metrics.sharpe_ratio:.2f}")
print(f"Max Drawdown: {metrics.max_drawdown:.2f}%")
```

---

## FastAPI Endpoints

### Generate Signal

```bash
curl -X POST http://localhost:8000/signal/generate \
  -H "Content-Type: application/json" \
  -d '{
    "symbol": "AAPL",
    "predicted_price": 150.5,
    "current_price": 145.0,
    "prediction_confidence": 0.85,
    "volatility": 0.018,
    "historical_volatility_pct": 18.5
  }'
```

### Get Framework Parameters

```bash
curl http://localhost:8000/signal/decision-framework
```

### Get Evaluation Metrics

```bash
curl "http://localhost:8000/signal/evaluate?symbol=AAPL&days=30"
```

---

## React/TypeScript Frontend

### Use Signal Hook

```typescript
import { useSignal } from "@/hooks/useSignal";

function MyComponent() {
  const {
    generateSignal,      // Function to generate signal
    signal,              // Current signal data
    loading,             // Loading state
    error,               // Error message
    clearCache          // Clear cached signals
  } = useSignal();

  const handleGenerateSignal = async () => {
    await generateSignal({
      symbol: "AAPL",
      predicted_price: 150.5,
      current_price: 145.0,
      prediction_confidence: 0.85,
      volatility: 0.018
    });
  };

  return (
    <div>
      <button onClick={handleGenerateSignal}>Generate</button>
      {signal && <TradingSignal data={signal} />}
      {error && <p className="text-red-500">{error}</p>}
    </div>
  );
}
```

### Display Signal

```typescript
import { TradingSignal, CompactSignal } from "@/components/TradingSignal";

// Full display
<TradingSignal data={signal} size="lg" showDetails={true} />

// Compact for lists
<CompactSignal data={signal} />

// Small badge
<TradingSignal data={signal} size="sm" showDetails={false} />
```

### Make Decisions

```typescript
import { useSignal } from "@/hooks/useSignal";

const { shouldExecute, isHighQuality, getRiskDescription } = useSignal();

if (shouldExecute(signal)) {
  // Signal is worth trading
  console.log(`${signal.action} ${signal.position_size * 100}% position`);
  console.log(`Risk: ${getRiskDescription(signal.risk_score.risk_level)}`);
}

if (isHighQuality(signal)) {
  // High conviction signal
  executeFullPosition(signal);
} else {
  // Low conviction - reduce or skip
  executeReducedPosition(signal);
}
```

---

## Signal Types at a Glance

| Signal  | Meaning                       | Color     | Action            | Typical Position |
| ------- | ----------------------------- | --------- | ----------------- | ---------------- |
| BUY     | Price up, strong confidence   | 🟢 Green  | Enter long        | 50-100%          |
| SELL    | Price down, strong confidence | 🔴 Red    | Enter short       | 50-100%          |
| HOLD    | Price near fair value         | 🟡 Yellow | Maintain position | 0%               |
| NEUTRAL | Insufficient confidence       | ⚪ Gray   | Wait for signal   | 0%               |

---

## Risk Levels Quick Reference

| Level        | Range  | Action       | Position |
| ------------ | ------ | ------------ | -------- |
| 🟢 Very Low  | 0-20%  | Aggressive   | 100%     |
| 🟢 Low       | 20-40% | Normal       | 80%      |
| 🟡 Medium    | 40-60% | Careful      | 50%      |
| 🔴 High      | 60-80% | Very careful | 25%      |
| 🔴 Very High | >80%   | SKIP         | 0%       |

---

## Quality Score Interpretation

```
Quality        Recommendation
████████████ 0.95   Execute immediately (very rare)
██████████░░ 0.82   Execute with confidence (typical buy)
████████░░░░ 0.68   Execute cautiously (acceptable)
██████░░░░░░ 0.52   Wait for confirmation
████░░░░░░░░ 0.35   SKIP - insufficient quality
```

---

## Decision Flowchart

```
Signal Generated
    ↓
    ├─ Quality ≤ 0.50?
    │  └─ YES → SKIP, wait for clearer signal
    │
    ├─ Risk ≥ 80%?
    │  └─ YES → SKIP, avoid trade
    │
    ├─ Action = HOLD?
    │  └─ YES → Don't enter, maintain if already in
    │
    └─ NO to all → EXECUTE
       Position: signal.position_size
       Stop Loss: current_price * (1 + stop_loss_pct/100)
       Take Profit: current_price * (1 + take_profit_pct/100)
```

---

## Common Scenarios

### Strong Buy (Execute)

```
Expected Return: +3.2%
Confidence: 90%
Risk: 28%
Quality: 0.88
Action: BUY 72% position
```

### Weak Sell (Skip)

```
Expected Return: -1.5%
Confidence: 55%
Risk: 52%
Quality: 0.42
Action: SKIP - too risky, too low confidence
```

### High Volatility (Reduce)

```
Expected Return: +2.5%
Confidence: 80%
Risk: 72%
Quality: 0.65
Action: BUY 35% position (reduced due to risk)
```

---

## Error Handling

### Python

```python
try:
    signal = SignalGenerator.generate_signal(...)
except ValueError as e:
    logger.error(f"Invalid input: {e}")
except Exception as e:
    logger.error(f"Signal generation failed: {e}")
```

### React

```typescript
const { signal, error, loading } = useSignal();

if (error) {
  return <div className="text-red-500">Error: {error}</div>;
}

if (loading) {
  return <div>Generating signal...</div>;
}

if (!signal) {
  return <div>No signal available</div>;
}
```

---

## Configuration & Thresholds

```python
# In signal_generator.py
STRONG_BUY_THRESHOLD = 0.75        # Quality threshold for strong buy
STRONG_SELL_THRESHOLD = 0.20       # Quality threshold for strong sell
NEUTRAL_ZONE = (-0.01, 0.015)      # Hold zone (±1.5%)
MAX_ACCEPTABLE_RISK = 0.80         # 80% risk threshold
POSITION_MIN = 0.1                 # 10% minimum position
POSITION_MAX = 1.0                 # 100% maximum position
```

---

## Testing

### Python Unit Test

```python
from api.services.signal_generator import SignalGenerator

def test_buy_signal():
    signal = SignalGenerator.generate_signal(
        symbol="TEST",
        predicted_price=110,
        current_price=100,
        prediction_confidence=0.85,
        volatility=0.018
    )
    assert signal.action == "BUY"
    assert signal.position_size > 0
    assert signal.signal_quality > 0.7
```

### React Component Test

```typescript
import { render, screen } from "@testing-library/react";
import { TradingSignal } from "@/components/TradingSignal";

test("displays BUY signal correctly", () => {
  const signal = { action: "BUY", ... };
  render(<TradingSignal data={signal} />);
  expect(screen.getByText("BUY")).toBeInTheDocument();
});
```

---

## Performance Benchmarks

**Good signal system should achieve:**

- Win Rate: >55%
- Average Return: >0.5% per trade
- Sharpe Ratio: >1.0
- Max Drawdown: <15%

**Check your system:**

```python
metrics = SignalEvaluator.evaluate_signal_series(signals, returns)

if metrics.win_rate > 0.55:
    print("✅ Win rate acceptable")
if metrics.sharpe_ratio > 1.0:
    print("✅ Risk-adjusted returns good")
if metrics.max_drawdown < 0.15:
    print("✅ Drawdown under control")
```

---

## Integration Checklist

**Backend**

- [ ] Import SignalGenerator in your prediction code
- [ ] Call `setup_signal_routes(app)` in main.py
- [ ] Test /signal/generate endpoint

**Frontend**

- [ ] Import useSignal hook
- [ ] Import TradingSignal component
- [ ] Pass signal data to component
- [ ] Handle loading/error states

**Complete Pipeline**

- [ ] Prediction model → SignalGenerator
- [ ] Backend API → Frontend hook
- [ ] Display signal → Make decision
- [ ] Execute trade with position sizing

---

## Debugging

**Signal not generating:**

```python
# Check inputs
assert current_price > 0
assert 0 < predicted_price
assert 0 <= prediction_confidence <= 1
assert volatility > 0
```

**Position size too small:**

```python
# Check quality score
assert signal.signal_quality > 0.5
# Check risk level
assert signal.risk_score.overall_risk < 80
```

**React component not showing:**

```typescript
// Verify signal exists
console.log(signal);
// Verify hook working
const { signal } = useSignal();
```

---

## Next Steps

1. **Pipeline**: Connect predictions → signals
2. **API**: Test all 5 endpoints
3. **UI**: Display signals on dashboard
4. **Backtest**: Evaluate on historical data
5. **Paper Trading**: Simulate trades first
6. **Live Trading**: Execute with real capital

---

**You're ready to build AI trading signals! 🎯**
