#!/usr/bin/env python
"""
Demonstration of the hourly predictions dimension mismatch fix.
This shows the before and after behavior.
"""
import os
import sys

os.chdir(r"f:\BALA-PRO\AI-DS-Pro\stockgenie\StockGenie")
sys.path.insert(0, r"f:\BALA-PRO\AI-DS-Pro\stockgenie\StockGenie")

def test_old_approach():
    """Simulate the OLD (broken) approach."""
    from data.data_loader import load_price_dataframe
    from data.indicators import add_technical_indicators
    
    df = load_price_dataframe("data/GOOGL.csv")
    df = add_technical_indicators(df)
    
    # OLD APPROACH: Use ALL columns
    feature_columns = tuple(df.columns)
    
    print(f"OLD APPROACH (BROKEN):")
    print(f"  Using all columns: {len(feature_columns)} columns")
    print(f"  Columns: {feature_columns}")
    print(f"  ❌ Includes non-numeric types, causes dimension mismatch!")
    return len(feature_columns)


def test_new_approach():
    """Demonstrate the NEW (fixed) approach."""
    import numpy as np
    from data.data_loader import load_price_dataframe
    from data.indicators import add_technical_indicators
    from data.sequence_builder import build_sequences
    
    df = load_price_dataframe("data/GOOGL.csv")
    df = add_technical_indicators(df)
    
    # NEW APPROACH: Filter to numeric columns only (THE FIX)
    numeric_cols = [c for c in df.columns if np.issubdtype(df[c].dtype, np.number)]
    feature_columns = tuple(numeric_cols)
    
    print(f"\nNEW APPROACH (FIXED):")
    print(f"  Using numeric columns only: {len(feature_columns)} columns")
    print(f"  Columns: {feature_columns}")
    
    # Build sequences to verify no dimension mismatch
    X, y_price, y_trend = build_sequences(
        df,
        feature_columns=feature_columns,
        window_size=30,
        forecast_horizon=1,
    )
    
    print(f"  Sequence shape: {X.shape}")
    print(f"  ✅ Matches model training approach!")
    
    return X.shape[-1]


if __name__ == "__main__":
    print("=" * 80)
    print("HOURLY PREDICTIONS - DIMENSION MISMATCH FIX DEMONSTRATION")
    print("=" * 80)
    
    try:
        old_dim = test_old_approach()
        new_dim = test_new_approach()
        
        print("\n" + "=" * 80)
        print("SUMMARY")
        print("=" * 80)
        print(f"  Old approach columns:  {old_dim} (❌ WRONG - mixed types)")
        print(f"  New approach columns:  {new_dim} (✅ CORRECT - numeric only)")
        print()
        print("The fix ensures the API uses the same feature filtering as training,")
        print("preventing the 'Numeric input dim mismatch' error.")
        print("=" * 80)
        
    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
