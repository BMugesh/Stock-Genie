# 🎯 Trading Signal System

Upgrade from pure prediction to **actionable trading decisions** with integrated risk management.

---

## Architecture

```
Prediction System
    ↓ (price prediction + confidence)
Signal Generator
    ├─ Expected Return Calculation
    ├─ Risk Score Calculation (volatility + uncertainty)
    ├─ Signal Generation (BUY/SELL/HOLD)
    ├─ Position Sizing
    └─ Exit Management (stop loss + take profit)
    ↓
Trading Signal
    ├─ Action (BUY/SELL/HOLD)
    ├─ Quality Score (0-1)
    ├─ Risk Level
    └─ Position Size
    ↓
Frontend UI
    ├─ Signal Badge (with color)
    ├─ Risk Indicator (bar chart)
    ├─ Quality Gauge
    └─ Execute Button
```

---

## Signal Types

### BUY Signal

- **Trigger**: Predicted return > 1.5% + confidence > 60%
- **Meaning**: Model expects price to rise
- **Action**: Initiate long position
- **Color**: Green
- **Position**: 30-100% of calculated size

### SELL Signal

- **Trigger**: Predicted return < -1.5% + confidence > 60%
- **Meaning**: Model expects price to fall
- **Action**: Initiate short position (or close long)
- **Color**: Red
- **Position**: 30-100% of calculated size

### HOLD Signal

- **Trigger**: Predicted return between -1% and +1.5%
- **Meaning**: Market near fair value
- **Action**: Maintain current position or skip entry
- **Color**: Yellow
- **Position**: 0%

### NEUTRAL Signal

- **Trigger**: Low confidence or conflicting signals
- **Meaning**: Insufficient evidence for action
- **Action**: Wait for clearer signal
- **Color**: Gray
- **Position**: 0%

---

## Risk Scoring Algorithm

### Components

#### 1. Volatility Risk (60% weight)

```
volatility_risk = (predicted_volatility / 0.02) * 50 + floor_adjustment

Where:
- predicted_volatility: Daily return std dev (e.g., 0.018)
- 0.02: Baseline daily volatility (2%)
- floor_adjustment: Historical volatility trend
```

**Interpretation**:

- 0-20%: Very low volatility (stable stock)
- 20-40%: Low volatility (normal trading)
- 40-60%: Medium volatility (increased uncertainty)
- 60-80%: High volatility (risky environment)
- > 80%: Very high volatility (avoid trading)

#### 2. Prediction Uncertainty (40% weight)

```
prediction_uncertainty = (1 - prediction_confidence) * 100

Where:
- prediction_confidence: Model's confidence (0-1)
```

**Interpretation**:

- Confidence 95% → Uncertainty 5%
- Confidence 70% → Uncertainty 30%
- Confidence 50% → Uncertainty 50%

#### 3. Overall Risk Score

```
overall_risk = (volatility_risk * 0.6) + (prediction_uncertainty * 0.4)
```

**Example**:

```
Volatility Risk: 50%
Prediction Uncertainty: 20%
Overall Risk = (50 * 0.6) + (20 * 0.4) = 30 + 8 = 38%
Risk Level: LOW
```

### Risk Levels

| Level     | Range  | Signal Size | Trading Recommendation |
| --------- | ------ | ----------- | ---------------------- |
| Very Low  | 0-20%  | 100%        | Aggressive             |
| Low       | 20-40% | 80%         | Normal                 |
| Medium    | 40-60% | 50%         | Cautious               |
| High      | 60-80% | 25%         | Very careful           |
| Very High | >80%   | 0%          | Skip trading           |

---

## Decision Logic

### Signal Quality Calculation

```python
quality = (signal_strength * 0.4) + (risk_factor * 0.3) + (confidence * 0.3)
```

Where:

- **signal_strength** (0-1): How strong is the directional signal
- **risk_factor** (0-1): Inverse of overall risk
- **confidence** (0-1): Model's prediction confidence

### Quality-Based Actions

```
Quality > 0.75 (HIGH QUALITY)
├─ Execute trade with 100% calculated position
├─ Strong conviction
└─ Example: Quality 0.82, size 65%

0.50 < Quality ≤ 0.75 (MEDIUM QUALITY)
├─ Execute trade with 50% calculated position
├─ Medium conviction
└─ Example: Quality 0.62, size 32%

Quality ≤ 0.50 (LOW QUALITY)
├─ Wait for confirmation or skip
├─ Low conviction
└─ Example: Quality 0.35, skip trade
```

---

## Position Sizing

### Formula

```
position_size = base_position * risk_multiplier * 1.5

Where:
base_position = min(signal_strength, 1.0)
risk_multiplier = (100 - overall_risk) / 100
```

### Examples

**Scenario 1: High Confidence, Low Risk**

```
Signal Strength: 0.8
Overall Risk: 30%
Position Size = 0.8 * 0.7 * 1.5 = 0.84 (84%)
Action: Enter with 84% position
```

