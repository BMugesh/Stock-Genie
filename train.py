"""Training entrypoint for StockGenie.

Loads configuration, prepares data, instantiates the hybrid model, and trains
it while tracking validation metrics and saving the best checkpoint.
"""

from __future__ import annotations

from pathlib import Path
from typing import Tuple

import numpy as np
import torch
from torch import nn
from torch.utils.data import DataLoader
from tqdm import tqdm

from .utils.config import ROOT_DIR, load_config, load_paths
from .utils.seed import get_device, set_global_seed
from .data.data_loader import (
    DataSplits,
    create_dataloaders,
    load_price_dataframe,
    train_val_test_split,
)
from .data.indicators import add_technical_indicators
from .data.sequence_builder import build_sequences
from .models.factory import build_hybrid_model
from .metrics import aggregate_price_metrics


def _prepare_data() -> Tuple[DataSplits, Tuple[DataLoader, DataLoader, DataLoader]]:
    cfg = load_config()
    paths = load_paths()

    data_cfg = cfg.data
    train_cfg = cfg.training

    csv_rel = data_cfg.get("csv_path", "data/AAPL.csv")
    csv_path = ROOT_DIR / csv_rel

    auto_fetch = bool(data_cfg.get("auto_fetch", True))

    if csv_path.is_file():
        df = load_price_dataframe(str(csv_path))
    elif auto_fetch:
        # Auto-fetch from Yahoo Finance
        from .utils.data_fetcher import fetch_and_save_stock_data

        symbol = data_cfg.get("symbol", "AAPL")
        period = data_cfg.get("fetch_period", "5y")
        print(f"[StockGenie] CSV not found. Fetching {period} of {symbol} from Yahoo Finance...")
        
        try:
            df_raw = fetch_and_save_stock_data(symbol, csv_path, period=period)
            df = load_price_dataframe(str(csv_path))
        except Exception as exc:
            print(f"[StockGenie] Failed to fetch data: {exc}. Using synthetic data.")
            from .data.data_loader import generate_synthetic_price_dataframe
            df = generate_synthetic_price_dataframe()
    else:
        from .data.data_loader import generate_synthetic_price_dataframe

        print(f"[StockGenie] CSV not found at {csv_path}, using synthetic data instead.")
        df = generate_synthetic_price_dataframe()

    features_cfg = data_cfg.get("features", {})
    if bool(features_cfg.get("use_technical_indicators", True)):
        df = add_technical_indicators(df)

    window_size = int(features_cfg.get("window_size", 30))
    forecast_horizon = int(features_cfg.get("forecast_horizon", 1))

    # Use only numeric columns (e.g. OHLCV, indicators, sentiment scores) as features.
    numeric_cols = [c for c in df.columns if np.issubdtype(df[c].dtype, np.number)]
    if not numeric_cols:
        raise ValueError("No numeric feature columns found in dataframe.")
    feature_columns = tuple(numeric_cols)

    X, y_price, y_trend = build_sequences(
        df,
        feature_columns=feature_columns,
        window_size=window_size,
        forecast_horizon=forecast_horizon,
    )

    splits = train_val_test_split(
        X,
        y_price,
        y_trend,
        val_ratio=float(train_cfg.get("val_split", 0.2)),
        test_ratio=float(train_cfg.get("test_split", 0.1)),
    )

    loaders = create_dataloaders(
        splits,
        batch_size=int(train_cfg.get("batch_size", 64)),
        num_workers=int(train_cfg.get("num_workers", 0)),
    )

    return splits, loaders


