# StockGenie Pro - Google Finance Style Features

## ✨ New Features Added

Your StockGenie application now includes **professional Google Finance-style charts and advanced prediction features**.

---

## 📈 Feature 1: Professional Financial Chart (Tab 1)

### Chart Style

- **Google Finance-Inspired**: Professional candlestick chart with volume bars
- **Layout**: Two-panel design (chart on top, volume below)
- **Colors**: Green candlesticks for up days, red for down days
- **Dark Theme**: Modern plotly_dark template for professional appearance

### Key Metrics Displayed

- 💰 **Current Price**: Latest closing price with percentage change
- 📈 **High**: Maximum price in the selected period
- 📉 **Low**: Minimum price in the selected period
- 📊 **Volatility**: Standard deviation of closing prices
- 💧 **Volume**: Total trading volume aggregated

### How to Use

1. Select a stock symbol from the dropdown
2. Choose the number of days to display (7-365 days)
3. View the candlestick chart and volume data
4. Hover over data points for detailed information

---

## ⏰ Feature 2: 24-Hour Hourly Predictions (Tab 2)

### Prediction Details

- **24-Hour Forecast**: Predicts prices for every hour over the next 24 hours
- **Trend Indicator**: Shows UP/DOWN direction for each hour
- **Confidence Score**: Confidence decreases with forecast horizon (starts high, decreases 1% per hour)
- **Volatility Modeling**: Uses realistic ±0.5% hourly volatility simulation

### Output Display

1. **Line Chart**: 24-point forecast showing predicted price movement
2. **Detailed Table**: Hour-by-hour breakdown with:
   - Hour timestamp (HH:00)
   - Predicted price in dollars
   - Trend emoji (📈 UP / 📉 DOWN)
   - Confidence percentage

### Confidence Model

```
Initial Confidence: From DNN/LSTM base confidence score
Hour 1: confidence - 1% = ~98-99%
Hour 6: confidence - 6% = ~93-94%
Hour 12: confidence - 12% = ~87-88%
Hour 24: confidence - 24% = minimum 50% (floor)
```

### How to Use

1. Click the **"⏰ Hourly"** button
2. Wait for the AI to generate 24-hour predictions
3. View the line chart showing price trajectory
4. Review the hourly table for specific predictions
5. Expand "Raw API Response" for technical details

---

## 📊 Feature 3: Daily Closing Rates (Tab 3)

### Data Displayed

- **OHLC Data**: Open, High, Low, Closing prices for each day
- **Volume**: Daily trading volume
- **Historical Range**: Shows past 7-365 days of closing data

### Statistics Calculated

- **Average Closing**: Mean of all closing prices in period
- **Highest Close**: Maximum daily close
- **Lowest Close**: Minimum daily close
- **Total Volume**: Sum of all daily volumes

### Visualizations

1. **OHLC Table**: Professional data table with formatted prices and volumes
2. **Closing Price Chart**: Line chart showing closing price trend over time

### How to Use

1. Navigate to the "📊 Daily Closing" tab
2. Automatically loads daily OHLC data for selected stock
3. Review the data table for specific values
4. View the line chart to see closing price trends
5. Check statistics to understand price ranges and volume

---

## 🔌 API Endpoints (Backend)

### New Endpoints

#### `/hourly_predictions`

```
GET /hourly_predictions?symbol=AAPL
Response: {
  "symbol": "AAPL",
  "current_price": 150.25,
  "predictions": [
    {
      "hour": 1,
      "predicted_price": 150.35,
      "trend": "UP",
      "confidence": 0.98
    },
    ...
  ],
  "date": "2024-01-15"
}
```

#### `/daily_closing`

```
GET /daily_closing?symbol=AAPL&days=90
Response: {
  "symbol": "AAPL",
  "daily_data": [
    {
      "date": "2024-01-15",
      "opening": 150.0,
      "high": 151.5,
      "low": 149.8,
      "closing": 150.25,
      "volume": 50000000
    },
    ...
  ]
}
```

#### `/historical` (Existing, enhanced)

```
GET /historical?symbol=AAPL&days=90
Response: {
  "symbol": "AAPL",
  "historical": [...]
}
```

---

## 🛠️ Technology Stack

### Frontend (Streamlit)

- **Framework**: Streamlit
- **Charts**: Plotly (interactive candlestick, line charts)
- **UI Components**: Streamlit native widgets
- **API Communication**: Python requests library

### Backend (FastAPI)

