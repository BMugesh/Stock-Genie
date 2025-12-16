# StockGenie Multi-Stock Usage Guide

## 🎯 Overview

StockGenie has been upgraded to support **multiple stocks** with full multi-stock prediction capabilities. The system now includes:

- ✅ **Multi-stock data fetching** - Download historical data for any stock
- ✅ **Dynamic stock selection** - Choose any stock in the API and frontend
- ✅ **Interactive dashboard** - Charts, trends, and predictions per stock
- ✅ **Model reusability** - Single trained model works for all stocks
- ✅ **Automatic discovery** - API auto-detects available stocks

---

## 📥 Step 1: Download Stock Data

### Option A: Download Multiple Popular Stocks (Recommended)

```bash
python -m StockGenie.fetch_multiple_stocks --period 5y
```

This downloads default stocks:

- **AAPL** (Apple)
- **MSFT** (Microsoft)
- **GOOGL** (Google)
- **TSLA** (Tesla)
- **AMZN** (Amazon)
- **META** (Meta)
- **NVDA** (Nvidia)
- **JPM** (JPMorgan)
- **V** (Visa)
- **JNJ** (Johnson & Johnson)

### Option B: Download Custom Stocks

```bash
python -m StockGenie.fetch_multiple_stocks --symbols AAPL,MSFT,AMZN,BRK.B,JNJ --period 10y
```

### Option C: Download Single Stock

```bash
python -m StockGenie.fetch_data --symbol AAPL --period 5y
```

**Data will be saved to:** `data/{SYMBOL}.csv`

---

## 🏋️ Step 2: Train the Model

The model is trained on one stock but works for **any stock** with the same feature structure.

### Configure Training Stock

Edit `configs/config.yaml`:

```yaml
data:
  symbol: "AAPL" # Stock to train on
  csv_path: "data/AAPL.csv" # Path to training data
  auto_fetch: true
  fetch_period: "10y"
  features:
    window_size: 30 # 30-day input sequence
    forecast_horizon: 1 # Predict 1 day ahead
    use_technical_indicators: true
```

### Start Training

```bash
python -m StockGenie.train
```

**Monitor training:**

- Loss metrics are printed to console
- Best checkpoint saved to: `models/checkpoints/best_model.pt`
- Training typically takes 5-30 minutes depending on data size and GPU

---

## 🚀 Step 3: Start the API Server

```bash
uvicorn StockGenie.api.app:app --host 0.0.0.0 --port 8000
```

**The API will automatically:**

- Detect all stock CSVs in `data/` directory
- Load the trained model once and reuse it
- Cache models in memory for efficiency

### API Endpoints

#### Health Check

```bash
curl http://localhost:8000/health
```

Response:

```json
{
  "status": "ok",
  "available_symbols": ["AAPL", "MSFT", "GOOGL", "TSLA", "AMZN"],
  "device": "cuda"
}
```

#### Get Available Symbols

```bash
curl http://localhost:8000/supported_symbols
```

Response:

```json
{
  "symbols": ["AAPL", "MSFT", "GOOGL", "TSLA", "AMZN", ...]
}
```

#### Get Next-Day Prediction

```bash
curl "http://localhost:8000/predict_latest?symbol=MSFT"
```

Response:

```json
{
  "symbol": "MSFT",
  "next_price": 420.75,
  "trend": "UP",
  "confidence": 0.87,
  "current_price": 418.32,
  "price_change_pct": 0.58
}
```

#### Get Historical Data

```bash
curl "http://localhost:8000/historical?symbol=GOOGL&days=30"
```

Response:

```json
{
  "symbol": "GOOGL",
  "historical": [
    {
      "date": "2024-11-15",
      "close": 175.42,
      "high": 176.50,
      "low": 174.80,
      "volume": 23456789
    },
    ...
  ]
}
```

---

## 📊 Step 4: Launch Interactive Dashboard

```bash
streamlit run StockGenie/frontend/app.py
```

The dashboard will open at: `http://localhost:8501`

### Dashboard Features

#### 🔧 Sidebar Settings

- API URL configuration
- List of available symbols
- Quick reference panel

#### 📈 Trends & History Tab

- **Interactive price chart** with Plotly candlestick view
- **Volume visualization** on secondary axis
- **Statistics:**
  - Current Price
  - Period Change (%)
  - 52-Week High/Low
  - Volatility (Std Dev)
  - Total Volume

#### 🔮 Prediction Tab

- **Next-day prediction** for selected stock
- **Current price** and predicted price
- **Expected change** percentage
- **Trend direction** (UP/DOWN) with emoji indicators
- **Confidence score** (0-100%)
- **Detailed metrics** expandable view

#### 📊 Advanced Analysis Tab

