import threading
import numpy as np
import pandas as pd
import torch
from pathlib import Path
from typing import Dict, Optional
from app.core.config import ROOT_DIR, data_cfg, device, logger
from data.indicators import add_technical_indicators


def _load_price_dataframe_cached(csv_path: str) -> pd.DataFrame:
    """Load and clean an OHLCV CSV, silencing the mixed-timezone FutureWarning."""
    df = pd.read_csv(csv_path)
    df.columns = [c.strip().title() for c in df.columns]

    numeric_cols = ["Open", "High", "Low", "Close", "Volume"]
    existing = [c for c in numeric_cols if c in df.columns]
    for col in existing:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    df = df.dropna(subset=existing, how="all")

    date_col = next((c for c in ("Date", "Datetime", "Dateonly") if c in df.columns), None)
    if date_col is None:
        raise ValueError("CSV must contain a date-like column.")

    for prefix, target in [("close", "Close"), ("open", "Open"), ("high", "High"),
                            ("low", "Low"), ("volume", "Volume")]:
        if target not in df.columns:
            matches = [c for c in df.columns if c.lower().startswith(prefix)]
            if matches:
                df = df.rename(columns={matches[0]: target})

    if "Close" not in df.columns:
        raise ValueError("CSV must contain a close-price column.")

    # utc=True silences the FutureWarning about mixed-timezone datetimes
    df[date_col] = pd.to_datetime(df[date_col], utc=True).dt.tz_localize(None)
    df = df.sort_values(date_col).reset_index(drop=True).set_index(date_col)
    return df


class DataProviderService:
    """
    Provides data access with an in-memory LRU-style cache.

    All CSV reads and indicator computations happen at most once per symbol
    per process lifetime (or after an explicit cache invalidation).
    """

    def __init__(self):
        self._df_cache: Dict[str, pd.DataFrame] = {}   # symbol → enriched df
        self._lock = threading.Lock()                    # protects _df_cache

    # ── Path helpers ─────────────────────────────────────────────────────────
    def get_csv_path(self, symbol: str) -> Path:
        symbol = symbol.upper()
        enriched = ROOT_DIR / "data" / f"{symbol}_enriched.csv"
        return enriched if enriched.is_file() else ROOT_DIR / "data" / f"{symbol}.csv"

    def get_checkpoint_path(self, symbol: str) -> Path:
        d = ROOT_DIR / "models" / "checkpoints" / symbol.upper()
        d.mkdir(parents=True, exist_ok=True)
        return d / "best_model.pt"

    def find_available_symbols(self) -> list[str]:
        data_dir = ROOT_DIR / "data"
        if not data_dir.exists():
            return []
        return sorted(
            f.stem.upper()
            for f in data_dir.glob("*.csv")
            if "combined" not in f.name.lower() and "enriched" not in f.name.lower()
        )

    # ── Cached DataFrame access ───────────────────────────────────────────────
    def get_dataframe(self, symbol: str) -> pd.DataFrame:
        """Return the fully enriched (indicators-added) DataFrame for a symbol.

        The result is cached after the first load so subsequent calls cost
        nothing beyond a dict lookup.
        """
        symbol = symbol.upper()
        with self._lock:
            if symbol in self._df_cache:
                return self._df_cache[symbol]

        # Build the enriched frame outside the lock (expensive operation)
        csv_path = self.get_csv_path(symbol)
        if not csv_path.is_file():
            raise RuntimeError(f"CSV not found for {symbol}. Run fetch_data first.")

        logger.info(f"[Cache] Loading & enriching {symbol} from {csv_path.name}…")
        df = _load_price_dataframe_cached(str(csv_path))

        features_cfg = data_cfg.get("features", {})
        if bool(features_cfg.get("use_technical_indicators", True)):
            df = add_technical_indicators(df)

        with self._lock:
            self._df_cache[symbol] = df
        return df

    def invalidate_cache(self, symbol: str) -> None:
        """Evict a symbol from the cache (call after retraining with fresh data)."""
        with self._lock:
            self._df_cache.pop(symbol.upper(), None)
        logger.info(f"[Cache] Evicted {symbol.upper()} from DataFrame cache.")

    def warm_cache(self, symbols: Optional[list] = None) -> None:
        """Pre-warm the cache at startup to avoid first-request latency."""
        targets = symbols or self.find_available_symbols()
        for sym in targets:
            try:
                self.get_dataframe(sym)
            except Exception as e:
                logger.warning(f"[Cache] Could not warm cache for {sym}: {e}")

    # ── Tensor window for Hybrid model inference ──────────────────────────────
    def prepare_latest_window(self, symbol: str, numeric_input_dim: int) -> tuple[torch.Tensor, float]:
        """Return the last window_size rows as a scaled tensor + current close price."""
        df = self.get_dataframe(symbol)
        features_cfg = data_cfg.get("features", {})
        window_size = int(features_cfg.get("window_size", 30))

        numeric_cols = [c for c in df.columns if np.issubdtype(df[c].dtype, np.number)]
        if not numeric_cols:
            raise RuntimeError(f"No numeric columns for {symbol}.")

        values = df[numeric_cols].values.astype("float32")
        if len(values) < window_size:
            raise RuntimeError(f"Not enough data for window_size={window_size} ({symbol}).")

        x_last = values[-window_size:][np.newaxis, :, :]
        if x_last.shape[-1] != numeric_input_dim:
            raise RuntimeError(
                f"Dimension mismatch for {symbol}: model expects {numeric_input_dim} "
                f"features, data has {x_last.shape[-1]}."
            )

        return torch.from_numpy(x_last).to(device), float(df["Close"].iloc[-1])
