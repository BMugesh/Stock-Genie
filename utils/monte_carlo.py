"""Monte Carlo simulation for uncertainty quantification in StockGenie."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Tuple

import numpy as np
import torch


@dataclass
class MonteCarloResult:
    """Container for Monte Carlo simulation results."""

    trajectories: np.ndarray  # shape: (n_simulations, n_steps)
    mean: np.ndarray  # shape: (n_steps,)
    median: np.ndarray  # shape: (n_steps,)
    lower_95: np.ndarray  # 2.5th percentile
    upper_95: np.ndarray  # 97.5th percentile
    lower_68: np.ndarray  # 16th percentile
    upper_68: np.ndarray  # 84th percentile


def run_monte_carlo_price_simulation(
    current_price: float,
    predicted_return: float,
    predicted_volatility: float,
    n_steps: int = 30,
    n_simulations: int = 300,
    dt: float = 1.0,
) -> MonteCarloResult:
    """Run Monte Carlo simulation of future price paths using Geometric Brownian Motion.

    Args:
        current_price: Starting price.
        predicted_return: Expected daily return (drift).
        predicted_volatility: Expected daily volatility (std dev of returns).
        n_steps: Number of forward steps (days).
        n_simulations: Number of trajectories to simulate.
        dt: Time step (in days).

    Returns:
        MonteCarloResult containing trajectory statistics.
    """

    rng = np.random.default_rng(42)

    # Simulate using Geometric Brownian Motion:
    # dS = mu * S * dt + sigma * S * dW
    # S(t+dt) = S(t) * exp((mu - 0.5*sigma^2)*dt + sigma*sqrt(dt)*Z)

    trajectories = np.zeros((n_simulations, n_steps + 1))
    trajectories[:, 0] = current_price

    for t in range(n_steps):
        Z = rng.standard_normal(n_simulations)
        drift = (predicted_return - 0.5 * predicted_volatility**2) * dt
        diffusion = predicted_volatility * np.sqrt(dt) * Z
        trajectories[:, t + 1] = trajectories[:, t] * np.exp(drift + diffusion)

    # Compute statistics across simulations at each time step
    mean = trajectories.mean(axis=0)
    median = np.median(trajectories, axis=0)
    lower_95 = np.percentile(trajectories, 2.5, axis=0)
    upper_95 = np.percentile(trajectories, 97.5, axis=0)
    lower_68 = np.percentile(trajectories, 16, axis=0)
    upper_68 = np.percentile(trajectories, 84, axis=0)

    return MonteCarloResult(
        trajectories=trajectories,
        mean=mean,
        median=median,
        lower_95=lower_95,
        upper_95=upper_95,
        lower_68=lower_68,
        upper_68=upper_68,
    )


def model_uncertainty_via_dropout(
    model: torch.nn.Module,
    x: torch.Tensor,
    n_samples: int = 100,
) -> Tuple[torch.Tensor, torch.Tensor]:
    """Estimate model uncertainty using Monte Carlo Dropout.

    Args:
        model: PyTorch model with dropout layers.
        x: Input tensor.
        n_samples: Number of stochastic forward passes.

    Returns:
        (mean, std) of predictions across samples.
    """

    model.train()  # Enable dropout

    samples = []
    with torch.no_grad():
        for _ in range(n_samples):
            out = model(x)
            if isinstance(out, dict):
                out = out.get("price", out.get("mean", torch.zeros(x.size(0))))
            samples.append(out)

    samples_tensor = torch.stack(samples, dim=0)
    mean = samples_tensor.mean(dim=0)
    std = samples_tensor.std(dim=0)

    return mean, std
