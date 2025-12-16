"""Regime classification module for StockGenie.

Classifies market states into: UPTREND, DOWNTREND, SIDEWAYS, HIGH_VOLATILITY.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

import torch
from torch import nn


class MarketRegime(Enum):
    """Market regime labels."""

    UPTREND = 0
    DOWNTREND = 1
    SIDEWAYS = 2
    HIGH_VOLATILITY = 3


@dataclass
class RegimeConfig:
    input_dim: int
    hidden_dim: int = 128
    num_classes: int = 4
    dropout: float = 0.2


class RegimeClassifier(nn.Module):
    """Classifies market regime from recent price/volume/indicator features.

    Output: Probability distribution over [UPTREND, DOWNTREND, SIDEWAYS, HIGH_VOLATILITY].
    """

    def __init__(self, cfg: RegimeConfig) -> None:
        super().__init__()

        self.encoder = nn.Sequential(
            nn.Linear(cfg.input_dim, cfg.hidden_dim),
            nn.ReLU(),
            nn.Dropout(cfg.dropout),
            nn.Linear(cfg.hidden_dim, cfg.hidden_dim // 2),
            nn.ReLU(),
            nn.Dropout(cfg.dropout),
        )

        self.classifier = nn.Linear(cfg.hidden_dim // 2, cfg.num_classes)

    def forward(self, x: torch.Tensor) -> torch.Tensor:  # type: ignore[override]
        """Forward pass.

        Args:
            x: Tensor of shape (batch, input_dim) representing aggregated
               recent market features (e.g. mean price change, volatility, volume).

        Returns:
            Logits of shape (batch, num_classes).
        """

        h = self.encoder(x)
        return self.classifier(h)


class VolatilityDetector(nn.Module):
    """Predicts forward volatility (standard deviation of returns) over the next N days."""

    def __init__(self, input_dim: int, hidden_dim: int = 64) -> None:
        super().__init__()

        self.net = nn.Sequential(
            nn.Linear(input_dim, hidden_dim),
            nn.ReLU(),
            nn.Dropout(0.1),
            nn.Linear(hidden_dim, 1),
            nn.Softplus(),  # Ensures positive volatility
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:  # type: ignore[override]
        """Predict volatility.

        Args:
            x: Tensor of shape (batch, input_dim).

        Returns:
            Volatility (positive scalar) of shape (batch,).
        """

        return self.net(x).squeeze(-1)


class MomentumScorer(nn.Module):
    """Scores momentum strength in [0, 1] where 1 = very strong momentum."""

    def __init__(self, input_dim: int, hidden_dim: int = 64) -> None:
        super().__init__()

        self.net = nn.Sequential(
            nn.Linear(input_dim, hidden_dim),
            nn.ReLU(),
            nn.Dropout(0.1),
            nn.Linear(hidden_dim, 1),
            nn.Sigmoid(),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:  # type: ignore[override]
        """Score momentum strength.

        Args:
            x: Tensor of shape (batch, input_dim).

        Returns:
            Momentum score in [0, 1] of shape (batch,).
        """

        return self.net(x).squeeze(-1)


class ReversalDetector(nn.Module):
    """Estimates probability of trend reversal in the near future."""

    def __init__(self, input_dim: int, hidden_dim: int = 64) -> None:
        super().__init__()

        self.net = nn.Sequential(
            nn.Linear(input_dim, hidden_dim),
            nn.ReLU(),
            nn.Dropout(0.1),
            nn.Linear(hidden_dim, 1),
            nn.Sigmoid(),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:  # type: ignore[override]
        """Estimate reversal probability.

        Args:
            x: Tensor of shape (batch, input_dim).

        Returns:
            Reversal probability in [0, 1] of shape (batch,).
        """

        return self.net(x).squeeze(-1)
