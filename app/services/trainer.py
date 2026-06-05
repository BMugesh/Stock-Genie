"""
TrainerService — pure in-memory training state, no file I/O.

State resets on server restart (correct behaviour for a single-process
deployment). If persistence is required, swap the in-memory dict for a
Redis adapter implementing the same interface.
"""
import threading
import torch
import numpy as np
from dataclasses import dataclass, field, asdict
from typing import Dict, Any, Optional

from torch import nn

from app.core.config import ROOT_DIR, load_config, train_cfg, model_cfg, data_cfg, device, logger
from data.data_loader import load_price_dataframe, train_val_test_split, create_dataloaders
from data.indicators import add_technical_indicators
from data.sequence_builder import build_sequences
from models.factory import build_hybrid_model
from utils.data_fetcher import fetch_and_save_stock_data
from metrics import aggregate_price_metrics
from models.transformer_trainer import TransformerTrainer, TransformerTrainConfig


@dataclass
class TrainingState:
    status: str = "idle"        # idle | training | completed | failed
    message: str = "Not started"
    current_epoch: int = 0
    total_epochs: int = 0
    loss: float = 0.0


class TrainerService:
    def __init__(self, data_service):
        self.data_service = data_service
        # Pure in-memory state — thread-safe with a lock
        self._state: Dict[str, TrainingState] = {}
        self._lock = threading.Lock()

    # ── State helpers ────────────────────────────────────────────────────────
    def update_training_status(
        self,
        symbol: str,
        status: str,
        msg: str = "",
        current_epoch: int = 0,
        total_epochs: int = 0,
        loss: float = 0.0,
    ) -> None:
        with self._lock:
            self._state[symbol.upper()] = TrainingState(
                status=status,
                message=msg,
                current_epoch=current_epoch,
                total_epochs=total_epochs,
                loss=loss,
            )

    def get_status(self, symbol: str) -> dict:
        with self._lock:
            state = self._state.get(symbol.upper())
        if state is None:
            return asdict(TrainingState())  # defaults: idle / Not started
        return asdict(state)

    # ── Hybrid model training ────────────────────────────────────────────────
    def train_model_internal(self, symbol: str) -> Dict[str, Any]:
        symbol = symbol.upper()
        self.update_training_status(symbol, "training", "Fetching data…")
        try:
            csv_path = self.data_service.get_csv_path(symbol)
            if not csv_path.is_file():
                fetch_and_save_stock_data(symbol, csv_path, period="5y")

            self.update_training_status(symbol, "training", "Loading data…")
            df = load_price_dataframe(str(csv_path))

            features_cfg = data_cfg.get("features", {})
            if bool(features_cfg.get("use_technical_indicators", True)):
                df = add_technical_indicators(df)

            window_size = int(features_cfg.get("window_size", 30))
            forecast_horizon = int(features_cfg.get("forecast_horizon", 1))

            numeric_cols = [c for c in df.columns if np.issubdtype(df[c].dtype, np.number)]
            if not numeric_cols:
                raise ValueError("No numeric feature columns found.")

            X, y_price, y_trend = build_sequences(
                df,
                feature_columns=tuple(numeric_cols),
                window_size=window_size,
                forecast_horizon=forecast_horizon,
            )

            self.update_training_status(symbol, "training", "Splitting data…")
            splits = train_val_test_split(
                X, y_price, y_trend,
                val_ratio=float(train_cfg.get("val_split", 0.15)),
                test_ratio=float(train_cfg.get("test_split", 0.1)),
            )
            loaders = create_dataloaders(
                splits,
                batch_size=int(train_cfg.get("batch_size", 32)),
                num_workers=int(train_cfg.get("num_workers", 0)),
            )
            train_loader, val_loader, _ = loaders
            numeric_input_dim = splits.X_train.shape[-1]

            self.update_training_status(symbol, "training", "Building model…")
            model = build_hybrid_model(model_cfg, numeric_input_dim=numeric_input_dim).to(device)
            optimizer = torch.optim.AdamW(
                model.parameters(),
                lr=float(train_cfg.get("learning_rate", 0.0005)),
                weight_decay=float(train_cfg.get("weight_decay", 0.00005)),
            )
            criterion_price = nn.MSELoss()
            criterion_trend = nn.BCEWithLogitsLoss()

            num_epochs = int(train_cfg.get("num_epochs", 50))
            best_val_rmse = float("inf")
            checkpoint_path = self.data_service.get_checkpoint_path(symbol)
            metrics: Dict[str, Any] = {}

            for epoch in range(1, num_epochs + 1):
                model.train()
                epoch_loss = 0.0
                for x, yp, yt in train_loader:
                    x, yp, yt = x.to(device), yp.to(device), yt.to(device)
                    optimizer.zero_grad()
                    outputs = model(x_numeric=x)
                    trend_key = "trend_logit" if "trend_logit" in outputs else "p_upside"
                    loss = (
                        0.01 * criterion_price(outputs["price"], yp)
                        + criterion_trend(outputs[trend_key], yt)
                    )
                    loss.backward()
                    optimizer.step()
                    epoch_loss += loss.item() * x.size(0)

                train_loss = epoch_loss / len(train_loader.dataset)
                self.update_training_status(
                    symbol, "training", f"Epoch {epoch}/{num_epochs}",
                    current_epoch=epoch, total_epochs=num_epochs, loss=train_loss,
                )

                model.eval()
                all_y_true, all_y_pred = [], []
                with torch.no_grad():
                    for x, yp, yt in val_loader:
                        x, yp = x.to(device), yp.to(device)
                        out = model(x_numeric=x)
                        all_y_true.append(yp)
                        all_y_pred.append(out["price"])

                metrics = aggregate_price_metrics(
                    torch.cat(all_y_true), torch.cat(all_y_pred)
                )
                if metrics["rmse"] < best_val_rmse:
                    best_val_rmse = metrics["rmse"]
                    torch.save(
                        {
                            "model_state_dict": model.state_dict(),
                            "config": load_config().raw,
                            "numeric_input_dim": int(numeric_input_dim),
                            "metrics": metrics,
                        },
                        checkpoint_path,
                    )

            # Invalidate the data cache so the next prediction uses fresh data
            self.data_service.invalidate_cache(symbol)
            self.update_training_status(symbol, "completed", "Complete")
            return {"status": "success", "message": f"Trained {symbol}", "metrics": metrics}

        except Exception as e:
            logger.error(f"Training failed for {symbol}: {e}", exc_info=True)
            self.update_training_status(symbol, "failed", f"Error: {e}")
            return {"status": "error", "message": str(e), "metrics": None}

    # ── Transformer training ─────────────────────────────────────────────────
    def train_transformer_internal(self, symbol: str) -> Dict[str, Any]:
        symbol = symbol.upper()

        def status_cb(sym: str, msg: str) -> None:
            self.update_training_status(sym, "training", msg)

        try:
            cfg = TransformerTrainConfig(
                window_size=int(data_cfg.get("features", {}).get("window_size", 30)),
                forecast_horizon=int(data_cfg.get("features", {}).get("forecast_horizon", 1)),
                num_epochs=int(train_cfg.get("num_epochs", 100)),
                batch_size=int(train_cfg.get("batch_size", 64)),
                learning_rate=float(train_cfg.get("learning_rate", 1e-3)),
                seed=int(train_cfg.get("seed", 42)),
            )
            trainer = TransformerTrainer(
                symbol=symbol, cfg=cfg, status_callback=status_cb, device=device
            )
            metrics = trainer.train()
            self.data_service.invalidate_cache(symbol)
            self.update_training_status(symbol, "completed", "Complete")
            return {"status": "success", "message": f"StockTransformer trained for {symbol}", "metrics": metrics}
        except Exception as exc:
            logger.error(f"Transformer training failed for {symbol}: {exc}", exc_info=True)
            self.update_training_status(symbol, "failed", f"Error: {exc}")
            return {"status": "error", "message": str(exc), "metrics": None}
