"""Sequence construction utilities for StockGenie.

Given a feature-enriched dataframe (price + indicators + optional sentiment),
this module builds fixed-length rolling windows suitable for feeding into
sequence models (LSTMs, GRUs, Transformers).
"""

from __future__ import annotations

from typing import Sequence, Tuple

import numpy as np
import pandas as pd


def build_sequences(
    df: pd.DataFrame,
    feature_columns: Sequence[str],
    window_size: int,
    forecast_horizon: int = 1,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Build rolling window sequences and next-step targets.

    Parameters
    ----------
    df:
        DataFrame indexed by datetime, containing `Close` and all feature
        columns. Rows should already be sorted by time and cleaned.
    feature_columns:
        Names of columns to use as input features.
    window_size:
        Number of timesteps per input sequence.
    forecast_horizon:
        How many steps ahead to predict the price/trend (default: 1).

    Returns
    -------
    X: np.ndarray
        Shape (num_samples, window_size, num_features).
    y_price: np.ndarray
        Shape (num_samples,), containing the target next-day price.
    y_trend: np.ndarray
        Shape (num_samples,), binary 0/1 for DOWN/UP relative to the
        last `Close` price in the input window.
    """

    if "Close" not in df.columns:
        raise ValueError("DataFrame must contain a 'Close' column.")

    if any(col not in df.columns for col in feature_columns):
        missing = [c for c in feature_columns if c not in df.columns]
        raise ValueError(f"Missing feature columns in dataframe: {missing}")

    # Pandas treats tuples as a single key; use a list for multi-column selection.
    values = df[list(feature_columns)].values.astype("float32")
    close_prices = df["Close"].values.astype("float32")

    num_timesteps = len(df)
    max_start = num_timesteps - window_size - forecast_horizon + 1
    if max_start <= 0:
        raise ValueError("Not enough timesteps to build any sequences.")

    X_list = []
    y_price_list = []
    y_trend_list = []

    for start in range(max_start):
        end = start + window_size
        target_idx = end + forecast_horizon - 1

        x_window = values[start:end]
        # Next-day (or horizon) price
        y_p = close_prices[target_idx]

        last_window_price = close_prices[end - 1]
        trend = 1.0 if y_p > last_window_price else 0.0

        X_list.append(x_window)
        y_price_list.append(y_p)
        y_trend_list.append(trend)

    X = np.stack(X_list, axis=0)
    y_price = np.array(y_price_list, dtype="float32")
    y_trend = np.array(y_trend_list, dtype="float32")

    return X, y_price, y_trend
