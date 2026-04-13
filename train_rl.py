"""Main training pipeline for the RL Trading Agent.

Usage:
    python train_rl.py --symbol AAPL --timesteps 100000
"""

import argparse
import os
import pandas as pd
import numpy as np
import torch
from pathlib import Path
from stable_baselines3.common.callbacks import EvalCallback, CheckpointCallback

from data.data_loader import load_price_dataframe, train_val_test_split
from data.rl_utils import precalculate_transformer_forecasts, prepare_rl_dataset
from models.trading_env import StockTradingEnv
from models.rl_agent import PPOTrader
from utils.config import ROOT_DIR

def train(symbol, timesteps=100000, device='cpu'):
    """Full RL training workflow."""
    print(f"--- Starting RL Training for {symbol} ---")
    
    # 1. Load Data
    data_path = ROOT_DIR / "data" / f"{symbol}.csv"
    enriched = ROOT_DIR / "data" / f"{symbol}_enriched.csv"
    actual = enriched if enriched.is_file() else data_path
    
    if not actual.exists():
        from utils.data_fetcher import fetch_and_save_stock_data
        print(f"Data not found. Fetching 5y data for {symbol}...")
        fetch_and_save_stock_data(symbol, data_path, period="5y")
        actual = data_path

    df = load_price_dataframe(str(actual))
    
    # 2. Pre-calculate Transformer Forecasts
    # Note: Ensure you've trained the transformer before running this!
    forecasts = precalculate_transformer_forecasts(symbol, df, device=device)
    
    # 3. Align & Prepare Data
    df, forecasts = prepare_rl_dataset(symbol, df, forecasts)
    
    # 4. Split for Training/Validation
    # Use time-based split: First 85% for training
    split_idx = int(len(df) * 0.85)
    train_df = df.iloc[:split_idx]
    train_forecasts = forecasts[:split_idx]
    
    val_df = df.iloc[split_idx:]
    val_forecasts = forecasts[split_idx:]
    
    # 5. Initialise Environments
    train_env = StockTradingEnv(train_df, transformer_preds=train_forecasts)
    val_env = StockTradingEnv(val_df, transformer_preds=val_forecasts)
    
    # 6. Set up Callbacks
    # Save best model based on validation portfolio value
    model_dir = Path("models/rl_checkpoints") / symbol.upper()
    model_dir.mkdir(parents=True, exist_ok=True)
    
    eval_callback = EvalCallback(
        val_env, 
        best_model_save_path=str(model_dir),
        log_path="./logs/rl_eval/", 
        eval_freq=5000,
        deterministic=True, 
        render=False
    )
    
    # 7. Initialise & Train Agent
    agent = PPOTrader(train_env, tensorboard_log="./logs/rl_tensorboard/")
    
    print(f"Training agent for {timesteps} steps...")
    agent.train(total_timesteps=timesteps, callback=eval_callback)
    
    # 8. Save Final Model
    final_path = model_dir / "final_ppo_model.zip"
    agent.save(str(final_path))
    print(f"RL Agent training for {symbol} complete.")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Train RL Trading Agent")
    parser.add_argument("--symbol", type=str, default="AAPL", help="Stock ticker symbol")
    parser.add_argument("--timesteps", type=int, default=100000, help="Total training steps")
    parser.add_argument("--device", type=str, default="cpu", help="Device to run on (cpu/cuda)")
    
    args = parser.parse_args()
    
    # Auto-detect CUDA if requested and available
    device = args.device
    if device == 'cuda' and not torch.cuda.is_available():
        print("CUDA requested but not available. Falling back to CPU.")
        device = 'cpu'
        
    train(args.symbol, args.timesteps, device=device)
