"""Data loading and dataset utilities for StockGenie.

This module is responsible for:
- Loading raw OHLCV price data from CSV
- Applying basic cleaning and sorting
- Splitting into train/val/test sets
- Wrapping numpy arrays into PyTorch Datasets and DataLoaders

The actual feature engineering and sequence construction live in
`indicators.py` and `sequence_builder.py`.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Tuple, Optional

import numpy as np
import pandas as pd
import torch
from torch.utils.data import Dataset, DataLoader


@dataclass
class DataSplits:
    """Container for train/val/test splits of sequences and targets."""

    X_train: np.ndarray
    y_price_train: np.ndarray
    y_trend_train: np.ndarray
    X_val: np.ndarray
    y_price_val: np.ndarray
    y_trend_val: np.ndarray
    X_test: np.ndarray
    y_price_test: np.ndarray
    y_trend_test: np.ndarray


class SequenceDataset(Dataset):
    """Simple Dataset for (sequence -> targets) mapping.

    Each item returns:
    - x: Tensor[seq_len, num_features]
    - price: scalar Tensor (next-day price)
    - trend: scalar Tensor (0.0 = DOWN, 1.0 = UP)
    """

    def __init__(self, X: np.ndarray, y_price: np.ndarray, y_trend: np.ndarray):
        assert (
            len(X) == len(y_price) == len(y_trend)
        ), "X, y_price, and y_trend must have the same length."
        self.X = torch.from_numpy(X.astype(np.float32))
        self.y_price = torch.from_numpy(y_price.astype(np.float32))
        self.y_trend = torch.from_numpy(y_trend.astype(np.float32))

    def __len__(self) -> int:  # type: ignore[override]
        return len(self.X)

    def __getitem__(self, idx: int):  # type: ignore[override]
        return self.X[idx], self.y_price[idx], self.y_trend[idx]


def load_price_dataframe(csv_path: str) -> pd.DataFrame:
    """Load OHLCV-style CSV data.

    Expected columns: at minimum a date column and a close-price column.
    Column names are normalized to Title Case and common variations like
    `Close_AAPL` are automatically mapped to `Close`.
    """

    df = pd.read_csv(csv_path)

    # Standardize column names (strip + Title Case)
    df.columns = [c.strip().title() for c in df.columns]

    # Remove rows where all numeric columns contain non-numeric values (e.g., symbol headers)
    # This handles CSV files with extra header rows like 'AAPL, AAPL, AAPL, ...'
    numeric_cols = ["Open", "High", "Low", "Close", "Volume"]
    existing_numeric = [col for col in numeric_cols if col in df.columns]
    if existing_numeric:
        for col in existing_numeric:
            df[col] = pd.to_numeric(df[col], errors="coerce")
        # Drop rows where all numeric columns are NaN (indicates a non-data row)
        df = df.dropna(subset=existing_numeric, how="all")

    # Identify the date column
    date_col = None
    for cand in ("Date", "Datetime", "Dateonly"):
        if cand in df.columns:
            date_col = cand
            break
    if date_col is None:
        raise ValueError("CSV must contain a date-like column (e.g. 'Date').")

    # Identify and/or create canonical OHLCV columns
    def _find_and_rename(prefix: str, target: str) -> None:
        nonlocal df
        if target in df.columns:
            return
        # Look for columns that start with prefix (e.g. Close_Aapl -> Close)
        matches = [c for c in df.columns if c.lower().startswith(prefix.lower())]
        if matches:
            df = df.rename(columns={matches[0]: target})

    _find_and_rename("close", "Close")
    _find_and_rename("open", "Open")
    _find_and_rename("high", "High")
    _find_and_rename("low", "Low")
    _find_and_rename("volume", "Volume")

    if "Close" not in df.columns:
        raise ValueError(
            "CSV must contain a close-price column (e.g. 'Close' or 'Close_AAPL')."
        )

    # Parse and set datetime index
    df[date_col] = pd.to_datetime(df[date_col])
    df = df.sort_values(date_col).reset_index(drop=True)
    df = df.set_index(date_col)

    return df


def generate_synthetic_price_dataframe(
    n_days: int = 500,
    start_date: str = "2015-01-01",
) -> pd.DataFrame:
    """Generate a synthetic OHLCV price dataframe.

    This is used as a fallback when the configured CSV file is missing so the
    project can run end-to-end out of the box. Replace this with real data for
    any serious use.
    """

    rng = np.random.default_rng(42)

    dates = pd.date_range(start=start_date, periods=n_days, freq="B")

    base_price = 100.0
    drift = 0.05  # small upward drift
    noise = rng.normal(0.0, 1.0, size=n_days)
    close = base_price + np.cumsum(drift + noise)

    high = close + np.abs(rng.normal(0.5, 0.5, size=n_days))
    low = close - np.abs(rng.normal(0.5, 0.5, size=n_days))
    open_ = close + rng.normal(0.0, 0.3, size=n_days)

    volume = np.maximum(1e6 + rng.normal(0.0, 1e5, size=n_days), 1e5).astype("int64")

    df = pd.DataFrame(
        {
            "Date": dates,
            "Open": open_,
            "High": high,
            "Low": low,
            "Close": close,
            "Volume": volume,
        }
    )

    df["Date"] = pd.to_datetime(df["Date"])
    df = df.sort_values("Date").reset_index(drop=True)
    df = df.set_index("Date")

    return df

def train_val_test_split(
    X: np.ndarray,
    y_price: np.ndarray,
    y_trend: np.ndarray,
    val_ratio: float,
    test_ratio: float,
    seed: Optional[int] = None,
) -> DataSplits:
    """Time-aware split of sequences into train/val/test.

    Splits are done sequentially to avoid leakage across time.
    """

    assert 0 <= val_ratio < 1 and 0 <= test_ratio < 1 and val_ratio + test_ratio < 1

    n_samples = len(X)
    if not (len(y_price) == len(y_trend) == n_samples):
        raise ValueError("X, y_price, and y_trend must have the same number of samples.")

    # No shuffling here because we want to preserve temporal order.
    n_test = int(n_samples * test_ratio)
    n_val = int(n_samples * val_ratio)
    n_train = n_samples - n_val - n_test

    if n_train <= 0:
        raise ValueError("Not enough data for the requested split ratios.")

    X_train = X[:n_train]
    y_price_train = y_price[:n_train]
    y_trend_train = y_trend[:n_train]

    X_val = X[n_train : n_train + n_val]
    y_price_val = y_price[n_train : n_train + n_val]
    y_trend_val = y_trend[n_train : n_train + n_val]

    X_test = X[n_train + n_val :]
    y_price_test = y_price[n_train + n_val :]
    y_trend_test = y_trend[n_train + n_val :]

    return DataSplits(
        X_train=X_train,
        y_price_train=y_price_train,
        y_trend_train=y_trend_train,
        X_val=X_val,
        y_price_val=y_price_val,
        y_trend_val=y_trend_val,
        X_test=X_test,
        y_price_test=y_price_test,
        y_trend_test=y_trend_test,
    )


def create_dataloaders(
    splits: DataSplits,
    batch_size: int,
    num_workers: int = 0,
) -> Tuple[DataLoader, DataLoader, DataLoader]:
    """Create PyTorch DataLoaders from pre-split numpy arrays."""

    train_ds = SequenceDataset(splits.X_train, splits.y_price_train, splits.y_trend_train)
    val_ds = SequenceDataset(splits.X_val, splits.y_price_val, splits.y_trend_val)
    test_ds = SequenceDataset(splits.X_test, splits.y_price_test, splits.y_trend_test)

    train_loader = DataLoader(
        train_ds,
        batch_size=batch_size,
        shuffle=True,
        num_workers=num_workers,
        drop_last=False,
    )

    val_loader = DataLoader(
        val_ds,
        batch_size=batch_size,
        shuffle=False,
        num_workers=num_workers,
        drop_last=False,
    )

    test_loader = DataLoader(
        test_ds,
        batch_size=batch_size,
        shuffle=False,
        num_workers=num_workers,
        drop_last=False,
    )

    return train_loader, val_loader, test_loader
