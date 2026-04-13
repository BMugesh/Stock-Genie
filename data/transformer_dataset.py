"""Multi-step sequence dataset for Transformer-based forecasting.

Extends the existing StockGenie data pipeline to support:
- Multi-step target sequences (forecast_horizon > 1)
- Per-feature normalisation with StandardScaler (fit on train, transform all splits)
- Scaler serialisation alongside model checkpoints for inverse-transform at inference

Why proper normalisation matters for Transformers:
- Unlike LSTMs which can partially handle scale through gating,
  Transformer attention is scale-sensitive. Large magnitude features
  (e.g., raw Volume: 1e8) will dominate attention if not normalised.
- We use StandardScaler (zero-mean, unit-variance) per feature, fit ONLY
  on training data to prevent data leakage.
- The scaler is saved to disk with the checkpoint and loaded at inference
  time to correctly scale the inference input window.
"""

from __future__ import annotations

import pickle
from pathlib import Path
from typing import Optional, Sequence, Tuple

import numpy as np
import torch
from sklearn.preprocessing import StandardScaler
from torch.utils.data import Dataset, DataLoader


class MultiStepStockDataset(Dataset):
    """Dataset supporting multi-step price sequence targets.

    For forecast_horizon == 1:
        y_price shape → (batch,)   — compatible with existing HybridStockModel

    For forecast_horizon > 1:
        y_price shape → (batch, horizon)
        y_trend shape → (batch, horizon)

    The trend labels are: 1.0 if predicted price > previous close (last window
    price), else 0.0 — computed per horizon step.

    Parameters
    ----------
    X : (N, seq_len, num_features) — normalised feature windows
    y_price : (N,) or (N, horizon) — target closing prices (raw, un-normalised)
    y_trend : (N,) or (N, horizon) — trend labels 0/1
    """

    def __init__(
        self,
        X: np.ndarray,
        y_price: np.ndarray,
        y_trend: np.ndarray,
    ) -> None:
        assert len(X) == len(y_price) == len(y_trend), \
            "X, y_price, y_trend must have the same first dimension."
        self.X = torch.from_numpy(X.astype(np.float32))
        self.y_price = torch.from_numpy(y_price.astype(np.float32))
        self.y_trend = torch.from_numpy(y_trend.astype(np.float32))

    def __len__(self) -> int:
        return len(self.X)

    def __getitem__(self, idx: int) -> Tuple[torch.Tensor, torch.Tensor, torch.Tensor]:
        return self.X[idx], self.y_price[idx], self.y_trend[idx]


