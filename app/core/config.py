import os
import logging
from pathlib import Path
from fastapi import HTTPException, Security
from fastapi.security import APIKeyHeader
from utils.config import ROOT_DIR as PROJECT_ROOT, load_config
from utils.seed import get_device

# Root directory of the project
ROOT_DIR = PROJECT_ROOT

# Load configuration
cfg = load_config()
train_cfg = cfg.training
model_cfg = cfg.model
data_cfg = cfg.data

# Device configuration
device = get_device(str(train_cfg.get("device", "cuda_if_available")))

# Logging config
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(module)s:%(funcName)s:%(lineno)d - %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("stockgenie")

# Security configuration
API_KEY_NAME = "X-API-Key"
api_key_header = APIKeyHeader(name=API_KEY_NAME, auto_error=False)

# If STOCKGENIE_API_KEY is not set in the environment, run in DEV mode
# (training endpoints are open). Set the env var in production to lock them down.
_CONFIGURED_API_KEY: str | None = os.environ.get("STOCKGENIE_API_KEY")
_DEV_MODE = _CONFIGURED_API_KEY is None

if _DEV_MODE:
    logger.warning(
        "STOCKGENIE_API_KEY is not set — running in DEV MODE. "
        "Training endpoints are open. Set this env var before deploying to production."
    )


def get_api_key(api_key_header: str = Security(api_key_header)):
    # Dev mode: no key required
    if _DEV_MODE:
        return "dev"

    # Production: key must be present and correct
    if not api_key_header or api_key_header != _CONFIGURED_API_KEY:
        raise HTTPException(status_code=401, detail="Invalid API Key")
    return api_key_header
