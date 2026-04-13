import torch

ckpt = torch.load('models/checkpoints/best_model.pt', map_location='cpu')
print(f'Checkpoint keys: {list(ckpt.keys())}')
print(f'numeric_input_dim: {ckpt.get("numeric_input_dim")}')
if 'config' in ckpt:
    print(f'Config: {ckpt["config"]}')