def build_multistep_sequences(
    df,
    feature_columns: Sequence[str],
    window_size: int,
    forecast_horizon: int,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Build rolling windows with multi-step targets.

    For each window at position `t`:
    - X         : features[t : t+window_size]           shape (window_size, F)
    - y_price   : close[t+window_size : t+window_size+H] shape (H,)
    - y_trend   : 1 if price[h] > close[t+window_size-1] shape (H,)

    This correctly encodes the multi-horizon output structure needed
    by StockTransformer's PredictionHead.

    Parameters
    ----------
    df : pd.DataFrame with 'Close' column and all feature_columns
    feature_columns : ordered list of feature column names
    window_size : input lookback timesteps
    forecast_horizon : number of future days to predict (H)

    Returns
    -------
    X       : (N, window_size, F)  float32
    y_price : (N, H)               float32
    y_trend : (N, H)               float32
    """
    if "Close" not in df.columns:
        raise ValueError("DataFrame must contain a 'Close' column.")

    values = df[list(feature_columns)].values.astype("float32")
    close_prices = df["Close"].values.astype("float32")

    n = len(df)
    max_start = n - window_size - forecast_horizon + 1
    if max_start <= 0:
        raise ValueError(
            f"Not enough timesteps ({n}) to build sequences. "
            f"Need at least {window_size + forecast_horizon}."
        )

    X_list, y_price_list, y_trend_list = [], [], []

    for start in range(max_start):
        end = start + window_size

        x_window = values[start:end]                      # (window_size, F)
        future_prices = close_prices[end : end + forecast_horizon]  # (H,)
        last_known_price = close_prices[end - 1]

        trend = (future_prices > last_known_price).astype("float32")  # (H,)

        X_list.append(x_window)
        y_price_list.append(future_prices)
        y_trend_list.append(trend)

    X = np.stack(X_list, axis=0)             # (N, window_size, F)
    y_price = np.stack(y_price_list, axis=0) # (N, H)
    y_trend = np.stack(y_trend_list, axis=0) # (N, H)

    # Squeeze horizon dim for single-step to maintain API backward compat
    if forecast_horizon == 1:
        y_price = y_price.squeeze(-1)   # (N,)
        y_trend = y_trend.squeeze(-1)   # (N,)

    return X, y_price, y_trend


class FeatureScaler:
    """Per-feature StandardScaler wrapper for OHLCV + indicator data.

    Workflow:
    1. fit(X_train) — compute mean/std on training data only
    2. transform(X_any) — normalise any split (train/val/test)
    3. save(path) / load(path) — serialise alongside checkpoint
    4. inverse_transform_price(y_scaled, close_col_idx) — denormalise
       predicted prices back to dollar values for result reporting

    Note: We fit the scaler on the FLATTENED (N*T, F) view of X_train
    so that each feature is normalised based on its distribution across
    all training windows and all timesteps. This is the correct approach
    for sliding-window datasets where each sample shares many timesteps.
    """

    def __init__(self) -> None:
        self._scaler = StandardScaler()
        self._fitted = False
        self._n_features: Optional[int] = None

    def fit(self, X_train: np.ndarray) -> "FeatureScaler":
        """Fit scaler on training data.

        Parameters
        ----------
        X_train : (N, seq_len, num_features)
        """
        N, T, F = X_train.shape
        self._n_features = F
        self._scaler.fit(X_train.reshape(N * T, F))
        self._fitted = True
        return self

    def transform(self, X: np.ndarray) -> np.ndarray:
        """Normalise X to zero-mean unit-variance per feature.

        Parameters
        ----------
        X : (N, seq_len, num_features)

        Returns
        -------
        X_scaled : same shape, float32
        """
        if not self._fitted:
            raise RuntimeError("Call .fit() before .transform()")
        N, T, F = X.shape
        X_flat = X.reshape(N * T, F)
        X_scaled = self._scaler.transform(X_flat).reshape(N, T, F)
        return X_scaled.astype(np.float32)

    def fit_transform(self, X_train: np.ndarray) -> np.ndarray:
        """Fit and transform in one step."""
        return self.fit(X_train).transform(X_train)

    def inverse_transform_price(
        self,
        price_scaled: np.ndarray,
        close_col_idx: int,
    ) -> np.ndarray:
        """Inverse-transform predicted Close prices back to dollar values.

        Parameters
        ----------
        price_scaled : (N,) or (N, H) — normalised price predictions
        close_col_idx : index of the 'Close' feature column in the feature array

        Returns
        -------
        prices in original dollar scale
        """
        if not self._fitted:
            raise RuntimeError("Scaler must be fitted first.")
        mean = self._scaler.mean_[close_col_idx]
        std = self._scaler.scale_[close_col_idx]
        return price_scaled * std + mean

    def save(self, path: Path) -> None:
        """Persist scaler to disk using pickle."""
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "wb") as f:
            pickle.dump(self._scaler, f)

    @classmethod
    def load(cls, path: Path) -> "FeatureScaler":
        """Load a previously saved scaler."""
        scaler = cls()
        with open(Path(path), "rb") as f:
            scaler._scaler = pickle.load(f)
        scaler._fitted = True
        return scaler


def create_transformer_dataloaders(
    X_train: np.ndarray,
    y_price_train: np.ndarray,
    y_trend_train: np.ndarray,
    X_val: np.ndarray,
    y_price_val: np.ndarray,
    y_trend_val: np.ndarray,
    X_test: np.ndarray,
    y_price_test: np.ndarray,
    y_trend_test: np.ndarray,
    batch_size: int = 64,
    num_workers: int = 0,
    scaler: Optional[FeatureScaler] = None,
) -> Tuple[DataLoader, DataLoader, DataLoader, FeatureScaler]:
    """Build train/val/test DataLoaders with proper feature normalisation.

    This is the recommended entry point for the Transformer training
    pipeline. It handles:
    1. Fitting the scaler on train only (no leakage)
    2. Transforming all splits
    3. Creating Dataset and DataLoader wrappers

    Parameters
    ----------
    All X_* : (N, seq_len, num_features) numpy arrays
    All y_* : (N,) or (N, H) numpy arrays
    batch_size : training batch size
    num_workers : DataLoader workers (0 on Windows to avoid spawn issues)
    scaler : optional pre-fitted FeatureScaler (for inference reuse)

    Returns
    -------
    train_loader, val_loader, test_loader, scaler
    """
    if scaler is None:
        scaler = FeatureScaler()
        X_train_scaled = scaler.fit_transform(X_train)
    else:
        X_train_scaled = scaler.transform(X_train)

    X_val_scaled = scaler.transform(X_val)
    X_test_scaled = scaler.transform(X_test)

    train_ds = MultiStepStockDataset(X_train_scaled, y_price_train, y_trend_train)
    val_ds = MultiStepStockDataset(X_val_scaled, y_price_val, y_trend_val)
    test_ds = MultiStepStockDataset(X_test_scaled, y_price_test, y_trend_test)

    common_kwargs = dict(num_workers=num_workers, pin_memory=torch.cuda.is_available())

    train_loader = DataLoader(
        train_ds, batch_size=batch_size, shuffle=True, drop_last=False, **common_kwargs
    )
    val_loader = DataLoader(
        val_ds, batch_size=batch_size, shuffle=False, drop_last=False, **common_kwargs
    )
    test_loader = DataLoader(
        test_ds, batch_size=batch_size, shuffle=False, drop_last=False, **common_kwargs
    )

    return train_loader, val_loader, test_loader, scaler
