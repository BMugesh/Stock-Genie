# Integration Guide: From Predictions to Trading Signals

Complete step-by-step guide to integrate the AI trading signal system into StockGenie.

---

## Part 1: Backend Integration

### Step 1: Register Signal Routes in FastAPI

Edit `api/main.py`:

```python
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from api.routes.signals import setup_signal_routes  # ADD THIS
from api.core.config import settings

app = FastAPI(title="StockGenie API")

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register routes
setup_signal_routes(app)  # ADD THIS - Sets up /signal/* endpoints

# ... rest of your code
```

### Step 2: Create Prediction-to-Signal Pipeline

Create `api/services/prediction_to_signal.py`:

```python
from typing import Optional
import numpy as np
from api.services.signal_generator import SignalGenerator, TradingSignal
from api.core.config import logger

class PredictionSignalPipeline:
    """Convert model predictions to trading signals"""

    @staticmethod
    def predict_to_signal(
        symbol: str,
        current_price: float,
        predicted_price: float,
        prediction_confidence: float,
        volatility: float,
        historical_volatility_pct: Optional[float] = None
    ) -> TradingSignal:
        """
        Pipeline: Model prediction → Trading signal

        Args:
            symbol: Stock symbol
            current_price: Current market price
            predicted_price: Model's price prediction
            prediction_confidence: Model confidence [0-1]
            volatility: Predicted volatility [0-1]
            historical_volatility_pct: Historical volatility percentage

        Returns:
            TradingSignal with BUY/SELL/HOLD recommendation

        Example:
            >>> signal = PredictionSignalPipeline.predict_to_signal(
            ...     symbol="AAPL",
            ...     current_price=145.00,
            ...     predicted_price=150.50,
            ...     prediction_confidence=0.85,
            ...     volatility=0.018,
            ...     historical_volatility_pct=18.5
            ... )
            >>> print(f"Action: {signal.action}")
            >>> print(f"Position: {signal.position_size * 100:.0f}%")
        """

        # Validate inputs
        if current_price <= 0 or predicted_price <= 0:
            raise ValueError("Prices must be positive")

        if not (0 <= prediction_confidence <= 1):
            raise ValueError("Confidence must be between 0 and 1")

        # Generate signal
        signal = SignalGenerator.generate_signal(
            symbol=symbol,
            predicted_price=predicted_price,
            current_price=current_price,
            prediction_confidence=prediction_confidence,
            volatility=volatility,
            historical_volatility_pct=historical_volatility_pct or (volatility * 100)
        )

        logger.info(
            f"Signal generated: {symbol} {signal.action} "
            f"(quality={signal.signal_quality:.2f}, "
            f"risk={signal.risk_score.overall_risk:.0f}%)"
        )

        return signal

    @staticmethod
    def batch_predict_to_signals(
        predictions: list[dict]
    ) -> list[TradingSignal]:
        """
        Batch convert predictions to signals

        Args:
            predictions: List of prediction dicts
                Each: {
                    'symbol': str,
                    'current_price': float,
                    'predicted_price': float,
                    'prediction_confidence': float,
                    'volatility': float,
                    'historical_volatility_pct': Optional[float]
                }

        Returns:
            List of TradingSignal objects
        """
        signals = []
        for pred in predictions:
            try:
                signal = PredictionSignalPipeline.predict_to_signal(**pred)
                signals.append(signal)
            except Exception as e:
                logger.error(f"Error processing {pred.get('symbol')}: {e}")

        return signals
```

### Step 3: Add Signal Endpoint to Prediction API

Edit your existing prediction endpoint to also return signals:

