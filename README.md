# StockGenie — Hybrid AI for Stock Price Prediction

StockGenie is an end-to-end, hybrid deep learning system for **next-day stock price prediction**.
It combines heterogeneous signals (price/volume + technical indicators + optional text sentiment)
using a hybrid deep learning architecture.

## Key Features

- **DNN feature extractor** over technical and numerical features
- **LSTM/GRU temporal encoder** over price/indicator sequences
- **Transformer-based sentiment encoder** (optional, off by default)
- **Late-fusion prediction head** producing:
  - Next-day stock price
  - Trend (UP/DOWN)
  - Confidence score in [0, 1]
- **FastAPI backend** for serving predictions
- **Streamlit frontend** for a simple dashboard
- GPU acceleration when available, and reproducible seeds

## Project Structure

```text
StockGenie/
  data/
    __init__.py
    data_loader.py        # CSV loader, dataset, DataLoader helpers
    indicators.py         # Technical indicators
    sequence_builder.py   # Rolling window sequence construction
  models/
    __init__.py
    dnn.py                # DNNFeatureExtractor
    lstm.py               # TemporalModule (LSTM/GRU)
    sentiment_transformer.py
    hybrid_model.py       # HybridStockModel (DNN + RNN + sentiment)
    factory.py            # Build HybridStockModel from config
  utils/
    __init__.py
    config.py             # YAML config + paths loaders
    seed.py               # Reproducible seeds and device selection
  api/
    __init__.py
    app.py                # FastAPI application
  frontend/
    __init__.py
    app.py                # Streamlit dashboard
  configs/
    config.yaml           # Training + model + API/frontend config
    paths.yaml            # Base directories
  notebooks/
    # (Your exploratory notebooks go here)
  logs/
  artifacts/
  README.md
  requirements.txt
```

## Architecture

High-level hybrid model diagram (numeric-only path shown; sentiment optional):

```text
   Price/Indicators Sequences       Optional Text Tokens
   (T x F numeric features)         (L tokens per news/headline)
                │                               │
                ▼                               ▼
        DNNFeatureExtractor         SentimentTransformerEncoder
        (per timestep MLP)         (token + position embeddings +
                │                   TransformerEncoder + pooling)
                ▼                               │
         TemporalModule                        ▼
           (LSTM/GRU)              Sentiment embedding (vector)
                │                               │
                └──────────────┬────────────────┘
                               ▼
                        Fusion MLP
                               │
                  ┌────────────┼────────────┐
                  ▼            ▼            ▼
           Next-day price   Trend logit   Confidence
```

### Data Flow

1. Raw OHLCV CSV is loaded from `configs/config.yaml:data.csv_path`.
2. Optional **technical indicators** are added (`data/indicators.py`).
3. Fixed-length rolling windows are built (`data/sequence_builder.py`).
4. Windows are split into train/val/test (`data/data_loader.py`).
5. **DNN → LSTM/GRU → (optional) Transformer sentiment → Fusion head**.
6. Model outputs next-day price, UP/DOWN trend, and a confidence score.

## Setup

1. Create and activate a virtual environment (recommended).
2. Install dependencies:

```bash
pip install -r requirements.txt
```

3. **Fetch data for multiple stocks** (NEW!):

```bash
python -m StockGenie.fetch_multiple_stocks --symbols AAPL,MSFT,GOOGL,TSLA --period 5y
```

Or use the default set of popular stocks:

```bash
python -m StockGenie.fetch_multiple_stocks --period 10y
```

This will download OHLCV data for each stock and save them as individual CSV files
in the `data/` directory.

Expected columns (case-insensitive, `Date` and `Close` are required):

- `Date`
- `Open`
- `High`
- `Low`
- `Close`
- `Volume`

## Configuration

Main configuration lives in `configs/config.yaml`:

- `data` — CSV path, symbol, feature options (window size, horizon, indicators).
- `model` — temporal type (`lstm` / `gru`), hidden sizes, sentiment settings.
- `training` — batch size, epochs, learning rate, splits, device, checkpoint path.
- `api` — FastAPI host/port.
- `frontend` — Base URL for the API used by the Streamlit app.

Directory paths are defined in `configs/paths.yaml` and resolved relative to the
StockGenie package root.

## Training

From the `StockGenie` package root (the directory containing this README):

```bash
# Train on a specific stock
python -m StockGenie.train
```

This will:

