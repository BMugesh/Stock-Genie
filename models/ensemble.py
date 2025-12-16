"""Ensemble model for StockGenie.

Combines predictions from multiple models (LSTM, GRU, Transformer, Linear) to
improve robustness and reduce overfitting.
"""

from __future__ import annotations

from typing import List

import torch
from torch import nn


class EnsembleModel(nn.Module):
    """Ensemble wrapper that combines predictions from multiple base models.

    Supports two combination strategies:
    - "average": Simple average of predictions
    - "weighted": Learned weighted combination
    """

    def __init__(
        self,
        models: List[nn.Module],
        mode: str = "average",
        num_outputs: int = 1,
    ) -> None:
        super().__init__()

        if not models:
            raise ValueError("Ensemble requires at least one model.")

        self.models = nn.ModuleList(models)
        self.mode = mode
        self.num_outputs = num_outputs

        if mode == "weighted":
            # Learnable weights for each model
            self.weights = nn.Parameter(torch.ones(len(models)) / len(models))

    def forward(self, x: torch.Tensor, **kwargs) -> torch.Tensor:  # type: ignore[override]
        """Forward pass through ensemble.

        Args:
            x: Input tensor.
            **kwargs: Additional arguments to pass to base models.

        Returns:
            Combined prediction from all models.
        """

        predictions = []
        for model in self.models:
            pred = model(x, **kwargs)
            # Handle both dict and tensor outputs
            if isinstance(pred, dict):
                pred = pred.get("price", pred.get("mean", torch.zeros_like(x[:, 0])))
            predictions.append(pred)

        stacked = torch.stack(predictions, dim=0)  # (num_models, batch, ...)

        if self.mode == "average":
            return stacked.mean(dim=0)
        elif self.mode == "weighted":
            # Normalize weights to sum to 1
            w = torch.softmax(self.weights, dim=0)
            # Weighted sum: (num_models, 1, ...) * (num_models, batch, ...)
            weighted = (w.view(-1, 1) * stacked).sum(dim=0)
            return weighted
        else:
            raise ValueError(f"Unknown ensemble mode: {self.mode}")


class StackedEnsemble(nn.Module):
    """Stacked ensemble with a meta-learner.

    Base models make predictions, then a meta-model combines them.
    """

    def __init__(
        self,
        base_models: List[nn.Module],
        meta_model: nn.Module,
    ) -> None:
        super().__init__()

        if not base_models:
            raise ValueError("Stacked ensemble requires at least one base model.")

        self.base_models = nn.ModuleList(base_models)
        self.meta_model = meta_model

    def forward(self, x: torch.Tensor, **kwargs) -> torch.Tensor:  # type: ignore[override]
        """Forward pass through stacked ensemble.

        Args:
            x: Input tensor.
            **kwargs: Additional arguments for base models.

        Returns:
            Meta-model prediction based on base model outputs.
        """

        base_predictions = []
        for model in self.base_models:
            pred = model(x, **kwargs)
            if isinstance(pred, dict):
                pred = pred.get("price", pred.get("mean", torch.zeros_like(x[:, 0])))
            base_predictions.append(pred)

        # Concatenate all base predictions: (batch, num_models)
        stacked = torch.stack(base_predictions, dim=-1)

        # Meta-model combines base predictions
        return self.meta_model(stacked)
