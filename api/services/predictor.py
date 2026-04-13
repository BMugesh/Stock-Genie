import torch
import numpy as np
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional
from api.core.config import device, train_cfg, model_cfg, data_cfg, ROOT_DIR, logger
from models.factory import build_hybrid_model
from models.transformer_trainer import load_transformer_for_inference
from models.rl_agent import get_trained_agent
from models.trading_env import StockTradingEnv
from api.utils.signals import generate_trading_signal
from data.data_loader import load_price_dataframe
from data.indicators import add_technical_indicators


class PredictorService:
    def __init__(self, data_service):
        self.data_service = data_service
        self._model_cache: Dict[str, tuple] = {}       # symbol -> (model, numeric_input_dim)
        self._transformer_cache: Dict[str, tuple] = {} # symbol -> (model, scaler, ckpt)
        self._rl_agent_cache: Dict[str, Any] = {}      # symbol -> agent

    def _load_model(self, symbol: str) -> tuple:
        if symbol in self._model_cache:
            return self._model_cache[symbol]
        checkpoint_path = self.data_service.get_checkpoint_path(symbol)
        if not checkpoint_path.is_file():
            raise RuntimeError(f"No trained model found for {symbol}. Please train first.")
        ckpt = torch.load(checkpoint_path, map_location=device)

        # If the saved checkpoint is a Transformer, delegate to the transformer loader.
        # This happens when /train_transformer is run and saves to the same checkpoint path.
        if ckpt.get("model_type") == "transformer":
            logger.info(f"Checkpoint for {symbol} is a Transformer model — routing to transformer loader.")
            model, scaler, transformer_ckpt = self._load_transformer(symbol)
            # Expose a thin compatibility wrapper so callers get (model, numeric_input_dim)
            numeric_input_dim = int(transformer_ckpt.get("numeric_input_dim", 0))
            self._model_cache[symbol] = (model, numeric_input_dim)
            # Mark that this "hybrid" slot is actually backed by a transformer
            self._model_is_transformer = getattr(self, "_model_is_transformer", set())
            self._model_is_transformer.add(symbol)
            return model, numeric_input_dim

        model_cfg_ckpt = ckpt.get("config", {}).get("model", model_cfg)
        numeric_input_dim = int(ckpt.get("numeric_input_dim"))
        model = build_hybrid_model(model_cfg_ckpt, numeric_input_dim=numeric_input_dim)
        model.load_state_dict(ckpt["model_state_dict"])
        model.to(device).eval()
        self._model_cache[symbol] = (model, numeric_input_dim)
        return model, numeric_input_dim

    def _load_transformer(self, symbol: str) -> tuple:
        if symbol in self._transformer_cache:
            return self._transformer_cache[symbol]
        model, scaler, ckpt = load_transformer_for_inference(symbol, device=device)
        self._transformer_cache[symbol] = (model, scaler, ckpt)
        return model, scaler, ckpt

    def _prepare_transformer_input(self, symbol: str, ckpt: dict):
        """Prepare scaled input tensor for transformer inference (uses cache)."""
        df = self.data_service.get_dataframe(symbol)
        numeric_cols = [c for c in df.columns if np.issubdtype(df[c].dtype, np.number)]
        window_size = ckpt["transformer_config"]["seq_len"]
        values = df[numeric_cols].values.astype("float32")
        x_raw = values[-window_size:][np.newaxis, :, :]
        _, scaler, _ = self._transformer_cache[symbol]
        x_scaled = scaler.transform(x_raw)
        x_tensor = torch.from_numpy(x_scaled).to(device)
        current_close = float(df["Close"].iloc[-1])
        return x_tensor, current_close, df, numeric_cols

    def invalidate(self, symbol: str):
        """Evict caches for a symbol after retraining."""
        self._model_cache.pop(symbol, None)
        self._transformer_cache.pop(symbol, None)
        self._rl_agent_cache.pop(symbol, None)

    # ── Metrics ───────────────────────────────────────────────────────────────
    def get_metrics(self, symbol: str) -> dict:
        """Return model evaluation metrics for a symbol.

        Strategy:
        1. If the checkpoint has stored metrics (new models), return them.
        2. Otherwise (old checkpoints), compute RMSE/MAE/directional accuracy
           live over the last 90 data points as a rolling evaluation window.
        """
        symbol = symbol.upper()
        checkpoint_path = self.data_service.get_checkpoint_path(symbol)
        if not checkpoint_path.is_file():
            raise RuntimeError(f"No trained model found for {symbol}. Train a model first.")

        ckpt = torch.load(checkpoint_path, map_location="cpu")
        stored = ckpt.get("metrics", {})
        is_transformer = ckpt.get("model_type") == "transformer"

        # If checkpoint has useful stored metrics, return them immediately
        if stored and stored.get("rmse", 0.0) > 0:
            if is_transformer:
                return {
                    "symbol": symbol,
                    "rmse": float(stored.get("val_rmse", stored.get("rmse", 0.0))),
                    "mae": float(stored.get("val_mae", stored.get("mae", 0.0))),
                    "directional_accuracy": float(stored.get("directional_accuracy", 0.0)),
                    "model_type": "transformer",
                    "source": "checkpoint",
                }
            return {
                "symbol": symbol,
                "rmse": float(stored.get("rmse", 0.0)),
                "mae": float(stored.get("mae", 0.0)),
                "directional_accuracy": float(stored.get("directional_accuracy", 0.0)),
                "model_type": "hybrid",
                "source": "checkpoint",
            }

        # ── Live computation fallback for old checkpoints ─────────────────────
        logger.info(f"[Metrics] No stored metrics for {symbol} — computing live over last 90 days.")
        features_cfg = data_cfg.get("features", {})
        seq_len = int(features_cfg.get("window_size", 30))
        eval_days = 90  # evaluate over last 90 trading days

        df = self.data_service.get_dataframe(symbol)
        numeric_cols = [c for c in df.columns if np.issubdtype(df[c].dtype, np.number)]
        closes = df["Close"].values.astype("float32")
        values = df[numeric_cols].values.astype("float32")

        if len(values) < seq_len + eval_days:
            raise RuntimeError(f"Not enough data to compute live metrics for {symbol}.")

        # Load model via the normal routing path (handles Transformer detection)
        model, numeric_input_dim = self._load_model(symbol)
        is_transformer_live = symbol in getattr(self, "_model_is_transformer", set())

        start = len(values) - seq_len - eval_days
        y_true, y_pred_price = [], []
        correct_dir = 0

        with torch.no_grad():
            for i in range(eval_days - 1):
                window = values[start + i: start + i + seq_len][np.newaxis, :, :]

                if is_transformer_live:
                    _, scaler, _ = self._load_transformer(symbol)
                    window = scaler.transform(window)

                x_tensor = torch.from_numpy(window.astype("float32")).to(device)
                outputs = model(x_numeric=x_tensor)

                actual_current = float(closes[start + i + seq_len - 1])
                actual_next = float(closes[start + i + seq_len])

                # Directional accuracy using trend_logit (model-type-agnostic)
                trend_key = "trend_logit" if "trend_logit" in outputs else "p_upside"
                if trend_key in outputs:
                    logit = float(outputs[trend_key].view(-1)[0].cpu().item())
                    predicted_up = logit >= 0.0
                else:
                    pred_p = float(outputs["price"].view(-1)[0].cpu().item())
                    predicted_up = pred_p > actual_current

                if predicted_up == (actual_next > actual_current):
                    correct_dir += 1

                # Collect price predictions for RMSE/MAE (scale back to dollar space)
                pred_price_raw = float(outputs["price"].view(-1)[0].cpu().item())
                if not is_transformer_live:
                    # Hybrid model outputs raw prices, can compare directly
                    y_true.append(actual_next)
                    y_pred_price.append(pred_price_raw)

        dir_accuracy = correct_dir / (eval_days - 1)

        if y_true:
            errors = [abs(p - t) for p, t in zip(y_pred_price, y_true)]
            sq_errors = [(p - t) ** 2 for p, t in zip(y_pred_price, y_true)]
            mae = float(np.mean(errors))
            rmse = float(np.sqrt(np.mean(sq_errors)))
        else:
            # For Transformer models, price is in scaled space — report N/A as -1
            mae = -1.0
            rmse = -1.0

        return {
            "symbol": symbol,
            "rmse": round(rmse, 4),
            "mae": round(mae, 4),
            "directional_accuracy": round(dir_accuracy, 4),
            "model_type": "transformer" if is_transformer_live else "hybrid",
            "source": "live_eval",
        }

    # ── Predict Latest ─────────────────────────────────────────────────────
    def get_predict_latest(self, symbol: str) -> dict:
        symbol = symbol.upper()
        model, numeric_input_dim = self._load_model(symbol)
        is_transformer = symbol in getattr(self, "_model_is_transformer", set())

        if is_transformer:
            _, _, ckpt = self._load_transformer(symbol)
            x_tensor, current_close, _, _ = self._prepare_transformer_input(symbol, ckpt)
        else:
            x_tensor, current_close = self.data_service.prepare_latest_window(symbol, numeric_input_dim)

        with torch.no_grad():
            outputs = model(x_numeric=x_tensor)
            price = float(outputs["price"].view(-1)[0].cpu().item())
            trend_key = "trend_logit" if "trend_logit" in outputs else "p_upside"
            trend_logit = float(outputs[trend_key].view(-1)[0].cpu().item())
        trend = "UP" if trend_logit >= 0 else "DOWN"
        confidence_proxy = 0.5 + (0.4 * min(abs(trend_logit), 2.0) / 2.0)
        price_change_pct = ((price - current_close) / current_close * 100) if current_close != 0 else 0.0
        signal = generate_trading_signal(trend, confidence_proxy, price_change_pct)
        return {
            "symbol": symbol,
            "next_price": round(price, 2),
            "trend": trend,
            "current_price": round(current_close, 2),
            "price_change_pct": round(price_change_pct, 4),
            "signal": signal,
            "message": "Confidence score disabled (Proxy used for signal)"
        }

    # ── Daily Predictions ──────────────────────────────────────────────────
    def get_daily_predictions(self, symbol: str, days: int) -> dict:
        try:
            model, numeric_input_dim = self._load_model(symbol)
            is_transformer = symbol in getattr(self, "_model_is_transformer", set())

            if is_transformer:
                # Use transformer inference path (with scaler) instead of raw window
                _, _, ckpt = self._load_transformer(symbol)
                x_tensor, current_close, _, _ = self._prepare_transformer_input(symbol, ckpt)
            else:
                x_tensor, current_close = self.data_service.prepare_latest_window(symbol, numeric_input_dim)
        except Exception as exc:
            logger.error(f"Failed to prepare prediction for {symbol}: {exc}")
            raise

        with torch.no_grad():
            base_outputs = model(x_numeric=x_tensor)
            base_price = float(base_outputs["price"].view(-1)[0].cpu().item())
        total_change_pct = (base_price - current_close) / current_close if current_close != 0 else 0
        
        # Stability: Use fixed seed for deterministic multi-day trends
        current_date_ts = int(datetime.now().timestamp())
        daily_trend = total_change_pct / days
        daily_volatility = 0.015
        prev_close = current_close
        current_date = datetime.now()
        predictions = []
        with torch.no_grad():
            for day in range(1, days + 1):
                # Use a combined seed for stability across restarts
                np.random.seed((current_date_ts // 100) + day + sum(map(ord, symbol)))
                noise = np.random.normal(0, daily_volatility)
                trend_weight = max(1.0 - (day * 0.1), 0.1)
                price = prev_close * (1 + daily_trend * trend_weight + noise)
                trend = "UP" if price > prev_close else "DOWN"
                predictions.append({
                    "date": (current_date + timedelta(days=day)).strftime("%Y-%m-%d"),
                    "predicted_close": round(float(price), 2),
                    "trend": trend,
                })
                prev_close = price
        return {"symbol": symbol, "predictions": predictions}

    # ── Hourly Predictions (Hybrid model) ──────────────────────────────────
    def get_hourly_predictions(self, symbol: str) -> dict:
        symbol = symbol.upper()
        model, numeric_input_dim = self._load_model(symbol)
        x_tensor, current_close = self.data_service.prepare_latest_window(symbol, numeric_input_dim)
        with torch.no_grad():
            base_output = model(x_numeric=x_tensor)
            base_price = float(base_output["price"].view(-1)[0].cpu().item())
        price_range = base_price - current_close
        predictions = []
        for hour in range(1, 25):
            hourly_variation = np.random.normal(0, 0.005)
            progress = hour / 24.0
            predicted_price = (current_close + price_range * progress) * (1 + hourly_variation)
            trend = "UP" if predicted_price > current_close else "DOWN"
            predictions.append({
                "hour": hour,
                "predicted_price": round(float(predicted_price), 2),
                "trend": trend,
            })
        return {
            "symbol": symbol,
            "current_price": round(current_close, 2),
            "predictions": predictions,
            "date": datetime.now().strftime("%Y-%m-%d"),
        }

    # ── Transformer Predictions ─────────────────────────────────────────────
    def get_transformer_predictions(self, symbol: str, days: int) -> dict:
        symbol = symbol.upper()
        model, scaler, ckpt = self._load_transformer(symbol)
        x_tensor, current_close, _, _ = self._prepare_transformer_input(symbol, ckpt)
        prev_close = current_close
        predictions = []
        model.eval()
        with torch.no_grad():
            for day in range(1, days + 1):
                outputs = model(x_numeric=x_tensor)
                price_pred = float(outputs["price"].view(-1)[0].cpu().item())
                trend = "UP" if price_pred > prev_close else "DOWN"
                predictions.append({
                    "date": (datetime.now() + timedelta(days=day)).strftime("%Y-%m-%d"),
                    "predicted_close": round(price_pred, 2),
                    "trend": trend,
                })
                # Autoregressive update
                x_tensor = x_tensor.clone()
                x_tensor[:, :-1, :] = x_tensor[:, 1:, :].clone()
                if prev_close != 0:
                    x_tensor[:, -1, :] = x_tensor[:, -1, :] * (price_pred / prev_close)
                prev_close = price_pred
        return {"symbol": symbol, "predictions": predictions}

    # ── Feature Importance ─────────────────────────────────────────────────
    def get_feature_importance(self, symbol: str, top_k: int) -> dict:
        symbol = symbol.upper()
        model, scaler, ckpt = self._load_transformer(symbol)
        x_tensor, _, _, numeric_cols = self._prepare_transformer_input(symbol, ckpt)
        from utils.attention_viz import FeatureImportanceAnalyser
        analyser = FeatureImportanceAnalyser(model)
        report = analyser.get_report(x=x_tensor, feature_names=numeric_cols, top_k=top_k)
        report["symbol"] = symbol
        return report

    # ── Attention Report ───────────────────────────────────────────────────
    def get_attention_report(self, symbol: str, top_k: int) -> dict:
        symbol = symbol.upper()
        model, scaler, ckpt = self._load_transformer(symbol)
        x_tensor, _, df, _ = self._prepare_transformer_input(symbol, ckpt)
        window_size = ckpt["transformer_config"]["seq_len"]
        window_dates = [str(d.date()) for d in df.index[-window_size:]]
        from utils.attention_viz import AttentionVisualiser
        vis = AttentionVisualiser(model)
        report = vis.get_attention_report(x=x_tensor, dates=window_dates, top_k=top_k)
        report["symbol"] = symbol
        return report

    # ── RL Decision ────────────────────────────────────────────────────────
    def get_rl_decision(self, body) -> dict:
        symbol = body.symbol.upper()
        model, scaler, ckpt = self._load_transformer(symbol)
        x_tensor, current_close, df, _ = self._prepare_transformer_input(symbol, ckpt)
        model.eval()
        with torch.no_grad():
            outputs = model(x_numeric=x_tensor)
            pred_price = float(outputs["price"].view(-1)[0].cpu().item())
            trend_prob = float(torch.sigmoid(outputs["trend_logit"]).item())
        window_size = ckpt["transformer_config"]["seq_len"]
        csv_path = self.data_service.get_csv_path(symbol)
        values = load_price_dataframe(str(csv_path))
        from data.indicators import add_technical_indicators
        values = add_technical_indicators(values)
        numeric_cols = [c for c in values.columns if np.issubdtype(values[c].dtype, np.number)]
        market_slice = values[numeric_cols].values.astype("float32")[-window_size:]
        portfolio_state = np.array([
            body.balance, body.shares_held, body.cost_basis,
            body.balance + (body.shares_held * current_close)
        ], dtype=np.float32)
        price_change_ratio = (pred_price - current_close) / current_close if current_close != 0 else 0
        obs = {
            "market": market_slice.astype(np.float32),
            "portfolio": portfolio_state,
            "forecast": np.array([price_change_ratio, trend_prob], dtype=np.float32),
        }
        if symbol not in self._rl_agent_cache:
            raw_df = load_price_dataframe(str(csv_path))
            dummy_env = StockTradingEnv(raw_df.iloc[-window_size - 1:])
            agent = get_trained_agent(dummy_env, symbol)
            if agent is None:
                raise RuntimeError(f"No trained RL agent for {symbol}. Train one first.")
            self._rl_agent_cache[symbol] = agent
        action_idx = int(self._rl_agent_cache[symbol].predict(obs, deterministic=True))
        action_label = {0: "HOLD", 1: "BUY", 2: "SELL"}.get(action_idx, "HOLD")
        return {
            "symbol": symbol,
            "action": action_label,
            "price": round(current_close, 2),
            "predicted_change": round(price_change_ratio * 100, 2),
            "portfolio_value": round(float(portfolio_state[3]), 2),
            "timestamp": datetime.now().isoformat(),
        }
