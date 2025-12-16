"""Advanced hybrid model for StockGenie integrating all upgraded modules.

This model combines:
- DNN + Temporal encoder (LSTM/GRU/Transformer)
- Regime classifier
- Volatility detector
- Momentum scorer
- Reversal detector
- Probabilistic prediction head
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Optional

import torch
from torch import nn

from .dnn import DNNFeatureExtractor
from .lstm import TemporalConfig, TemporalModule
from .regime_classifier import (
    MomentumScorer,
    RegimeClassifier,
    RegimeConfig,
    ReversalDetector,
    VolatilityDetector,
)
from .probabilistic_head import ProbabilisticConfig, ProbabilisticHead


@dataclass
class AdvancedHybridConfig:
    numeric_input_dim: int
    dnn_hidden_dims: Iterable[int]
    dnn_dropout: float
    temporal_hidden_dim: int
    temporal_num_layers: int
    temporal_bidirectional: bool
    temporal_dropout: float
    temporal_type: str
    enable_regime: bool
    enable_volatility: bool
    enable_momentum: bool
    enable_reversal: bool
    fusion_hidden_dim: int


class AdvancedHybridModel(nn.Module):
    """Advanced hybrid model with probabilistic outputs and regime detection."""

    def __init__(self, cfg: AdvancedHybridConfig) -> None:
        super().__init__()

        # Feature extraction path
        self.dnn = DNNFeatureExtractor(
            input_dim=cfg.numeric_input_dim,
            hidden_dims=cfg.dnn_hidden_dims,
            dropout=cfg.dnn_dropout,
        )

        temporal_cfg = TemporalConfig(
            input_dim=self.dnn.output_dim,
            hidden_dim=cfg.temporal_hidden_dim,
            num_layers=cfg.temporal_num_layers,
            bidirectional=cfg.temporal_bidirectional,
            dropout=cfg.temporal_dropout,
            rnn_type=cfg.temporal_type,
        )
        self.temporal = TemporalModule(temporal_cfg)

        temporal_out_dim = self.temporal.output_dim

        # Regime and market state modules
        self.enable_regime = cfg.enable_regime
        if self.enable_regime:
            regime_cfg = RegimeConfig(input_dim=temporal_out_dim, hidden_dim=128)
            self.regime_classifier = RegimeClassifier(regime_cfg)

        self.enable_volatility = cfg.enable_volatility
        if self.enable_volatility:
            self.volatility_detector = VolatilityDetector(
                input_dim=temporal_out_dim, hidden_dim=64
            )

        self.enable_momentum = cfg.enable_momentum
        if self.enable_momentum:
            self.momentum_scorer = MomentumScorer(input_dim=temporal_out_dim, hidden_dim=64)

        self.enable_reversal = cfg.enable_reversal
        if self.enable_reversal:
            self.reversal_detector = ReversalDetector(
                input_dim=temporal_out_dim, hidden_dim=64
            )

        # Fusion layer
        self.fusion = nn.Sequential(
            nn.Linear(temporal_out_dim, cfg.fusion_hidden_dim),
            nn.ReLU(),
            nn.Dropout(0.1),
        )

        # Probabilistic prediction head
        prob_cfg = ProbabilisticConfig(
            input_dim=cfg.fusion_hidden_dim, hidden_dim=128
        )
        self.prob_head = ProbabilisticHead(prob_cfg)

        # Legacy price head for backward compatibility
        self.price_head = nn.Linear(cfg.fusion_hidden_dim, 1)

    def forward(self, x_numeric: torch.Tensor) -> dict:  # type: ignore[override]
        """Forward pass producing comprehensive predictions.

        Args:
            x_numeric: Tensor of shape (batch, seq_len, numeric_input_dim).

        Returns:
            dict with keys:
            - "price": point estimate (legacy)
            - "p_upside": probability of upside move
            - "p_downside": probability of downside move
            - "expected_volatility": predicted volatility
            - "confidence": model confidence
            - "regime_logits": regime classification logits (if enabled)
            - "volatility_forecast": volatility forecast (if enabled)
            - "momentum_score": momentum strength (if enabled)
            - "reversal_prob": reversal probability (if enabled)
        """

        # Numeric path
        dnn_features = self.dnn(x_numeric)  # (batch, seq, dnn_out)
        temporal_out = self.temporal(dnn_features)  # (batch, temporal_out_dim)

        # Fusion
        fused = self.fusion(temporal_out)

        # Probabilistic predictions
        prob_outputs = self.prob_head(fused)

        # Legacy price prediction
        price = self.price_head(fused).squeeze(-1)

        outputs = {
            "price": price,
            "p_upside": prob_outputs["p_upside"],
            "p_downside": prob_outputs["p_downside"],
            "expected_volatility": prob_outputs["expected_volatility"],
            "confidence": prob_outputs["confidence"],
        }

        # Regime and state predictions
        if self.enable_regime:
            regime_logits = self.regime_classifier(temporal_out)
            outputs["regime_logits"] = regime_logits

        if self.enable_volatility:
            vol_forecast = self.volatility_detector(temporal_out)
            outputs["volatility_forecast"] = vol_forecast

        if self.enable_momentum:
            momentum = self.momentum_scorer(temporal_out)
            outputs["momentum_score"] = momentum

        if self.enable_reversal:
            reversal = self.reversal_detector(temporal_out)
            outputs["reversal_prob"] = reversal

        return outputs
