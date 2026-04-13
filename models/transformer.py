"""Transformer-based time series model for StockGenie.

Architecture: Encoder-only Transformer with learnable input projection,
sinusoidal + learnable positional encoding, multi-head self-attention,
and multi-step prediction heads for price, trend, and confidence.

Why Encoder-only (not Encoder-Decoder)?
- Stock price prediction is a sequence-to-vector (or sequence-to-short-sequence)
  task — we are NOT doing sequence-to-sequence translation.
- The encoder sees the full historical window and compresses it into rich
  contextual representations. A decoder adds complexity and requires teacher
  forcing, which can cause exposure-bias at inference time.
- For multi-step output (1–30 days), we use a direct multi-output projection
  head on top of the encoder CLS token, which is faster and more stable.

Key design decisions:
1. Input projection: Linear(feature_dim -> d_model) — maps raw features into
   a high-dimensional embedding space where attention operates efficiently.
2. Positional encoding: Sinusoidal base + learnable residual — captures both
   absolute temporal ordering and allows the model to learn dataset-specific
   temporal patterns.
3. Pre-LN (Pre-LayerNorm) Transformer blocks — more stable gradient flow vs
   post-LN, critical for financial time series which can have extreme values.
4. CLS token aggregation — a learnable [CLS] token attends to the full
   sequence, producing a single summary vector for prediction. This is better
   than mean-pooling because the model learns WHAT to aggregate.
5. Huber loss compatibility — price head outputs raw floats, enabling Huber
   loss in the trainer (more robust to price outliers than pure MSE).
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Dict, Optional, Tuple

import torch
import torch.nn as nn
import torch.nn.functional as F


# ─────────────────────────────── Config ────────────────────────────────

@dataclass
class TransformerConfig:
    """Full configuration for StockTransformer.

    All hyperparameters are documented with sensible defaults suitable for
    OHLCV + 28+ indicator sequences of length 30–60.
    """
    # Input
    numeric_input_dim: int = 32          # Number of input features (OHLCV + indicators)
    seq_len: int = 30                    # Input window size (timesteps)
    forecast_horizon: int = 1            # Number of future days to predict

    # Model dimensions
    d_model: int = 128                   # Transformer embedding dimension
    nhead: int = 8                       # Number of attention heads (d_model % nhead == 0)
    num_encoder_layers: int = 4          # Number of stacked Transformer encoder layers
    dim_feedforward: int = 512           # FFN inner dimension (typically 4 × d_model)
    dropout: float = 0.1                 # Dropout applied in attention and FFN

    # Positional encoding
    max_seq_len: int = 512               # Max supported sequence length for PE table
    learnable_pe: bool = True            # Add learnable PE on top of sinusoidal

    # Output heads
    use_multistep_head: bool = True      # If True, predict forecast_horizon prices at once
    fusion_hidden_dim: int = 256         # Hidden dim of prediction MLP heads

    # Regularisation
    attention_dropout: float = 0.05     # Extra dropout on attention weights


# ─────────────────────────────── Modules ───────────────────────────────

class SinusoidalPositionalEncoding(nn.Module):
    """Standard sinusoidal positional encoding (Vaswani et al. 2017).

    Generates encodings of shape (1, max_len, d_model) and registers them as
    a non-trainable buffer so they move to the correct device automatically.

    For financial data, the temporal position is especially important because
    recent timesteps should have higher influence on predictions. Sinusoidal
    PE gives the model an inductive bias about sequence order without
    increasing the parameter count.
    """

    def __init__(self, d_model: int, max_len: int = 512, dropout: float = 0.1) -> None:
        super().__init__()
        self.dropout = nn.Dropout(p=dropout)

        pe = torch.zeros(max_len, d_model)  # (max_len, d_model)
        position = torch.arange(0, max_len, dtype=torch.float).unsqueeze(1)  # (max_len, 1)
        div_term = torch.exp(
            torch.arange(0, d_model, 2, dtype=torch.float)
            * -(math.log(10000.0) / d_model)
        )  # (d_model/2,)

        pe[:, 0::2] = torch.sin(position * div_term)  # Even dimensions
        pe[:, 1::2] = torch.cos(position * div_term)  # Odd dimensions

        pe = pe.unsqueeze(0)  # (1, max_len, d_model)
        self.register_buffer("pe", pe)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        """Add positional encoding to input.

        Parameters
        ----------
        x : Tensor of shape (batch, seq_len, d_model)

        Returns
        -------
        Tensor of same shape with PE added.
        """
        seq_len = x.size(1)
        x = x + self.pe[:, :seq_len, :]  # type: ignore[index]
        return self.dropout(x)


class LearnablePositionalEncoding(nn.Module):
    """Learnable positional embedding added on top of sinusoidal PE.

    This allows the model to learn dataset-specific temporal patterns
    beyond what sinusoidal PE provides. Especially useful for financial data
    where weekly seasonality (5-day trading week) and monthly patterns matter.
    """

    def __init__(self, max_len: int, d_model: int, dropout: float = 0.05) -> None:
        super().__init__()
        self.embed = nn.Embedding(max_len, d_model)
        self.dropout = nn.Dropout(p=dropout)
        nn.init.normal_(self.embed.weight, mean=0.0, std=0.02)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        seq_len = x.size(1)
        positions = torch.arange(seq_len, device=x.device).unsqueeze(0)  # (1, seq_len)
        return self.dropout(x + self.embed(positions))


class PreLNEncoderLayer(nn.Module):
    """Pre-LN Transformer Encoder Layer (improved gradient stability).

    Standard PyTorch TransformerEncoderLayer applies LayerNorm AFTER the
    residual add. Pre-LN applies it BEFORE — this significantly improves
    training stability for deep networks and is now the recommended approach
    for time series models. Reference: 'On Layer Normalization in the
    Transformer Architecture' (Xiong et al., 2020).

    Components:
    - Multi-Head Self-Attention (MHSA) with optional attention weight capture
    - Position-wise Feed-Forward Network (FFN): Linear -> GELU -> Dropout -> Linear
    - Layer normalisation before each sub-layer (Pre-LN)
    - Residual connections around each sub-layer

    GELU activation (instead of ReLU) provides smoother gradient flow for
    financial data where feature values span multiple scales.
    """

    def __init__(
        self,
        d_model: int,
        nhead: int,
        dim_feedforward: int,
        dropout: float = 0.1,
        attention_dropout: float = 0.05,
    ) -> None:
        super().__init__()

        # Self-attention
        self.self_attn = nn.MultiheadAttention(
            embed_dim=d_model,
            num_heads=nhead,
            dropout=attention_dropout,
            batch_first=True,       # (batch, seq, d_model) — more intuitive
        )

        # Feed-forward network
        self.ffn = nn.Sequential(
            nn.Linear(d_model, dim_feedforward),
            nn.GELU(),
            nn.Dropout(dropout),
            nn.Linear(dim_feedforward, d_model),
            nn.Dropout(dropout),
        )

        # Pre-LN normalisations
        self.norm1 = nn.LayerNorm(d_model)
        self.norm2 = nn.LayerNorm(d_model)

        # Captured attention weights (set during forward if capture=True)
        self._last_attn_weights: Optional[torch.Tensor] = None

    def forward(
        self,
        x: torch.Tensor,
        src_key_padding_mask: Optional[torch.Tensor] = None,
        capture_attention: bool = False,
    ) -> torch.Tensor:
        """Forward pass with Pre-LN.

        Parameters
        ----------
        x : (batch, seq_len, d_model)
        src_key_padding_mask : optional (batch, seq_len) boolean mask
        capture_attention : if True, store attention weights for visualisation

        Returns
        -------
        (batch, seq_len, d_model)
        """
        # ── Sub-layer 1: Multi-Head Self-Attention ──
        residual = x
        x_norm = self.norm1(x)
        attn_out, attn_weights = self.self_attn(
            query=x_norm,
            key=x_norm,
            value=x_norm,
            key_padding_mask=src_key_padding_mask,
            need_weights=capture_attention,
            average_attn_weights=True,  # Average over heads → (batch, seq, seq)
        )
        if capture_attention:
            self._last_attn_weights = attn_weights.detach().cpu()

        x = residual + attn_out

        # ── Sub-layer 2: Feed-Forward Network ──
        residual = x
        x = residual + self.ffn(self.norm2(x))

        return x


class PredictionHead(nn.Module):
    """MLP prediction head for price, trend, and confidence.

    Uses a bottleneck MLP with GELU activations for smooth gradient flow.
    Separate output projections for each prediction target allow the model
    to learn independent representations for price magnitude, direction, and
    uncertainty.
    """

    def __init__(
        self,
        input_dim: int,
        hidden_dim: int,
        forecast_horizon: int,
        dropout: float = 0.1,
    ) -> None:
        super().__init__()
        self.forecast_horizon = forecast_horizon

        # Shared backbone (bottleneck MLP)
        self.backbone = nn.Sequential(
            nn.Linear(input_dim, hidden_dim),
            nn.GELU(),
            nn.Dropout(dropout),
            nn.Linear(hidden_dim, hidden_dim // 2),
            nn.GELU(),
            nn.Dropout(dropout),
        )

        backbone_out = hidden_dim // 2

        # Price regression: forecast_horizon outputs (multi-step)
        # Raw linear — Huber / MSE loss outside
        self.price_head = nn.Linear(backbone_out, forecast_horizon)

        # Trend classification: probability of UP move per horizon step
        # Raw logit — BCEWithLogitsLoss outside (numerically stable)
        self.trend_head = nn.Linear(backbone_out, forecast_horizon)

        # Confidence: scalar [0, 1] estimated uncertainty
        self.confidence_head = nn.Sequential(
            nn.Linear(backbone_out, 1),
            nn.Sigmoid(),
        )

    def forward(self, x: torch.Tensor) -> Dict[str, torch.Tensor]:
        """Forward pass.

        Parameters
        ----------
        x : (batch, input_dim) — typically the CLS token embedding

        Returns
        -------
        dict with:
        - "price"      : (batch,) if horizon==1, else (batch, horizon)
        - "trend_logit": same shape as price
        - "p_upside"   : same shape — sigmoid of trend_logit
        - "confidence" : (batch,)
        """
        h = self.backbone(x)

        price = self.price_head(h)           # (batch, horizon)
        trend_logit = self.trend_head(h)     # (batch, horizon)
        p_upside = torch.sigmoid(trend_logit)
        confidence = self.confidence_head(h).squeeze(-1)  # (batch,)

        # Squeeze horizon dim if single-step to maintain API compatibility
        if self.forecast_horizon == 1:
            price = price.squeeze(-1)            # (batch,)
            trend_logit = trend_logit.squeeze(-1)
            p_upside = p_upside.squeeze(-1)

        return {
            "price": price,
            "trend_logit": trend_logit,
            "p_upside": p_upside,
            "confidence": confidence,
        }


# ─────────────────────────── Main Model ────────────────────────────────

class StockTransformer(nn.Module):
    """Production-grade Encoder-only Transformer for stock price forecasting.

    Full forward pass:
    ┌─────────────────────────────────────────────────────────┐
    │ Input: (batch, seq_len, num_features)                   │
    │   → Input Projection: Linear → d_model                 │
    │   → Prepend learnable [CLS] token                      │
    │   → Sinusoidal PE + optional Learnable PE              │
    │   → N × PreLN Transformer Encoder Layers               │
    │   → Extract CLS token output → (batch, d_model)        │
    │   → Final LayerNorm                                     │
    │   → PredictionHead → {price, trend_logit, confidence}  │
    └─────────────────────────────────────────────────────────┘

    Attention Visualisation:
    Call model.get_attention_maps() after a forward pass with
    capture_attention=True to retrieve per-layer attention matrices.
    These can be plotted as heatmaps over (timestep × timestep) to
    understand which historical days the model focuses on.

    Feature Importance via Gradient Attribution:
    Use model.feature_importance(x) to compute input-gradient saliency scores,
    giving a ranking of which technical indicators drive predictions the most.
    """

    def __init__(self, cfg: TransformerConfig) -> None:
        super().__init__()
        self.cfg = cfg

        assert cfg.d_model % cfg.nhead == 0, (
            f"d_model ({cfg.d_model}) must be divisible by nhead ({cfg.nhead})"
        )

        # ── 1. Input Projection ─────────────────────────────────────────
        # Maps raw feature vectors to the Transformer's d_model space.
        # BN before projection helps normalise the highly varied financial features
        # (e.g., Volume is 1e6–1e9 while RSI is 0–100).
        self.input_bn = nn.BatchNorm1d(cfg.numeric_input_dim)
        self.input_proj = nn.Sequential(
            nn.Linear(cfg.numeric_input_dim, cfg.d_model),
            nn.GELU(),
            nn.Dropout(cfg.dropout),
        )

        # ── 2. CLS Token ────────────────────────────────────────────────
        # A learnable vector prepended to the sequence. The encoder computes
        # attention over all timesteps and updates the CLS token to aggregate
        # the most relevant information for prediction.
        self.cls_token = nn.Parameter(torch.zeros(1, 1, cfg.d_model))
        nn.init.trunc_normal_(self.cls_token, std=0.02)

        # ── 3. Positional Encoding ──────────────────────────────────────
        self.sinusoidal_pe = SinusoidalPositionalEncoding(
            d_model=cfg.d_model,
            max_len=cfg.max_seq_len,
            dropout=cfg.dropout,
        )
        self.learnable_pe: Optional[LearnablePositionalEncoding] = None
        if cfg.learnable_pe:
            self.learnable_pe = LearnablePositionalEncoding(
                max_len=cfg.max_seq_len,
                d_model=cfg.d_model,
                dropout=cfg.dropout / 2,
            )

        # ── 4. Transformer Encoder Stack ────────────────────────────────
        self.encoder_layers = nn.ModuleList([
            PreLNEncoderLayer(
                d_model=cfg.d_model,
                nhead=cfg.nhead,
                dim_feedforward=cfg.dim_feedforward,
                dropout=cfg.dropout,
                attention_dropout=cfg.attention_dropout,
            )
            for _ in range(cfg.num_encoder_layers)
        ])

        # Final LayerNorm after encoder (Pre-LN convention)
        self.final_norm = nn.LayerNorm(cfg.d_model)

        # ── 5. Prediction Head ──────────────────────────────────────────
        self.head = PredictionHead(
            input_dim=cfg.d_model,
            hidden_dim=cfg.fusion_hidden_dim,
            forecast_horizon=cfg.forecast_horizon,
            dropout=cfg.dropout,
        )

        # Weight initialisation
        self._init_weights()

    def _init_weights(self) -> None:
        """Initialise weights using Xavier/Kaiming for stable training start."""
        for name, p in self.named_parameters():
            if "weight" in name and p.dim() >= 2:
                nn.init.xavier_uniform_(p)
            elif "bias" in name:
                nn.init.zeros_(p)

    def forward(
        self,
        x_numeric: torch.Tensor,
        src_key_padding_mask: Optional[torch.Tensor] = None,
        capture_attention: bool = False,
    ) -> Dict[str, torch.Tensor]:
        """Full forward pass.

        Parameters
        ----------
        x_numeric : (batch, seq_len, num_features) — OHLCV + indicators
        src_key_padding_mask : optional (batch, seq_len+1) boolean mask for padding
        capture_attention : capture attention maps for visualisation

        Returns
        -------
        dict:
        - "price"      : predicted next closing price(s)
        - "trend_logit": raw logit for UP/DOWN prediction
        - "p_upside"   : sigmoid(trend_logit) — probability of upward move
        - "confidence" : scalar confidence in [0, 1]
        """
        batch_size, seq_len, num_features = x_numeric.shape

        # ── Step 1: Feature normalisation + projection ──────────────────
        # BatchNorm1d expects (batch, num_features) so we reshape
        x_flat = x_numeric.reshape(batch_size * seq_len, num_features)
        x_flat = self.input_bn(x_flat)
        x_flat = x_flat.reshape(batch_size, seq_len, num_features)

        # Project to d_model
        x = self.input_proj(x_flat)  # (batch, seq_len, d_model)

        # ── Step 2: Prepend CLS token ───────────────────────────────────
        cls_tokens = self.cls_token.expand(batch_size, -1, -1)  # (batch, 1, d_model)
        x = torch.cat([cls_tokens, x], dim=1)  # (batch, seq_len+1, d_model)

        # ── Step 3: Positional Encoding ─────────────────────────────────
        x = self.sinusoidal_pe(x)
        if self.learnable_pe is not None:
            x = self.learnable_pe(x)

        # ── Step 4: Transformer Encoder Layers ──────────────────────────
        for layer in self.encoder_layers:
            x = layer(
                x,
                src_key_padding_mask=src_key_padding_mask,
                capture_attention=capture_attention,
            )

        x = self.final_norm(x)  # (batch, seq_len+1, d_model)

        # ── Step 5: Extract CLS token for prediction ────────────────────
        cls_out = x[:, 0, :]  # (batch, d_model)

        # ── Step 6: Prediction heads ─────────────────────────────────────
        return self.head(cls_out)

    # ─────────── Attention Visualisation ────────────────────────────────

    def get_attention_maps(self) -> list[Optional[torch.Tensor]]:
        """Return attention weight tensors from the last forward pass.

        Must have called forward() with capture_attention=True first.

        Returns
        -------
        List of attention weight tensors, one per encoder layer.
        Each tensor has shape (batch, seq_len+1, seq_len+1).
        Index 0 = CLS token (most informative for interpretation).
        """
        return [
            layer._last_attn_weights
            for layer in self.encoder_layers
        ]

    def feature_importance(
        self,
        x: torch.Tensor,
        target: str = "price",
    ) -> torch.Tensor:
        """Compute input-gradient saliency for feature importance.

        Uses vanilla gradient attribution: computes ∂output/∂input, then
        takes the L2 norm across (batch, time) to get per-feature importance.

        This tells you which technical indicators (RSI, MACD, BB, etc.) are
        most influential for the model's predictions on a given input.

        Parameters
        ----------
        x : (batch, seq_len, num_features) — input to explain
        target : which head to compute gradients for ("price" or "p_upside")

        Returns
        -------
        importance : (num_features,) — importance score per input feature.
        """
        x = x.clone().requires_grad_(True)
        outputs = self.forward(x_numeric=x)
        out = outputs[target]

        # Sum over batch and horizon for scalar loss
        scalar = out.sum()
        scalar.backward()

        # Gradient magnitude: (batch, seq_len, num_features) → (num_features,)
        grad = x.grad  # (batch, seq_len, num_features)
        importance = grad.abs().mean(dim=(0, 1))  # (num_features,)

        return importance.detach()

    @property
    def num_parameters(self) -> int:
        """Total number of trainable parameters."""
        return sum(p.numel() for p in self.parameters() if p.requires_grad)


# ─────────────────────── Factory Helper ──────────────────────────

def build_stock_transformer(
    numeric_input_dim: int,
    seq_len: int = 30,
    forecast_horizon: int = 1,
    d_model: int = 128,
    nhead: int = 8,
    num_encoder_layers: int = 4,
    dim_feedforward: int = 512,
    dropout: float = 0.1,
    fusion_hidden_dim: int = 256,
    learnable_pe: bool = True,
) -> StockTransformer:
    """Convenience factory for building StockTransformer from primitives.

    Examples
    --------
    >>> model = build_stock_transformer(numeric_input_dim=32, seq_len=30)
    >>> print(f"Parameters: {model.num_parameters:,}")
    """
    cfg = TransformerConfig(
        numeric_input_dim=numeric_input_dim,
        seq_len=seq_len,
        forecast_horizon=forecast_horizon,
        d_model=d_model,
        nhead=nhead,
        num_encoder_layers=num_encoder_layers,
        dim_feedforward=dim_feedforward,
        dropout=dropout,
        fusion_hidden_dim=fusion_hidden_dim,
        learnable_pe=learnable_pe,
    )
    return StockTransformer(cfg)
