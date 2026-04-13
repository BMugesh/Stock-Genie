"""Evaluation and Backtesting for the RL Trading Agent.

Usage:
    python test_rl.py --symbol AAPL
"""

import argparse
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
from pathlib import Path

from data.data_loader import load_price_dataframe
from data.rl_utils import precalculate_transformer_forecasts, prepare_rl_dataset
from models.trading_env import StockTradingEnv
from models.rl_agent import get_trained_agent
from utils.config import ROOT_DIR

def evaluate(symbol, device='cpu'):
    """Backtest the agent on the latest data or test split."""
    print(f"--- Evaluating RL Agent for {symbol} ---")
    
    # 1. Load Data
    data_path = ROOT_DIR / "data" / f"{symbol}.csv"
    enriched = ROOT_DIR / "data" / f"{symbol}_enriched.csv"
    actual = enriched if enriched.is_file() else data_path
    df = load_price_dataframe(str(actual))
    
    # 2. Get Transformer Forecasts
    forecasts = precalculate_transformer_forecasts(symbol, df, device=device)
    df, forecasts = prepare_rl_dataset(symbol, df, forecasts)
    
    # 3. Use the last 10% for test (unseen data)
    test_idx = int(len(df) * 0.90)
    test_df = df.iloc[test_idx:]
    test_forecasts = forecasts[test_idx:]
    
    # 4. Initialise Environment and Agent
    env = StockTradingEnv(test_df, transformer_preds=test_forecasts)
    agent_wrapper = get_trained_agent(env, symbol)
    
    if agent_wrapper is None:
        print(f"Error: No trained model found for {symbol}. Run train_rl.py first.")
        return

    # 5. Run Evaluation Loop
    obs, _ = env.reset()
    done = truncated = False
    
    portfolio_values = []
    actions = []
    prices = []
    
    while not (done or truncated):
        action = agent_wrapper.predict(obs, deterministic=True)
        obs, reward, done, truncated, info = env.step(action)
        
        portfolio_values.append(info['total_value'])
        actions.append(action)
        prices.append(test_df.iloc[env.current_step-1]['Close'])
    
    # 6. Calculate Metrics
    returns = np.diff(portfolio_values) / portfolio_values[:-1]
    total_return = (portfolio_values[-1] - portfolio_values[0]) / portfolio_values[0]
    
    risk_free_rate = 0.02 / 252 # Daily proxy for 2% annual risk-free
    excess_returns = returns - risk_free_rate
    sharpe_ratio = np.sqrt(252) * np.mean(excess_returns) / np.std(excess_returns) if np.std(excess_returns) > 0 else 0
    
    # Max Drawdown
    peak = np.maximum.accumulate(portfolio_values)
    drawdown = (portfolio_values - peak) / peak
    max_drawdown = np.min(drawdown)
    
    print("\n--- PERFORMANCE SUMMARY ---")
    print(f"Total Return: {total_return:.2%}")
    print(f"Sharpe Ratio: {sharpe_ratio:.2f}")
    print(f"Max Drawdown: {max_drawdown:.2%}")
    print(f"Initial Value: ${portfolio_values[0]:,.2f}")
    print(f"Final Value: ${portfolio_values[-1]:,.2f}")
    
    # 7. Plotting
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(12, 10), sharex=True)
    
    # Price and Actions
    ax1.plot(prices, label='Stock Price', color='blue', alpha=0.6)
    
    # Plot buy/sell signals
    buy_signals = [i for i, a in enumerate(actions) if a == 1]
    sell_signals = [i for i, a in enumerate(actions) if a == 2]
    
    ax1.scatter(buy_signals, [prices[i] for i in buy_signals], marker='^', color='green', label='BUY', alpha=1)
    ax1.scatter(sell_signals, [prices[i] for i in sell_signals], marker='v', color='red', label='SELL', alpha=1)
    
    ax1.set_ylabel('Price ($)')
    ax1.set_title(f'RL Trading Actions for {symbol}')
    ax1.legend()
    
    # Equity Curve
    ax2.plot(portfolio_values, label='Equity Curve', color='purple')
    ax2.set_ylabel('Portfolio Value ($)')
    ax2.set_title('Equity Growth')
    ax2.legend()
    
    # Save the plot
    results_dir = Path("results/rl_plots")
    results_dir.mkdir(parents=True, exist_ok=True)
    plt.savefig(results_dir / f"{symbol}_backtest.png")
    print(f"Backtest plot saved to {results_dir / f'{symbol}_backtest.png'}")
    plt.close()

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Evaluate RL Trading Agent")
    parser.add_argument("--symbol", type=str, default="AAPL", help="Stock ticker symbol")
    parser.add_argument("--device", type=str, default="cpu", help="Device (cpu/cuda)")
    
    args = parser.parse_args()
    evaluate(args.symbol, device=args.device)