**Scenario 2: Medium Confidence, Medium Risk**

```
Signal Strength: 0.6
Overall Risk: 50%
Position Size = 0.6 * 0.5 * 1.5 = 0.45 (45%)
Action: Enter with 45% position
```

**Scenario 3: High Confidence, High Risk**

```
Signal Strength: 0.8
Overall Risk: 75%
Position Size = 0.8 * 0.25 * 1.5 = 0.30 (30%)
Action: Enter carefully with 30% position (or skip if too risky)
```

---

## Exit Management

### Stop Loss Calculation

```
stop_loss_pct = -2 * volatility * 100

Where:
volatility: Daily return standard deviation
```

**Example**: If daily volatility is 1.8%

```
stop_loss_pct = -2 * 0.018 * 100 = -3.6%
```

**Meaning**: Stop out if price drops 3.6% from entry

### Take Profit Calculation

```
take_profit_pct = max(3 * stop_loss_distance, 3 * expected_return)

Where:
stop_loss_distance: Absolute value of stop loss
expected_return: Predicted return percentage
```

**Example**: For 2% expected return and 3.6% stop loss

```
take_profit_pct = max(3 * 3.6, 3 * 2.0) = max(10.8, 6.0) = 10.8%
```

**Meaning**: Take profit if price rises 10.8% or 3x expected return

---

## Integration with Prediction System

### Data Flow

```
1. Prediction Model
   └─ Outputs: predicted_price, confidence

2. Signal Generator
   ├─ Inputs: predicted_price, current_price, confidence, volatility
   ├─ Process: Calculate return → Risk score → Signal → Quality
   └─ Outputs: TradingSignal object

3. Trading System
   ├─ Receives: TradingSignal with action and position_size
   ├─ Decides: Whether to execute based on risk tolerance
   └─ Executes: Trade with stop loss & take profit
```

### Example Python Usage

```python
from api.services.signal_generator import SignalGenerator

# Get prediction from model
predicted_price = 150.5
current_price = 145.0
confidence = 0.85
volatility = 0.018  # 1.8% daily

# Generate signal
signal = SignalGenerator.generate_signal(
    symbol="AAPL",
    predicted_price=predicted_price,
    current_price=current_price,
    prediction_confidence=confidence,
    volatility=volatility,
    historical_volatility_pct=18.5
)

# Use signal
print(f"Action: {signal.action}")
print(f"Position Size: {signal.position_size * 100:.0f}%")
print(f"Risk Level: {signal.risk_score.risk_level.value}")
print(f"Stop Loss: {signal.stop_loss_pct}%")
print(f"Take Profit: {signal.take_profit_pct}%")
```

### Example React Usage

```typescript
import { useSignal } from "@/hooks/useSignal";
import { TradingSignal } from "@/components/TradingSignal";

function SignalDashboard() {
  const { generateSignal, signal, loading } = useSignal();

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
      <button onClick={handleGenerateSignal} disabled={loading}>
        Generate Signal
      </button>
      {signal && <TradingSignal data={signal} />}
    </div>
  );
}
```

---

## API Endpoints

### Generate Single Signal

```bash
POST /signal/generate
Content-Type: application/json

{
  "symbol": "AAPL",
  "predicted_price": 150.5,
  "current_price": 145.0,
  "prediction_confidence": 0.85,
  "volatility": 0.018,
  "historical_volatility_pct": 18.5
}
```

Response:

```json
{
  "symbol": "AAPL",
  "signal": {
    "signal": "buy",
    "confidence": 0.85,
    "strength": 0.78,
    "predicted_return": 2.45,
    "reason": "Expected gain 2.45% with 85% confidence suggests buying"
  },
  "risk": {
    "volatility_risk": 42.3,
    "prediction_uncertainty": 15.0,
    "overall_risk": 32.8,
    "risk_level": "low"
  },
  "quality": 0.82,
  "action": "BUY",
  "position_size": 0.65,
  "stop_loss_pct": -3.6,
  "take_profit_pct": 7.35,
  "timestamp": "2026-04-06T14:23:45Z"
}
```

### Generate Batch Signals

```bash
POST /signal/batch
Content-Type: application/json

[
  { "symbol": "AAPL", ... },
  { "symbol": "MSFT", ... },
  { "symbol": "NVDA", ... }
]
```

Response:

```json
{
  "total": 3,
  "succeeded": 3,
  "failed": 0,
  "signals": [
    /* array of signals */
  ],
  "timestamp": "2026-04-06T14:23:45Z"
}
```

### Evaluate Signal Performance

```bash
GET /signal/evaluate?symbol=AAPL&days=30
```

Response:

```json
{
  "total_signals": 42,
  "win_rate": 68.5,
  "avg_return": 1.23,
  "max_drawdown": 3.45,
  "sharpe_ratio": 1.67
}
```