- Load the CSV (configured via `data.csv_path` and `data.symbol`).
- Build sequences for prediction.
- Split into train/val/test according to `val_split` and `test_split`.
- Train the hybrid model for `num_epochs`.
- Save the best model checkpoint (lowest validation RMSE) to
  `training.checkpoint_path` (default `models/checkpoints/best_model.pt`).

## Evaluation

After training, evaluate on the held-out test set:

```bash
python -m StockGenie.evaluate
```

You will see metrics including:

- RMSE
- MAE
- Directional accuracy (based on price changes)
- Trend BCE loss
- Trend accuracy (UP/DOWN classification)

## API (FastAPI Backend)

Start the API server (from the project root where `StockGenie/` lives):

```bash
uvicorn StockGenie.api.app:app --host 0.0.0.0 --port 8000
```

**Key Features:**

- **Multi-stock support**: Automatically detects all available stock CSV files
- **Model caching**: Efficiently loads models once and reuses them
- **Dynamic stock selection**: Query any stock with data available

**Key endpoints:**

- `GET /health` — Health check with available symbols and device info.
- `GET /supported_symbols` — List all available stock symbols with data.
- `GET /predict_latest?symbol=AAPL` — Get next-day prediction for a specific stock.
- `GET /historical?symbol=AAPL&days=30` — Fetch historical OHLCV data.

Example `GET /predict_latest?symbol=AAPL` response:

```json
{
  "symbol": "AAPL",
  "next_price": 195.42,
  "trend": "UP",
  "confidence": 0.83,
  "current_price": 192.5,
  "price_change_pct": 1.51
}
```

## Frontend (Streamlit Dashboard)

The Streamlit app now supports **interactive stock selection with real-time charts and predictions**.

From the project root:

```bash
streamlit run StockGenie/frontend/app.py
```

**Features:**

- 📊 **Stock selector dropdown** - Choose any stock from available data
- 📈 **Interactive charts** - Candlestick-style price charts with volume
- 🔮 **Next-day predictions** - Real-time predictions with confidence scores
- 📊 **Advanced analysis** - Moving averages (20, 50, 200-day), volatility, trends
- 💾 **Historical data** - Full OHLCV data for selected period

Make sure:

1. The FastAPI app is running (`uvicorn` command above)
2. `configs/config.yaml.frontend.api_url` matches the API address (e.g., `http://localhost:8000`)
3. Stock data has been downloaded (use `fetch_multiple_stocks.py`)

## Sentiment Module

The sentiment Transformer is optional and **disabled by default** in
`configs/config.yaml`:

```yaml
model:
  sentiment:
    enabled: false
```

To enable it, you must:

1. Set `enabled: true` in `model.sentiment`.
2. Provide tokenized text inputs during training and inference (this reference
   implementation uses only numeric/technical features by default).

## Reproducibility and Devices

- Global seeds are set via `utils/seed.py` using `training.seed`.
- Device selection is controlled by `training.device`:
  - `"cuda_if_available"` (default)
  - `"cuda"`
  - `"cpu"`

When CUDA is available and `cuda_if_available` is selected, training and
inference will run on the GPU.

## Multi-Stock Workflow

### Step 1: Download Data for Multiple Stocks

```bash
# Fetch popular tech stocks
python -m StockGenie.fetch_multiple_stocks --symbols AAPL,MSFT,GOOGL,TSLA,AMZN --period 5y
```

### Step 2: Train Model

Train on your preferred stock (model is universal and works for any stock with same features):

```bash
# Edit configs/config.yaml to set symbol
# data:
#   symbol: "AAPL"
#   csv_path: "data/AAPL.csv"

python -m StockGenie.train
```

### Step 3: Start API Server

```bash
uvicorn StockGenie.api.app:app --host 0.0.0.0 --port 8000
```

The API will automatically detect all stock CSV files in `data/` directory.

### Step 4: Launch Interactive Dashboard

```bash
streamlit run StockGenie/frontend/app.py
```

Now you can:

- Select any stock from the dropdown
- View historical trends and charts
- Get next-day predictions with confidence scores
- Analyze moving averages and volatility patterns

## Notes

- The model trained on one stock (e.g., AAPL) can make predictions for **any stock**
  with the same technical indicators and features.
- The API and frontend automatically discover all available stock files.
- For production use, consider:
  - Adding more robust data validation and cleaning.
  - Integrating a live data feed.
  - Persisting predictions and logs in a database.
  - Using multiple models optimized per-sector.
  - Implementing portfolio risk management.

```

```
