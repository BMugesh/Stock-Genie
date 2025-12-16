# 🚀 StockGenie Pro - Quick Start Guide

## ⚡ 30-Second Setup

### 1. Install Dependencies (one time)

```bash
pip install fastapi uvicorn streamlit plotly numpy pandas torch pydantic requests
```

### 2. Start API Server (Terminal 1)

```bash
cd f:\BALA-PRO\AI-DS-Pro\stockgenie\StockGenie
uvicorn api.app:app --host 0.0.0.0 --port 8000 --reload
```

### 3. Start Dashboard (Terminal 2)

```bash
cd f:\BALA-PRO\AI-DS-Pro\stockgenie\StockGenie
streamlit run frontend/app.py
```

### 4. Open Browser

- Dashboard: http://localhost:8501
- API Docs: http://localhost:8000/docs

---

## 📊 3 Amazing Features

### Feature 1: 📈 Google Finance-Style Charts

**Location**: Tab 1 - "Financial Chart"

Shows professional candlestick charts just like Google Finance:

- ✅ Green/red candlesticks
- ✅ Volume bars
- ✅ Current price, High, Low, Volatility
- ✅ Interactive tooltips

### Feature 2: ⏰ 24-Hour Hourly Predictions

**Location**: Tab 2 - "Hourly Predictions"

Predicts prices for **every hour** of the next 24 hours:

- ✅ Hour-by-hour forecast
- ✅ Trend direction (UP/DOWN)
- ✅ Confidence scores (decreases over time)
- ✅ Both chart and table view

### Feature 3: 📊 Daily Closing Rates

**Location**: Tab 3 - "Daily Closing"

Complete daily stock data with OHLCV:

- ✅ Open, High, Low, Close prices
- ✅ Trading volume
- ✅ Historical data (7-365 days)
- ✅ Professional data table

---

## 🎯 Basic Usage

1. **Select a stock**: Dropdown at top (AAPL, MSFT, GOOGL, TSLA, etc.)
2. **Choose time range**: Slider (7-365 days)
3. **Click tabs**:
   - **Tab 1**: See candlestick chart automatically
   - **Tab 2**: Click "⏰ Hourly" button to generate predictions
   - **Tab 3**: See daily closing rates automatically

---

## 💡 Common Tasks

### View Apple Stock Chart

1. Select "AAPL" from dropdown
2. Go to "Financial Chart" tab
3. Hover over candles for details

### Get Next 24 Hours Prediction

1. Select any stock
2. Go to "Hourly Predictions" tab
3. Click "⏰ Hourly" button
4. Wait for chart to load
5. Review table and confidence scores

### Check Daily Prices

1. Select any stock
2. Go to "Daily Closing" tab
3. Scroll through OHLCV table
4. Check statistics at bottom

### Compare Multiple Stocks

1. Run dashboard in two browser tabs
2. Select different stocks in each tab
3. Compare charts side-by-side

---

## 🔑 Key Indicators Explained

### Candlestick Chart

- 🟢 **Green**: Price went UP that day
- 🔴 **Red**: Price went DOWN that day
- **Top of wick**: Highest price
- **Bottom of wick**: Lowest price
- **Body**: Open to close range

### Hourly Predictions

- **Confidence**: Trust level for that prediction
  - 98% (Hour 1) = Very reliable
  - 80% (Hour 8) = Fairly reliable
  - 50% (Hour 24) = Least reliable

### Daily Stats

- **Average**: Mean closing price
- **High**: Best price of period
- **Low**: Worst price of period
- **Volume**: Total shares traded

---

## ✅ Quick Verification

Test that everything works:

```bash
# In Python
import requests

# Check API
resp = requests.get('http://localhost:8000/supported_symbols')
print(resp.json())  # Should list available stocks

# Get hourly predictions
resp = requests.get('http://localhost:8000/hourly_predictions?symbol=AAPL')
data = resp.json()
print(f"Got 24 predictions for {data['symbol']}")
print(f"Hour 1: ${data['predictions'][0]['predicted_price']:.2f}")

# Get daily closing
resp = requests.get('http://localhost:8000/daily_closing?symbol=AAPL&days=7')
data = resp.json()
print(f"Got {len(data['daily_data'])} days of data")
```

---

## 🐛 Troubleshooting

| Problem               | Solution                                                  |
| --------------------- | --------------------------------------------------------- |
| "Module not found"    | Run: `pip install fastapi uvicorn streamlit plotly`       |
| Can't connect to API  | Check API terminal - should say "running on 0.0.0.0:8000" |
| No stocks in dropdown | Download data: `python fetch_multiple_stocks.py`          |
| Empty charts          | Check stock CSV files exist in `data/` folder             |
| Slow predictions      | Normal on first run (model loading), then fast            |

---

## 📚 Need Help?

1. **Feature Details**: Read `GOOGLE_FINANCE_FEATURES.md`
2. **Technical Info**: Read `FINAL_IMPLEMENTATION_REPORT.md`
3. **API Docs**: Open `http://localhost:8000/docs`
4. **Code Comments**: Check `api/app.py` and `frontend/app.py`

---

## 🎓 What You Have

✅ Professional stock charting (Google Finance style)
✅ AI-powered hourly predictions (24-hour forecast)
✅ Complete daily OHLCV data (historical analysis)
✅ Multi-stock support (unlimited stocks)
✅ Interactive dashboard (modern UI)
✅ Fast async API (scalable backend)

**Everything is production-ready. Start using it now!** 🚀

---

_Quick Start Guide | StockGenie Pro v2.1_
