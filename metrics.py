"""Evaluation metrics for StockGenie."""

from __future__ import annotations

from typing import Dict

import torch


def rmse(y_true: torch.Tensor, y_pred: torch.Tensor) -> float:
    """Root Mean Squared Error."""

    mse = torch.mean((y_pred - y_true) ** 2)
    return torch.sqrt(mse).item()


def mae(y_true: torch.Tensor, y_pred: torch.Tensor) -> float:
    """Mean Absolute Error."""

    return torch.mean(torch.abs(y_pred - y_true)).item()


def directional_accuracy(y_true: torch.Tensor, y_pred: torch.Tensor) -> float:
    """Directional accuracy based on price changes.

    Compares the sign of successive changes in prediction vs. truth.
    """

    if y_true.numel() < 2:
        return 0.0

    dy_true = y_true[1:] - y_true[:-1]
    dy_pred = y_pred[1:] - y_pred[:-1]

    correct = (dy_true * dy_pred > 0).float().mean()
    return correct.item()


def aggregate_price_metrics(y_true: torch.Tensor, y_pred: torch.Tensor) -> Dict[str, float]:
    """Compute a dictionary of core regression metrics."""

    y_true = y_true.detach().cpu().view(-1)
    y_pred = y_pred.detach().cpu().view(-1)

    return {
        "rmse": rmse(y_true, y_pred),
        "mae": mae(y_true, y_pred),
        "directional_accuracy": directional_accuracy(y_true, y_pred),
    }
