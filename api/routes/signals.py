"""
Trading Signal Endpoints

Exposes signal generation and decision-making capabilities.
"""

from typing import Optional, List
from datetime import datetime, timedelta
from fastapi import APIRouter, Query, HTTPException, status
from pydantic import BaseModel, Field
from api.services.signal_generator import (
    SignalGenerator, SignalEvaluator, TradingSignal, SignalMetrics
)
from config.logging import LoggerSetup


logger = LoggerSetup.get_logger("stockgenie.signals")

router = APIRouter(tags=["signals"])


# ============================================================================
# Pydantic Models for API
# ============================================================================

class SignalRequest(BaseModel):
    """Request to generate trading signal"""
    symbol: str = Field(..., example="AAPL")
    predicted_price: float = Field(..., example=150.5)
    current_price: float = Field(..., example=145.0)
    prediction_confidence: float = Field(..., ge=0, le=1, example=0.85)
    volatility: float = Field(..., ge=0, example=0.018, description="Daily return volatility")
    historical_volatility_pct: Optional[float] = Field(default=20.0, example=18.5)


class SignalResponse(BaseModel):
    """Trading signal response"""
    symbol: str
    signal: dict
    risk: dict
    quality: float
    action: str
    position_size: float
    stop_loss_pct: float
    take_profit_pct: float
    timestamp: str


class SignalMetricsResponse(BaseModel):
    """Signal performance metrics"""
    total_signals: int
    win_rate: float
    avg_return: float
    max_drawdown: float
    sharpe_ratio: float


# ============================================================================
# Endpoints
# ============================================================================

@router.post("/signal/generate", response_model=SignalResponse, tags=["decision"])
async def generate_signal(request: SignalRequest) -> dict:
    """
    Generate trading signal from prediction
    
    Combines prediction with risk assessment to produce actionable trade signal.
    
    Takes model prediction and computes:
    - Signal strength (BUY / SELL / HOLD)
    - Risk score (volatility + prediction uncertainty)
    - Position size (based on signal quality)
    - Stop loss & take profit
    
    Args:
        symbol: Stock symbol
        predicted_price: Model's price prediction
        current_price: Current reference price
        prediction_confidence: Model confidence 0-1
        volatility: Predicted daily volatility (std dev)
        historical_volatility_pct: Recent historical volatility
    
    Returns:
        Trading signal with decision and risk metrics
    
    Example:
    ```json
    {
      "symbol": "AAPL",
      "action": "BUY",
      "signal": {
        "signal": "buy",
        "confidence": 0.85,
        "strength": 0.78,
        "predicted_return": 2.45,
        "reason": "Expected gain 2.45% with 85% confidence suggests buying"
      },
      "risk": {
        "volatility_risk": 42.3,
        "prediction_uncertainty": 15.0,
        "overall_risk": 32.8,
        "risk_level": "low"
      },
      "quality": 0.82,
      "position_size": 0.65,
      "stop_loss_pct": -3.20,
      "take_profit_pct": 7.35
    }
    ```
    """
    try:
        # Generate signal
        signal = SignalGenerator.generate_signal(
            symbol=request.symbol,
            predicted_price=request.predicted_price,
            current_price=request.current_price,
            prediction_confidence=request.prediction_confidence,
            volatility=request.volatility,
            historical_volatility_pct=request.historical_volatility_pct or 20.0
        )
        
        logger.info(f"Signal generated: {request.symbol} → {signal.action}")
        
        return signal.to_dict()
    
    except Exception as e:
        logger.error(f"Signal generation failed for {request.symbol}: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Signal generation failed: {str(e)}"
        )


@router.post("/signal/batch", tags=["decision"])
async def generate_signals_batch(signals_data: List[SignalRequest]) -> dict:
    """
    Generate multiple signals in batch
    
    More efficient than individual requests for multiple symbols.
    
    Args:
        signals_data: List of signal requests
    
    Returns:
        Dictionary with results and summary
    """
    results = []
    errors = []
    
    for i, request in enumerate(signals_data):
        try:
            signal = SignalGenerator.generate_signal(
                symbol=request.symbol,
                predicted_price=request.predicted_price,
                current_price=request.current_price,
                prediction_confidence=request.prediction_confidence,
                volatility=request.volatility,
                historical_volatility_pct=request.historical_volatility_pct or 20.0
            )
            results.append(signal.to_dict())
        except Exception as e:
            errors.append({
                "index": i,
                "symbol": request.symbol,
                "error": str(e)
            })
    
    return {
        "total": len(signals_data),
        "succeeded": len(results),
        "failed": len(errors),
        "signals": results,
        "errors": errors,
        "timestamp": datetime.utcnow().isoformat()
    }