```python
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from api.services.prediction_to_signal import PredictionSignalPipeline

router = APIRouter(prefix="/api", tags=["predictions"])

class PredictionWithSignalRequest(BaseModel):
    symbol: str
    # ... other prediction params

class PredictionWithSignalResponse(BaseModel):
    prediction: dict
    signal: dict  # TradingSignal data

@router.post("/predict-with-signal")
async def predict_with_signal(request: PredictionWithSignalRequest):
    """Get prediction AND trading signal in one call"""

    try:
        # Get prediction from your model
        prediction = await get_model_prediction(request.symbol)

        # Convert to signal
        signal = PredictionSignalPipeline.predict_to_signal(
            symbol=request.symbol,
            current_price=prediction['current_price'],
            predicted_price=prediction['predicted_price'],
            prediction_confidence=prediction['confidence'],
            volatility=prediction['volatility']
        )

        return {
            "prediction": prediction,
            "signal": signal.dict()
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
```

---

## Part 2: Frontend Integration

### Step 1: Add Signal Hook to React Components

```typescript
// Example: Import in your prediction display component
import { useSignal } from "@/hooks/useSignal";
import { TradingSignal } from "@/components/TradingSignal";

function PredictionDisplay({ prediction }) {
  const { generateSignal, signal, loading, error } = useSignal();

  useEffect(() => {
    if (prediction) {
      generateSignal({
        symbol: prediction.symbol,
        predicted_price: prediction.predicted_price,
        current_price: prediction.current_price,
        prediction_confidence: prediction.confidence,
        volatility: prediction.volatility
      });
    }
  }, [prediction]);

  return (
    <div className="grid grid-cols-2 gap-4">
      {/* Prediction Display */}
      <div className="bg-blue-50 p-4 rounded">
        <h3>Prediction</h3>
        <p>Price: ${prediction.predicted_price.toFixed(2)}</p>
        <p>Confidence: {(prediction.confidence * 100).toFixed(0)}%</p>
      </div>

      {/* Signal Display */}
      <div>
        {loading && <p>Generating signal...</p>}
        {error && <p className="text-red-500">{error}</p>}
        {signal && (
          <TradingSignal
            data={signal}
            size="lg"
            showDetails={true}
            onActionClick={(action) => handleExecuteTrade(action)}
          />
        )}
      </div>
    </div>
  );
}
```

### Step 2: Create Signal Dashboard Page

Create `src/pages/SignalDashboard.tsx`:

```typescript
import { useState, useEffect } from "react";
import { useSignal } from "@/hooks/useSignal";
import { TradingSignal } from "@/components/TradingSignal";

interface StockPrediction {
  symbol: string;
  predicted_price: number;
  current_price: number;
  prediction_confidence: number;
  volatility: number;
}

export function SignalDashboard() {
  const [stocks, setStocks] = useState<StockPrediction[]>([]);
  const { generateBatch, signals, loading } = useSignal();

  // Load predictions
  useEffect(() => {
    loadPredictions();
  }, []);

  async function loadPredictions() {
    try {
      const response = await fetch("/api/predictions/all");
      const predictions = await response.json();
      setStocks(predictions);

      // Generate signals for all
      await generateBatch(
        predictions.map(p => ({
          symbol: p.symbol,
          predicted_price: p.predicted_price,
          current_price: p.current_price,
          prediction_confidence: p.prediction_confidence,
          volatility: p.volatility
        }))
      );
    } catch (error) {
      console.error("Failed to load predictions:", error);
    }
  }

  return (
    <div className="p-6">
      <h1 className="text-3xl font-bold mb-6">Trading Signals</h1>

      {loading && <p>Loading signals...</p>}

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {signals?.map((signal) => (
          <TradingSignal
            key={signal.symbol}
            data={signal}
            size="md"
            showDetails={false}
          />
        ))}
      </div>
    </div>
  );
}
```

### Step 3: Add Signal Alerts

Create `src/components/SignalAlert.tsx`:

