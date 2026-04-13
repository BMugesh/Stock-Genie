"""Reinforcement Learning Agent for Stock Trading.

Uses Stable-Baselines3's PPO with MultiInputPolicy to handle the
dictionary-based observation space of StockTradingEnv.
"""

from stable_baselines3 import PPO
from stable_baselines3.common.vec_env import DummyVecEnv, VecNormalize
from stable_baselines3.common.callbacks import CheckpointCallback, EvalCallback
from pathlib import Path
import os

class PPOTrader:
    """Wrapper for the Stable-Baselines3 PPO agent."""
    
    def __init__(self, env, model_path=None, tensorboard_log="./logs/ppo_trading/"):
        self.env = env
        self.model_path = model_path
        
        # Hyperparameters chosen for financial time-series stability:
        # - Lower learning rate to avoid moving too fast on noise
        # - High n_steps for better gradient estimation
        # - Clip range of 0.2 is standard for PPO
        self.params = {
            "policy": "MultiInputPolicy",
            "learning_rate": 3e-4,
            "n_steps": 2048,
            "batch_size": 128,
            "n_epochs": 10,
            "gamma": 0.99,
            "gae_lambda": 0.95,
            "clip_range": 0.2,
            "ent_coef": 0.01, # Encourage some exploration
            "verbose": 1,
            "tensorboard_log": tensorboard_log
        }
        
        if model_path and os.path.exists(model_path):
            print(f"Loading existing PPO model from {model_path}...")
            self.model = PPO.load(model_path, env=self.env)
        else:
            print("Initialising new PPO model with MultiInputPolicy...")
            self.model = PPO(env=self.env, **self.params)

    def train(self, total_timesteps=100000, callback=None):
        """Train the agent in the environment."""
        self.model.learn(total_timesteps=total_timesteps, callback=callback)
        return self.model

    def save(self, path):
        """Save the model checkpoint."""
        self.model.save(path)
        print(f"Model saved to {path}")

    def predict(self, observation, deterministic=True):
        """Get the next action for a given observation."""
        action, _states = self.model.predict(observation, deterministic=deterministic)
        return action

def get_trained_agent(env, symbol):
    """Helper to load a trained agent for a specific stock."""
    model_dir = Path("models/rl_checkpoints") / symbol.upper()
    model_path = model_dir / "best_ppo_model.zip"
    
    if model_path.exists():
        return PPOTrader(env, model_path=str(model_path))
    else:
        return None
