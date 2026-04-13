import json
import asyncio
import numpy as np
import torch
from typing import Any, Dict, List
from datetime import datetime, timedelta
from fastapi import FastAPI, HTTPException, Query, BackgroundTasks, Request, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.websockets import WebSocket, WebSocketDisconnect
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded
from sse_starlette.sse import EventSourceResponse

from api.core.config import logger, train_cfg, model_cfg, data_cfg, device, get_api_key, ROOT_DIR
from api.schemas.schemas import (
    PredictionResponse, TrainingResponse, HistoricalResponse, HistoricalDataPoint,
    SupportedSymbolsResponse, RLDecisionRequest, RLDecisionResponse,
    HourlyPredictionResponse, HourlyPredictionPoint,
    DailyPredictionResponse, DailyPredictionPoint,
    DailyClosingResponse, DailyClosingRate,
)
from api.services.data_provider import DataProviderService
from api.services.predictor import PredictorService
from api.services.trainer import TrainerService
from api.services.backtester import BacktestService

app = FastAPI(title="StockGenie API", version="1.0.0")

# Rate Limiting
limiter = Limiter(key_func=get_remote_address)
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,  # Must be False when allow_origins=["*"]
    allow_methods=["*"],
    allow_headers=["*"],
)

# Services
data_service = DataProviderService()
trainer_service = TrainerService(data_service)
predictor_service = PredictorService(data_service)
backtest_service = BacktestService(data_service, predictor_service)


@app.on_event("startup")
async def startup_event():
    logger.info("StockGenie Modular API starting up")
    try:
        available = data_service.find_available_symbols()
        if available:
            logger.info(f"Available symbols: {', '.join(available)}")
            # Pre-warm the dataframe cache in a background thread to avoid
            # startup latency blocking the event loop
            import threading
            threading.Thread(target=data_service.warm_cache, daemon=True).start()
    except Exception as exc:
        logger.warning(f"Startup warning: {exc}")


@app.get("/health")
@limiter.limit("60/minute")
async def health(request: Request):
    return {"status": "ok", "symbols": data_service.find_available_symbols(), "device": str(device)}


@app.get("/supported_symbols", response_model=SupportedSymbolsResponse)
@limiter.limit("120/minute")
async def supported_symbols(request: Request):
    return SupportedSymbolsResponse(symbols=data_service.find_available_symbols())


@app.get("/predict_latest", response_model=PredictionResponse)
@limiter.limit("60/minute")
async def predict_latest(request: Request, symbol: str = Query(default="AAPL")):
    try:
        return predictor_service.get_predict_latest(symbol)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/historical", response_model=HistoricalResponse)
@limiter.limit("60/minute")
async def get_historical(
    request: Request,
    symbol: str = Query(default="AAPL"),
    days: int = Query(default=30, ge=1, le=365),
):
    symbol = symbol.upper()
    try:
        df = data_service.get_dataframe(symbol)
    except RuntimeError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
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


