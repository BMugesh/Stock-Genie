"""
Signal Generation Algorithm

Converts predictions and market data into BUY/SELL/HOLD signals with risk scoring.
"""

from typing import Tuple, Optional, Dict, Any
from dataclasses import dataclass, asdict, field
from enum import Enum
from datetime import datetime
import numpy as np
from config.logging import LoggerSetup


logger = LoggerSetup.get_logger("stockgenie.signals")


class SignalType(Enum):
    """Trading signal types"""
    BUY = "buy"
    SELL = "sell"
    HOLD = "hold"
    NEUTRAL = "neutral"


class RiskLevel(Enum):
    """Risk severity levels"""
    VERY_LOW = "very_low"      # <20%
    LOW = "low"                # 20-40%
    MEDIUM = "medium"          # 40-60%
    HIGH = "high"              # 60-80%
    VERY_HIGH = "very_high"    # >80%


@dataclass
class RiskScore:
    """Risk assessment breakdown"""
    volatility_risk: float = 0.0      # 0-100, higher = more volatile
    prediction_uncertainty: float = 0.0  # 0-100, higher = less confident
    overall_risk: float = 0.0         # Combined risk score
    risk_level: RiskLevel = RiskLevel.MEDIUM
    
    def to_dict(self) -> dict:
        return {
            "volatility_risk": round(self.volatility_risk, 2),
            "prediction_uncertainty": round(self.prediction_uncertainty, 2),
            "overall_risk": round(self.overall_risk, 2),
            "risk_level": self.risk_level.value
        }


@dataclass
class Signal:
    """Trading signal with justification"""
    signal_type: SignalType
    confidence: float              # 0-1, prediction confidence
    strength: float                # 0-1, signal strength
    predicted_return: float        # Expected return %
    support_reason: str            # Why this signal
    
    def to_dict(self) -> dict:
        return {
            "signal": self.signal_type.value,
            "confidence": round(self.confidence, 3),
            "strength": round(self.strength, 3),
            "predicted_return": round(self.predicted_return, 2),
            "reason": self.support_reason
        }


@dataclass
class TradingSignal:
    """Complete trading signal with risk and decision context"""
    symbol: str
    signal: Signal
    risk_score: RiskScore
    signal_quality: float          # 0-1, overall quality
    action: str                    # BUY / SELL / HOLD with conviction
    position_size: float           # Fraction of capital (0-1)
    stop_loss_pct: float          # Stop loss percentage
    take_profit_pct: float        # Take profit percentage
    timestamp: datetime = field(default_factory=datetime.utcnow)
    
    def to_dict(self) -> dict:
        return {
            "symbol": self.symbol,
            "signal": self.signal.to_dict(),
            "risk": self.risk_score.to_dict(),
            "quality": round(self.signal_quality, 3),
            "action": self.action,
            "position_size": round(self.position_size, 3),
            "stop_loss_pct": round(self.stop_loss_pct, 2),
            "take_profit_pct": round(self.take_profit_pct, 2),
            "timestamp": self.timestamp.isoformat()
        }


@dataclass
class SignalMetrics:
    """Historical signal performance"""
    total_signals: int = 0
    win_rate: float = 0.0         # % of profitable signals
    avg_return: float = 0.0       # Average return per signal
    max_drawdown: float = 0.0     # Worst peak-to-trough
    sharpe_ratio: float = 0.0     # Risk-adjusted return
    
    def to_dict(self) -> dict:
        return asdict(self)


