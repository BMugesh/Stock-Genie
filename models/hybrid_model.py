"""Hybrid late-fusion model for StockGenie.

Combines:
- DNNFeatureExtractor (per-timestep technical features)
- TemporalModule (LSTM/GRU over sequences)
- Optional SentimentTransformerEncoder
- Late-fusion prediction head producing next-day price, UP/DOWN trend,
  and a confidence score.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Optional

import torch
from torch import nn

from .dnn import DNNFeatureExtractor
from .lstm import TemporalConfig, TemporalModule
from .sentiment_transformer import SentimentConfig, SentimentTransformerEncoder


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
            self.sentiment_encoder = SentimentTransformerEncoder(cfg.sentiment_cfg)  # type: ignore[arg-type]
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
        # Binary trend: we return a single logit for UP (1) vs DOWN (0)
        self.trend_head = nn.Linear(cfg.fusion_hidden_dim, 1)
        # Confidence score in [0, 1]
        self.confidence_head = nn.Sequential(
            nn.Linear(cfg.fusion_hidden_dim, 1),
            nn.Sigmoid(),
        )

    def forward(
        self,
        x_numeric: torch.Tensor,
        sentiment_input_ids: Optional[torch.Tensor] = None,
        sentiment_attention_mask: Optional[torch.Tensor] = None,
    ) -> dict:  # type: ignore[override]
        """Forward pass.

        Parameters
        ----------
        x_numeric:
            Tensor of shape (batch, seq_len, numeric_input_dim).
        sentiment_input_ids:
            Optional LongTensor of shape (batch, sent_seq_len).
        sentiment_attention_mask:
            Optional attention mask for sentiment_input_ids.

        Returns
        -------
        dict with keys:
        - "price": Tensor[batch]
        - "trend_logit": Tensor[batch]
        - "confidence": Tensor[batch]
        """

        # Numeric path
        dnn_features = self.dnn(x_numeric)  # (batch, seq_len, dnn_out)
        temporal_out = self.temporal(dnn_features)  # (batch, temporal_out_dim)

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
