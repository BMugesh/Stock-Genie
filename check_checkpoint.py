#!/usr/bin/env python3
"""Check what the model checkpoint contains."""

import sys
import os
import torch

os.chdir(os.path.dirname(__file__))
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

try:
    from StockGenie.utils.config import ROOT_DIR
    
    checkpoint_path = ROOT_DIR / "models" / "checkpoints" / "best_model.pt"
    
    print(f"[CHECK] Loading checkpoint from: {checkpoint_path}")
    print(f"[CHECK] File exists: {checkpoint_path.exists()}")
    
    if checkpoint_path.exists():
        ckpt = torch.load(checkpoint_path, map_location="cpu")
        
        print(f"\n[CHECKPOINT CONTENTS]")
        print(f"Keys in checkpoint: {list(ckpt.keys())}")
        
        if "numeric_input_dim" in ckpt:
            print(f"Numeric input dim: {ckpt['numeric_input_dim']}")
        
        if "config" in ckpt:
            print(f"Config available: {list(ckpt['config'].keys())}")
        
        # Check model state dict for weight shapes
        if "model_state_dict" in ckpt:
            state = ckpt["model_state_dict"]
            print(f"\nFirst few model layers:")
            for k in list(state.keys())[:5]:
                print(f"  {k}: {state[k].shape}")
                
except Exception as e:
    import traceback
    print(f"[ERROR] {type(e).__name__}: {e}")
    traceback.print_exc()