def train() -> None:
    cfg = load_config()
    train_cfg = cfg.training
    model_cfg = cfg.model

    set_global_seed(int(train_cfg.get("seed", 42)))
    device = get_device(str(train_cfg.get("device", "cuda_if_available")))

    splits, (train_loader, val_loader, test_loader) = _prepare_data()
    del test_loader  # not used during training

    numeric_input_dim = splits.X_train.shape[-1]

    model = build_hybrid_model(model_cfg, numeric_input_dim=numeric_input_dim).to(device)

    optimizer = torch.optim.AdamW(
        model.parameters(),
        lr=float(train_cfg.get("learning_rate", 1e-3)),
        weight_decay=float(train_cfg.get("weight_decay", 1e-4)),
    )

    criterion_price = nn.MSELoss()
    criterion_trend = nn.BCEWithLogitsLoss()
    
    # Loss weights: trend loss needs much higher weight because price MSE is ~10000x larger
    price_loss_weight = 0.01  # Downweight massive price MSE
    trend_loss_weight = 1.0   # Full weight on trend

    num_epochs = int(train_cfg.get("num_epochs", 10))
    grad_clip = float(train_cfg.get("gradient_clip", 1.0))
    early_stopping_patience = int(train_cfg.get("early_stopping_patience", 15))

    best_val_rmse = float("inf")
    patience_counter = 0

    checkpoint_rel = train_cfg.get("checkpoint_path", "models/checkpoints/best_model.pt")
    checkpoint_path = Path(ROOT_DIR / checkpoint_rel)
    checkpoint_path.parent.mkdir(parents=True, exist_ok=True)

    for epoch in range(1, num_epochs + 1):
        model.train()
        train_loss = 0.0

        for batch in tqdm(train_loader, desc=f"Epoch {epoch}/{num_epochs} [train]"):
            x, y_price, y_trend = batch
            x = x.to(device)
            y_price = y_price.to(device)
            y_trend = y_trend.to(device)

            optimizer.zero_grad()

            outputs = model(x_numeric=x)
            price_pred = outputs["price"]
            
            # Handle both legacy and advanced model outputs
            if "trend_logit" in outputs:
                # Legacy model with trend head
                trend_logit = outputs["trend_logit"]
                loss_price = criterion_price(price_pred, y_price)
                loss_trend = criterion_trend(trend_logit, y_trend)
                loss = price_loss_weight * loss_price + trend_loss_weight * loss_trend
            else:
                # Advanced model with probabilistic head
                p_upside = outputs["p_upside"]
                loss_price = criterion_price(price_pred, y_price)
                loss_trend = criterion_trend(p_upside, y_trend)
                loss = price_loss_weight * loss_price + trend_loss_weight * loss_trend

            loss.backward()
            if grad_clip > 0:
                nn.utils.clip_grad_norm_(model.parameters(), grad_clip)
            optimizer.step()

            train_loss += loss.item() * x.size(0)

        train_loss /= len(train_loader.dataset)

        # Validation
        model.eval()
        val_loss = 0.0
        all_y_true = []
        all_y_pred = []
        all_trend_true = []
        all_trend_pred = []

        with torch.no_grad():
            for batch in tqdm(val_loader, desc=f"Epoch {epoch}/{num_epochs} [val]"):
                x, y_price, y_trend = batch
                x = x.to(device)
                y_price = y_price.to(device)
                y_trend = y_trend.to(device)

                outputs = model(x_numeric=x)
                price_pred = outputs["price"]
                
                # Handle both legacy and advanced model outputs
                if "trend_logit" in outputs:
                    trend_logit = outputs["trend_logit"]
                    trend_pred = torch.sigmoid(trend_logit)  # Convert to probability
                    loss_price = criterion_price(price_pred, y_price)
                    loss_trend = criterion_trend(trend_logit, y_trend)
                    loss = price_loss_weight * loss_price + trend_loss_weight * loss_trend
                else:
                    p_upside = outputs["p_upside"]
                    trend_pred = torch.sigmoid(p_upside)
                    loss_price = criterion_price(price_pred, y_price)
                    loss_trend = criterion_trend(p_upside, y_trend)
                    loss = price_loss_weight * loss_price + trend_loss_weight * loss_trend

                val_loss += loss.item() * x.size(0)

                all_y_true.append(y_price)
                all_y_pred.append(price_pred)
                all_trend_true.append(y_trend)
                all_trend_pred.append(trend_pred)

        val_loss /= len(val_loader.dataset)

        y_true_cat = torch.cat(all_y_true, dim=0)
        y_pred_cat = torch.cat(all_y_pred, dim=0)
        metrics = aggregate_price_metrics(y_true_cat, y_pred_cat)
        val_rmse = metrics["rmse"]
        
        # Calculate trend accuracy
        trend_true_cat = torch.cat(all_trend_true, dim=0)
        trend_pred_cat = torch.cat(all_trend_pred, dim=0)
        trend_pred_binary = (trend_pred_cat > 0.5).float()
        trend_accuracy = (trend_pred_binary == trend_true_cat).float().mean().item()

        print(
            f"Epoch {epoch}: train_loss={train_loss:.4f}, val_loss={val_loss:.4f}, "
            f"val_rmse={val_rmse:.4f}, val_mae={metrics['mae']:.4f}, "
            f"val_dir_acc={metrics['directional_accuracy']:.4f}, trend_acc={trend_accuracy:.4f}"
        )

        if val_rmse < best_val_rmse:
            best_val_rmse = val_rmse
            patience_counter = 0
            torch.save(
                {
                    "model_state_dict": model.state_dict(),
                    "config": cfg.raw,
                    "numeric_input_dim": int(numeric_input_dim),
                },
                checkpoint_path,
            )
            print(f"Saved new best model to {checkpoint_path}")
        else:
            patience_counter += 1
            if patience_counter >= early_stopping_patience:
                print(f"Early stopping triggered after {epoch} epochs (no improvement for {early_stopping_patience} epochs).")
                break


if __name__ == "__main__":
    train()
