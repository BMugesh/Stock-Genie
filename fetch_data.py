"""Command-line script to fetch stock data from Yahoo Finance.

Usage:
    python -m StockGenie.fetch_data --symbol AAPL --period 5y
    python -m StockGenie.fetch_data --symbol TSLA,MSFT,GOOGL --period 10y
"""

from __future__ import annotations

import argparse
from pathlib import Path

from .utils.config import ROOT_DIR, load_config, load_paths
from .utils.data_fetcher import fetch_and_save_stock_data, fetch_multiple_symbols


def main() -> None:
    parser = argparse.ArgumentParser(description="Fetch stock data from Yahoo Finance")
    parser.add_argument(
        "--symbol",
        type=str,
        default=None,
        help="Stock symbol(s) to fetch (comma-separated for multiple). Defaults to config symbol.",
    )
    parser.add_argument(
        "--period",
        type=str,
        default="5y",
        help="Period to fetch: 1y, 2y, 5y, 10y, max. Default: 5y",
    )
    parser.add_argument(
        "--output",
        type=str,
        default=None,
        help="Output CSV path. Defaults to data/{symbol}.csv",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Force re-download even if file exists",
    )

    args = parser.parse_args()

    cfg = load_config()
    paths = load_paths()

    # Determine symbol(s)
    if args.symbol:
        symbols = [s.strip().upper() for s in args.symbol.split(",")]
    else:
        # Use symbol from config
        symbols = [cfg.data.get("symbol", "AAPL").upper()]

    # Determine output directory
    if args.output:
        output_path = Path(args.output)
        if len(symbols) == 1:
            fetch_and_save_stock_data(
                symbols[0],
                output_path,
                period=args.period,
                force_refresh=args.force,
            )
        else:
            print("[StockGenie] Error: --output can only be used with a single symbol.")
            return
    else:
        # Save to data/ directory
        data_dir = paths.data_dir
        if len(symbols) == 1:
            output_path = data_dir / f"{symbols[0]}.csv"
            fetch_and_save_stock_data(
                symbols[0],
                output_path,
                period=args.period,
                force_refresh=args.force,
            )
        else:
            fetch_multiple_symbols(symbols, data_dir, period=args.period)

    print("\n[StockGenie] ✓ Data fetch complete!")
    print(f"[StockGenie] Update your config.yaml to use the downloaded data:")
    for symbol in symbols:
        print(f'  csv_path: "data/{symbol}.csv"')


if __name__ == "__main__":
    main()
