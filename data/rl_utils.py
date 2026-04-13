"""Utilities for preparing data for RL training.

This module handles:
1. Pre-calculating Transformer forecasts for the entire dataset.
2. Aligning market features with Transformer outputs.
3. Normalising states for the RL agent.
"""

import numpy as np
import pandas as pd
import torch
from pathlib import Path
from tqdm import tqdm

from models.factory import load_model_from_checkpoint
from data.transformer_dataset import FeatureScaler

def precalculate_transformer_forecasts(symbol, df, device='cpu'):
    """Generate price/trend forecasts for every timestep in the dataframe.
    
    This allows the RL environment to 'look ahead' using the model without
    running the expensive Transformer forward pass during training.
    """
    ckpt_dir = Path("models/checkpoints") / symbol.upper()
    ckpt_path = ckpt_dir / "best_model.pt"
    
    if not ckpt_path.exists():
        print(f"Warning: No Transformer checkpoint found for {symbol}. Returning zeros.")
        return np.zeros((len(df), 2), dtype=np.float32)

    # 1. Load Model and Scaler
    model = load_model_from_checkpoint(ckpt_path, device=device)
    scaler_path = ckpt_dir / "feature_scaler.pkl"
    if not scaler_path.exists():
        # Fallback to a new scaler if not found (less accurate)
        scaler = FeatureScaler()
        print("Warning: FeatureScaler not found. Using unfitted scaler.")
    else:
        scaler = FeatureScaler.load(scaler_path)

    # 2. Prepare Features
    # Identify numeric columns used during training
    feature_cols = [c for c in df.columns if np.issubdtype(df[c].dtype, np.number)]
    values = df[feature_cols].values.astype(np.float32)
    
    # 3. Sliding Window Inference
    # The Transformer needs a window of size 'seq_len'
    try:
        with open(ckpt_path, 'rb') as f:
            checkpoint = torch.load(f, map_location='cpu')
            window_size = checkpoint['transformer_config']['seq_len']
    except:
        window_size = 30 # Default

    forecasts = np.zeros((len(df), 2), dtype=np.float32)
    
    print(f"Generating Transformer forecasts for {symbol}...")
    model.eval()
    with torch.no_grad():
        for i in tqdm(range(window_size, len(df))):
            # Extract window
            window = values[i - window_size : i] # (W, F)
            
            # Normalise
            window_scaled = scaler.transform(window[np.newaxis, :, :]) # (1, W, F)
            x_tensor = torch.from_numpy(window_scaled).to(device)
            
            # Predict
            outputs = model(x_numeric=x_tensor)
            
            # Store [predicted_price_change_ratio, trend_probability]
            # Price change ratio relative to current close
            current_close = values[i-1, feature_cols.index('Close')]
            pred_price = outputs['price'].item()
            price_ratio = (pred_price - current_close) / current_close
            
            trend_prob = torch.sigmoid(outputs['trend_logit']).item()
            
            forecasts[i] = [price_ratio, trend_prob]
            
    return forecasts

def prepare_rl_dataset(symbol, df, transformer_preds=None):
    """Aligns indicators with forecasts and returns clean numpy/dataframe."""
    # Ensure technical indicators are added
    from data.indicators import add_technical_indicators
    df = add_technical_indicators(df)
    
    # Drop rows with NaN from indicator calculations
    df = df.dropna()
    
    # Slice transformer_preds to match df index if needed
    if transformer_preds is not None:
        # If df was dropped, we need to match the indices
        # This assumes transformer_preds was built on the FULL raw DF
        idx = df.index
        transformer_preds = transformer_preds[idx]
        
    return df, transformer_preds
