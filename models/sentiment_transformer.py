"""Transformer-based sentiment encoder for StockGenie.

This module provides a lightweight Transformer encoder that can operate on
integer token ids plus an optional attention mask, producing a fixed-size
sentiment embedding suitable for fusion with numeric price features.
"""

from __future__ import annotations

from dataclasses import dataclass

import torch
from torch import nn


@dataclass
class SentimentConfig:
    vocab_size: int = 30522
    max_seq_len: int = 64
    embedding_dim: int = 64
    num_heads: int = 4
    num_layers: int = 2
    dropout: float = 0.1
    output_dim: int = 64


class SentimentTransformerEncoder(nn.Module):
    """Lightweight Transformer encoder for sentiment features.

    Parameters
    ----------
    cfg:
        SentimentConfig specifying vocabulary size, embedding dimension, etc.

    Inputs
    ------
    input_ids:
        LongTensor of shape (batch, seq_len) with token ids.
    attention_mask:
        Optional Byte/Bool tensor of shape (batch, seq_len) where 1/True
        indicates a valid token and 0/False indicates padding.

    Output
    ------
    Tensor of shape (batch, output_dim) representing the pooled sentiment
    representation.
    """

    def __init__(self, cfg: SentimentConfig) -> None:
        super().__init__()
        self.cfg = cfg

        self.token_embed = nn.Embedding(cfg.vocab_size, cfg.embedding_dim, padding_idx=0)
        self.pos_embed = nn.Embedding(cfg.max_seq_len, cfg.embedding_dim)

        encoder_layer = nn.TransformerEncoderLayer(
            d_model=cfg.embedding_dim,
            nhead=cfg.num_heads,
            dropout=cfg.dropout,
            batch_first=True,
        )
        self.encoder = nn.TransformerEncoder(encoder_layer, num_layers=cfg.num_layers)

        self.proj = nn.Sequential(
            nn.Linear(cfg.embedding_dim, cfg.output_dim),
            nn.ReLU(),
            nn.Dropout(cfg.dropout),
        )

        self.output_dim = cfg.output_dim

    def forward(
        self,
        input_ids: torch.Tensor,
        attention_mask: torch.Tensor | None = None,
    ) -> torch.Tensor:  # type: ignore[override]
        batch_size, seq_len = input_ids.shape
        device = input_ids.device

        if seq_len > self.cfg.max_seq_len:
            raise ValueError(
                f"Sequence length {seq_len} exceeds max_seq_len {self.cfg.max_seq_len}."
            )

        positions = torch.arange(seq_len, device=device).unsqueeze(0).expand(batch_size, -1)

        x = self.token_embed(input_ids) + self.pos_embed(positions)

        if attention_mask is not None:
            # TransformerEncoder expects a mask where True values indicate tokens to *ignore*.
            src_key_padding_mask = ~attention_mask.bool()
        else:
            src_key_padding_mask = None

        encoded = self.encoder(x, src_key_padding_mask=src_key_padding_mask)

        if attention_mask is not None:
            mask = attention_mask.unsqueeze(-1).float()
            summed = (encoded * mask).sum(dim=1)
            denom = mask.sum(dim=1).clamp(min=1.0)
            pooled = summed / denom
        else:
            pooled = encoded.mean(dim=1)

        return self.proj(pooled)
