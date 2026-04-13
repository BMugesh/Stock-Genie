"""Production training pipeline for StockTransformer.

This module implements the full training loop with:
- AdamW optimiser with weight decay (L2 regularisation)
- CosineAnnealingWarmRestarts LR scheduler (better than StepLR for Transformers)
- Warmup phase (first N epochs with linear LR ramp)
- Huber loss for price regression (robust to outlier price movements)
- BCEWithLogitsLoss for trend classification
- Early stopping with configurable patience
- Checkpoint saving: model state + TransformerConfig + FeatureScaler path
- Per-epoch metrics: RMSE, MAE, Directional Accuracy, Trend Accuracy

Why CosineAnnealingWarmRestarts?
- Transformers are sensitive to LR scheduling.
- Step/exponential decay can stick in local minima.
- Cosine annealing with warm restarts allows the model to escape sharp
  minima and find flatter (more generalisable) regions of loss surface.
- Reference: 'SGDR: Stochastic Gradient Descent with Warm Restarts'
  (Loshchilov & Hutter, 2017)

Why Huber loss instead of MSE for price regression?
- Stock prices can have extreme one-day moves (earnings surprises, crashes).
- MSE heavily penalises these outliers, causing the model to over-fit to
  them and hurt generalisation.
- Huber loss is quadratic near zero and linear for large errors — combining
  the smoothness of MSE with the robustness of MAE.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

import numpy as np
import torch
import torch.nn as nn
from torch.optim.lr_scheduler import CosineAnnealingWarmRestarts
from torch.utils.data import DataLoader
from tqdm import tqdm

from models.transformer import StockTransformer, TransformerConfig, build_stock_transformer
from data.transformer_dataset import (
    FeatureScaler,
    build_multistep_sequences,
    create_transformer_dataloaders,
)
from data.data_loader import load_price_dataframe, train_val_test_split
from data.indicators import add_technical_indicators
from metrics import aggregate_price_metrics
from utils.config import ROOT_DIR, load_config
from utils.seed import get_device, set_global_seed


# ──────────────────────────────── Config ──────────────────────────────

@dataclass
class TransformerTrainConfig:
    """All hyperparameters for the Transformer training pipeline."""
    # Data
    window_size: int = 30
    forecast_horizon: int = 1
    val_ratio: float = 0.15
    test_ratio: float = 0.10

    # Training
    num_epochs: int = 100
    batch_size: int = 64
    num_workers: int = 0

    # Optimiser
    learning_rate: float = 1e-3
    weight_decay: float = 1e-4
    gradient_clip: float = 1.0

    # LR schedule
    warmup_epochs: int = 5          # Linear LR ramp from 0 → lr
    lr_t0: int = 20                 # Cosine period T0
    lr_t_mult: int = 2              # Period multiplier after each restart

    # Loss weights
    price_loss_weight: float = 1.0  # Weight for Huber price loss
    trend_loss_weight: float = 0.5  # Weight for BCE trend loss
    huber_delta: float = 1.0        # Huber loss δ

    # Early stopping
    early_stopping_patience: int = 20

    # Paths
    checkpoint_dir: str = "models/checkpoints"
    seed: int = 42

    # Model (will be set by factory from inferred input dim)
    d_model: int = 128
    nhead: int = 8
    num_encoder_layers: int = 4
    dim_feedforward: int = 512
    dropout: float = 0.1
    fusion_hidden_dim: int = 256
    learnable_pe: bool = True


# ──────────────────────────── Training Utilities ───────────────────────

class WarmupScheduler:
    """Linear learning rate warmup wrapper.

    For the first `warmup_epochs` epochs, linearly scales LR from
    `start_lr` to the full `base_lr`. After warmup, delegates to the
    main scheduler (CosineAnnealingWarmRestarts).

    Why warmup?
    - Transformers have many parameters and deep architectures.
    - Starting with a large LR causes exploding gradients in early epochs.
    - Warmup gives the model time to form stable representations before
      aggressive optimisation begins.
    """

    def __init__(
        self,
        optimiser: torch.optim.Optimizer,
        base_lr: float,
        warmup_epochs: int,
        main_scheduler: CosineAnnealingWarmRestarts,
    ) -> None:
        self.optimiser = optimiser
        self.base_lr = base_lr
        self.warmup_epochs = warmup_epochs
        self.main_scheduler = main_scheduler
        self._epoch = 0

    def step(self, epoch: int) -> None:
        self._epoch = epoch
        if epoch < self.warmup_epochs:
            # Linear warmup
            warmup_lr = self.base_lr * (epoch + 1) / self.warmup_epochs
            for pg in self.optimiser.param_groups:
                pg["lr"] = warmup_lr
        else:
            # Hand off to cosine scheduler
            self.main_scheduler.step(epoch - self.warmup_epochs)

    def get_last_lr(self) -> float:
        return self.optimiser.param_groups[0]["lr"]


def compute_epoch_metrics(
    y_true: list[torch.Tensor],
    y_pred: list[torch.Tensor],
    y_trend_true: list[torch.Tensor],
    y_trend_pred: list[torch.Tensor],
) -> Dict[str, float]:
    """Compute all evaluation metrics from collected epoch tensors."""
    y_true_cat = torch.cat(y_true, dim=0).view(-1)
    y_pred_cat = torch.cat(y_pred, dim=0).view(-1)
    t_true_cat = torch.cat(y_trend_true, dim=0).view(-1)
    t_pred_cat = torch.cat(y_trend_pred, dim=0).view(-1)

    base = aggregate_price_metrics(y_true_cat, y_pred_cat)

    trend_bin = (t_pred_cat > 0.5).float()
    trend_acc = (trend_bin == t_true_cat).float().mean().item()

    return {
        "rmse": base["rmse"],
        "mae": base["mae"],
        "directional_accuracy": base["directional_accuracy"],
        "trend_accuracy": trend_acc,
    }


# ───────────────────────────── Main Trainer ────────────────────────────

class TransformerTrainer:
    """Encapsulates the full Transformer training loop for StockGenie.

    Usage
    -----
    >>> trainer = TransformerTrainer(symbol="AAPL")
    >>> metrics = trainer.train()
    >>> print(metrics)

    The trainer integrates with the existing API training status tracking
    via the optional `status_callback` parameter.
    """

    def __init__(
        self,
        symbol: str,
        cfg: Optional[TransformerTrainConfig] = None,
        status_callback: Optional[Any] = None,
        device: Optional[torch.device] = None,
    ) -> None:
        self.symbol = symbol.upper()
        self.cfg = cfg or TransformerTrainConfig()
        self.status_callback = status_callback  # callable(symbol, status_str) or None

        # Device resolution
        if device is None:
            _app_cfg = load_config()
            device_str = str(_app_cfg.training.get("device", "cuda_if_available"))
            self.device = get_device(device_str)
        else:
            self.device = device

        set_global_seed(self.cfg.seed)

    def _update_status(self, msg: str) -> None:
        if self.status_callback is not None:
            self.status_callback(self.symbol, msg)
        print(f"[StockTransformer][{self.symbol}] {msg}")

    def _get_checkpoint_path(self) -> Path:
        ckpt_dir = ROOT_DIR / self.cfg.checkpoint_dir / self.symbol
        ckpt_dir.mkdir(parents=True, exist_ok=True)
        return ckpt_dir / "best_model.pt"

    def _get_scaler_path(self) -> Path:
        ckpt_dir = ROOT_DIR / self.cfg.checkpoint_dir / self.symbol
        return ckpt_dir / "feature_scaler.pkl"

    def _prepare_data(
        self,
    ) -> Tuple[DataLoader, DataLoader, DataLoader, FeatureScaler, int]:
        """Load, engineer features, build sequences, normalise, and create loaders."""
        self._update_status("Loading data...")

        csv_path = ROOT_DIR / "data" / f"{self.symbol}.csv"
        enriched_path = ROOT_DIR / "data" / f"{self.symbol}_enriched.csv"
        actual_path = enriched_path if enriched_path.is_file() else csv_path

        if not actual_path.is_file():
            from ..utils.data_fetcher import fetch_and_save_stock_data
            self._update_status(f"Fetching 5y data for {self.symbol}...")
            fetch_and_save_stock_data(self.symbol, csv_path, period="5y")

        df = load_price_dataframe(str(actual_path))

        self._update_status("Engineering features...")
        df = add_technical_indicators(df)

        numeric_cols = [c for c in df.columns if np.issubdtype(df[c].dtype, np.number)]
        feature_columns = tuple(numeric_cols)
        num_features = len(feature_columns)

        self._update_status("Building sequences...")
        X, y_price, y_trend = build_multistep_sequences(
            df,
            feature_columns=feature_columns,
            window_size=self.cfg.window_size,
            forecast_horizon=self.cfg.forecast_horizon,
        )

        # Time-aware split — NO shuffling to prevent leakage
        n = len(X)
        n_test = int(n * self.cfg.test_ratio)
        n_val = int(n * self.cfg.val_ratio)
        n_train = n - n_val - n_test

        X_train, X_val, X_test = X[:n_train], X[n_train:n_train+n_val], X[n_train+n_val:]
        yp_train, yp_val, yp_test = y_price[:n_train], y_price[n_train:n_train+n_val], y_price[n_train+n_val:]
        yt_train, yt_val, yt_test = y_trend[:n_train], y_trend[n_train:n_train+n_val], y_trend[n_train+n_val:]

        self._update_status("Normalising features (fit on train only)...")
        train_loader, val_loader, test_loader, scaler = create_transformer_dataloaders(
            X_train, yp_train, yt_train,
            X_val,   yp_val,   yt_val,
            X_test,  yp_test,  yt_test,
            batch_size=self.cfg.batch_size,
            num_workers=self.cfg.num_workers,
        )

        return train_loader, val_loader, test_loader, scaler, num_features

    def train(self) -> Dict[str, float]:
        """Execute the full training pipeline.

        Returns
        -------
        Best validation metrics dict: {rmse, mae, directional_accuracy, trend_accuracy}
        """
        train_loader, val_loader, test_loader, scaler, num_features = self._prepare_data()

        # ── Build model ──────────────────────────────────────────────────
        self._update_status("Building StockTransformer...")
        model = build_stock_transformer(
            numeric_input_dim=num_features,
            seq_len=self.cfg.window_size,
            forecast_horizon=self.cfg.forecast_horizon,
            d_model=self.cfg.d_model,
            nhead=self.cfg.nhead,
            num_encoder_layers=self.cfg.num_encoder_layers,
            dim_feedforward=self.cfg.dim_feedforward,
            dropout=self.cfg.dropout,
            fusion_hidden_dim=self.cfg.fusion_hidden_dim,
            learnable_pe=self.cfg.learnable_pe,
        ).to(self.device)

        self._update_status(
            f"Model ready. Parameters: {model.num_parameters:,} | Device: {self.device}"
        )

        # ── Optimiser ────────────────────────────────────────────────────
        optimiser = torch.optim.AdamW(
            model.parameters(),
            lr=self.cfg.learning_rate,
            weight_decay=self.cfg.weight_decay,
            betas=(0.9, 0.999),
            eps=1e-8,
        )

        cosine_scheduler = CosineAnnealingWarmRestarts(
            optimiser,
            T_0=self.cfg.lr_t0,
            T_mult=self.cfg.lr_t_mult,
            eta_min=1e-6,
        )
        scheduler = WarmupScheduler(
            optimiser=optimiser,
            base_lr=self.cfg.learning_rate,
            warmup_epochs=self.cfg.warmup_epochs,
            main_scheduler=cosine_scheduler,
        )

        # ── Loss functions ───────────────────────────────────────────────
        price_criterion = nn.HuberLoss(delta=self.cfg.huber_delta)
        trend_criterion = nn.BCEWithLogitsLoss()

        # ── Training state ───────────────────────────────────────────────
        best_val_rmse = float("inf")
        patience_counter = 0
        best_metrics: Dict[str, float] = {}
        checkpoint_path = self._get_checkpoint_path()
        scaler_path = self._get_scaler_path()

        # ── Epoch loop ───────────────────────────────────────────────────
        for epoch in range(1, self.cfg.num_epochs + 1):
            epoch_start = time.time()

            # ── TRAIN ────────────────────────────────────────────────────
            model.train()
            train_loss = 0.0
            scheduler.step(epoch - 1)

            self._update_status(f"Training epoch {epoch}/{self.cfg.num_epochs}...")

            for x, y_price_b, y_trend_b in tqdm(
                train_loader,
                desc=f"  Epoch {epoch:03d}/{self.cfg.num_epochs} [train]",
                leave=False,
            ):
                x = x.to(self.device, non_blocking=True)
                y_price_b = y_price_b.to(self.device, non_blocking=True)
                y_trend_b = y_trend_b.to(self.device, non_blocking=True)

                optimiser.zero_grad(set_to_none=True)

                outputs = model(x_numeric=x)
                price_pred = outputs["price"]
                trend_logit = outputs["trend_logit"]

                # Huber loss on price, BCE on trend direction
                loss_price = price_criterion(price_pred, y_price_b)
                loss_trend = trend_criterion(trend_logit, y_trend_b)
                loss = (
                    self.cfg.price_loss_weight * loss_price
                    + self.cfg.trend_loss_weight * loss_trend
                )

                loss.backward()

                if self.cfg.gradient_clip > 0:
                    nn.utils.clip_grad_norm_(
                        model.parameters(), self.cfg.gradient_clip
                    )

                optimiser.step()
                train_loss += loss.item() * x.size(0)

            train_loss /= len(train_loader.dataset)

            # ── VALIDATE ─────────────────────────────────────────────────
            model.eval()
            val_loss = 0.0
            y_true_list, y_pred_list = [], []
            t_true_list, t_pred_list = [], []

            self._update_status(f"Validating epoch {epoch}/{self.cfg.num_epochs}...")

            with torch.no_grad():
                for x, y_price_b, y_trend_b in val_loader:
                    x = x.to(self.device, non_blocking=True)
                    y_price_b = y_price_b.to(self.device, non_blocking=True)
                    y_trend_b = y_trend_b.to(self.device, non_blocking=True)

                    outputs = model(x_numeric=x)
                    price_pred = outputs["price"]
                    trend_logit = outputs["trend_logit"]
                    p_upside = outputs["p_upside"]

                    loss_price = price_criterion(price_pred, y_price_b)
                    loss_trend = trend_criterion(trend_logit, y_trend_b)
                    loss = (
                        self.cfg.price_loss_weight * loss_price
                        + self.cfg.trend_loss_weight * loss_trend
                    )
                    val_loss += loss.item() * x.size(0)

                    y_true_list.append(y_price_b.cpu())
                    y_pred_list.append(price_pred.cpu())
                    t_true_list.append(y_trend_b.cpu())
                    t_pred_list.append(p_upside.cpu())

            val_loss /= len(val_loader.dataset)
            metrics = compute_epoch_metrics(
                y_true_list, y_pred_list, t_true_list, t_pred_list
            )
            val_rmse = metrics["rmse"]

            epoch_time = time.time() - epoch_start
            lr_now = scheduler.get_last_lr()

            print(
                f"Epoch {epoch:03d} | "
                f"train_loss={train_loss:.5f} | "
                f"val_loss={val_loss:.5f} | "
                f"RMSE={val_rmse:.4f} | "
                f"MAE={metrics['mae']:.4f} | "
                f"DirAcc={metrics['directional_accuracy']:.3f} | "
                f"TrendAcc={metrics['trend_accuracy']:.3f} | "
                f"LR={lr_now:.2e} | "
                f"Time={epoch_time:.1f}s"
            )

            # ── Checkpoint best model ────────────────────────────────────
            if val_rmse < best_val_rmse:
                best_val_rmse = val_rmse
                patience_counter = 0
                best_metrics = metrics

                torch.save(
                    {
                        "model_state_dict": model.state_dict(),
                        "transformer_config": {
                            "numeric_input_dim": num_features,
                            "seq_len": self.cfg.window_size,
                            "forecast_horizon": self.cfg.forecast_horizon,
                            "d_model": self.cfg.d_model,
                            "nhead": self.cfg.nhead,
                            "num_encoder_layers": self.cfg.num_encoder_layers,
                            "dim_feedforward": self.cfg.dim_feedforward,
                            "dropout": self.cfg.dropout,
                            "fusion_hidden_dim": self.cfg.fusion_hidden_dim,
                            "learnable_pe": self.cfg.learnable_pe,
                        },
                        "numeric_input_dim": num_features,
                        "best_val_rmse": best_val_rmse,
                        "best_metrics": best_metrics,
                        "epoch": epoch,
                        "model_type": "transformer",
                        "scaler_path": str(scaler_path),
                    },
                    checkpoint_path,
                )
                scaler.save(scaler_path)
                print(f"  ✅ New best checkpoint saved (RMSE={best_val_rmse:.4f})")
            else:
                patience_counter += 1
                if patience_counter >= self.cfg.early_stopping_patience:
                    self._update_status(
                        f"Early stopping at epoch {epoch} "
                        f"(patience={self.cfg.early_stopping_patience})"
                    )
                    break

        self._update_status(
            f"Training complete. Best RMSE={best_val_rmse:.4f} | "
            f"DirAcc={best_metrics.get('directional_accuracy', 0):.3f}"
        )
        return best_metrics


# ──────────────────────────── Inference Helpers ───────────────────────

def load_transformer_for_inference(
    symbol: str,
    device: Optional[torch.device] = None,
) -> Tuple[StockTransformer, FeatureScaler, Dict]:
    """Load a trained StockTransformer and its FeatureScaler for inference.

    This function is used by the FastAPI backend to serve predictions.

    Parameters
    ----------
    symbol : stock ticker (e.g. "AAPL")
    device : torch device (auto-detected if None)

    Returns
    -------
    (model, scaler, checkpoint_dict)

    Raises
    ------
    RuntimeError if no checkpoint found for symbol
    """
    if device is None:
        device = get_device("cuda_if_available")

    ckpt_dir = ROOT_DIR / "models" / "checkpoints" / symbol.upper()
    ckpt_path = ckpt_dir / "best_model.pt"
    scaler_path = ckpt_dir / "feature_scaler.pkl"

    if not ckpt_path.is_file():
        raise RuntimeError(
            f"No Transformer checkpoint found for {symbol} at {ckpt_path}. "
            "Please train the model first."
        )

    ckpt = torch.load(ckpt_path, map_location=device)

    # Handle both Transformer and legacy checkpoints
    if "transformer_config" not in ckpt:
        raise RuntimeError(
            f"Checkpoint for {symbol} is a legacy model (not Transformer). "
            "Please retrain with the Transformer pipeline."
        )

    tcfg = ckpt["transformer_config"]
    model = build_stock_transformer(**tcfg).to(device)
    model.load_state_dict(ckpt["model_state_dict"])
    model.eval()

    if not scaler_path.is_file():
        raise RuntimeError(
            f"FeatureScaler not found at {scaler_path}. "
            "Checkpoint was saved without a scaler — retrain."
        )
    scaler = FeatureScaler.load(scaler_path)

    return model, scaler, ckpt
