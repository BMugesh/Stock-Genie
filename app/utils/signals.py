from typing import Dict, Any

def generate_trading_signal(trend: str, confidence: float, price_change_pct: float) -> Dict[str, Any]:
    """Generates a text-based actionable signal based on model predictions.
    
    Rules:
      - BUY: trend UP and confidence > 0.70
      - SELL: trend DOWN and confidence > 0.70
      - HOLD: otherwise
    """
    signal = "HOLD"
    reason = "Market is uncertain. Maintain current positions."
    color = "info"  # Usually maps to zinc/gray
    
    if trend == "UP" and confidence >= 0.70:
        signal = "BUY"
        reason = f"Strong upward momentum predicted with {confidence*100:.0f}% confidence."
        if price_change_pct > 2.0:
            reason += " Expecting significant gains."
        color = "gain"
    elif trend == "DOWN" and confidence >= 0.70:
        signal = "SELL"
        reason = f"Downward momentum detected with {confidence*100:.0f}% confidence."
        if price_change_pct < -2.0:
            reason += " High risk of sharp decline."
        color = "loss"
    elif confidence < 0.55:
        reason = f"Low confidence ({confidence*100:.0f}%). The model is unsure, wait for clearer signals."
    else:
        reason = f"Slight {trend.lower()}ward lean, but confidence ({confidence*100:.0f}%) isn't high enough for a strong action."
        
    return {
        "action": signal,
        "reason": reason,
        "color_theme": color
    }
