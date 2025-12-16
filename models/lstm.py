"""Temporal sequence modeling modules for StockGenie.

Wraps LSTM/GRU layers that operate on per-timestep features produced by the
DNN feature extractor.
"""

from __future__ import annotations

from dataclasses import dataclass

import torch
from torch import nn


@dataclass
class TemporalConfig:
    input_dim: int
    hidden_dim: int = 64
    num_layers: int = 1
    bidirectional: bool = False
    dropout: float = 0.1
    rnn_type: str = "lstm"  # "lstm" or "gru"


class TemporalModule(nn.Module):
    """Configurable LSTM/GRU-based temporal encoder.

    Input shape: (batch, seq_len, input_dim)
    Output:      (batch, hidden_dim * num_directions)
    """

    def __init__(self, cfg: TemporalConfig) -> None:
        super().__init__()
        rnn_cls = {"lstm": nn.LSTM, "gru": nn.GRU}.get(cfg.rnn_type.lower())
        if rnn_cls is None:
            raise ValueError("rnn_type must be 'lstm' or 'gru'")

        self.cfg = cfg
        self.rnn_type = cfg.rnn_type.lower()
        self.rnn = rnn_cls(
            input_size=cfg.input_dim,
            hidden_size=cfg.hidden_dim,
            num_layers=cfg.num_layers,
            dropout=cfg.dropout if cfg.num_layers > 1 else 0.0,
            bidirectional=cfg.bidirectional,
            batch_first=True,
        )

        self.output_dim = cfg.hidden_dim * (2 if cfg.bidirectional else 1)

    def forward(self, x: torch.Tensor) -> torch.Tensor:  # type: ignore[override]
        """Encode an input sequence.

        Parameters
        ----------
        x:
            Tensor of shape (batch, seq_len, input_dim).

        Returns
        -------
        Tensor of shape (batch, output_dim) representing the final hidden state
        of the top recurrent layer.
        """

        out, hidden = self.rnn(x)

        if self.rnn_type == "lstm":
            h_n, _ = hidden  # type: ignore[misc]
        else:
            h_n = hidden  # type: ignore[assignment]

        # h_n shape: (num_layers * num_directions, batch, hidden_dim)
        # Take the last layer for each direction and concatenate.
        if self.cfg.bidirectional:
            # Last two entries correspond to the last layer's directions.
            h_last_fwd = h_n[-2]
            h_last_bwd = h_n[-1]
            h = torch.cat([h_last_fwd, h_last_bwd], dim=-1)
        else:
            h = h_n[-1]

        return h
