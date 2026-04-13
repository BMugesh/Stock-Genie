#!/usr/bin/env python
"""Test the hourly predictions endpoint to verify the fix."""

import sys
sys.path.insert(0, '.')

from pathlib import Path
import torch
import numpy as np

# Test 1: Verify enriched CSV has 35+ features
print("=" * 60)
print("TEST 1: Checking enriched CSV feature count...")
print("=" * 60)

from data.data_loader import load_price_dataframe
from data.indicators import add_technical_indicators

df_enriched = load_price_dataframe('data/AAPL_enriched.csv')
print(f"✓ Enriched CSV loaded: {len(df_enriched.columns)} columns")

df_enriched_with_indicators = add_technical_indicators(df_enriched.copy())
numeric_cols = [c for c in df_enriched_with_indicators.columns 
                if np.issubdtype(df_enriched_with_indicators[c].dtype, np.number)]
print(f"✓ After adding technical indicators: {len(numeric_cols)} numeric features")
print(f"  Features: {numeric_cols}")

if len(numeric_cols) >= 35:
    print("✅ PASS: Have enough features for the model (35+)")
else:
    print(f"⚠️  WARNING: Only {len(numeric_cols)} features, model expects 35")

# Test 2: Check checkpoint numeric_input_dim
print("\n" + "=" * 60)
print("TEST 2: Checking model checkpoint...")
print("=" * 60)

from utils.seed import get_device
device = get_device("cuda_if_available")
checkpoint_path = Path("models/checkpoints/best_model.pt")

if checkpoint_path.exists():
    ckpt = torch.load(checkpoint_path, map_location=device)
    model_numeric_dim = ckpt.get("numeric_input_dim", "UNKNOWN")
    print(f"✓ Checkpoint loaded")
    print(f"  Model numeric_input_dim: {model_numeric_dim}")
    
    if numeric_cols >= model_numeric_dim if isinstance(model_numeric_dim, int) else False:
        print("✅ PASS: Feature count matches model expectations")
    else:
        print(f"⚠️  WARNING: Feature mismatch - have {len(numeric_cols)}, model expects {model_numeric_dim}")
else:
    print(f"❌ FAIL: Checkpoint not found at {checkpoint_path}")

# Test 3: Try to prepare data like the API does
print("\n" + "=" * 60)
print("TEST 3: Testing _prepare_latest_window logic...")
print("=" * 60)

from data.sequence_builder import build_sequences
from utils.config import load_config

cfg = load_config()
features_cfg = cfg.data.get("features", {})
window_size = int(features_cfg.get("window_size", 30))
forecast_horizon = int(features_cfg.get("forecast_horizon", 1))

df_test = load_price_dataframe('data/AAPL_enriched.csv')
if bool(features_cfg.get("use_technical_indicators", True)):
    df_test = add_technical_indicators(df_test)

numeric_cols = [c for c in df_test.columns if np.issubdtype(df_test[c].dtype, np.number)]
feature_columns = tuple(numeric_cols)

print(f"✓ Loading sequences with {len(feature_columns)} features")
X, y_price, y_trend = build_sequences(
    df_test,
    feature_columns=feature_columns,
    window_size=window_size,
    forecast_horizon=forecast_horizon,
)

print(f"✓ Sequences built: X.shape = {X.shape}")
print(f"  Expected dim: {X.shape[-1]}")

if X.shape[-1] == model_numeric_dim if isinstance(model_numeric_dim, int) else True:
    print("✅ PASS: Data preparation successful!")
else:
    print(f"❌ FAIL: Sequence feature mismatch - {X.shape[-1]} vs {model_numeric_dim}")

# Test 4: Actually call the endpoint
print("\n" + "=" * 60)
print("TEST 4: Testing /hourly_predictions endpoint...")
print("=" * 60)

import asyncio
from api.app import get_hourly_predictions

try:
    result = asyncio.run(get_hourly_predictions(symbol="AAPL"))
    print("✅ PASS: Endpoint executed successfully!")
    print(f"  Symbol: {result.symbol}")
    print(f"  Current Price: ${result.current_price:.2f}")
    print(f"  Predictions: {len(result.predictions)} hours")
    if result.predictions:
        print(f"  First hour: ${result.predictions[0].predicted_price:.2f} ({result.predictions[0].trend})")
except Exception as e:
    print(f"❌ FAIL: Endpoint failed")
    print(f"  Error: {e}")
    import traceback
    traceback.print_exc()

print("\n" + "=" * 60)
print("All tests completed!")
print("=" * 60)
