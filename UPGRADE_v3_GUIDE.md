# 🚀 StockGenie Pro v3.0 - Complete Upgrade Guide

## What's New in v3.0

### ✨ Key Features

1. **Daily Closing Rate Predictions** (Instead of Hourly)

   - Removed hourly prediction functionality
   - Focus on accurate daily closing rate predictions
   - Multi-day ahead forecasting (up to 30 days)

2. **Multi-Timeframe Charts**

   - Daily (1 month)
   - 1-3 Month views
   - 6-Month view
   - 1-Year view
   - Max (365 days)
   - Professional Google Finance-style candlestick charts
   - Volume analysis included

3. **Dynamic Model Training**

   - Train models for ANY stock symbol on-demand
   - Real-time training with progress tracking
   - Automatic data fetching from Yahoo Finance
   - Model saved per stock for future predictions

4. **Advanced Visualizations**

   - Beautiful Plotly charts with dark theme
   - Interactive hover information
   - Real-time metrics dashboard
   - Trend indicators (📈 UP / 📉 DOWN)
   - Confidence score display

5. **Performance Metrics**
   - RMSE (Root Mean Squared Error)
   - MAE (Mean Absolute Error)
   - Directional Accuracy
   - Real-time training status monitoring

## Project Structure

```
StockGenie/
├── api/
│   └── app.py                    # FastAPI backend with new endpoints
├── frontend/
│   └── app.py                    # Enhanced Streamlit dashboard
├── data/
│   ├── data_loader.py
│   ├── indicators.py
│   └── sequence_builder.py
├── models/
│   ├── factory.py
│   ├── hybrid_model.py
│   └── checkpoints/              # Per-stock model checkpoints
│       ├── AAPL/best_model.pt
│       ├── MSFT/best_model.pt
│       └── ...
├── utils/
│   ├── config.py
│   ├── data_fetcher.py
│   ├── monte_carlo.py
│   └── seed.py
└── configs/
    └── config.yaml               # Main configuration file
```

## New API Endpoints

### Training Endpoints

#### 1. `/train_model` (POST)

Train a model for a specific stock

**Parameters:**

- `symbol` (str): Stock ticker symbol (e.g., "AAPL")

**Returns:**

```json
{
  "symbol": "AAPL",
  "status": "success",
  "message": "Successfully trained model for AAPL",
  "metrics": {
    "rmse": 2.1234,
    "mae": 1.5678,
    "directional_accuracy": 0.6234
  }
}
```

#### 2. `/training_status` (GET)

Check the training status for a stock

**Parameters:**

- `symbol` (str): Stock ticker symbol

**Returns:**

```json
{
  "symbol": "AAPL",
  "status": "Training epoch 45/100...",
  "message": "Training status for AAPL: Training epoch 45/100..."
}
```

### Prediction Endpoints

#### 3. `/daily_predictions` (GET)

Get daily closing rate predictions for the next N days

**Parameters:**

- `symbol` (str): Stock ticker symbol
- `days` (int, optional): Number of days to predict (default: 5, max: 30)

**Returns:**

```json
{
    "symbol": "AAPL",
    "predictions": [
        {
            "date": "2024-12-18",
            "predicted_close": 245.67,
            "trend": "UP",
            "confidence": 0.87
        },
        ...
    ]
}
```

#### 4. `/historical` (GET)

Get historical OHLCV data

**Parameters:**

- `symbol` (str): Stock ticker symbol
- `days` (int, optional): Number of days (default: 30, max: 365)

**Returns:**

```json
{
    "symbol": "AAPL",
    "historical": [
        {
            "date": "2024-12-17",
            "close": 243.45,
            "high": 245.67,
            "low": 242.10,
            "volume": 123456789
        },
        ...
    ]
}
```

### Utility Endpoints

#### 5. `/supported_symbols` (GET)

List all available stock symbols

**Returns:**

```json
{
    "symbols": ["AAPL", "MSFT", "GOOGL", "TSLA", "META", ...]
}
```

#### 6. `/health` (GET)

Health check with available symbols

**Returns:**

```json
{
    "status": "ok",
    "available_symbols": ["AAPL", "MSFT", ...],
    "device": "cuda"
}
```

## How to Use

### 1. Start the Backend API

```bash
cd StockGenie
python -m uvicorn api.app:app --host 0.0.0.0 --port 8000 --reload
```

### 2. Start the Streamlit Frontend

In a new terminal:

```bash
cd StockGenie
streamlit run frontend/app.py
```

### 3. Using the Dashboard

1. **Select a Stock**: Choose from available symbols in the dropdown
2. **Choose Timeframe**: Select Daily, 1 Month, 3 Months, 6 Months, 1 Year, or Max
3. **View Financial Chart**: See the professional candlestick chart with volume data
4. **Train Model**: Click "Train" button to train a model for the selected stock
5. **Get Predictions**: View daily closing rate predictions
6. **Monitor Metrics**: Track model performance metrics

