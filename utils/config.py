"""Configuration loading utilities for StockGenie.

Provides helpers to load the main training/deployment configuration and
path configuration from YAML files.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict

import yaml


ROOT_DIR = Path(__file__).resolve().parents[1]
CONFIGS_DIR = ROOT_DIR / "configs"


@dataclass
class Config:
    raw: Dict[str, Any]

    @property
    def project(self) -> Dict[str, Any]:
        return self.raw.get("project", {})

    @property
    def data(self) -> Dict[str, Any]:
        return self.raw.get("data", {})

    @property
    def model(self) -> Dict[str, Any]:
        return self.raw.get("model", {})

    @property
    def training(self) -> Dict[str, Any]:
        return self.raw.get("training", {})

    @property
    def evaluation(self) -> Dict[str, Any]:
        return self.raw.get("evaluation", {})

    @property
    def api(self) -> Dict[str, Any]:
        return self.raw.get("api", {})

    @property
    def frontend(self) -> Dict[str, Any]:
        return self.raw.get("frontend", {})


@dataclass
class Paths:
    raw: Dict[str, Any]

    @property
    def data_dir(self) -> Path:
        return ROOT_DIR / self.raw.get("data_dir", "data")

    @property
    def models_dir(self) -> Path:
        return ROOT_DIR / self.raw.get("models_dir", "models")

    @property
    def logs_dir(self) -> Path:
        return ROOT_DIR / self.raw.get("logs_dir", "logs")

    @property
    def configs_dir(self) -> Path:
        return ROOT_DIR / self.raw.get("configs_dir", "configs")

    @property
    def artifacts_dir(self) -> Path:
        return ROOT_DIR / self.raw.get("artifacts_dir", "artifacts")


def _load_yaml(path: Path) -> Dict[str, Any]:
    if not path.is_file():
        raise FileNotFoundError(f"YAML file not found: {path}")
    with path.open("r", encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def load_config(config_name: str = "config.yaml") -> Config:
    path = CONFIGS_DIR / config_name
    data = _load_yaml(path)
    return Config(raw=data)


def load_paths(paths_name: str = "paths.yaml") -> Paths:
    path = CONFIGS_DIR / paths_name
    data = _load_yaml(path)
    return Paths(raw=data)
