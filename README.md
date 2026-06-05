# 🧠 StockGenie — Hybrid AI for Stock Price Prediction

[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/)
[![PyTorch](https://img.shields.io/badge/PyTorch-2.0+-ee4c2c.svg)](https://pytorch.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115.0+-009688.svg)](https://fastapi.tiangolo.com/)
[![React](https://img.shields.io/badge/React-18.0+-61dafb.svg)](https://react.dev/)
[![Docker](https://img.shields.io/badge/Docker-enabled-blue.svg)](https://www.docker.com/)

An end-to-end, production-grade hybrid deep learning system for **next-day stock price prediction**. 

StockGenie combines heterogeneous signals (OHLCV price/volume, technical indicators, and optional text sentiment) using a custom late-fusion neural network architecture. It serves predictions via a modular FastAPI backend and displays them in a rich React dashboard as well as an interactive Streamlit UI.

---

## 🏛️ System Architecture

```
    Price & Technical Indicators            News & Headlines (Text)
    (T x F numerical features)           (L tokens per news item)
                 │                                   │
                 ▼                                   ▼
        DNNFeatureExtractor              SentimentTransformerEncoder
        (per-timestep MLP)             (token + position embeddings +
                 │                      TransformerEncoder + pooling)
                 ▼                                   │
           TemporalModule                            ▼
             (LSTM/GRU)                 Sentiment embedding (vector)
                 │                                   │
                 └─────────────────┬─────────────────┘
                                   ▼
                            Fusion Network
                                   │
                   ┌───────────────┼───────────────┐
                   ▼               ▼               ▼
             Next-Day Price   Trend Logit     Confidence
```

1. **Feature Extraction**: Technical indicators (RSI, MACD, Bollinger Bands) are extracted from raw OHLCV data. A multi-layer DNN extracts features at each time step.
2. **Temporal Encoding**: An LSTM/GRU recurrent module encodes temporal dependencies over a rolling window.
3. **Sentiment Analysis**: An optional token-level Transformer Encoder processes text features.
4. **Prediction Head**: A late-fusion network outputs the predicted next-day price, a direction logit (UP/DOWN), and a model confidence score (epistemic uncertainty).

---

## ✨ Features

- **Hybrid Model Architecture**: Fusion of deep neural networks, recurrent temporal encoders, and transformer encoders.
- **Dual Dashboards**:
  - **dashboard/**: A modern React + Vite client with real-time charts and beautiful glassmorphic UI.
  - **frontend/**: A Streamlit-based quick-demo interface.
- **FastAPI Backend**: Real-time websocket endpoints, background training execution, model caching, and rate-limiting.
- **Auto-fetching Pipeline**: Automated data collection from Yahoo Finance via `yfinance` when local datasets are missing.
- **Production-Ready**: Packed with `Dockerfile` and `docker-compose.yml` for unified, multi-container deployments.
- **Testing Discipline**: Pre-configured `pytest` suite testing data pipelines, Pytorch model shape compliance, and REST endpoints.

---

## 📁 Repository Structure

```text
StockGenie/
├── app/                        # FastAPI application backend
│   ├── main.py                 # FastAPI server entry point
│   ├── routes/                 # Endpoint routers (health, predictions, signals)
│   ├── services/               # Business logic services (backtest, predictions, trainer)
│   └── schemas/                # Pydantic schemas
├── dashboard/                  # Production React + Vite dashboard
├── frontend/                   # Streamlit dashboard
├── models/                     # PyTorch deep learning models (Hybrid, Transformer, DNN, LSTM)
├── data/                       # Preprocessing pipeline and local data caching
├── utils/                      # Configurations, seeding, and plotting utilities
├── configs/                    # YAML configuration files
├── tests/                      # Pytest automated test suite
├── Dockerfile                  # Container definition for the backend
├── docker-compose.yml          # Multi-container orchestration
├── requirements.txt            # Python production dependencies
└── requirements-dev.txt        # Development and testing tools
```

> 💡 *Note: The experimental reinforcement learning (RL) modules and trading environments have been moved to the `experiments` branch to keep the main production branch lean and focused.*

---

## 🚀 Quick Start

### 1. Run with Docker Compose (Recommended)

Start the entire stack (FastAPI Backend + Streamlit UI) in one command:

```bash
docker-compose up --build
```
- API will be live at `http://localhost:8000`
- Streamlit Demo will be live at `http://localhost:8501`

### 2. Manual Startup

**Step 1: Clone and install dependencies**
```bash
git clone https://github.com/BMugesh/Stock-Genie.git
cd Stock-Genie
pip install -r requirements.txt
pip install -r requirements-dev.txt
```

**Step 2: Train the Hybrid model**
```bash
python train.py
```
*(If no CSV is found in the `data/` folder, the pipeline will auto-fetch data using Yahoo Finance)*

**Step 3: Run the FastAPI backend**
```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

**Step 4: Launch the Streamlit dashboard**
```bash
streamlit run frontend/app.py
```

---

## 📡 API Reference

| Endpoint | Method | Description |
|---|---|---|
| `/health` | `GET` | Health check with available stock symbols |
| `/predict_latest?symbol=AAPL` | `GET` | Next-day stock price, trend direction, and confidence |
| `/daily_predictions_fast?symbol=AAPL&days=7` | `GET` | High-performance cached daily predictions |
| `/backtest?symbol=AAPL&days=180` | `GET` | Directional accuracy and paper returns simulation |
| `/train_model?symbol=AAPL` | `POST` | Start background model training |

### Sample `/predict_latest` Response:
```json
{
  "symbol": "AAPL",
  "next_price": 195.42,
  "trend": "UP",
  "current_price": 192.5,
  "price_change_pct": 1.51,
  "signal": {
    "action": "BUY",
    "strength": 0.83
  }
}
```

---

## 🧪 Testing

Run unit tests to verify PyTorch model shape requirements and data flow constraints:

```bash
pytest tests/
```

---

## 🛠️ Tech Stack

- **Deep Learning**: PyTorch
- **API & Backend**: FastAPI, Uvicorn, Slowapi (rate-limiting)
- **Data Engineering**: Pandas, NumPy, Scikit-learn, yfinance
- **UI Frontends**: React, Vite, TailwindCSS (for React dashboard), Streamlit
- **DevOps**: Docker, Docker Compose
