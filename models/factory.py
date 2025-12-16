"""Model factory utilities for StockGenie.

Provides helpers to construct the `HybridStockModel` from the configuration
dictionary and the inferred numeric input dimension.
"""

from __future__ import annotations

from typing import Any, Dict

from .hybrid_model import FusionConfig, HybridStockModel
from .advanced_hybrid import AdvancedHybridConfig, AdvancedHybridModel
from .sentiment_transformer import SentimentConfig


def build_hybrid_model(model_cfg: Dict[str, Any], numeric_input_dim: int):
    """Build a model from config and input dimension.
    
    Returns either AdvancedHybridModel or legacy HybridStockModel based on config.
    """

    dnn_cfg = model_cfg.get("dnn", {})
    temporal_cfg = model_cfg.get("temporal", {})
    sentiment_cfg_dict = model_cfg.get("sentiment", {})
    fusion_cfg_dict = model_cfg.get("fusion", {})
    advanced_cfg = model_cfg.get("advanced", {})

    # Check if advanced features are enabled
    use_advanced = (
        advanced_cfg.get("enable_regime", False)
        or advanced_cfg.get("enable_volatility", False)
        or advanced_cfg.get("enable_momentum", False)
        or advanced_cfg.get("enable_reversal", False)
        or advanced_cfg.get("use_probabilistic_head", False)
    )

    if use_advanced:
        # Build advanced model
        cfg = AdvancedHybridConfig(
            numeric_input_dim=int(numeric_input_dim),
            dnn_hidden_dims=dnn_cfg.get("hidden_dims", [128, 64]),
            dnn_dropout=float(dnn_cfg.get("dropout", 0.1)),
            temporal_hidden_dim=int(temporal_cfg.get("hidden_dim", 64)),
            temporal_num_layers=int(temporal_cfg.get("num_layers", 1)),
            temporal_bidirectional=bool(temporal_cfg.get("bidirectional", False)),
            temporal_dropout=float(temporal_cfg.get("dropout", 0.1)),
            temporal_type=str(model_cfg.get("temporal_type", "lstm")),
            enable_regime=bool(advanced_cfg.get("enable_regime", False)),
            enable_volatility=bool(advanced_cfg.get("enable_volatility", False)),
            enable_momentum=bool(advanced_cfg.get("enable_momentum", False)),
            enable_reversal=bool(advanced_cfg.get("enable_reversal", False)),
            fusion_hidden_dim=int(fusion_cfg_dict.get("hidden_dim", 64)),
        )
        return AdvancedHybridModel(cfg)

    # Legacy model path
    use_sentiment = bool(sentiment_cfg_dict.get("enabled", False))

    sentiment_cfg = None
    if use_sentiment:
        sentiment_cfg = SentimentConfig(
            vocab_size=int(sentiment_cfg_dict.get("vocab_size", 30522)),
            max_seq_len=int(sentiment_cfg_dict.get("max_seq_len", 64)),
            embedding_dim=int(sentiment_cfg_dict.get("embedding_dim", 64)),
            num_heads=int(sentiment_cfg_dict.get("num_heads", 4)),
            num_layers=int(sentiment_cfg_dict.get("num_layers", 2)),
            dropout=float(sentiment_cfg_dict.get("dropout", 0.1)),
            output_dim=int(sentiment_cfg_dict.get("output_dim", 64)),
        )

    fusion_cfg = FusionConfig(
        numeric_input_dim=int(numeric_input_dim),
        dnn_hidden_dims=dnn_cfg.get("hidden_dims", [128, 64]),
        dnn_dropout=float(dnn_cfg.get("dropout", 0.1)),
        temporal_hidden_dim=int(temporal_cfg.get("hidden_dim", 64)),
        temporal_num_layers=int(temporal_cfg.get("num_layers", 1)),
        temporal_bidirectional=bool(temporal_cfg.get("bidirectional", False)),
        temporal_dropout=float(temporal_cfg.get("dropout", 0.1)),
        temporal_type=str(model_cfg.get("temporal_type", "lstm")),
        use_sentiment=use_sentiment,
        sentiment_cfg=sentiment_cfg,
        fusion_hidden_dim=int(fusion_cfg_dict.get("hidden_dim", 64)),
    )

    return HybridStockModel(fusion_cfg)