@app.get("/daily_predictions", response_model=DailyPredictionResponse)
@limiter.limit("60/minute")
async def get_daily_predictions(
    request: Request,
    symbol: str = Query(default="AAPL"),
    days: int = Query(default=5, ge=1, le=30),
):
    symbol = symbol.upper()
    try:
        result = predictor_service.get_daily_predictions(symbol, days)
        return DailyPredictionResponse(**result)
    except RuntimeError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        logger.error(f"Daily predictions error for {symbol}: {exc}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(exc))


@app.get("/hourly_predictions", response_model=HourlyPredictionResponse)
@limiter.limit("60/minute")
async def get_hourly_predictions(request: Request, symbol: str = Query(default="AAPL")):
    symbol = symbol.upper()
    try:
        result = predictor_service.get_hourly_predictions(symbol)
        return HourlyPredictionResponse(**result)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@app.get("/daily_closing", response_model=DailyClosingResponse)
@limiter.limit("60/minute")
async def get_daily_closing(
    request: Request,
    symbol: str = Query(default="AAPL"),
    days: int = Query(default=30, ge=1, le=365),
):
    symbol = symbol.upper()
    try:
        df = data_service.get_dataframe(symbol)
    except RuntimeError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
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


@app.get("/metrics")
@limiter.limit("30/minute")
async def get_metrics(
    request: Request,
    symbol: str = Query(...),
):
    """Return the evaluation metrics for the most recently trained model for a symbol."""
    symbol = symbol.upper()
    try:
        result = predictor_service.get_metrics(symbol)
        return result
    except RuntimeError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except Exception as exc:
        logger.error(f"Metrics error for {symbol}: {exc}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(exc))


@app.get("/transformer_predictions", response_model=DailyPredictionResponse)
@limiter.limit("60/minute")
async def transformer_predictions(
    request: Request,
    symbol: str = Query(default="AAPL"),
    days: int = Query(default=7, ge=1, le=30),
):
    try:
        data = predictor_service.get_transformer_predictions(symbol, days)
        return DailyPredictionResponse(**data)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/feature_importance")
@limiter.limit("60/minute")
async def get_feature_importance(
    request: Request,
    symbol: str = Query(default="AAPL"),
    top_k: int = Query(default=10, ge=1, le=50),
):
    try:
        return predictor_service.get_feature_importance(symbol, top_k)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@app.get("/attention_report")
@limiter.limit("60/minute")
async def get_attention_report(
    request: Request,
    symbol: str = Query(default="AAPL"),
    top_k: int = Query(default=5, ge=1, le=15),
):
    try:
        return predictor_service.get_attention_report(symbol, top_k)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@app.post("/rl_decision", response_model=RLDecisionResponse)
@limiter.limit("12/minute")
async def rl_decision(request: Request, body: RLDecisionRequest):
    try:
        data = predictor_service.get_rl_decision(body)
        return RLDecisionResponse(**data)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/train_model", response_model=TrainingResponse)
@limiter.limit("5/minute")
async def train_model(
    request: Request,
    background_tasks: BackgroundTasks,
    symbol: str = Query(default="AAPL"),
    api_key: str = Depends(get_api_key),
):
    symbol = symbol.upper()
    st = trainer_service.get_status(symbol)
    if st["status"] == "training":
        return TrainingResponse(symbol=symbol, status="in_progress", message=f"Already training: {st['message']}")
    background_tasks.add_task(trainer_service.train_model_internal, symbol)
    return TrainingResponse(symbol=symbol, status="training", message=f"Started training for {symbol}")


@app.post("/train_transformer", response_model=TrainingResponse)
@limiter.limit("5/minute")
async def train_transformer(
    request: Request,
    background_tasks: BackgroundTasks,
    symbol: str = Query(default="AAPL"),
    api_key: str = Depends(get_api_key),
):
    symbol = symbol.upper()
    st = trainer_service.get_status(symbol)
    if st["status"] == "training":
        return TrainingResponse(symbol=symbol, status="in_progress", message="Already training")
    background_tasks.add_task(trainer_service.train_transformer_internal, symbol)
    return TrainingResponse(symbol=symbol, status="training", message=f"Started transformer training for {symbol}")


@app.get("/training_status")
@limiter.limit("120/minute")
async def get_training_status(request: Request, symbol: str = Query(default="AAPL")):
    st = trainer_service.get_status(symbol)
    return {"symbol": symbol.upper(), **st}


@app.get("/training_stream")
async def training_stream(request: Request, symbol: str = Query(default="AAPL")):
    symbol = symbol.upper()

    async def event_generator():
        last_msg = None
        while not await request.is_disconnected():
            st = trainer_service.get_status(symbol)
            if st["message"] != last_msg:
                yield {"event": "message", "data": json.dumps({"symbol": symbol, **st})}
                last_msg = st["message"]
            if st["status"] in ["completed", "failed"]:
                break
            await asyncio.sleep(1.0)

    return EventSourceResponse(event_generator())


@app.websocket("/ws/prices")
async def ws_prices(websocket: WebSocket, symbol: str = Query(default="AAPL")):
    """Stream the latest predicted price every 30 seconds over WebSocket."""
    await websocket.accept()
    symbol = symbol.upper()
    try:
        while True:
            try:
                prediction = predictor_service.get_predict_latest(symbol)
                await websocket.send_json(prediction)
            except (WebSocketDisconnect, ConnectionError):
                # Connection was lost while sending, break the loop
                break
            except Exception as exc:
                # Other logic errors (e.g. model missing)
                try:
                    await websocket.send_json({"error": str(exc)})
                except:
                    # If we can't even send the error, the socket is toast
                    break
            await asyncio.sleep(30)
    except WebSocketDisconnect:
        logger.info(f"WebSocket client disconnected for {symbol}")
    except Exception as exc:
        logger.error(f"WebSocket error for {symbol}: {exc}")
    finally:
        try:
            await websocket.close()
        except:
            pass


@app.get("/backtest")
@limiter.limit("5/minute")
async def run_backtest(
    request: Request,
    symbol: str = Query(...),
    days: int = Query(default=180, ge=30, le=365),
):
    """Walk-forward directional backtest over the last N trading days."""
    try:
        result = backtest_service.run(symbol, window_days=days)
        return result
    except RuntimeError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        logger.error(f"Backtest error for {symbol}: {exc}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(exc))
