"""
Fetch external features for enhanced stock prediction:
- Market indices (S&P 500, NASDAQ, sector ETFs)
- Macroeconomic indicators (VIX, interest rates)
- Sentiment data (optional)

Usage:
    python -m StockGenie.fetch_external_features --symbol AAPL --period 10y
"""

import argparse
import pandas as pd
import yfinance as yf
from pathlib import Path
from typing import Dict, List, Optional
import warnings
warnings.filterwarnings('ignore')


class ExternalFeatureFetcher:
    """Fetch and merge external market data with stock data."""
    
    # Key market indices
    MARKET_INDICES = {
        'SPY': 'S&P 500',
        'QQQ': 'NASDAQ',
        'DIA': 'Dow Jones',
        'IWM': 'Russell 2000',
    }
    
    # Sector ETFs
    SECTOR_ETFS = {
        'XLK': 'Technology',
        'XLF': 'Financials',
        'XLE': 'Energy',
        'XLV': 'Healthcare',
        'XLI': 'Industrials',
        'XLC': 'Communications',
        'XLY': 'Consumer Discretionary',
        'XLP': 'Consumer Staples',
    }
    
    # Macro indicators
    MACRO_INDICATORS = {
        '^VIX': 'Volatility Index',
        '^TNX': '10-Year Treasury Yield',
        'DX-Y.NYB': 'US Dollar Index',
        'GC=F': 'Gold Futures',
    }
    
    def __init__(self, symbol: str, period: str = '10y'):
        self.symbol = symbol
        self.period = period
        self.main_df: Optional[pd.DataFrame] = None
        
    def fetch_stock_data(self) -> pd.DataFrame:
        """Fetch the main stock OHLCV data."""
        print(f"Fetching {self.symbol} data for {self.period}...")
        ticker = yf.Ticker(self.symbol)
        df = ticker.history(period=self.period)
        
        if df.empty:
            raise ValueError(f"No data found for {self.symbol}")
        
        df.index = pd.to_datetime(df.index)
        self.main_df = df
        print(f"✓ Fetched {len(df)} rows for {self.symbol}")
        return df
    
    def fetch_market_indices(self) -> pd.DataFrame:
        """Fetch major market indices."""
        print("\nFetching market indices...")
        all_series = []
        
        for ticker, name in self.MARKET_INDICES.items():
            try:
                data = yf.Ticker(ticker).history(period=self.period)
                if not data.empty:
                    # Ensure datetime index for proper joining
                    data.index = pd.to_datetime(data.index)
                    close_series = data['Close'].rename(f'{ticker}_Close')
                    returns_series = data['Close'].pct_change().rename(f'{ticker}_Returns')
                    all_series.extend([close_series, returns_series])
                    print(f"  ✓ {name} ({ticker})")
            except Exception as e:
                print(f"  ✗ Failed to fetch {ticker}: {e}")
        
        if all_series:
            return pd.concat(all_series, axis=1)
        return pd.DataFrame()
    
    def fetch_sector_etfs(self, top_n: int = 3) -> pd.DataFrame:
        """
        Fetch sector ETFs.
        For stock-specific relevance, you can manually select relevant sectors.
        """
        print("\nFetching sector ETFs...")
        all_series = []
        
        for ticker, name in list(self.SECTOR_ETFS.items())[:top_n]:
            try:
                data = yf.Ticker(ticker).history(period=self.period)
                if not data.empty:
                    data.index = pd.to_datetime(data.index)
                    close_series = data['Close'].rename(f'{ticker}_Close')
                    returns_series = data['Close'].pct_change().rename(f'{ticker}_Returns')
                    all_series.extend([close_series, returns_series])
                    print(f"  ✓ {name} ({ticker})")
            except Exception as e:
                print(f"  ✗ Failed to fetch {ticker}: {e}")
        
        if all_series:
            return pd.concat(all_series, axis=1)
        return pd.DataFrame()
    
    def fetch_macro_indicators(self) -> pd.DataFrame:
        """Fetch macroeconomic indicators."""
        print("\nFetching macro indicators...")
        all_series = []
        
        for ticker, name in self.MACRO_INDICATORS.items():
            try:
                data = yf.Ticker(ticker).history(period=self.period)
                if not data.empty:
                    data.index = pd.to_datetime(data.index)
                    clean_ticker = ticker.replace("^", "").replace("=F", "").replace("-", "_").replace(".", "_")
                    close_series = data['Close'].rename(f'{clean_ticker}_Close')
                    all_series.append(close_series)
                    print(f"  ✓ {name} ({ticker})")
            except Exception as e:
                print(f"  ✗ Failed to fetch {ticker}: {e}")
        
        if all_series:
            return pd.concat(all_series, axis=1)
        return pd.DataFrame()
    
    def merge_features(self, main_df: pd.DataFrame, *feature_dfs: pd.DataFrame) -> pd.DataFrame:
        """Merge all features with the main stock dataframe."""
        print("\nMerging all features...")
        
        # Start with main dataframe
        merged = main_df.copy()
        
        # Merge each feature dataframe
        for feature_df in feature_dfs:
            if not feature_df.empty:
                merged = merged.join(feature_df, how='left')
        
        # Forward fill missing values (for non-trading days)
        merged = merged.fillna(method='ffill').fillna(method='bfill')
        
        print(f"✓ Final dataset shape: {merged.shape}")
        print(f"  Columns: {list(merged.columns)}")
        
        return merged
    
    def fetch_all(self, include_sectors: bool = True, include_macro: bool = True) -> pd.DataFrame:
        """Fetch all external features and merge with main stock data."""
        # Fetch main stock data
        main_df = self.fetch_stock_data()
        
        # Fetch external features
        features_to_merge = []
        
        # Market indices (always include)
        market_df = self.fetch_market_indices()
        features_to_merge.append(market_df)
        
        # Sector ETFs (optional)
        if include_sectors:
            sector_df = self.fetch_sector_etfs(top_n=3)
            features_to_merge.append(sector_df)
        
        # Macro indicators (optional)
        if include_macro:
            macro_df = self.fetch_macro_indicators()
            features_to_merge.append(macro_df)
        
        # Merge all
        enriched_df = self.merge_features(main_df, *features_to_merge)
        
        return enriched_df
    
    def save(self, df: pd.DataFrame, output_path: Path) -> None:
        """Save enriched dataframe to CSV."""
        output_path.parent.mkdir(parents=True, exist_ok=True)
        df.to_csv(output_path)
        print(f"\n✅ Saved enriched data to: {output_path}")


