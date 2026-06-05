"""
BacktestService — runs a simplified walk-forward directional-accuracy backtest.

We take the last `window_days` of historical prices, simulate what the model
*would have* predicted for each day given the prior N-day window, and compare
the predicted direction (UP/DOWN) against the actual next-day price movement.

This gives a realistic, auditable signal of model directional accuracy that can
be shown in the UI as a trust-building metric.

NOTE: No real money is committed. This is a paper simulation.
"""
from __future__ import annotations

import numpy as np
import torch
from typing import Dict, Any

from app.core.config import data_cfg, device, logger
from app.services.data_provider import DataProviderService
from app.services.predictor import PredictorService


class BacktestService:
    def __init__(
        self,
        data_service: DataProviderService,
        predictor_service: PredictorService,
    ):
        self.data_service = data_service
        self.predictor = predictor_service

    def run(self, symbol: str, window_days: int = 180) -> Dict[str, Any]:
        """
        Run a directional backtest over the last `window_days` trading days.

        Returns
        -------
        dict with:
          - directional_accuracy: float  (0–1)
          - cumulative_return: float     (e.g. 0.12 = +12%)
          - days_tested: int
          - correct_predictions: int
          - symbol: str
        """
        symbol = symbol.upper()
        features_cfg = data_cfg.get("features", {})
        seq_len = int(features_cfg.get("window_size", 30))

        df = self.data_service.get_dataframe(symbol)
        numeric_cols = [c for c in df.columns if np.issubdtype(df[c].dtype, np.number)]
        close_idx = list(df.columns).index("Close") if "Close" in df.columns else None

        if close_idx is None:
            raise RuntimeError(f"No 'Close' column in data for {symbol}.")

        values = df[numeric_cols].values.astype("float32")
        closes = df["Close"].values.astype("float32")

        # Only backtest the last `window_days` days (each needs a prior seq_len window)
        start = max(0, len(closes) - window_days - seq_len)
        test_closes = closes[start:]
        test_values = values[start:]

        if len(test_closes) < seq_len + 2:
            raise RuntimeError("Not enough historical data for backtesting.")

        try:
            model, numeric_input_dim = self.predictor._load_model(symbol)
        except RuntimeError as exc:
            raise RuntimeError(f"No trained model for {symbol}: {exc}") from exc

        is_transformer = symbol in getattr(self.predictor, "_model_is_transformer", set())

        correct = 0
        total = 0
        portfolio = 1.0  # $1 invested; multiplicative returns

        test_range = len(test_closes) - seq_len - 1
        test_range = min(test_range, window_days)

        with torch.no_grad():
            for i in range(test_range):
                window = test_values[i: i + seq_len][np.newaxis, :, :]

                if is_transformer:
                    # Transformer requires scaled input
                    _, scaler, _ = self.predictor._load_transformer(symbol)
                    window = scaler.transform(window)

                if window.shape[-1] != numeric_input_dim and not is_transformer:
                    continue  # skip dimension mismatch silently

                x_tensor = torch.from_numpy(window.astype("float32")).to(device)
                outputs = model(x_numeric=x_tensor)

                actual_current = float(test_closes[i + seq_len - 1])
                actual_next = float(test_closes[i + seq_len])

                # Use trend_logit for direction when available — avoids comparing
                # a normalized pred_price against a raw dollar price (which breaks
                # Transformer models whose output is in scaler space, not dollar space).
                trend_key = "trend_logit" if "trend_logit" in outputs else "p_upside"
                if trend_key in outputs:
                    trend_logit = float(outputs[trend_key].view(-1)[0].cpu().item())
                    predicted_up = trend_logit >= 0.0
                else:
                    pred_price = float(outputs["price"].view(-1)[0].cpu().item())
                    predicted_up = pred_price > actual_current

                actual_up = actual_next > actual_current

                if predicted_up == actual_up:
                    correct += 1

                # Simple long-only strategy: if predicted UP, buy; else hold cash
                if predicted_up:
                    day_return = (actual_next - actual_current) / max(abs(actual_current), 1e-6)
                    portfolio *= 1 + day_return

                total += 1

        if total == 0:
            raise RuntimeError("No valid test windows found.")

        accuracy = correct / total
        cumulative_return = portfolio - 1.0

        logger.info(
            f"[Backtest] {symbol} over {total} days: "
            f"accuracy={accuracy:.1%}, cumReturn={cumulative_return:.2%}"
        )

        return {
            "symbol": symbol,
            "days_tested": total,
            "correct_predictions": correct,
            "directional_accuracy": round(accuracy, 4),
            "cumulative_return": round(cumulative_return, 4),
        }
