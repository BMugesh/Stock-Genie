"""DNN feature extractor for StockGenie.

Applies a stack of fully-connected layers with ReLU activations and dropout to
per-timestep feature vectors. Can operate on 2D tensors (batch, feat) or
3D tensors (batch, seq_len, feat).
"""

from __future__ import annotations

from typing import Iterable, List

import torch
from torch import nn


class DNNFeatureExtractor(nn.Module):
    """Simple MLP-based feature extractor.

    Parameters
    ----------
    input_dim:
        Number of input features per timestep.
    hidden_dims:
        Iterable of hidden layer sizes.
    dropout:
        Dropout probability applied after each hidden layer.
    """

    def __init__(
        self,
        input_dim: int,
        hidden_dims: Iterable[int] = (128, 64),
        dropout: float = 0.1,
    ) -> None:
        super().__init__()
        hidden_dims = list(hidden_dims)
        if not hidden_dims:
            raise ValueError("hidden_dims must contain at least one dimension.")

        layers: List[nn.Module] = []
        in_dim = input_dim
        for h in hidden_dims:
            layers.append(nn.Linear(in_dim, h))
            layers.append(nn.ReLU())
            if dropout > 0:
                layers.append(nn.Dropout(dropout))
            in_dim = h

        self.net = nn.Sequential(*layers)
        self._output_dim = in_dim

    @property
    def output_dim(self) -> int:
        return self._output_dim

    def forward(self, x: torch.Tensor) -> torch.Tensor:  # type: ignore[override]
        """Forward pass.

        Accepts tensors of shape:
        - (batch, feat)
        - (batch, seq_len, feat)
        """

        if x.dim() == 2:
            return self.net(x)
        elif x.dim() == 3:
            b, t, f = x.shape
            x_flat = x.view(b * t, f)
            out = self.net(x_flat)
            return out.view(b, t, -1)
        else:
            raise ValueError(f"Unsupported input shape {x.shape}, expected 2D or 3D.")
