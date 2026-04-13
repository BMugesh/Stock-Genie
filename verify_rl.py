"""Verification script for the RL Trading System integration.
Checks if all components can talk to each other correctly.
"""

import torch
import numpy as np
import pandas as pd
from pathlib import Path

# Local imports
from models.trading_env import StockTradingEnv
from models.rl_agent import PPOTrader
from data.rl_utils import prepare_rl_dataset

def verify_integration():
    print("--- Verifying RL System Integration ---")
    
    # 1. Mock Data
    dates = pd.date_range('2023-01-01', periods=100)
    df = pd.DataFrame({
        'Close': np.random.uniform(100, 200, 100),
        'Open': np.random.uniform(100, 200, 100),
        'High': np.random.uniform(100, 200, 100),
        'Low': np.random.uniform(100, 200, 100),
        'Volume': np.random.uniform(1e6, 1e7, 100)
    }, index=dates)
    
    # Add some indicators
    from data.indicators import add_technical_indicators
    df = add_technical_indicators(df).dropna()
    
    # 2. Mock Forecasts [price_ratio, trend_prob]
    mock_forecasts = np.random.uniform(-0.05, 0.05, (len(df), 2)).astype(np.float32)
    mock_forecasts[:, 1] = np.clip(mock_forecasts[:, 1] + 0.5, 0, 1) # Trend between 0-1
    
    print(f"Data prepared: {len(df)} steps.")
    
    # 3. Test Environment
    print("Testing StockTradingEnv initialization...")
    env = StockTradingEnv(df, transformer_preds=mock_forecasts, window_size=10)
    obs, info = env.reset()
    
    assert "market" in obs, "Observation missing 'market'"
    assert "portfolio" in obs, "Observation missing 'portfolio'"
    assert "forecast" in obs, "Observation missing 'forecast'"
    print("  ✅ Environment observation space valid.")
    
    # 4. Test RL Agent
    print("Testing PPO Agent (Untrained) initialization...")
    agent = PPOTrader(env)
    
    # 5. Check Prediction
    action = agent.predict(obs)
    print(f"  ✅ Agent predicted action: {action} (0=HOLD, 1=BUY, 2=SELL)")
    
    # 6. Check Step
    obs_next, reward, done, truncated, info = env.step(action)
    assert obs_next['market'].shape == obs['market'].shape, "Observation shape mismatch after step"
    print(f"  ✅ Environment step successful. Reward: {reward:.4f}")
    
    print("\n--- ALL RL COMPONENTS VERIFIED SUCCESSFULLY ---")

if __name__ == "__main__":
    try:
        verify_integration()
    except Exception as e:
        import traceback
        traceback.print_exc()
        print(f"\n❌ Verification failed: {e}")
