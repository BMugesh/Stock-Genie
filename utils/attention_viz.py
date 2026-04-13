"""Attention visualisation and feature importance tools for StockTransformer.

These tools provide interpretability into the Transformer's predictions:

1. AttentionVisualiser — renders attention heatmaps over time:
   - Which historical days does the model focus on most?
   - Do peaks align with technical support/resistance levels?
   - Are recent days attended to more than older ones?

2. FeatureImportanceAnalyser — gradient-based saliency:
   - Which technical indicators (RSI, MACD, BB, etc.) matter most?
   - Does importance shift in bull vs. bear market regimes?
   - Useful for feature pruning and explaining predictions to stakeholders.

Both tools are fully GPU-compatible and designed for production use —
they can be called from the FastAPI backend to enrich API responses with
interpretability data.
"""

from __future__ import annotations

from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np
import torch

from models.transformer import StockTransformer


class AttentionVisualiser:
    """Extract and format attention weights from StockTransformer.

    The attention weights for layer L at head H form a matrix:
        A[L][H] ∈ R^{(seq_len+1) × (seq_len+1)}

    Row 0 corresponds to the [CLS] token — how much it attends to each
    timestep. This row is the most informative for financial interpretation
    because the CLS output drives all predictions.

    Usage
    -----
    >>> vis = AttentionVisualiser(model)
    >>> weights = vis.get_cls_attention(x_tensor)
    >>> report = vis.get_attention_report(x_tensor, feature_dates)
    """

    def __init__(self, model: StockTransformer) -> None:
        self.model = model

    @torch.no_grad()
    def get_cls_attention(
        self,
        x: torch.Tensor,
        layer_idx: int = -1,
    ) -> np.ndarray:
        """Extract [CLS] token attention over input timesteps.

        Parameters
        ----------
        x : (1, seq_len, num_features) — single input window
        layer_idx : which encoder layer to extract from (-1 = last)

        Returns
        -------
        attention : (seq_len,) — attention weight of CLS token over each timestep
        """
        self.model.eval()
        _ = self.model(x_numeric=x, capture_attention=True)

        attn_maps = self.model.get_attention_maps()
        # Select layer
        attn = attn_maps[layer_idx]  # (1, seq_len+1, seq_len+1) or None

        if attn is None:
            raise RuntimeError(
                "Attention not captured. Ensure capture_attention=True was passed "
                "and the model was called with this flag."
            )

        # CLS token (row 0) attending to all other positions
        # We skip position 0 (CLS→CLS) and take positions 1: (CLS→timesteps)
        cls_attn = attn[0, 0, 1:].numpy()  # (seq_len,)
        return cls_attn

    @torch.no_grad()
    def get_all_layer_attention(
        self,
        x: torch.Tensor,
    ) -> List[np.ndarray]:
        """Extract CLS attention from every encoder layer.

        Useful for understanding how attention evolves through depth:
        - Early layers: attend to local patterns (recent days)
        - Deep layers: attend to global patterns (long-term cycles)

        Returns
        -------
        List of (seq_len,) arrays, one per layer
        """
        self.model.eval()
        _ = self.model(x_numeric=x, capture_attention=True)
        attn_maps = self.model.get_attention_maps()

        result = []
        for attn in attn_maps:
            if attn is not None:
                cls_attn = attn[0, 0, 1:].numpy()
                result.append(cls_attn)
        return result

    def get_attention_report(
        self,
        x: torch.Tensor,
        dates: Optional[List[str]] = None,
        top_k: int = 5,
    ) -> Dict:
        """Generate a structured attention report for the API.

        Returns a JSON-serialisable dict with:
        - top_k most attended timesteps (date + weight)
        - attention weights as a list (for chart rendering)
        - per-layer summary

        Parameters
        ----------
        x : (1, seq_len, num_features)
        dates : optional list of date strings for each timestep
        top_k : number of most-attended timesteps to highlight

        Returns
        -------
        Dict suitable for JSON serialisation
        """
        all_layers = self.get_all_layer_attention(x)
        # Average across layers for a consensus view
        mean_attn = np.mean(np.stack(all_layers, axis=0), axis=0)  # (seq_len,)

        # Normalise to [0, 1]
        mean_attn = mean_attn / (mean_attn.sum() + 1e-8)

        top_indices = np.argsort(mean_attn)[-top_k:][::-1]

        top_days = []
        for idx in top_indices:
            entry: Dict = {
                "timestep_index": int(idx),
                "attention_weight": float(mean_attn[idx]),
            }
            if dates is not None and idx < len(dates):
                entry["date"] = dates[idx]
            top_days.append(entry)

        layer_summaries = []
        for i, layer_attn in enumerate(all_layers):
            layer_norm = layer_attn / (layer_attn.sum() + 1e-8)
            layer_summaries.append({
                "layer": i,
                "top_timestep": int(np.argmax(layer_norm)),
                "entropy": float(-np.sum(layer_norm * np.log(layer_norm + 1e-8))),
            })

        return {
            "mean_attention": mean_attn.tolist(),
            "top_attended_days": top_days,
            "layer_summaries": layer_summaries,
            "num_layers": len(all_layers),
        }


class FeatureImportanceAnalyser:
    """Gradient-based feature importance for StockTransformer.

    Method: Input × Gradient (Integrated Gradient-lite)
    - Compute ∂output/∂input for each feature dimension
    - Multiply by input magnitude to get signed importance
    - Average over batch and time dimensions → per-feature score

    This reveals WHICH technical indicators (RSI, MACD, Bollinger Bands,
    Volume, etc.) are driving the model's predictions the most.

    Usage
    -----
    >>> analyser = FeatureImportanceAnalyser(model)
    >>> importance = analyser.compute(x, feature_names)
    >>> report = analyser.get_report(x, feature_names)
    """

    def __init__(self, model: StockTransformer) -> None:
        self.model = model

    def compute(
        self,
        x: torch.Tensor,
        target: str = "price",
    ) -> np.ndarray:
        """Compute per-feature importance via input gradients.

        Parameters
        ----------
        x : (batch, seq_len, num_features)
        target : "price" or "p_upside"

        Returns
        -------
        importance : (num_features,) — importance score per feature
        """
        self.model.eval()
        importance = self.model.feature_importance(x, target=target)
        return importance.numpy()

    def get_report(
        self,
        x: torch.Tensor,
        feature_names: Sequence[str],
        top_k: int = 10,
        target: str = "price",
    ) -> Dict:
        """Generate a ranked feature importance report.

        Parameters
        ----------
        x : (batch, seq_len, num_features)
        feature_names : ordered list of feature name strings
        top_k : number of top features to highlight
        target : which output head to attribute to

        Returns
        -------
        Dict with ranked features and importance scores
        """
        importance = self.compute(x, target=target)

        # Normalise to [0, 1]
        importance_norm = importance / (importance.max() + 1e-8)

        # Pair and rank
        pairs = list(zip(feature_names, importance_norm.tolist()))
        ranked = sorted(pairs, key=lambda kv: kv[1], reverse=True)

        top_features = [
            {"feature": name, "importance": round(score, 4), "rank": i + 1}
            for i, (name, score) in enumerate(ranked[:top_k])
        ]

        return {
            "target": target,
            "top_features": top_features,
            "all_features": {
                name: round(float(score), 4)
                for name, score in ranked
            },
            "num_features": len(feature_names),
        }
