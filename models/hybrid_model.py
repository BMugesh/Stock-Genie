"""Hybrid and Advanced Hybrid models for StockGenie.

Combines:
- DNNFeatureExtractor (per-timestep technical features)
- TemporalModule (LSTM/GRU over sequences)
- Optional SentimentTransformerEncoder
- Late-fusion prediction head
- Regime Classifier, Volatility, Momentum, and Reversal Detectors
- Probabilistic prediction head integration
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Iterable, Optional

import torch
from torch import nn

from .dnn import DNNFeatureExtractor
from .lstm import TemporalConfig, TemporalModule
from .sentiment_transformer import SentimentConfig, SentimentTransformerEncoder
from .probabilistic_head import ProbabilisticConfig, ProbabilisticHead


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
    """Classifies market regime from recent price/volume/indicator features."""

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

    def forward(self, x: torch.Tensor) -> torch.Tensor:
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
            nn.Softplus(),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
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

    def forward(self, x: torch.Tensor) -> torch.Tensor:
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

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.net(x).squeeze(-1)


@dataclass
class FusionConfig:
    numeric_input_dim: int
    dnn_hidden_dims: Iterable[int]
    dnn_dropout: float
    temporal_hidden_dim: int
    temporal_num_layers: int
    temporal_bidirectional: bool
    temporal_dropout: float
    temporal_type: str  # "lstm" | "gru"
    use_sentiment: bool
    sentiment_cfg: Optional[SentimentConfig]
    fusion_hidden_dim: int


class HybridStockModel(nn.Module):
    """Hybrid model for joint price and trend prediction."""

    def __init__(self, cfg: FusionConfig) -> None:
        super().__init__()

        # Numeric feature path: DNN -> Temporal RNN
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

        # Optional sentiment path
        self.use_sentiment = cfg.use_sentiment and cfg.sentiment_cfg is not None
        if self.use_sentiment:
            self.sentiment_encoder = SentimentTransformerEncoder(cfg.sentiment_cfg)
            sentiment_dim = self.sentiment_encoder.output_dim
        else:
            self.sentiment_encoder = None
            sentiment_dim = 0

        fusion_input_dim = temporal_out_dim + sentiment_dim

        self.fusion = nn.Sequential(
            nn.Linear(fusion_input_dim, cfg.fusion_hidden_dim),
            nn.ReLU(),
            nn.Dropout(0.1),
        )

        # Prediction heads
        self.price_head = nn.Linear(cfg.fusion_hidden_dim, 1)
        self.trend_head = nn.Linear(cfg.fusion_hidden_dim, 1)
        self.confidence_head = nn.Sequential(
            nn.Linear(cfg.fusion_hidden_dim, 1),
            nn.Sigmoid(),
        )

    def forward(
        self,
        x_numeric: torch.Tensor,
        sentiment_input_ids: Optional[torch.Tensor] = None,
        sentiment_attention_mask: Optional[torch.Tensor] = None,
    ) -> dict:
        # Numeric path
        dnn_features = self.dnn(x_numeric)
        temporal_out = self.temporal(dnn_features)

        features = [temporal_out]

        if self.use_sentiment and sentiment_input_ids is not None:
            sent_repr = self.sentiment_encoder(
                sentiment_input_ids, attention_mask=sentiment_attention_mask
            )
            features.append(sent_repr)

        fused = torch.cat(features, dim=-1)
        fused = self.fusion(fused)

        price = self.price_head(fused).squeeze(-1)
        trend_logit = self.trend_head(fused).squeeze(-1)
        confidence = self.confidence_head(fused).squeeze(-1)

        return {
            "price": price,
            "trend_logit": trend_logit,
            "confidence": confidence,
        }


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

        self.fusion = nn.Sequential(
            nn.Linear(temporal_out_dim, cfg.fusion_hidden_dim),
            nn.ReLU(),
            nn.Dropout(0.1),
        )

        prob_cfg = ProbabilisticConfig(
            input_dim=cfg.fusion_hidden_dim, hidden_dim=128
        )
        self.prob_head = ProbabilisticHead(prob_cfg)

        self.price_head = nn.Linear(cfg.fusion_hidden_dim, 1)

    def forward(self, x_numeric: torch.Tensor) -> dict:
        dnn_features = self.dnn(x_numeric)
        temporal_out = self.temporal(dnn_features)

        fused = self.fusion(temporal_out)
        prob_outputs = self.prob_head(fused)
        price = self.price_head(fused).squeeze(-1)

        outputs = {
            "price": price,
            "p_upside": prob_outputs["p_upside"],
            "p_downside": prob_outputs["p_downside"],
            "expected_volatility": prob_outputs["expected_volatility"],
            "confidence": prob_outputs["confidence"],
        }

        if self.enable_regime:
            outputs["regime_logits"] = self.regime_classifier(temporal_out)

        if self.enable_volatility:
            outputs["volatility_forecast"] = self.volatility_detector(temporal_out)

        if self.enable_momentum:
            outputs["momentum_score"] = self.momentum_scorer(temporal_out)

        if self.enable_reversal:
            outputs["reversal_prob"] = self.reversal_detector(temporal_out)

        return outputs
