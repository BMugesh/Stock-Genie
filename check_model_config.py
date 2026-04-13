#!/usr/bin/env python
"""Check the model checkpoint to understand what it was trained with."""
import os
import sys
import torch

os.chdir(r"f:\BALA-PRO\AI-DS-Pro\stockgenie\StockGenie")

try:
    print("=" * 70)
    print("Checking Model Checkpoint")
    print("=" * 70)
    
    checkpoint_path = "models/checkpoints/best_model.pt"
    
    if not os.path.exists(checkpoint_path):
        print(f"\n❌ Checkpoint not found at {checkpoint_path}")
        sys.exit(1)
    
    print(f"\n1. Loading checkpoint from {checkpoint_path}...")
    ckpt = torch.load(checkpoint_path, map_location="cpu")
    
    print("\n2. Checkpoint keys:")
    for key in ckpt.keys():
        if key != "model_state_dict":
            print(f"   - {key}: {type(ckpt[key])}")
    
    print("\n3. Model info:")
    numeric_input_dim = ckpt.get("numeric_input_dim")
    print(f"   numeric_input_dim: {numeric_input_dim}")
    
    config = ckpt.get("config", {})
    if config:
        print(f"   config keys: {list(config.keys())}")
    
    print("\n4. Model state dict keys (sample):")
    state_dict = ckpt.get("model_state_dict", {})
    for i, key in enumerate(list(state_dict.keys())[:5]):
        shape = state_dict[key].shape if hasattr(state_dict[key], 'shape') else "N/A"
        print(f"   - {key}: {shape}")
    
    print("\n" + "=" * 70)
    print(f"Model expects input dimension: {numeric_input_dim}")
    print("=" * 70)
    
except Exception as e:
    print(f"\n❌ ERROR: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)