- **Moving averages:** 20-day, 50-day, 200-day
- **Trend indicators:**
  - Price above 20-day MA?
  - Price above 200-day MA?
- **Historical volatility** analysis
- **Price momentum** visualization

---

## 📈 Example Workflow

### Complete Setup from Scratch

```bash
# 1. Download data
python -m StockGenie.fetch_multiple_stocks --symbols AAPL,MSFT,GOOGL --period 5y

# 2. Train model (on terminal 1)
python -m StockGenie.train

# 3. Start API (on terminal 2)
uvicorn StockGenie.api.app:app --host 0.0.0.0 --port 8000

# 4. Start dashboard (on terminal 3)
streamlit run StockGenie/frontend/app.py

# 5. Open browser and go to:
# http://localhost:8501
```

### Quick Prediction from CLI

```bash
# Get AAPL prediction
curl "http://localhost:8000/predict_latest?symbol=AAPL"

# Get MSFT last 60 days history
curl "http://localhost:8000/historical?symbol=MSFT&days=60"

# List all stocks
curl "http://localhost:8000/supported_symbols"
```

---

## 🎨 Customization

### Add More Stocks to Dashboard

Edit `fetch_multiple_stocks.py` DEFAULT_SYMBOLS:

```python
DEFAULT_SYMBOLS = [
    "AAPL", "MSFT", "GOOGL", "TSLA",
    "YOUR_STOCK_HERE",  # Add any NYSE/NASDAQ symbol
]
```

### Adjust Model Parameters

Edit `configs/config.yaml`:

```yaml
model:
  temporal_type: "lstm" # or "gru"
  dnn:
    hidden_dims: [256, 128] # Larger network
    dropout: 0.2
  temporal:
    hidden_dim: 128
    num_layers: 2 # Deeper LSTM
    bidirectional: true # Bidirectional encoding

training:
  num_epochs: 150
  learning_rate: 0.0001
  batch_size: 64
```

### Enable Sentiment Analysis (Optional)

```yaml
model:
  sentiment:
    enabled: true
    vocab_size: 30522
    max_seq_len: 64
    embedding_dim: 64
    num_heads: 4
    num_layers: 2
```

---

## ⚡ Performance Optimization

### GPU Usage

Model automatically uses GPU if available. Verify:

```bash
# In Python
import torch
print(torch.cuda.is_available())      # Should be True
print(torch.cuda.get_device_name(0))  # Shows GPU name
```

### Model Caching

API caches models in memory after first load. Subsequent predictions are much faster.

### Data Caching

Consider updating stock data periodically:

```bash
# Force refresh AAPL data
python -m StockGenie.fetch_data --symbol AAPL --force --period 1y
```

---

## 🐛 Troubleshooting

### Issue: "No data found for MSFT"

**Solution:** Download the stock first:

```bash
python -m StockGenie.fetch_multiple_stocks --symbols MSFT
```

### Issue: API returns "Model is not initialized"

**Solution:** Train the model:

```bash
python -m StockGenie.train
```

### Issue: "Numeric input dim mismatch"

**Solution:** This means model was trained on different features. Retrain:

```bash
python -m StockGenie.train
```

### Issue: Slow predictions

**Solution:** Use GPU and ensure batch size matches your hardware:

```yaml
training:
  device: "cuda_if_available"
  batch_size: 128 # Increase for faster training
```

---

## 📊 Understanding Predictions

### Price Prediction

The model predicts the next trading day's closing price based on the last 30 days of data.

### Trend Direction

- **UP**: Model predicts price will increase
- **DOWN**: Model predicts price will decrease

### Confidence Score

- **0.9+**: High confidence prediction
- **0.7-0.9**: Moderate confidence
- **<0.7**: Low confidence, treat with caution

### Price Change %

- **Positive**: Expected increase from current price
- **Negative**: Expected decrease from current price

---

## 🎓 Model Architecture

```
Input (30-day window of OHLCV + Technical Indicators)
     ↓
DNN Feature Extractor (Processes each day's features)
     ↓
LSTM/GRU Temporal Encoder (Learns temporal patterns)
     ↓
Optional Sentiment Encoder (Market sentiment - if enabled)
     ↓
Fusion Layer (Combines all signals)
     ↓
Prediction Head
     ├─ Next-Day Price
     ├─ Trend (UP/DOWN)
     └─ Confidence Score
```

---

## 📝 Important Notes

⚠️ **Disclaimer:**

- Predictions are for **educational purposes only**
- Not financial advice
- Always conduct independent research
- Past performance ≠ future results
- Use as one input among many decision factors

---

## 🤝 Support & Feedback

For issues or improvements, please refer to the main README.md or project issues.

---

**Happy predicting! 🚀📈**