```typescript
import { useSignal } from "@/hooks/useSignal";
import { CompactSignal } from "@/components/TradingSignal";

export function SignalAlert({ signal }) {
  const { shouldExecute } = useSignal();

  if (!shouldExecute(signal)) return null;

  return (
    <div className="fixed top-4 right-4 bg-white shadow-lg rounded p-4 max-w-sm">
      <div className="flex items-center justify-between mb-3">
        <h3 className="font-bold">{signal.symbol}</h3>
        <span className="text-sm text-gray-500">{signal.action}</span>
      </div>
      <CompactSignal data={signal} />
      <div className="mt-3 flex gap-2">
        <button
          onClick={() => executeSignal(signal)}
          className="flex-1 bg-green-500 text-white px-3 py-2 rounded"
        >
          Execute
        </button>
        <button
          onClick={() => dismissSignal(signal)}
          className="flex-1 bg-gray-300 px-3 py-2 rounded"
        >
          Dismiss
        </button>
      </div>
    </div>
  );
}
```

---

## Part 3: Example: Complete Signal-Based Trade

### Full Pipeline Example

```python
# File: examples/run_signal_trading.py

from api.services.signal_generator import SignalGenerator
from api.services.prediction_to_signal import PredictionSignalPipeline
from api.core.config import logger

def main():
    """Complete example: Prediction → Signal → Decision"""

    # 1. Get price prediction from model
    symbol = "AAPL"
    current_price = 145.00
    predicted_price = 150.50
    confidence = 0.85
    volatility = 0.018

    logger.info(f"=== Processing {symbol} ===")
    logger.info(f"Current Price: ${current_price}")
    logger.info(f"Predicted Price: ${predicted_price}")
    logger.info(f"Confidence: {confidence * 100:.0f}%")

    # 2. Convert prediction to signal
    signal = PredictionSignalPipeline.predict_to_signal(
        symbol=symbol,
        current_price=current_price,
        predicted_price=predicted_price,
        prediction_confidence=confidence,
        volatility=volatility,
        historical_volatility_pct=18.5
    )

    # 3. Display signal details
    logger.info(f"\n--- SIGNAL GENERATED ---")
    logger.info(f"Action: {signal.action}")
    logger.info(f"Quality: {signal.signal_quality:.2%}")
    logger.info(f"Risk Level: {signal.risk_score.risk_level.value}")
    logger.info(f"Overall Risk: {signal.risk_score.overall_risk:.1f}%")
    logger.info(f"Position Size: {signal.position_size:.1%}")
    logger.info(f"Stop Loss: {signal.stop_loss_pct:.2f}%")
    logger.info(f"Take Profit: {signal.take_profit_pct:.2f}%")
    logger.info(f"Reason: {signal.signal.support_reason}")

    # 4. Make trading decision
    logger.info(f"\n--- DECISION ---")

    if signal.action == "HOLD" or signal.signal_quality < 0.50:
        logger.info("❌ SKIP: Hold or low quality signal")
        return

    if signal.risk_score.overall_risk > 80:
        logger.info("❌ SKIP: Risk too high")
        return

    logger.info(f"✅ EXECUTE: {signal.action} {symbol}")
    logger.info(f"  Position: {signal.position_size * 100:.0f}%")
    logger.info(f"  Entry: ${current_price}")
    logger.info(f"  Stop: ${current_price * (1 + signal.stop_loss_pct / 100):.2f}")
    logger.info(f"  Target: ${current_price * (1 + signal.take_profit_pct / 100):.2f}")

    # 5. Execute trade (placeholder)
    execute_trade(signal)

def execute_trade(signal):
    """Placeholder: Execute actual trade"""
    logger.info(f"📊 Executing {signal.action} order for {signal.symbol}...")
    # Your trading execution code here

if __name__ == "__main__":
    main()
```

---

## Part 4: Testing the Integration

### Unit Test Example

