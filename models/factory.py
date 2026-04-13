"""Model factory utilities for StockGenie.

Provides helpers to construct any StockGenie model from configuration:
- HybridStockModel (legacy DNN + LSTM/GRU)
- AdvancedHybridModel (with regime/volatility/probabilistic heads)
- StockTransformer (new Encoder-only Transformer — recommended)

The factory respects backward compatibility: existing checkpoints without
a 'model_type' field are assumed to be Hybrid models.
"""

from __future__ import annotations

from typing import Any, Dict, Optional

import torch

from .hybrid_model import FusionConfig, HybridStockModel
from .advanced_hybrid import AdvancedHybridConfig, AdvancedHybridModel
from .sentiment_transformer import SentimentConfig


def build_hybrid_model(model_cfg: Dict[str, Any], numeric_input_dim: int):
    """Build a legacy Hybrid model from configuration dict.

    Returns either AdvancedHybridModel or HybridStockModel based on config flags.
    Does NOT build a Transformer — use build_stock_transformer for that.
    """

    dnn_cfg = model_cfg.get("dnn", {})
    temporal_cfg = model_cfg.get("temporal", {})
    sentiment_cfg_dict = model_cfg.get("sentiment", {})
    fusion_cfg_dict = model_cfg.get("fusion", {})
    advanced_cfg = model_cfg.get("advanced", {})

    use_advanced = (
        advanced_cfg.get("enable_regime", False)
        or advanced_cfg.get("enable_volatility", False)
        or advanced_cfg.get("enable_momentum", False)
        or advanced_cfg.get("enable_reversal", False)
        or advanced_cfg.get("use_probabilistic_head", False)
    )

    if use_advanced:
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


def load_model_from_checkpoint(
    checkpoint_path: str,
    device: Optional[torch.device] = None,
):
    """Load any StockGenie model (Transformer or Hybrid) from a checkpoint.

    Inspects the saved checkpoint's 'model_type' field:
    - 'transformer' → StockTransformer (new pipeline)
    - anything else → legacy HybridStockModel (backward compatible)

    Parameters
    ----------
    checkpoint_path : path to .pt checkpoint file
    device : torch.device (auto-detected if None)

    Returns
    -------
    model — nn.Module in eval() mode on the correct device
    """
    from utils.seed import get_device

    if device is None:
        device = get_device("cuda_if_available")

    ckpt = torch.load(str(checkpoint_path), map_location=device)
    model_type = ckpt.get("model_type", "hybrid")

    if model_type == "transformer":
        from models.transformer import build_stock_transformer
        tcfg = ckpt["transformer_config"]
        model = build_stock_transformer(**tcfg)
    else:
        from utils.config import load_config
        _cfg = load_config()
        model_cfg = ckpt.get("config", {}).get("model", _cfg.model)
        numeric_input_dim = int(ckpt.get("numeric_input_dim", 32))
        model = build_hybrid_model(model_cfg, numeric_input_dim=numeric_input_dim)

    model.load_state_dict(ckpt["model_state_dict"])
    model.to(device)
    model.eval()
    return model
