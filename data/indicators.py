"""Technical indicator utilities for StockGenie.

This module provides a small set of common technical indicators that can be
used as additional features on top of raw OHLCV data.
"""

from __future__ import annotations

import numpy as np
import pandas as pd


def _rolling_z_score(series: pd.Series, window: int) -> pd.Series:
    mean = series.rolling(window).mean()
    std = series.rolling(window).std(ddof=0)
    return (series - mean) / (std + 1e-8)


def add_technical_indicators(df: pd.DataFrame) -> pd.DataFrame:
    """Add a set of basic technical indicators to a price dataframe.

    The input dataframe is expected to have at least a `Close` column, and
    ideally also `High`, `Low`, and `Volume`.
    """

    if "Close" not in df.columns:
        raise ValueError("DataFrame must have a 'Close' column for indicators.")

    df = df.copy()

    close = df["Close"]

    # Moving averages
    df["ma_5"] = close.rolling(window=5).mean()
    df["ma_10"] = close.rolling(window=10).mean()
    df["ma_20"] = close.rolling(window=20).mean()

    # Exponential moving average
    df["ema_12"] = close.ewm(span=12, adjust=False).mean()
    df["ema_26"] = close.ewm(span=26, adjust=False).mean()

    # MACD (12,26,9)
    macd = df["ema_12"] - df["ema_26"]
    df["macd"] = macd
    df["macd_signal"] = macd.ewm(span=9, adjust=False).mean()
    df["macd_hist"] = df["macd"] - df["macd_signal"]

    # RSI (14)
    delta = close.diff()
    gain = (delta.where(delta > 0, 0.0)).rolling(window=14).mean()
    loss = (-delta.where(delta < 0, 0.0)).rolling(window=14).mean()
    rs = gain / (loss + 1e-8)
    df["rsi_14"] = 100 - (100 / (1 + rs))

    # Bollinger Bands (20, 2)
    rolling_mean = close.rolling(window=20).mean()
    rolling_std = close.rolling(window=20).std(ddof=0)
    df["bb_middle"] = rolling_mean
    df["bb_upper"] = rolling_mean + 2 * rolling_std
    df["bb_lower"] = rolling_mean - 2 * rolling_std

    # Volatility (rolling std of log returns)
    log_ret = (close / close.shift(1)).apply(lambda x: 0.0 if x <= 0 else np.log(x))
    df["volatility_10"] = log_ret.rolling(window=10).std(ddof=0)

    # Z-scored close price (20 window)
    df["zscore_20"] = _rolling_z_score(close, window=20)

    # Drop initial rows with NaNs from rolling calculations
    df = df.dropna().copy()

    return df
