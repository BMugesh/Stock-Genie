"""Evaluation script for StockGenie.

Loads the best saved checkpoint and reports metrics on the held-out test set.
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

    # Use only numeric columns as features to avoid date-like/text columns.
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


def evaluate() -> None:
    cfg = load_config()
    train_cfg = cfg.training

    set_global_seed(int(train_cfg.get("seed", 42)))
    device = get_device(str(train_cfg.get("device", "cuda_if_available")))

    splits, (train_loader, val_loader, test_loader) = _prepare_data()
    del train_loader, val_loader  # not used here

    numeric_input_dim = splits.X_train.shape[-1]

    checkpoint_rel = train_cfg.get("checkpoint_path", "models/checkpoints/best_model.pt")
    checkpoint_path = Path(ROOT_DIR / checkpoint_rel)
    if not checkpoint_path.is_file():
        raise FileNotFoundError(f"Checkpoint not found: {checkpoint_path}")

    ckpt = torch.load(checkpoint_path, map_location=device)
    model_cfg = ckpt.get("config", {}).get("model", cfg.model)
    numeric_input_dim = int(ckpt.get("numeric_input_dim", numeric_input_dim))

    model = build_hybrid_model(model_cfg, numeric_input_dim=numeric_input_dim).to(device)
    model.load_state_dict(ckpt["model_state_dict"])
    model.eval()

    all_y_true = []
    all_y_pred = []
    all_trend_true = []
    all_trend_logits = []

    criterion_trend = nn.BCEWithLogitsLoss()
    total_trend_loss = 0.0

    with torch.no_grad():
        for x, y_price, y_trend in tqdm(test_loader, desc="Evaluate [test]"):
            x = x.to(device)
            y_price = y_price.to(device)
            y_trend = y_trend.to(device)

            outputs = model(x_numeric=x)
            price_pred = outputs["price"]
            trend_logit = outputs["trend_logit"]

            loss_trend = criterion_trend(trend_logit, y_trend)
            total_trend_loss += loss_trend.item() * x.size(0)

            all_y_true.append(y_price)
            all_y_pred.append(price_pred)
            all_trend_true.append(y_trend)
            all_trend_logits.append(trend_logit)

    y_true_cat = torch.cat(all_y_true, dim=0)
    y_pred_cat = torch.cat(all_y_pred, dim=0)
    trend_true_cat = torch.cat(all_trend_true, dim=0)
    trend_logits_cat = torch.cat(all_trend_logits, dim=0)

    metrics = aggregate_price_metrics(y_true_cat, y_pred_cat)
    trend_loss = total_trend_loss / len(test_loader.dataset)
    trend_probs = torch.sigmoid(trend_logits_cat)
    trend_pred_labels = (trend_probs >= 0.5).float()
    trend_acc = (trend_pred_labels == trend_true_cat).float().mean().item()

    print("Test metrics:")
    print(f"  RMSE: {metrics['rmse']:.4f}")
    print(f"  MAE: {metrics['mae']:.4f}")
    print(f"  Directional accuracy (price): {metrics['directional_accuracy']:.4f}")
    print(f"  Trend BCE loss: {trend_loss:.4f}")
    print(f"  Trend accuracy: {trend_acc:.4f}")


if __name__ == "__main__":
    evaluate()