class SignalGenerator:
    """Generate trading signals from predictions"""
    
    # Signal generation thresholds
    STRONG_BUY_THRESHOLD = 0.75      # Predicted return > 3% + high confidence
    BUY_THRESHOLD = 0.55             # Predicted return > 1.5% + medium confidence
    HOLD_THRESHOLD = 0.45            # Stay in range [-1%, +1.5%]
    SELL_THRESHOLD = 0.20            # Predicted return < -1.5% + low confidence
    STRONG_SELL_THRESHOLD = 0.05     # Predicted return < -3% + high confidence
    
    # Risk thresholds
    MAX_ACCEPTABLE_RISK = 0.8        # Don't trade if risk > 80%
    POSITION_SIZE_MULTIPLIER = 1.5   # Reduce position for high risk
    
    @staticmethod
    def generate_signal(
        symbol: str,
        predicted_price: float,
        current_price: float,
        prediction_confidence: float,
        volatility: float,
        historical_volatility_pct: float = 20.0
    ) -> TradingSignal:
        """
        Generate trading signal from prediction
        
        Args:
            symbol: Stock symbol
            predicted_price: Model prediction for next period
            current_price: Current/reference price
            prediction_confidence: Confidence 0-1 (higher = more confident)
            volatility: Model's predicted volatility (std dev of returns)
            historical_volatility_pct: Historical volatility as percentage
            
        Returns:
            TradingSignal with decision and risk assessment
        """
        # 1. Calculate expected return
        expected_return = (predicted_price - current_price) / current_price
        
        # 2. Calculate risk score
        risk_score = SignalGenerator._calculate_risk_score(
            prediction_confidence=prediction_confidence,
            volatility=volatility,
            historical_volatility_pct=historical_volatility_pct
        )
        
        # 3. Generate base signal
        signal, signal_strength = SignalGenerator._generate_base_signal(
            expected_return=expected_return,
            prediction_confidence=prediction_confidence
        )
        
        # 4. Adjust for risk
        adjusted_action, position_size = SignalGenerator._adjust_for_risk(
            signal=signal,
            risk_score=risk_score,
            signal_strength=signal_strength
        )
        
        # 5. Calculate stop loss and take profit
        stop_loss_pct, take_profit_pct = SignalGenerator._calculate_exits(
            expected_return=expected_return,
            volatility=volatility,
            signal=signal
        )
        
        # 6. Calculate overall signal quality
        signal_quality = SignalGenerator._calculate_quality(
            signal_strength=signal_strength,
            risk_score=risk_score,
            prediction_confidence=prediction_confidence
        )
        
        # Create signal object
        base_signal = Signal(
            signal_type=signal,
            confidence=prediction_confidence,
            strength=signal_strength,
            predicted_return=expected_return * 100,
            support_reason=SignalGenerator._get_reason(
                signal, expected_return, prediction_confidence
            )
        )
        
        trading_signal = TradingSignal(
            symbol=symbol,
            signal=base_signal,
            risk_score=risk_score,
            signal_quality=signal_quality,
            action=adjusted_action,
            position_size=position_size,
            stop_loss_pct=stop_loss_pct,
            take_profit_pct=take_profit_pct
        )
        
        logger.info(
            f"Signal generated for {symbol}: {adjusted_action} "
            f"(confidence={prediction_confidence:.1%}, risk={risk_score.overall_risk:.0f}%)"
        )
        
        return trading_signal
    
    @staticmethod
    def _calculate_risk_score(
        prediction_confidence: float,
        volatility: float,
        historical_volatility_pct: float = 20.0
    ) -> RiskScore:
        """
        Calculate comprehensive risk score
        
        Args:
            prediction_confidence: Model confidence (0-1)
            volatility: Predicted volatility (daily return std dev)
            historical_volatility_pct: Historical volatility percentage
            
        Returns:
            RiskScore with breakdown
        """
        # Normalize volatility to 0-100 scale
        # Assume 2% daily volatility = medium risk (50%)
        volatility_normalized = min(100, (volatility / 0.02) * 50)
        volatility_risk = min(100, volatility_normalized + (historical_volatility_pct - 20) * 1.5)
        
        # Prediction uncertainty (inverse of confidence)
        # Low confidence = high uncertainty risk
        prediction_uncertainty = (1 - prediction_confidence) * 100
        
        # Combined risk: weighted average
        # 60% volatility, 40% prediction uncertainty
        overall_risk = (volatility_risk * 0.6) + (prediction_uncertainty * 0.4)
        overall_risk = min(100, max(0, overall_risk))
        
        # Determine risk level
        if overall_risk < 20:
            risk_level = RiskLevel.VERY_LOW
        elif overall_risk < 40:
            risk_level = RiskLevel.LOW
        elif overall_risk < 60:
            risk_level = RiskLevel.MEDIUM
        elif overall_risk < 80:
            risk_level = RiskLevel.HIGH
        else:
            risk_level = RiskLevel.VERY_HIGH
        
        return RiskScore(
            volatility_risk=volatility_risk,
            prediction_uncertainty=prediction_uncertainty,
            overall_risk=overall_risk,
            risk_level=risk_level
        )
    
    @staticmethod
    def _generate_base_signal(
        expected_return: float,
        prediction_confidence: float
    ) -> Tuple[SignalType, float]:
        """
        Generate base signal from return prediction
        
        Returns:
            (SignalType, signal_strength)
        """
        # Return thresholds (percentage)
        STRONG_BUY_RETURN = 0.03      # +3%
        BUY_RETURN = 0.015            # +1.5%
        SELL_RETURN = -0.015          # -1.5%
        STRONG_SELL_RETURN = -0.03    # -3%
        
        # Generate signal without confidence adjustment
        if expected_return > STRONG_BUY_RETURN:
            signal = SignalType.BUY
            signal_strength = min(1.0, expected_return / STRONG_BUY_RETURN)
        elif expected_return > BUY_RETURN:
            signal = SignalType.BUY
            signal_strength = 0.5 + (expected_return / BUY_RETURN) * 0.3
        elif expected_return > SELL_RETURN:
            signal = SignalType.HOLD
            signal_strength = 0.5
        elif expected_return > STRONG_SELL_RETURN:
            signal = SignalType.SELL
            signal_strength = 0.5 + abs(expected_return / SELL_RETURN) * 0.3
        else:
            signal = SignalType.SELL
            signal_strength = min(1.0, abs(expected_return) / abs(STRONG_SELL_RETURN))
        
        # Adjust strength by confidence
        confidence_adjusted_strength = signal_strength * prediction_confidence
        
        return signal, confidence_adjusted_strength
    
    @staticmethod
    def _adjust_for_risk(
        signal: SignalType,
        risk_score: RiskScore,
        signal_strength: float
    ) -> Tuple[str, float]:
        """
        Adjust signal action based on risk
        
        Returns:
            (action, position_size)
        """
        # If risk too high, reduce conviction
        base_action = signal.value.upper()
        
        if risk_score.overall_risk > SignalGenerator.MAX_ACCEPTABLE_RISK:
            # Don't take trades in very high risk environments
            if signal == SignalType.HOLD:
                action = "HOLD"
                position_size = 0.0
            else:
                # Convert strong signals to weak ones
                action = f"{base_action} (HIGH_RISK)"
                position_size = 0.25
        else:
            action = base_action
        
        # Position sizing based on signal strength and risk
        # High confidence + low risk = larger position
        # Low confidence + high risk = tiny position
        base_position = min(1.0, signal_strength)
        
        # Risk adjustment factor: higher risk = smaller position
        risk_multiplier = (100 - risk_score.overall_risk) / 100
        position_size = base_position * risk_multiplier * 1.5
        position_size = min(1.0, max(0.1, position_size)) if signal != SignalType.HOLD else 0.0
        
        return action, position_size
    
    @staticmethod
    def _calculate_exits(
        expected_return: float,
        volatility: float,
        signal: SignalType
    ) -> Tuple[float, float]:
        """
        Calculate stop loss and take profit levels
        
        Returns:
            (stop_loss_pct, take_profit_pct)
        """
        if signal == SignalType.HOLD:
            return 0.0, 0.0
        
        # Use volatility as basis for risk management
        # Assume 2x volatility for stop loss, 3x expected return for profit target
        stop_loss_distance = max(0.02, volatility * 2)  # Minimum 2%
        
        if signal == SignalType.BUY:
            stop_loss_pct = -stop_loss_distance * 100
            take_profit_pct = max(stop_loss_distance * 100 * 2, expected_return * 300)
        else:  # SELL
            stop_loss_pct = stop_loss_distance * 100
            take_profit_pct = -max(stop_loss_distance * 100 * 2, abs(expected_return) * 300)
        
        return round(stop_loss_pct, 2), round(take_profit_pct, 2)
    
    @staticmethod
    def _calculate_quality(
        signal_strength: float,
        risk_score: RiskScore,
        prediction_confidence: float
    ) -> float:
        """
        Calculate overall signal quality (0-1)
        
        Combines:
        - Signal strength
        - Risk level
        - Prediction confidence
        """
        # Normalize risk to 0-1 (inverted: lower risk = higher quality)
        risk_factor = (100 - risk_score.overall_risk) / 100
        
        # Combined quality
        quality = (signal_strength * 0.4 + 
                  risk_factor * 0.3 + 
                  prediction_confidence * 0.3)
        
        return min(1.0, max(0.0, quality))
    
    @staticmethod
    def _get_reason(
        signal: SignalType,
        expected_return: float,
        prediction_confidence: float
    ) -> str:
        """Get human-readable reason for signal"""
        return_pct = expected_return * 100
        confidence_pct = prediction_confidence * 100
        
        if signal == SignalType.HOLD:
            return f"Expected return {return_pct:.1f}% keeps position near fair value"
        elif signal == SignalType.BUY:
            return f"Expected gain {return_pct:.1f}% with {confidence_pct:.0f}% confidence suggests buying"
        elif signal == SignalType.SELL:
            return f"Expected loss {return_pct:.1f}% with {confidence_pct:.0f}% confidence suggests selling"
        else:
            return f"Neutral signal - insufficient evidence for action"


