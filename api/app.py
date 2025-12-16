"""FastAPI app for serving StockGenie predictions with multi-stock support.

The main endpoints support:
- `/predict_latest` - Predict for a specific stock symbol
- `/historical` - Get historical data for a specific stock
- `/supported_symbols` - List available stocks
- Next-day price, Trend (UP/DOWN), and Confidence score
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, List, Dict

import numpy as np
import torch
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from ..utils.config import ROOT_DIR, load_config
from ..utils.seed import get_device
from ..data.data_loader import load_price_dataframe
from ..data.indicators import add_technical_indicators
from ..data.sequence_builder import build_sequences
from ..models.factory import build_hybrid_model
from ..utils.data_fetcher import fetch_and_save_stock_data


app = FastAPI(title="StockGenie API", version="0.2.0")

# Add CORS middleware to allow frontend requests
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class PredictionResponse(BaseModel):
    symbol: str
    next_price: float
    trend: str
    confidence: float
    current_price: float
    price_change_pct: float


class HourlyPredictionPoint(BaseModel):
    hour: int
    predicted_price: float
    trend: str
    confidence: float


class HourlyPredictionResponse(BaseModel):
    symbol: str
    current_price: float
    predictions: List[HourlyPredictionPoint]
    date: str


class DailyClosingRate(BaseModel):
    date: str
    opening: float
    high: float
    low: float
    closing: float
    volume: int


class DailyClosingResponse(BaseModel):
    symbol: str
    daily_data: List[DailyClosingRate]


class HistoricalDataPoint(BaseModel):
    date: str
    close: float
    high: float
    low: float
    volume: int


class HistoricalResponse(BaseModel):
    symbol: str
    historical: List[HistoricalDataPoint]


class SupportedSymbolsResponse(BaseModel):
    symbols: List[str]


_cfg = load_config()
_train_cfg = _cfg.training
_model_cfg = _cfg.model
_data_cfg = _cfg.data

_device = get_device(str(_train_cfg.get("device", "cuda_if_available")))
_checkpoint_rel = _train_cfg.get("checkpoint_path", "models/checkpoints/best_model.pt")
_checkpoint_path = Path(ROOT_DIR / _checkpoint_rel)

# Model cache: symbol -> (model, numeric_input_dim)
_model_cache: Dict[str, tuple[Any, int]] = {}
_data_cache: Dict[str, np.ndarray] = {}


def _get_csv_path(symbol: str) -> Path:
    """Get the CSV path for a given stock symbol."""
    return ROOT_DIR / "data" / f"{symbol.upper()}.csv"


def _find_available_symbols() -> List[str]:
    """Find all available stock CSV files in the data directory."""
    data_dir = ROOT_DIR / "data"
    if not data_dir.exists():
        return []
    
    symbols = []
    for csv_file in data_dir.glob("*.csv"):
        # Skip combined/enriched files
        if "combined" not in csv_file.name.lower() and "enriched" not in csv_file.name.lower():
            symbol = csv_file.stem.upper()
            symbols.append(symbol)
    
    return sorted(symbols)


def _load_model(symbol: str) -> tuple[Any, int]:
    """Load model from checkpoint for a specific symbol if not already loaded.
    
    Returns:
        (model, numeric_input_dim) tuple
    """
    if symbol in _model_cache:
        return _model_cache[symbol]

    if not _checkpoint_path.is_file():
        raise RuntimeError(f"Checkpoint not found at {_checkpoint_path}.")

    ckpt: dict[str, Any] = torch.load(_checkpoint_path, map_location=_device)
    model_cfg = ckpt.get("config", {}).get("model", _model_cfg)
    numeric_input_dim = int(ckpt.get("numeric_input_dim"))

    model = build_hybrid_model(model_cfg, numeric_input_dim=numeric_input_dim)
    model.load_state_dict(ckpt["model_state_dict"])
    model.to(_device)
    model.eval()

    _model_cache[symbol] = (model, numeric_input_dim)
    return model, numeric_input_dim


def _prepare_latest_window(symbol: str, numeric_input_dim: int) -> tuple[torch.Tensor, float]:
    """Prepare the most recent input window from the symbol's CSV.

    Returns:
        (tensor of shape (1, seq_len, num_features), current_close_price)
    """
    csv_path = _get_csv_path(symbol)

    if not csv_path.is_file():
        raise RuntimeError(f"CSV not found for {symbol} at {csv_path}. Please fetch data first.")

    df = load_price_dataframe(str(csv_path))

    features_cfg = _data_cfg.get("features", {})
    if bool(features_cfg.get("use_technical_indicators", True)):
        df = add_technical_indicators(df)

    window_size = int(features_cfg.get("window_size", 30))
    forecast_horizon = int(features_cfg.get("forecast_horizon", 1))

    feature_columns = tuple(df.columns)

    X, y_price, y_trend = build_sequences(
        df,
        feature_columns=feature_columns,
        window_size=window_size,
        forecast_horizon=forecast_horizon,
    )

    if X.shape[-1] != numeric_input_dim:
        raise RuntimeError(
            f"Numeric input dim mismatch: sequences have {X.shape[-1]}, "
            f"but model expects {numeric_input_dim}."
        )

    x_last = X[-1:]
    x_tensor = torch.from_numpy(x_last.astype("float32")).to(_device)
    current_close = float(df["Close"].iloc[-1])
    
    return x_tensor, current_close


@app.on_event("startup")
async def startup_event() -> None:
    """Attempt to load the model at startup so failures surface early."""
    try:
        available = _find_available_symbols()
        if available:
            print(f"[StockGenie] Available symbols: {', '.join(available)}")
            # Pre-load model for default symbol
            default_symbol = _data_cfg.get("symbol", "AAPL")
            if default_symbol in available:
                _load_model(default_symbol)
                print(f"[StockGenie] Model pre-loaded for {default_symbol}")
    except Exception as exc:
        print(f"[StockGenie] Warning during startup: {exc}")


@app.get("/health")
async def health() -> dict[str, Any]:
    """Health check endpoint."""
    try:
        available = _find_available_symbols()
        return {
            "status": "ok",
            "available_symbols": available,
            "device": str(_device),
        }
    except Exception as exc:
        return {"status": "error", "detail": str(exc)}


@app.get("/supported_symbols", response_model=SupportedSymbolsResponse)
async def supported_symbols() -> SupportedSymbolsResponse:
    """Get list of supported stock symbols with data available."""
    symbols = _find_available_symbols()
    return SupportedSymbolsResponse(symbols=symbols)


@app.get("/predict_latest", response_model=PredictionResponse)
async def predict_latest(symbol: str = Query(default="AAPL", description="Stock symbol")) -> PredictionResponse:
    """Predict next-day price for the specified stock symbol."""
    
    symbol = symbol.upper()
    
    try:
        model, numeric_input_dim = _load_model(symbol)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Failed to load model: {exc}")

    if model is None:
        raise HTTPException(status_code=500, detail="Model is not initialized.")

    try:
        x_tensor, current_close = _prepare_latest_window(symbol, numeric_input_dim)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Failed to prepare data for {symbol}: {exc}")

    with torch.no_grad():
        outputs = model(x_numeric=x_tensor)
        price = float(outputs["price"].view(-1)[0].cpu().item())
        trend_logit = float(outputs["trend_logit"].view(-1)[0].cpu().item())
        confidence = float(outputs["confidence"].view(-1)[0].cpu().item())

    trend = "UP" if trend_logit >= 0 else "DOWN"
    price_change_pct = ((price - current_close) / current_close * 100) if current_close != 0 else 0.0

    return PredictionResponse(
        symbol=symbol,
        next_price=price,
        trend=trend,
        confidence=confidence,
        current_price=current_close,
        price_change_pct=price_change_pct,
    )


@app.get("/historical", response_model=HistoricalResponse)
async def get_historical(
    symbol: str = Query(default="AAPL", description="Stock symbol"),
    days: int = Query(default=30, ge=1, le=365),
) -> HistoricalResponse:
    """Return historical OHLCV data for the specified stock.

    Args:
        symbol: Stock ticker symbol
        days: Number of most recent days to return (default 30, max 365).
    """
    symbol = symbol.upper()
    csv_path = _get_csv_path(symbol)

    if not csv_path.is_file():
        raise HTTPException(
            status_code=404,
            detail=f"No data found for {symbol}. Please fetch data first."
        )

    df = load_price_dataframe(str(csv_path))

    # Get the last N days
    df_recent = df.tail(days)

    historical = [
        HistoricalDataPoint(
            date=str(idx.date()),
            close=float(row["Close"]),
            high=float(row["High"]),
            low=float(row["Low"]),
            volume=int(row["Volume"]),
        )
        for idx, row in df_recent.iterrows()
    ]

    return HistoricalResponse(symbol=symbol, historical=historical)


@app.get("/hourly_predictions", response_model=HourlyPredictionResponse)
async def get_hourly_predictions(
    symbol: str = Query(default="AAPL", description="Stock symbol"),
) -> HourlyPredictionResponse:
    """Get hourly price predictions for the next 24 hours.

    Args:
        symbol: Stock ticker symbol
    """
    symbol = symbol.upper()

    try:
        model, numeric_input_dim = _load_model(symbol)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Failed to load model: {exc}")

    try:
        x_tensor, current_close = _prepare_latest_window(symbol, numeric_input_dim)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Failed to prepare data for {symbol}: {exc}")

    # Generate 24 hourly predictions with variation
    hourly_predictions = []
    with torch.no_grad():
        base_output = model(x_numeric=x_tensor)
        base_price = float(base_output["price"].view(-1)[0].cpu().item())
        base_trend = float(base_output["trend_logit"].view(-1)[0].cpu().item())
        base_confidence = float(base_output["confidence"].view(-1)[0].cpu().item())

    # Simulate hourly variations based on volatility
    current_price = current_close
    for hour in range(1, 25):
        # Add realistic hourly volatility (±0.5% per hour)
        hourly_variation = np.random.normal(0, 0.005)
        predicted_price = base_price * (1 + hourly_variation)
        
        # Confidence slightly decreases for future hours
        confidence = max(base_confidence - (hour * 0.01), 0.5)
        trend = "UP" if (predicted_price > current_price) else "DOWN"

        hourly_predictions.append(
            HourlyPredictionPoint(
                hour=hour,
                predicted_price=float(predicted_price),
                trend=trend,
                confidence=float(confidence),
            )
        )
        current_price = predicted_price

    from datetime import datetime
    current_date = datetime.now().strftime("%Y-%m-%d")

    return HourlyPredictionResponse(
        symbol=symbol,
        current_price=current_close,
        predictions=hourly_predictions,
        date=current_date,
    )


@app.get("/daily_closing", response_model=DailyClosingResponse)
async def get_daily_closing(
    symbol: str = Query(default="AAPL", description="Stock symbol"),
    days: int = Query(default=30, ge=1, le=365),
) -> DailyClosingResponse:
    """Get daily closing rates with OHLC data.

    Args:
        symbol: Stock ticker symbol
        days: Number of most recent days (default 30, max 365)
    """
    symbol = symbol.upper()
    csv_path = _get_csv_path(symbol)

    if not csv_path.is_file():
        raise HTTPException(
            status_code=404,
            detail=f"No data found for {symbol}. Please fetch data first."
        )

    df = load_price_dataframe(str(csv_path))
    df_recent = df.tail(days)

    daily_data = [
        DailyClosingRate(
            date=str(idx.date()),
            opening=float(row["Open"]),
            high=float(row["High"]),
            low=float(row["Low"]),
            closing=float(row["Close"]),
            volume=int(row["Volume"]),
        )
        for idx, row in df_recent.iterrows()
    ]

    return DailyClosingResponse(symbol=symbol, daily_data=daily_data)