### 4. Training a Stock for the First Time

When you select a new stock and click "Train":

1. The system fetches 5 years of historical data
2. Adds 28+ technical indicators
3. Trains the neural network (takes 2-10 minutes)
4. Saves the trained model in `models/checkpoints/{SYMBOL}/`
5. Displays evaluation metrics (RMSE, MAE, Directional Accuracy)

## Model Architecture

### Deep Neural Network

**Input Layer:**

- 30-day historical windows
- 28+ technical indicators (OHLCV, Moving Averages, RSI, MACD, etc.)

**Feature Extractor (DNN):**

- 3 fully connected layers (128 → 64 → 32)
- Batch normalization
- Dropout (0.1)

**Temporal Encoder (LSTM/GRU):**

- Single layer bidirectional
- Hidden dimension: 64
- Captures multi-day price patterns

**Output Head:**

- Price prediction (regression)
- Trend prediction (binary classification)
- Confidence score
- Advanced: Probabilistic head for uncertainty quantification

**Total Parameters:** ~250K

## Configuration

Edit `configs/config.yaml` to customize:

```yaml
data:
  window_size: 30 # Historical window for predictions
  forecast_horizon: 1 # Days ahead to predict
  features:
    use_technical_indicators: true

model:
  temporal_type: "lstm" # or "gru"
  dnn:
    hidden_dims: [128, 64]
    dropout: 0.1

training:
  batch_size: 32
  num_epochs: 100
  learning_rate: 0.0005
  val_split: 0.15
  test_split: 0.1
  device: "cuda_if_available" # or "cpu"
```

## Performance Metrics Explained

### RMSE (Root Mean Squared Error)

- Measures prediction accuracy
- Lower is better
- Units: Stock price in dollars
- Example: RMSE of 2.5 means predictions are off by ~$2.50 on average

### MAE (Mean Absolute Error)

- Average absolute difference between predicted and actual
- Less sensitive to outliers than RMSE
- Units: Stock price in dollars

### Directional Accuracy

- Percentage of times the model correctly predicted UP or DOWN
- Range: 0-100%
- Random guess: 50%
- Good models: 55-65%+

## Example Workflow

```python
# 1. Check available stocks
GET /supported_symbols
# Response: {"symbols": ["AAPL", "MSFT", "GOOGL", ...]}

# 2. Train model for a new stock
POST /train_model?symbol=TSLA
# Training in progress... (2-10 minutes)
# Response: Training metrics

# 3. Get predictions
GET /daily_predictions?symbol=TSLA&days=7
# Response: Next 7 days of closing rate predictions

# 4. Get historical data
GET /historical?symbol=TSLA&days=90
# Response: 90 days of OHLCV data

# 5. Make investment decisions (based on predictions + research)
```

## Troubleshooting

### "No data found for {SYMBOL}"

- Run the training endpoint to fetch data
- Or manually add CSV file to `data/{SYMBOL}.csv`

### "Checkpoint not found"

- Train the model first using the `/train_model` endpoint
- Or copy from `models/checkpoints/best_model.pt` to `models/checkpoints/{SYMBOL}/best_model.pt`

### Out of Memory (OOM)

- Reduce batch size in `config.yaml`
- Use CPU instead of GPU (set `device: "cpu"`)
- Reduce model hidden dimensions

### Predictions are unrealistic

- Check that the model is trained (not using random weights)
- Verify sufficient historical data (at least 30+ days)
- Check technical indicators are being calculated

## System Requirements

### Hardware

- **GPU** (Recommended): NVIDIA GPU with CUDA 11.8+
- **CPU** (Fallback): Intel/AMD processor (slower but works)
- **RAM**: 8GB minimum, 16GB recommended
- **Storage**: 2GB for data and models

### Software

- Python 3.9+
- PyTorch 2.0+
- FastAPI, Streamlit
- Yahoo Finance API (yfinance)

## Future Enhancements

- [ ] Real-time streaming data
- [ ] Ensemble predictions from multiple models
- [ ] Monte Carlo uncertainty quantification
- [ ] Advanced regime detection
- [ ] Options pricing predictions
- [ ] Portfolio optimization
- [ ] Mobile app support

## Support & Troubleshooting

For issues or questions:

1. Check the logs in the terminal
2. Verify API is running: `curl http://localhost:8000/health`
3. Verify Streamlit is running: `http://localhost:8501`
4. Check `configs/config.yaml` for correct settings

## Version History

### v3.0 (Current)

- ✅ Daily closing rate predictions (removed hourly)
- ✅ Multi-timeframe charts
- ✅ Dynamic model training per stock
- ✅ Enhanced visualizations
- ✅ Real-time performance metrics

### v2.1

- Hourly predictions
- Single model per checkpoint
- Basic visualizations

### v1.0

- Initial release
- AAPL-only predictions
- Command-line interface

---

**Happy Trading! 🚀📈**

Remember: These predictions are for educational purposes. Always conduct your own research and consult with financial advisors before making investment decisions.
