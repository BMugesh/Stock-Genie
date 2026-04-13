# 🚀 StockGenie v3.0 - Quick Start Guide

## 5-Minute Setup

### Step 1: Install Dependencies (if not already installed)

```bash
pip install torch torchvision torchaudio
pip install fastapi uvicorn pydantic
pip install streamlit plotly pandas numpy
pip install yfinance
```

### Step 2: Start the Backend API

Open **Terminal 1**:

```bash
cd F:\BALA-PRO\AI-DS-Pro\stockgenie\StockGenie
python -m uvicorn api.app:app --host 0.0.0.0 --port 8000 --reload
```

You should see:

```
INFO:     Uvicorn running on http://0.0.0.0:8000
```

**Test the API:**

```bash
curl http://localhost:8000/health
```

### Step 3: Start the Streamlit Frontend

Open **Terminal 2**:

```bash
cd F:\BALA-PRO\AI-DS-Pro\stockgenie\StockGenie
streamlit run frontend/app.py
```

You should see:

```
You can now view your Streamlit app in your browser.
  Local URL: http://localhost:8501
```

Automatically opens in your browser!

## Using the App

### First Time: Training a Stock

1. **Open**: http://localhost:8501
2. **Select Stock**: Choose "AAPL" from dropdown
3. **Click "Train"** button
4. **Wait**: 2-10 minutes for training to complete
5. **View Results**: Check metrics (RMSE, MAE, Accuracy)

### Daily: View Predictions

1. **Select Stock**: Choose your stock
2. **Select Timeframe**: Daily, 1 Month, etc.
3. **View Charts**: Professional candlestick with volume
4. **Check Predictions**: Daily closing rates for next 5 days
5. **Monitor Metrics**: Model performance

## Available Stocks

Pre-loaded stocks (have historical data):

- AAPL, MSFT, GOOGL, TSLA, META, AMZN, NVDA, JPM, JNJ, V

To add more stocks:

1. Click "Train" for any stock symbol
2. System automatically fetches 5 years of data
3. Trains and saves model

## Key Features Explained

### 📈 Financial Chart

- **Green candles**: Price went UP
- **Red candles**: Price went DOWN
- **Volume bars**: Trading volume below chart
- **Timeframes**: Select different date ranges

### 🔮 Daily Predictions

- **Date**: Predicted date
- **Predicted Close**: Expected closing price
- **Trend**: UP (📈) or DOWN (📉)
- **Confidence**: How certain is the model (0-100%)

### 🎓 Model Training

- Fetches 5 years of historical data
- Adds 28+ technical indicators
- Trains neural network (2-10 minutes)
- Saves model per stock
- Shows evaluation metrics

### 📊 Metrics Dashboard

- **RMSE**: Lower is better (prediction accuracy)
- **MAE**: Average prediction error in dollars
- **Directional Accuracy**: % correct trend predictions

## Common Tasks

### Train a New Stock

```
1. Select stock symbol
2. Go to "Model Training" tab
3. Click "🚀 Start Training"
4. Wait for "✅ Training completed"
```

### Get 7-Day Predictions

```
1. Select stock
2. Move "Predict Days Ahead" slider to 7
3. Go to "Daily Predictions" tab
4. See 7-day forecast
```

### Compare Timeframes

```
1. Go to "Financial Chart" tab
2. Change "Timeframe" dropdown
3. View: Daily, 1M, 3M, 6M, 1Y, or Max
```

### Check Model Status

```
1. Go to "Model Training" tab
2. Click "🔍 Check Training Status"
3. See current status: Complete, Training, Error, etc.
```

## Keyboard Shortcuts

| Key | Action       |
| --- | ------------ |
| `r` | Refresh page |
| `c` | Clear cache  |
| `R` | Rerun script |

(In browser Dev Tools → Charts interact with mouse)

## API Reference (For Advanced Users)

### Check API Health

```bash
curl http://localhost:8000/health
```

### Get Available Symbols

```bash
curl http://localhost:8000/supported_symbols
```

### Train a Stock

```bash
curl -X POST "http://localhost:8000/train_model?symbol=TSLA"
```

### Get Predictions

```bash
curl "http://localhost:8000/daily_predictions?symbol=TSLA&days=5"
```

### Get Historical Data

```bash
curl "http://localhost:8000/historical?symbol=TSLA&days=90"
```

## Troubleshooting

### Problem: "Cannot connect to API"

**Solution:**

- Check Terminal 1 (backend) is running
- Verify API URL is `http://localhost:8000`
- Try: `curl http://localhost:8000/health`

### Problem: "No data available for STOCK"

**Solution:**

- Click "Train" to fetch data
- Or manually add CSV to `data/STOCK.csv`

### Problem: "Model takes too long to train"

**Solution:**

- Reduce `batch_size` in `configs/config.yaml`
- Use CPU instead (slower but works)
- Close other apps to free RAM

### Problem: "Out of memory"

**Solution:**

```yaml
# In configs/config.yaml, reduce:
training:
  batch_size: 16 # Down from 32
model:
  dnn:
    hidden_dims: [64, 32] # Smaller model
```

### Problem: "Predictions look wrong"

**Solution:**

- Retrain the model (old model might be stale)
- Check that training completed successfully
- Verify historical data looks correct

## Performance Tips

1. **Faster Training**: Use GPU

   - Check: `curl http://localhost:8000/health | grep device`
   - Should say `"device": "cuda"`

2. **Better Predictions**: Use more data

   - Increase `fetch_period` in `configs/config.yaml`
   - From: `"5y"` to `"10y"` (10 years)

3. **Real-time Updates**: Refresh periodically
   - Click "🔄 Refresh" button regularly
   - Or auto-refresh in browser settings

## Data Privacy

- All data stored locally in `data/` folder
- No data sent to external services (except Yahoo Finance API)
- Models saved in `models/checkpoints/`
- You control all data

## What's Happening Behind the Scenes

1. **Data Collection**: Yahoo Finance API
2. **Feature Engineering**: Technical indicators (28+)
3. **Sequence Building**: 30-day windows
4. **Model Training**: Deep Neural Network (250K params)
5. **Prediction**: Next day closing prices
6. **Visualization**: Plotly charts with dark theme

## Next Steps

1. ✅ Try with AAPL (most data available)
2. ✅ Train a model and check metrics
3. ✅ Compare predictions vs actual prices
4. ✅ Try different stocks
5. ✅ Customize settings in `configs/config.yaml`
6. ✅ Check `UPGRADE_v3_GUIDE.md` for advanced features

## Support

- Check terminal logs for errors
- Read `UPGRADE_v3_GUIDE.md` for detailed docs
- Verify `configs/config.yaml` settings
- Test API with `curl` commands

---

**You're all set! Happy trading! 🚀📈**

Remember: These are AI predictions for education. Always do your own research!
