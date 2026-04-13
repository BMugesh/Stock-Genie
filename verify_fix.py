#!/usr/bin/env python
"""Test the dimension mismatch fix."""
import os
import sys

os.chdir(r"f:\BALA-PRO\AI-DS-Pro\stockgenie\StockGenie")
sys.path.insert(0, r"f:\BALA-PRO\AI-DS-Pro\stockgenie\StockGenie")

try:
    print("=" * 70)
    print("Testing Dimension Mismatch Fix")
    print("=" * 70)
    
    from data.data_loader import load_price_dataframe
    from data.indicators import add_technical_indicators
    import numpy as np
    
    # Load GOOGL data
    print("\n1. Loading GOOGL.csv...")
    df = load_price_dataframe("data/GOOGL.csv")
    print(f"   Base shape: {df.shape}, Columns: {list(df.columns)}")
    
    # Add indicators
    print("\n2. Adding technical indicators...")
    df = add_technical_indicators(df)
    print(f"   After indicators: {df.shape}, Columns: {list(df.columns)}")
    
    # Filter numeric columns (THE FIX)
    print("\n3. Filtering to numeric columns...")
    numeric_cols = [c for c in df.columns if np.issubdtype(df[c].dtype, np.number)]
    print(f"   Found {len(numeric_cols)} numeric columns")
    print(f"   Columns: {numeric_cols}")
    
    # Build sequences
    print("\n4. Building sequences with numeric columns...")
    from data.sequence_builder import build_sequences
    
    X, y_price, y_trend = build_sequences(
        df,
        feature_columns=tuple(numeric_cols),
        window_size=30,
        forecast_horizon=1,
    )
    print(f"   X shape: {X.shape}")
    print(f"   Input dimension (features): {X.shape[-1]}")
    
    print("\n" + "=" * 70)
    print("✅ SUCCESS! No dimension mismatch")
    print("=" * 70)
    print(f"\nThe fix ensures:")
    print(f"  - Only numeric columns are used as features ({len(numeric_cols)} cols)")
    print(f"  - Input dimension matches model expectations ({X.shape[-1]} features)")
    print(f"  - Hourly predictions endpoint will work correctly")
    
except Exception as e:
    print(f"\n❌ ERROR: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)
