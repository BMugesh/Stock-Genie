import torch

ckpt = torch.load('models/checkpoints/best_model.pt', map_location='cpu')
print(f'numeric_input_dim: {ckpt.get("numeric_input_dim")}')
print(f'Keys: {list(ckpt.keys())}')
