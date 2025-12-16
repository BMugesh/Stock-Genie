"""Script to fetch and prepare data for multiple stocks.

Usage:
    python -m StockGenie.fetch_multiple_stocks
    python -m StockGenie.fetch_multiple_stocks --symbols AAPL,MSFT,GOOGL,TSLA --period 5y
"""

from __future__ import annotations

import argparse
from pathlib import Path

from .utils.config import ROOT_DIR, load_paths
from .utils.data_fetcher import fetch_and_save_stock_data


DEFAULT_SYMBOLS = [
    "AAPL",   # Apple
    "MSFT",   # Microsoft
    "GOOGL",  # Google
    "TSLA",   # Tesla
    "AMZN",   # Amazon
    "META",   # Meta
    "NVDA",   # Nvidia
    "JPM",    # JPMorgan
    "V",      # Visa
    "JNJ",    # Johnson & Johnson
]


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Fetch and prepare stock data for multiple symbols"
    )
    parser.add_argument(
        "--symbols",
        type=str,
        default=None,
        help=f"Comma-separated list of stock symbols. Default: {','.join(DEFAULT_SYMBOLS)}",
    )
    parser.add_argument(
        "--period",
        type=str,
        default="5y",
        help="Period to fetch: 1y, 2y, 5y, 10y, max. Default: 5y",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Force re-download even if files exist",
    )

    args = parser.parse_args()

    # Determine symbols to fetch
    if args.symbols:
        symbols = [s.strip().upper() for s in args.symbols.split(",")]
    else:
        symbols = DEFAULT_SYMBOLS

    paths = load_paths()
    data_dir = paths.data_dir
    data_dir.mkdir(parents=True, exist_ok=True)

    print(f"\n[StockGenie] 📊 Fetching data for {len(symbols)} stocks...")
    print(f"[StockGenie] Period: {args.period}")
    print(f"[StockGenie] Symbols: {', '.join(symbols)}\n")

    successful = []
    failed = []

    for i, symbol in enumerate(symbols, 1):
        print(f"[{i}/{len(symbols)}] Fetching {symbol}...", end=" ")
        
        output_path = data_dir / f"{symbol}.csv"
        
        if output_path.exists() and not args.force:
            print("✓ Already exists (skipping)")
            successful.append(symbol)
            continue
        
        try:
            fetch_and_save_stock_data(
                symbol,
                output_path,
                period=args.period,
                force_refresh=args.force,
            )
            print("✓ Downloaded successfully")
            successful.append(symbol)
        except Exception as exc:
            print(f"✗ Failed: {exc}")
            failed.append((symbol, str(exc)))

    # Print summary
    print("\n" + "=" * 60)
    print("[StockGenie] 📋 Summary")
    print("=" * 60)
    print(f"✓ Successful: {len(successful)}/{len(symbols)}")
    if successful:
        print(f"  {', '.join(successful)}")
    
    if failed:
        print(f"\n✗ Failed: {len(failed)}")
        for symbol, error in failed:
            print(f"  {symbol}: {error}")
    
    print(f"\n✓ Data saved to: {data_dir}")
    print("[StockGenie] You can now run training with any of these symbols!")
    print("[StockGenie] The API and frontend will automatically detect all available stocks.")


if __name__ == "__main__":
    main()