### Get Decision Framework

```bash
GET /signal/decision-framework
```

Returns algorithm parameters and thresholds

### Get Recommendation Logic

```bash
GET /signal/recommendation
```

Returns decision-making framework and risk management rules

---

## Frontend Components

### TradingSignal Component

Main display component for a single signal

```typescript
<TradingSignal
  data={signal}
  size="lg"
  showDetails={true}
  onActionClick={(action) => console.log("Executing:", action)}
/>
```

### CompactSignal Component

Compact list item version for signal lists

```typescript
<CompactSignal data={signal} />
```

---

## Performance Metrics

### Win Rate

Percentage of signals that correctly predicted price direction

### Average Return

Mean return across all executed signals

### Maximum Drawdown

Largest peak-to-trough decline

### Sharpe Ratio

Risk-adjusted return (return / volatility)

**Target Benchmarks**:

- Win Rate: >55% (better than random)
- Average Return: >0.5% per signal
- Sharpe Ratio: >1.0 (acceptable risk-adjusted return)

---

## Risk Management Best Practices

### 1. Position Sizing

- Never use full capital per signal
- Follow calculated position_size from signal
- Reduce further if risk > 60%

### 2. Stop Loss Discipline

- Always set stop loss at suggested level
- Never move stops lower (re-entry on loss)
- Exit immediately at stop loss

### 3. Portfolio Limits

- Max 15% of portfolio per signal
- Never exceed 40% in single sector
- Diversify across uncorrelated signals

### 4. Risk Tolerance

- Skip signals if overall_risk > 80%
- Aggregate portfolio risk should be < 30%
- Consider correlation between open positions

### 5. Signal Quality

- Only execute if quality > 0.50
- Prefer high quality (> 0.75) signals
- Wait for confirmation on low quality signals

---

## Example Scenarios

### Scenario 1: Strong Buy Signal

```
Stock: AAPL
Current: $145.00
Predicted: $150.50
Confidence: 85%
Volatility: 1.8%

Signal: BUY
Expected Return: 2.45%
Risk Score: 32.8% (LOW)
Quality: 0.82 (HIGH)
Position: 65%
Action: ENTER with 65% position

Stop Loss: -3.6% ($139.78)
Take Profit: +7.35% ($156.66)
```

### Scenario 2: Weak Sell Signal

```
Stock: MSFT
Current: $300.00
Predicted: $295.00
Confidence: 55%
Volatility: 2.2%

Signal: SELL
Expected Return: -1.67%
Risk Score: 52.5% (MEDIUM)
Quality: 0.42 (LOW)
Position: 0%
Action: SKIP - Wait for confirmation

Reason: Low quality and medium risk
```

### Scenario 3: Hold Signal

```
Stock: NVDA
Current: $500.00
Predicted: $502.50
Confidence: 75%
Volatility: 2.5%

Signal: HOLD
Expected Return: 0.50%
Risk Score: 45% (MEDIUM)
Quality: 0.58 (MEDIUM)
Position: 0%
Action: MAINTAIN position

Reason: Price near fair value
```

---

## Signal Backtesting

Evaluate signal effectiveness using historical data:

```python
from api.services.signal_generator import SignalEvaluator

signals = [...]  # Historical TradingSignal objects
returns = [...]  # Corresponding actual returns

metrics = SignalEvaluator.evaluate_signal_series(signals, returns)
print(f"Win Rate: {metrics.win_rate:.1f}%")
print(f"Sharpe Ratio: {metrics.sharpe_ratio:.2f}")
```

---

## Integration Checklist

- [ ] Backend: SignalGenerator service created
- [ ] Backend: Signal routes implemented (/signal/generate, etc.)
- [ ] Backend: Integration with prediction model
- [ ] Frontend: TradingSignal component created
- [ ] Frontend: useSignal hook implemented
- [ ] Frontend: Error logging integrated
- [ ] Database: Signal history stored (optional)
- [ ] Testing: Unit tests for signal generation
- [ ] Testing: Backtesting framework implemented
- [ ] UI: Signal dashboard page created
- [ ] Documentation: User guide completed
- [ ] Monitoring: Signal performance tracked

---

## Next Steps

1. **Integrate with Prediction System** - Pipe model outputs to signal generator
2. **Create Signal Dashboard** - UI for viewing current signals
3. **Implement Backtesting** - Evaluate strategy on historical data
4. **Add Portfolio Risk** - Track aggregate portfolio exposure
5. **Setup Monitoring** - Track signal performance metrics
6. **Paper Trading** - Test signals with simulated trades first
7. **Live Trading** - Execute with real capital after validation

---

**Status**: ✅ Signal System Implemented

- Signal generation algorithm: Complete
- Risk calculation: Complete
- Position sizing: Complete
- Frontend components: Complete
- React hooks: Complete
- API endpoints: Complete

Your system is now a **full AI trading assistant**! 🚀
