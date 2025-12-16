"""Probabilistic prediction head for StockGenie.

Outputs probability distributions over price movements and uncertainty estimates.
"""

from __future__ import annotations

from dataclasses import dataclass

import torch
from torch import nn


@dataclass
class ProbabilisticConfig:
    input_dim: int
    hidden_dim: int = 128


class ProbabilisticHead(nn.Module):
    """Probabilistic prediction head that outputs:

    - P(upside): Probability of price going up
    - P(downside): Probability of price going down (= 1 - P(upside))
    - Expected volatility: Predicted standard deviation of returns
    - Confidence score: Model's confidence in the prediction (epistemic uncertainty)
    """

    def __init__(self, cfg: ProbabilisticConfig) -> None:
        super().__init__()

        self.shared = nn.Sequential(
            nn.Linear(cfg.input_dim, cfg.hidden_dim),
            nn.ReLU(),
            nn.Dropout(0.1),
        )

        # Direction: P(upside)
        self.direction_head = nn.Sequential(
            nn.Linear(cfg.hidden_dim, 1),
            nn.Sigmoid(),
        )

        # Volatility: expected std dev
        self.volatility_head = nn.Sequential(
            nn.Linear(cfg.hidden_dim, 1),
            nn.Softplus(),
        )

        # Confidence: how certain is the model? (0 = low, 1 = high)
        self.confidence_head = nn.Sequential(
            nn.Linear(cfg.hidden_dim, 1),
            nn.Sigmoid(),
        )

    def forward(self, x: torch.Tensor) -> dict:  # type: ignore[override]
        """Forward pass.

        Args:
            x: Tensor of shape (batch, input_dim).

        Returns:
            dict with keys:
            - "p_upside": Tensor[batch], probability of upside
            - "p_downside": Tensor[batch], probability of downside
            - "expected_volatility": Tensor[batch], predicted volatility (%)
            - "confidence": Tensor[batch], model confidence in [0, 1]
        """

        h = self.shared(x)

        p_upside = self.direction_head(h).squeeze(-1)
        p_downside = 1.0 - p_upside

        volatility = self.volatility_head(h).squeeze(-1)
        confidence = self.confidence_head(h).squeeze(-1)

        return {
            "p_upside": p_upside,
            "p_downside": p_downside,
            "expected_volatility": volatility,
            "confidence": confidence,
        }


class MonteCarloDropout(nn.Module):
    """Wrapper to enable Monte Carlo Dropout for uncertainty estimation.

    Run multiple forward passes with dropout enabled to get a distribution of predictions.
    """

    def __init__(self, base_model: nn.Module) -> None:
        super().__init__()
        self.base_model = base_model

    def forward(self, x: torch.Tensor, n_samples: int = 100) -> dict:  # type: ignore[override]
        """Run Monte Carlo sampling.

        Args:
            x: Input tensor.
            n_samples: Number of stochastic forward passes.

        Returns:
            dict with keys:
            - "mean": Mean prediction
            - "std": Standard deviation (epistemic uncertainty)
            - "samples": All sampled predictions
        """

        self.base_model.train()  # Enable dropout

        samples = []
        for _ in range(n_samples):
            out = self.base_model(x)
            samples.append(out)

        # Stack samples: (n_samples, batch, ...)
        samples_tensor = torch.stack(samples, dim=0)

        mean = samples_tensor.mean(dim=0)
        std = samples_tensor.std(dim=0)

        return {
            "mean": mean,
            "std": std,
            "samples": samples_tensor,
        }
