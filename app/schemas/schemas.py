from pydantic import BaseModel
from typing import List, Optional, Dict, Any

class PredictionResponse(BaseModel):
    symbol: str
    next_price: float
    trend: str
    message: str = "Confidence score disabled"
    current_price: float
    price_change_pct: float
    signal: Optional[Dict[str, Any]] = None

class HourlyPredictionPoint(BaseModel):
    hour: int
    predicted_price: float
    trend: str
    message: str = "Confidence score disabled"

class HourlyPredictionResponse(BaseModel):
    symbol: str
    current_price: float
    predictions: List[HourlyPredictionPoint]
    date: str

class DailyPredictionPoint(BaseModel):
    date: str
    predicted_close: float
    trend: str
    message: str = "Confidence score disabled"

class DailyPredictionResponse(BaseModel):
    symbol: str
    predictions: List[DailyPredictionPoint]

class PredictionMetrics(BaseModel):
    rmse: float
    mae: float
    directional_accuracy: float

class TrainingResponse(BaseModel):
    symbol: str
    status: str
    message: str = "Training finished"
    metrics: Optional[PredictionMetrics] = None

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

class RLDecisionRequest(BaseModel):
    symbol: str
    balance: float = 10000.0
    shares_held: float = 0.0
    cost_basis: float = 0.0

class RLDecisionResponse(BaseModel):
    symbol: str
    action: str
    price: float
    predicted_change: float
    message: str = "Confidence score disabled"
    portfolio_value: float
    timestamp: str