def main():
    parser = argparse.ArgumentParser(description='Fetch external features for stock prediction')
    parser.add_argument('--symbol', type=str, default='AAPL', help='Stock symbol')
    parser.add_argument('--period', type=str, default='10y', help='Data period (1y, 5y, 10y, max)')
    parser.add_argument('--output', type=str, default=None, help='Output CSV path')
    parser.add_argument('--no-sectors', action='store_true', help='Skip sector ETFs')
    parser.add_argument('--no-macro', action='store_true', help='Skip macro indicators')
    args = parser.parse_args()
    
    # Default output path
    if args.output is None:
        output_path = Path(__file__).parent / 'data' / f'{args.symbol}_enriched.csv'
    else:
        output_path = Path(args.output)
    
    # Fetch features
    fetcher = ExternalFeatureFetcher(symbol=args.symbol, period=args.period)
    
    enriched_df = fetcher.fetch_all(
        include_sectors=not args.no_sectors,
        include_macro=not args.no_macro,
    )
    
    # Save
    fetcher.save(enriched_df, output_path)
    
    # Summary
    print("\n" + "="*60)
    print("FEATURE SUMMARY")
    print("="*60)
    print(f"Symbol: {args.symbol}")
    print(f"Period: {args.period}")
    print(f"Total rows: {len(enriched_df)}")
    print(f"Total features: {len(enriched_df.columns)}")
    print(f"\nFeature categories:")
    print(f"  - Price/Volume: 6 (Open, High, Low, Close, Volume, Dividends)")
    print(f"  - Market Indices: ~8 (4 indices × 2 features)")
    if not args.no_sectors:
        print(f"  - Sector ETFs: ~6 (3 sectors × 2 features)")
    if not args.no_macro:
        print(f"  - Macro Indicators: ~4")
    
    print(f"\n💡 Next steps:")
    print(f"  1. Update config.yaml to use: data/csv_path: '{output_path.name}'")
    print(f"  2. Train with enriched features: python -m StockGenie.train")
    print(f"  3. Expected improvement: +2-4% directional accuracy")


if __name__ == '__main__':
    main()
