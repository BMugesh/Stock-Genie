"""Real-time data fetching utilities for StockGenie using Yahoo Finance.

Fetches 5+ years of OHLCV data for any stock symbol.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional

import pandas as pd


def fetch_yahoo_finance_data(
    symbol: str,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    period: str = "5y",
) -> pd.DataFrame:
    """Fetch historical stock data from Yahoo Finance.

    Args:
        symbol: Stock ticker symbol (e.g. "AAPL", "TSLA").
        start_date: Start date in "YYYY-MM-DD" format. If None, uses period.
        end_date: End date in "YYYY-MM-DD" format. Defaults to today.
        period: Period to fetch if start_date is None. Options: "1y", "2y", "5y", "10y", "max".

    Returns:
        DataFrame with columns: Date, Open, High, Low, Close, Volume.
    """

    try:
        import yfinance as yf
    except ImportError:
        raise ImportError(
            "yfinance is required for data fetching. Install it with: pip install yfinance"
        )

    if start_date is not None and end_date is not None:
        df = yf.download(symbol, start=start_date, end=end_date, progress=False)
    else:
        df = yf.download(symbol, period=period, progress=False)

    if df.empty:
        raise ValueError(f"No data found for symbol {symbol}. Check if the symbol is valid.")

    # Reset index to get Date as a column
    df = df.reset_index()

    # Keep only OHLCV columns
    expected_cols = ["Date", "Open", "High", "Low", "Close", "Volume"]
    available_cols = [c for c in expected_cols if c in df.columns]

    df = df[available_cols].copy()

    # Drop rows with NaN values
    df = df.dropna()

    return df


def save_data_to_csv(df: pd.DataFrame, output_path: Path) -> None:
    """Save DataFrame to CSV.

    Args:
        df: DataFrame to save.
        output_path: Path to output CSV file.
    """

    output_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(output_path, index=False)
    print(f"[StockGenie] Saved {len(df)} rows to {output_path}")


def fetch_and_save_stock_data(
    symbol: str,
    output_path: Path,
    period: str = "5y",
    force_refresh: bool = False,
) -> pd.DataFrame:
    """Fetch stock data and save to CSV if not already present.

    Args:
        symbol: Stock ticker symbol.
        output_path: Path to save CSV.
        period: Period to fetch (e.g. "5y" for 5 years).
        force_refresh: If True, re-download even if file exists.

    Returns:
        DataFrame with historical data.
    """

    if output_path.is_file() and not force_refresh:
        print(f"[StockGenie] Loading existing data from {output_path}")
        return pd.read_csv(output_path)

    print(f"[StockGenie] Fetching {period} of data for {symbol} from Yahoo Finance...")
    df = fetch_yahoo_finance_data(symbol, period=period)

    save_data_to_csv(df, output_path)

    return df


def fetch_multiple_symbols(
    symbols: list[str],
    output_dir: Path,
    period: str = "5y",
) -> dict[str, pd.DataFrame]:
    """Fetch data for multiple symbols.

    Args:
        symbols: List of stock ticker symbols.
        output_dir: Directory to save CSVs.
        period: Period to fetch for each symbol.

    Returns:
        Dict mapping symbol to DataFrame.
    """

    results = {}
    for symbol in symbols:
        output_path = output_dir / f"{symbol}.csv"
        try:
            df = fetch_and_save_stock_data(symbol, output_path, period=period)
            results[symbol] = df
            print(f"[StockGenie] ✓ {symbol}: {len(df)} rows")
        except Exception as exc:
            print(f"[StockGenie] ✗ {symbol}: {exc}")

    return results
