"""Reproducibility and device utilities for StockGenie."""

from __future__ import annotations

import os
import random
from dataclasses import dataclass

import numpy as np
import torch


def set_global_seed(seed: int) -> None:
    """Set random seeds for Python, NumPy, and PyTorch."""

    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)

    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)

    os.environ["PYTHONHASHSEED"] = str(seed)


@dataclass
class DeviceConfig:
    device_str: str

    @property
    def torch_device(self) -> torch.device:
        if self.device_str == "cuda_if_available":
            return torch.device("cuda" if torch.cuda.is_available() else "cpu")
        return torch.device(self.device_str)


def get_device(device_str: str = "cuda_if_available") -> torch.device:
    """Return an appropriate torch.device based on the config string."""

    return DeviceConfig(device_str=device_str).torch_device
