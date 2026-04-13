"""A realistic stock trading environment for Reinforcement Learning.

This environment implements a standard Gymnasium interface for stock trading,
incorporating:
- Balanced Portfolio Tracking (Cash + Stock Value)
- Transaction Costs (0.1% per trade)
- Slippage (simulated as 0.05% of price)
- Transformer Prediction State (Explicitly using our model's forecasts)
- Reward Shaping (Profit/Loss + Daily Reward)
"""

import gymnasium as gym
from gymnasium import spaces
import numpy as np
import pandas as pd

class StockTradingEnv(gym.Env):
    """Custom Trading Environment that follows gymnasium interface."""
    metadata = {'render.modes': ['human']}

    def __init__(self, df, transformer_preds=None, initial_balance=10000, 
                 commission=0.001, slippage=0.0005, window_size=30):
        super(StockTradingEnv, self).__init__()

        self.df = df.reset_index(drop=True)
        self.transformer_preds = transformer_preds  # Optional: Pre-calculated model forecasts
        self.initial_balance = initial_balance
        self.commission = commission
        self.slippage = slippage
        self.window_size = window_size

        # Actions: 0 = HOLD, 1 = BUY, 2 = SELL
        self.action_space = spaces.Discrete(3)

        # Observation Space:
        # 1. Market Data (OHLCV + Indicators) - window_size x num_features
        # 2. Portfolio State (Balance, Shares, Cost Basis, Current Value)
        # 3. Transformer Preds (Price, Trend)
        
        num_features = len([c for c in df.columns if c not in ['Date', 'Symbol']])
        self.observation_space = spaces.Dict({
            "market": spaces.Box(low=-np.inf, high=np.inf, shape=(window_size, num_features), dtype=np.float32),
            "portfolio": spaces.Box(low=0, high=np.inf, shape=(4,), dtype=np.float32), # [balance, shares, cost_basis, total_value]
            "forecast": spaces.Box(low=-np.inf, high=np.inf, shape=(2,), dtype=np.float32) # [pred_price, pred_trend]
        })

        self.reset()

    def reset(self, seed=None, options=None):
        super().reset(seed=seed)
        self.balance = self.initial_balance
        self.shares_held = 0
        self.cost_basis = 0
        self.total_value = self.initial_balance
        self.current_step = self.window_size
        
        # Track history for reporting
        self.history = []

        return self._get_observation(), {}

    def _get_observation(self):
        # 1. Market Data Slice
        market_slice = self.df.iloc[self.current_step - self.window_size : self.current_step]
        # Remove non-numeric columns if any
        numeric_market = market_slice.select_dtypes(include=[np.number]).values
        
        # 2. Portfolio State
        portfolio_state = np.array([
            self.balance, 
            self.shares_held, 
            self.cost_basis, 
            self.total_value
        ], dtype=np.float32)

        # 3. Transformer Forecast (fallback to 0 if not provided)
        if self.transformer_preds is not None and self.current_step < len(self.transformer_preds):
            forecast = self.transformer_preds[self.current_step]
        else:
            forecast = np.array([0.0, 0.0], dtype=np.float32)

        return {
            "market": numeric_market.astype(np.float32),
            "portfolio": portfolio_state,
            "forecast": forecast.astype(np.float32)
        }

    def step(self, action):
        # Get current price
        current_price = self.df.iloc[self.current_step]['Close']
        
        # Calculate value before action
        prev_total_value = self.total_value
        
        # Execute Action
        # 1 = BUY
        if action == 1: 
            # Simplified: Buy as much as we can with current balance
            if self.balance > 0:
                buy_price = current_price * (1 + self.slippage)
                total_cost = self.balance
                shares_to_buy = (total_cost * (1 - self.commission)) / buy_price
                
                # Update weighted average cost basis
                total_shares = self.shares_held + shares_to_buy
                self.cost_basis = ((self.cost_basis * self.shares_held) + (buy_price * shares_to_buy)) / total_shares
                
                self.shares_held = total_shares
                self.balance = 0
        
        # 2 = SELL
        elif action == 2:
            # Simplified: Sell everything we have
            if self.shares_held > 0:
                sell_price = current_price * (1 - self.slippage)
                total_sale = self.shares_held * sell_price * (1 - self.commission)
                
                self.balance += total_sale
                self.shares_held = 0
                self.cost_basis = 0
        
        # Increment Step
        self.current_step += 1
        
        # Update current total value
        current_price_next = self.df.iloc[self.current_step]['Close'] if self.current_step < len(self.df) else current_price
        self.total_value = self.balance + (self.shares_held * current_price_next)
        
        # Reward Shaping:
        # Primary reward is the change in portfolio value (log-returns style)
        reward = (self.total_value - prev_total_value) / prev_total_value
        
        # Bonus reward for being in profit relative to cost basis
        if self.shares_held > 0:
            unrealized_profit = (current_price_next - self.cost_basis) / self.cost_basis
            reward += 0.01 * unrealized_profit

        # Terminal conditions
        done = self.current_step >= len(self.df) - 1
        truncated = self.total_value < (self.initial_balance * 0.1) # Terminate if lost 90%
        
        obs = self._get_observation()
        
        return obs, reward, done, truncated, {"total_value": self.total_value}

    def render(self, mode='human'):
        print(f'Step: {self.current_step}')
        print(f'Balance: {self.balance:.2f}')
        print(f'Shares Held: {self.shares_held:.2f}')
        print(f'Total Value: {self.total_value:.2f}')
        print(f'Profit: {self.total_value - self.initial_balance:.2f}')
