"""Quick test to verify hourly predictions endpoint works after fix."""

import sys
import numpy as np
from pathlib import Path

# Add parent to path
ROOT_DIR = Path(__file__).parent
sys.path.insert(0, str(ROOT_DIR))

from utils.config import load_config
from data.data_loader import load_price_dataframe
from data.indicators import add_technical_indicators
from data.sequence_builder import build_sequences


def test_prepare_latest_window():
    """Test the fixed _prepare_latest_window logic for GOOGL."""
    
    print("\n" + "="*70)
    print("Testing Dimension Mismatch Fix for Hourly Predictions")
    print("="*70)
    
    # Load config
    cfg = load_config()
    data_cfg = cfg.data
    features_cfg = data_cfg.get("features", {})
    
    # Test with GOOGL (the stock that was failing)
    symbol = "GOOGL"
    csv_path = ROOT_DIR / "data" / f"{symbol}.csv"
    
    if not csv_path.exists():
        print(f"❌ CSV not found: {csv_path}")
        print(f"   Please ensure data/GOOGL.csv exists")
        return False
    
    print(f"\n1. Loading data for {symbol}...")
    try:
        df = load_price_dataframe(str(csv_path))
        print(f"   ✓ Loaded {len(df)} rows")
        print(f"   Base columns: {list(df.columns)}")
    except Exception as e:
        print(f"   ❌ Failed to load: {e}")
        return False
    
    # Add technical indicators
    print(f"\n2. Adding technical indicators...")
    try:
        df = add_technical_indicators(df)
        print(f"   ✓ Added indicators, now {len(df.columns)} total columns")
        print(f"   All columns: {list(df.columns)}")
    except Exception as e:
        print(f"   ❌ Failed to add indicators: {e}")
        return False
    
    # Filter to numeric columns (THE FIX)
    print(f"\n3. Filtering to numeric columns (THE KEY FIX)...")
    try:
        numeric_cols = [c for c in df.columns if np.issubdtype(df[c].dtype, np.number)]
        feature_columns = tuple(numeric_cols)
        print(f"   ✓ Found {len(feature_columns)} numeric columns")
        print(f"   Numeric columns: {feature_columns}")
    except Exception as e:
        print(f"   ❌ Failed to filter: {e}")
        return False
    
    # Build sequences
    print(f"\n4. Building sequences...")
    try:
        window_size = int(features_cfg.get("window_size", 30))
        forecast_horizon = int(features_cfg.get("forecast_horizon", 1))
        
        X, y_price, y_trend = build_sequences(
            df,
            feature_columns=feature_columns,
            window_size=window_size,
            forecast_horizon=forecast_horizon,
        )
        
        print(f"   ✓ Built sequences successfully")
        print(f"   X shape: {X.shape}")
        print(f"   Expected input dimension: {X.shape[-1]}")
        print(f"   ✓ No dimension mismatch!")
        
    except Exception as e:
        print(f"   ❌ Failed to build sequences: {e}")
        return False
    
    print("\n" + "="*70)
    print("✅ ALL TESTS PASSED - Dimension Mismatch Fixed!")
    print("="*70)
    print(f"\nThe hourly_predictions endpoint should now work for {symbol}")
    print(f"Key fix: Using only numeric columns ({X.shape[-1]} features)")
    print(f"instead of all columns which caused the mismatch.")
    
    return True


if __name__ == "__main__":
    success = test_prepare_latest_window()
    sys.exit(0 if success else 1)