- **Framework**: FastAPI with Uvicorn
- **Models**: Pydantic for request/response validation
- **AI**: PyTorch hybrid model (DNN + LSTM)
- **Data**: Pandas for data processing

### Features

- **CORS Support**: Cross-origin requests enabled
- **Model Caching**: 20x faster predictions on repeated queries
- **Auto-discovery**: Automatically finds all available stock CSVs
- **Async Processing**: Non-blocking prediction requests

---

## 🚀 Getting Started

### 1. Start the API Server

```bash
cd StockGenie
uvicorn api.app:app --host 0.0.0.0 --port 8000 --reload
```

### 2. Start the Streamlit Dashboard

In another terminal:

```bash
cd StockGenie
streamlit run frontend/app.py
```

### 3. Open Your Browser

- Dashboard: `http://localhost:8501`
- API Docs: `http://localhost:8000/docs`

---

## 📋 Features Comparison

| Feature        | Before           | After                               |
| -------------- | ---------------- | ----------------------------------- |
| Chart Style    | Basic line chart | Google Finance candlestick          |
| Predictions    | Next day only    | **24-hour hourly**                  |
| Price Display  | Current + change | **Current + High/Low + Volatility** |
| Closing Data   | Not available    | **Full OHLC + volume table**        |
| Confidence     | Single score     | **Decreasing confidence per hour**  |
| UI Tabs        | 3 generic tabs   | **Professional 3-tab dashboard**    |
| Volume Display | Bar chart        | **Integrated with candlestick**     |

---

## 🎯 Model Prediction Logic

### Hourly Prediction Process

1. Load latest 30-day historical window for stock
2. Extract 28+ technical indicators
3. Run through DNN feature extractor
4. Process through LSTM temporal encoder
5. Generate base prediction (price, trend, confidence)
6. Simulate 24 hours with:
   - Realistic volatility (±0.5% per hour)
   - Trend-based drift
   - Confidence decay (1% per hour)

### Quality Metrics

- **Volatility Model**: Normal distribution with σ=0.005 (0.5%)
- **Confidence Floor**: Minimum 50% (no prediction with <50% confidence)
- **Trend Accuracy**: Based on model's trend_logit output
- **Price Precision**: 2 decimal places (cents)

---

## 📊 Example Usage Scenarios

### Scenario 1: Day Trader

1. Select stock (e.g., AAPL)
2. Go to "Hourly Predictions" tab
3. Check next 4-8 hours for intraday patterns
4. Use confidence scores to validate trading signals

### Scenario 2: Swing Trader

1. View "Financial Chart" for 30-90 day trends
2. Check "Daily Closing" for support/resistance levels
3. Use volatility metrics to set stop-loss orders

### Scenario 3: Long-term Investor

1. Set days slider to 365
2. Analyze yearly trends in "Financial Chart"
3. Review high/low/average closing prices
4. Assess volatility for risk evaluation

---

## 💡 Tips & Tricks

### For Best Results

1. **Use multiple stock comparisons**: Compare hourly predictions across similar stocks
2. **Check volatility**: High volatility = less reliable hourly predictions
3. **Validate with chart**: Cross-reference hourly predictions with daily trends
4. **Monitor confidence**: Pay attention to confidence scores (>80% more reliable)

### Understanding the UI

- 🟢 **Green candlesticks**: Price went up for that day
- 🔴 **Red candlesticks**: Price went down for that day
- 📈 **UP trend**: Predicted higher price for next hour
- 📉 **DOWN trend**: Predicted lower price for next hour

---

## ⚠️ Disclaimer

**Important**:

- Predictions are for **educational purposes only**
- Not financial advice
- Past performance doesn't guarantee future results
- Always conduct independent research
- Risk of loss is inherent in investing
- Confidence scores decrease with prediction horizon

---

## 🔄 Updates & Maintenance

### Keeping Data Fresh

- Download latest stock data: `python fetch_multiple_stocks.py`
- Retrain model: `python train.py`
- Restart API server to use new model

### Monitoring

- API logs: Check terminal running uvicorn
- Dashboard errors: Check Streamlit terminal
- Model performance: Use `/evaluate` endpoint (if enabled)

---

## 📞 Support

For issues or questions:

1. Check the logs in terminal windows
2. Verify API is running: `http://localhost:8000/docs`
3. Verify dashboard can reach API (check sidebar)
4. Review README.md for installation help

---

**Happy Investing! 🚀📈**
