import torch
from models.hybrid_model import HybridStockModel, AdvancedHybridModel, FusionConfig, AdvancedHybridConfig

def test_hybrid_model_forward():
    cfg = FusionConfig(
        numeric_input_dim=10,
        dnn_hidden_dims=[32, 16],
        dnn_dropout=0.1,
        temporal_hidden_dim=16,
        temporal_num_layers=1,
        temporal_bidirectional=False,
        temporal_dropout=0.1,
        temporal_type="lstm",
        use_sentiment=False,
        sentiment_cfg=None,
        fusion_hidden_dim=16
    )
    model = HybridStockModel(cfg)
    x = torch.randn(8, 30, 10)  # batch_size=8, seq_len=30, input_dim=10
    out = model(x_numeric=x)
    
    assert "price" in out
    assert "trend_logit" in out
    assert "confidence" in out
    assert out["price"].shape == (8,)

def test_advanced_hybrid_model_forward():
    cfg = AdvancedHybridConfig(
        numeric_input_dim=10,
        dnn_hidden_dims=[32, 16],
        dnn_dropout=0.1,
        temporal_hidden_dim=16,
        temporal_num_layers=1,
        temporal_bidirectional=False,
        temporal_dropout=0.1,
        temporal_type="lstm",
        enable_regime=True,
        enable_volatility=True,
        enable_momentum=True,
        enable_reversal=True,
        fusion_hidden_dim=16
    )
    model = AdvancedHybridModel(cfg)
    x = torch.randn(8, 30, 10)
    out = model(x_numeric=x)
    
    assert "price" in out
    assert "p_upside" in out
    assert "p_downside" in out
    assert "expected_volatility" in out
    assert "confidence" in out
    assert "regime_logits" in out
    assert "volatility_forecast" in out
    assert "momentum_score" in out
    assert "reversal_prob" in out
    assert out["price"].shape == (8,)