```python
# File: tests/test_signal_integration.py

import pytest
from api.services.prediction_to_signal import PredictionSignalPipeline

def test_predict_to_signal_buy():
    """Test BUY signal generation"""
    signal = PredictionSignalPipeline.predict_to_signal(
        symbol="AAPL",
        current_price=100.0,
        predicted_price=103.0,  # +3%
        prediction_confidence=0.85,
        volatility=0.018
    )

    assert signal.action == "BUY"
    assert signal.signal_quality > 0.7
    assert 0 < signal.position_size <= 1.0

def test_predict_to_signal_sell():
    """Test SELL signal generation"""
    signal = PredictionSignalPipeline.predict_to_signal(
        symbol="MSFT",
        current_price=300.0,
        predicted_price=295.0,  # -1.67%
        prediction_confidence=0.75,
        volatility=0.022
    )

    assert signal.action in ["SELL", "HOLD"]
    assert signal.risk_score.overall_risk > 0

def test_predict_to_signal_batch():
    """Test batch signal generation"""
    predictions = [
        {
            "symbol": "AAPL",
            "current_price": 145.0,
            "predicted_price": 150.5,
            "prediction_confidence": 0.85,
            "volatility": 0.018
        },
        {
            "symbol": "MSFT",
            "current_price": 300.0,
            "predicted_price": 308.0,
            "prediction_confidence": 0.72,
            "volatility": 0.020
        }
    ]

    signals = PredictionSignalPipeline.batch_predict_to_signals(predictions)

    assert len(signals) == 2
    assert all(s.symbol in ["AAPL", "MSFT"] for s in signals)
```

---

## Part 5: Deployment Checklist

### Backend

- [ ] Register `setup_signal_routes(app)` in `api/main.py`
- [ ] Create `PredictionSignalPipeline` service
- [ ] Add signal endpoint to prediction routes
- [ ] Test signal generation with mock predictions
- [ ] Add database logging for signals (optional)

### Frontend

- [ ] Import `useSignal` hook in components
- [ ] Create `TradingSignal` component display
- [ ] Add signal to prediction display page
- [ ] Create dedicated Signal Dashboard page
- [ ] Add alert system for high-quality signals

### Testing & Validation

- [ ] Run unit tests for signal generation
- [ ] Test API endpoints with Postman/curl
- [ ] Validate React components render correctly
- [ ] Test error handling and edge cases
- [ ] Backtest on historical data (optional)

### Documentation

- [ ] Add API documentation
- [ ] Create user guide for signals
- [ ] Document decision-making framework
- [ ] Record demo video (optional)

---

## Quick Start

### Backend Only (Python)

```bash
# 1. Ensure signal service exists
ls api/services/signal_generator.py

# 2. Test signal generation
python -m examples.run_signal_trading

# 3. Start API
uvicorn api.main:app --reload
```

### Frontend Only (React)

```bash
# 1. Test signal hook
npm test -- useSignal.test.ts

# 2. Run story book for components
npm run storybook

# 3. Start frontend
npm run dev
```

### Full Stack

```bash
# Terminal 1: Backend
cd api && uvicorn main:app --reload

# Terminal 2: Frontend
cd stockgenie-dashboard && npm run dev

# Browser:
# Navigate to http://localhost:3000/signals
```

---

## Troubleshooting

### Signal Generation Fails

```python
# Check inputs are valid
assert current_price > 0
assert predicted_price > 0
assert 0 <= prediction_confidence <= 1
assert volatility > 0
```

### React Component Not Displaying

```typescript
// Check signal data exists
console.log(signal);

// Check useSignal hook called
const { signal } = useSignal();
console.log(signal);

// Check Tailwind CSS loaded
```

### API Endpoint Returns 404

```bash
# Verify route registered
curl http://localhost:8000/signal/generate -X POST

# Check main.py calls setup_signal_routes(app)
grep "setup_signal_routes" api/main.py
```

---

## Next Evolution

After signals are working, consider:

1. **Portfolio Optimization** - Multi-stock portfolio weighting
2. **Backtesting Framework** - Historical signal performance
3. **Live Paper Trading** - Simulate trades without real money
4. **Risk Monitoring** - Real-time portfolio risk dashboard
5. **ML Model Improvement** - Use signal performance to retrain models

---

**Your AI trading assistant is ready to deploy!** 🚀
