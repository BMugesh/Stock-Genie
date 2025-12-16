"""Signal processing utilities for StockGenie.

Includes wavelet denoising, Kalman filtering, and z-score normalization.
"""

from __future__ import annotations

from typing import Optional

import numpy as np
import pandas as pd


def rolling_zscore(series: pd.Series, window: int = 20) -> pd.Series:
    """Compute rolling z-score normalization.

    Args:
        series: Input time series.
        window: Rolling window size.

    Returns:
        Z-scored series.
    """

    mean = series.rolling(window).mean()
    std = series.rolling(window).std(ddof=0)
    return (series - mean) / (std + 1e-8)


def exponential_smoothing(series: pd.Series, alpha: float = 0.3) -> pd.Series:
    """Apply exponential smoothing to reduce noise.

    Args:
        series: Input time series.
        alpha: Smoothing factor in [0, 1].

    Returns:
        Smoothed series.
    """

    return series.ewm(alpha=alpha, adjust=False).mean()


class KalmanFilter1D:
    """Simple 1D Kalman filter for time series denoising.

    Assumes constant position model with Gaussian noise.
    """

    def __init__(
        self,
        process_variance: float = 1e-5,
        measurement_variance: float = 1e-2,
    ) -> None:
        self.process_variance = process_variance
        self.measurement_variance = measurement_variance

        self.x_est = 0.0  # Estimated state
        self.p_est = 1.0  # Estimated covariance

    def update(self, measurement: float) -> float:
        """Update filter with new measurement.

        Args:
            measurement: Observed value.

        Returns:
            Filtered estimate.
        """

        # Prediction step
        x_pred = self.x_est
        p_pred = self.p_est + self.process_variance

        # Update step
        kalman_gain = p_pred / (p_pred + self.measurement_variance)
        self.x_est = x_pred + kalman_gain * (measurement - x_pred)
        self.p_est = (1 - kalman_gain) * p_pred

        return self.x_est

    def filter_series(self, series: pd.Series) -> pd.Series:
        """Filter an entire time series.

        Args:
            series: Input time series.

        Returns:
            Filtered series.
        """

        self.x_est = series.iloc[0]
        self.p_est = 1.0

        filtered = [self.update(val) for val in series]
        return pd.Series(filtered, index=series.index)


def denoise_price_series(
    series: pd.Series,
    method: str = "kalman",
    **kwargs,
) -> pd.Series:
    """Denoise a price series using specified method.

    Args:
        series: Input price series.
        method: Denoising method ("kalman", "ema", "zscore").
        **kwargs: Additional method-specific parameters.

    Returns:
        Denoised series.
    """

    if method == "kalman":
        kf = KalmanFilter1D(
            process_variance=kwargs.get("process_variance", 1e-5),
            measurement_variance=kwargs.get("measurement_variance", 1e-2),
        )
        return kf.filter_series(series)
    elif method == "ema":
        alpha = kwargs.get("alpha", 0.3)
        return exponential_smoothing(series, alpha=alpha)
    elif method == "zscore":
        window = kwargs.get("window", 20)
        return rolling_zscore(series, window=window)
    else:
        raise ValueError(f"Unknown denoising method: {method}")