class SignalEvaluator:
    """Evaluate signal performance"""
    
    @staticmethod
    def evaluate_signal_series(
        signals: list,
        actual_returns: list
    ) -> SignalMetrics:
        """
        Evaluate series of signals against actual returns
        
        Args:
            signals: List of TradingSignal objects
            actual_returns: List of actual returns (same length as signals)
            
        Returns:
            SignalMetrics with performance statistics
        """
        if len(signals) == 0 or len(actual_returns) == 0:
            return SignalMetrics()
        
        # Filter out HOLD signals
        executed_signals = [s for s in signals if s.signal.signal_type != SignalType.HOLD]
        
        if len(executed_signals) == 0:
            return SignalMetrics(total_signals=0)
        
        # Compare predicted direction to actual
        profits = []
        wins = 0
        
        for signal, actual_return in zip(executed_signals, actual_returns[:len(executed_signals)]):
            predicted_direction = np.sign(signal.signal.predicted_return)
            actual_direction = np.sign(actual_return * 100)
            
            # Correct prediction = profit (simplification)
            if predicted_direction == actual_direction:
                wins += 1
                profit = abs(actual_return) * signal.position_size
            else:
                profit = -abs(actual_return) * signal.position_size
            
            profits.append(profit)
        
        # Calculate metrics
        win_rate = (wins / len(executed_signals)) * 100 if executed_signals else 0
        avg_return = np.mean(profits) * 100 if profits else 0
        
        # Rough Sharpe ratio (profit / volatility)
        if len(profits) > 1:
            returns_vol = np.std(profits)
            sharpe = (np.mean(profits) / returns_vol) * np.sqrt(252) if returns_vol > 0 else 0
        else:
            sharpe = 0
        
        # Max drawdown
        cumulative = np.cumsum(profits)
        running_max = np.maximum.accumulate(cumulative)
        drawdown = running_max - cumulative
        max_drawdown = np.max(drawdown) * 100 if len(drawdown) > 0 else 0
        
        return SignalMetrics(
            total_signals=len(executed_signals),
            win_rate=win_rate,
            avg_return=avg_return,
            max_drawdown=max_drawdown,
            sharpe_ratio=sharpe
        )