@router.get("/signal/evaluate", response_model=SignalMetricsResponse, tags=["decision"])
async def evaluate_signals(
    symbol: str = Query(..., example="AAPL"),
    days: int = Query(30, ge=1, le=365, description="Historical days to evaluate")
) -> dict:
    """
    Evaluate signal performance over period
    
    Calculates:
    - Win rate (% signals in correct direction)
    - Average return per signal
    - Maximum drawdown
    - Sharpe ratio (risk-adjusted return)
    
    Args:
        symbol: Stock symbol to evaluate
        days: Number of historical days
    
    Returns:
        SignalMetrics with performance statistics
    
    Note: This is mock implementation. Integrate with historical database.
    """
    # TODO: Fetch historical signals and returns from database
    # For now return placeholder
    
    metrics = SignalMetrics(
        total_signals=42,
        win_rate=68.5,
        avg_return=1.23,
        max_drawdown=3.45,
        sharpe_ratio=1.67
    )
    
    logger.info(f"Signal evaluation for {symbol} (last {days}d): {metrics.win_rate:.1f}% win rate")
    
    return metrics.to_dict()


@router.get("/signal/decision-framework", tags=["decision"])
async def get_decision_framework() -> dict:
    """
    Get the decision-making framework and thresholds
    
    Returns the algorithm parameters used for signal generation.
    """
    return {
        "framework": "Integration of prediction + risk",
        "signal_thresholds": {
            "strong_buy": {
                "return_threshold": 3.0,
                "confidence_min": 0.70
            },
            "buy": {
                "return_threshold": 1.5,
                "confidence_min": 0.60
            },
            "hold": {
                "return_range": [-1.0, 1.5]
            },
            "sell": {
                "return_threshold": -1.5,
                "confidence_min": 0.60
            },
            "strong_sell": {
                "return_threshold": -3.0,
                "confidence_min": 0.70
            }
        },
        "risk_scoring": {
            "volatility_weight": 0.60,
            "uncertainty_weight": 0.40,
            "max_acceptable_risk": 80.0
        },
        "position_sizing": {
            "formula": "signal_strength × risk_multiplier × 1.5",
            "min_position": 0.10,
            "max_position": 1.0
        },
        "exit_management": {
            "stop_loss": "2x predicted volatility",
            "take_profit": "3x expected return (minimum 2x volatility)"
        },
        "quality_scoring": {
            "signal_strength": 0.4,
            "risk_factor": 0.3,
            "prediction_confidence": 0.3
        }
    }


@router.get("/signal/recommendation", tags=["decision"])
async def get_recommendation_logic() -> dict:
    """
    Get recommendation logic for decision-making
    
    Returns:
        Dictionary explaining how signals translate to actions
    """
    return {
        "decision_logic": {
            "high_quality_signal": {
                "threshold": "quality > 0.75",
                "action": "Execute signal with full position",
                "conviction": "Strong"
            },
            "medium_quality_signal": {
                "threshold": "0.50 < quality ≤ 0.75",
                "action": "Execute signal with reduced position",
                "conviction": "Medium"
            },
            "low_quality_signal": {
                "threshold": "quality ≤ 0.50",
                "action": "Skip or wait for confirmation",
                "conviction": "Weak"
            }
        },
        "risk_management": {
            "very_high_risk": {
                "risk": "> 80%",
                "action": "Do not enter new positions",
                "override": "Only follow strongest signals"
            },
            "high_risk": {
                "risk": "60-80%",
                "action": "Reduce position size",
                "sizing": "50% of calculated"
            },
            "acceptable_risk": {
                "risk": "< 60%",
                "action": "Normal sizing",
                "sizing": "100% of calculated"
            }
        },
        "portfolio_level": {
            "diversification": "Max 15% per signal across portfolio",
            "correlation": "Avoid highly correlated signals",
            "sector_limits": "No more than 40% in single sector"
        }
    }


def setup_signal_routes(app) -> None:
    """Register signal routes with FastAPI app"""
    app.include_router(router)
    logger.info("Signal generation routes registered")
