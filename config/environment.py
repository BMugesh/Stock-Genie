"""
Environment Configuration Management

Handles dev/prod configuration with environment variables and validation.
"""

import os
from enum import Enum
from pathlib import Path
from dataclasses import dataclass
from typing import Optional


class Environment(Enum):
    """Deployment environments"""
    DEV = "dev"
    STAGING = "staging"
    PROD = "prod"


@dataclass
class SecurityConfig:
    """Security settings"""
    # HTTPS
    https_only: bool = False
    hsts_max_age: int = 31536000  # 1 year
    
    # Rate limiting
    rate_limit_enabled: bool = True
    rate_limit_per_minute: int = 60
    rate_limit_burst: int = 10
    
    # CORS
    cors_origins: list = None
    allow_credentials: bool = True
    allow_methods: list = None
    allow_headers: list = None
    
    # API Keys
    require_api_key: bool = False
    api_key_header: str = "X-API-Key"
    
    def __post_init__(self):
        if self.cors_origins is None:
            self.cors_origins = ["*"]
        if self.allow_methods is None:
            self.allow_methods = ["GET", "POST", "PUT", "DELETE", "OPTIONS"]
        if self.allow_headers is None:
            self.allow_headers = ["*"]


@dataclass
class LoggingConfig:
    """Logging settings"""
    # Level
    level: str = "INFO"
    
    # File logging
    log_to_file: bool = True
    log_dir: Path = None
    log_file: str = "stockgenie.log"
    max_log_size_mb: int = 100
    backup_count: int = 5
    
    # Format
    log_format: str = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    
    # Features
    log_requests: bool = False
    log_database: bool = False
    log_errors_to_file: bool = True
    
    def __post_init__(self):
        if self.log_dir is None:
            self.log_dir = Path(__file__).parent.parent / "logs"
        self.log_dir.mkdir(parents=True, exist_ok=True)


@dataclass
class MonitoringConfig:
    """Monitoring settings"""
    # Health checks
    health_check_interval: int = 60  # seconds
    
    # Metrics
    collect_metrics: bool = True
    metrics_port: int = 8001
    
    # Error tracking
    track_errors: bool = False
    error_tracking_dsn: Optional[str] = None  # Sentry DSN
    
    # Performance
    slow_request_threshold: float = 1.0  # seconds


@dataclass
class DatabaseConfig:
    """Database settings"""
    url: str = "sqlite:///./stockgenie.db"
    echo: bool = False  # Log SQL queries
    pool_size: int = 5


@dataclass
class AppConfig:
    """Main application configuration"""
    # Environment
    env: Environment = Environment.DEV
    debug: bool = False
    
    # Server
    host: str = "0.0.0.0"
    port: int = 8000
    workers: int = 4
    
    # Paths
    project_root: Path = None
    data_dir: Path = None
    models_dir: Path = None
    
    # Timeouts
    request_timeout: int = 300  # seconds
    training_timeout: int = 3600  # seconds
    
    # Sub-configs
    security: SecurityConfig = None
    logging: LoggingConfig = None
    monitoring: MonitoringConfig = None
    database: DatabaseConfig = None
    
    def __post_init__(self):
        if self.project_root is None:
            self.project_root = Path(__file__).parent.parent
        
        if self.data_dir is None:
            self.data_dir = self.project_root / "data"
        
        if self.models_dir is None:
            self.models_dir = self.project_root / "models"
        
        if self.security is None:
            self.security = SecurityConfig()
        
        if self.logging is None:
            self.logging = LoggingConfig()
        
        if self.monitoring is None:
            self.monitoring = MonitoringConfig()
        
        if self.database is None:
            self.database = DatabaseConfig()
        
        # Set environment-specific defaults
        if self.env == Environment.PROD:
            self.debug = False
            self.security.https_only = True
            self.security.require_api_key = True
            self.logging.level = "WARNING"
            self.monitoring.track_errors = True
            self.workers = max(2, os.cpu_count() or 4)
        
        elif self.env == Environment.STAGING:
            self.debug = False
            self.security.https_only = True
            self.logging.level = "INFO"
            self.monitoring.track_errors = True
            self.workers = 2
        
        else:  # DEV
            self.debug = True
            self.security.https_only = False
            self.logging.level = "DEBUG"
            self.monitoring.track_errors = False
            self.workers = 1


def load_config() -> AppConfig:
    """
    Load configuration from environment variables and create AppConfig
    
    Environment Variables:
        STOCKGENIE_ENV: Environment (dev/staging/prod)
        STOCKGENIE_DEBUG: Debug mode (true/false)
        STOCKGENIE_HOST: Server host (default: 0.0.0.0)
        STOCKGENIE_PORT: Server port (default: 8000)
        STOCKGENIE_WORKERS: Number of workers (default: CPU count)
        STOCKGENIE_DB_URL: Database URL
        STOCKGENIE_LOG_LEVEL: Logging level (DEBUG/INFO/WARNING/ERROR)
        STOCKGENIE_LOG_TO_FILE: Log to file (true/false)
        STOCKGENIE_RATE_LIMIT: Rate limit per minute (default: 60)
        STOCKGENIE_HTTPS_ONLY: HTTPS enforcement (true/false)
        STOCKGENIE_API_KEY_REQUIRED: Require API key (true/false)
        STOCKGENIE_CORS_ORIGINS: CORS origins (comma-separated)
        SENTRY_DSN: Sentry error tracking DSN
    
    Returns:
        AppConfig: Configuration object
    """
    # Get environment
    env_str = os.getenv("STOCKGENIE_ENV", "dev").lower()
    try:
        env = Environment[env_str.upper()]
    except KeyError:
        env = Environment.DEV
    
    # Create base config
    config = AppConfig(env=env)
    
    # Override with environment variables
    if os.getenv("STOCKGENIE_DEBUG"):
        config.debug = os.getenv("STOCKGENIE_DEBUG").lower() == "true"
    
    if os.getenv("STOCKGENIE_HOST"):
        config.host = os.getenv("STOCKGENIE_HOST")
    
    if os.getenv("STOCKGENIE_PORT"):
        config.port = int(os.getenv("STOCKGENIE_PORT"))
    
    if os.getenv("STOCKGENIE_WORKERS"):
        config.workers = int(os.getenv("STOCKGENIE_WORKERS"))
    
    if os.getenv("STOCKGENIE_DB_URL"):
        config.database.url = os.getenv("STOCKGENIE_DB_URL")
    
    if os.getenv("STOCKGENIE_LOG_LEVEL"):
        config.logging.level = os.getenv("STOCKGENIE_LOG_LEVEL").upper()
    
    if os.getenv("STOCKGENIE_LOG_TO_FILE"):
        config.logging.log_to_file = os.getenv("STOCKGENIE_LOG_TO_FILE").lower() == "true"
    
    if os.getenv("STOCKGENIE_RATE_LIMIT"):
        config.security.rate_limit_per_minute = int(os.getenv("STOCKGENIE_RATE_LIMIT"))
    
    if os.getenv("STOCKGENIE_HTTPS_ONLY"):
        config.security.https_only = os.getenv("STOCKGENIE_HTTPS_ONLY").lower() == "true"
    
    if os.getenv("STOCKGENIE_API_KEY_REQUIRED"):
        config.security.require_api_key = os.getenv("STOCKGENIE_API_KEY_REQUIRED").lower() == "true"
    
    if os.getenv("STOCKGENIE_CORS_ORIGINS"):
        origins_str = os.getenv("STOCKGENIE_CORS_ORIGINS")
        config.security.cors_origins = [o.strip() for o in origins_str.split(",")]
    
    if os.getenv("SENTRY_DSN"):
        config.monitoring.error_tracking_dsn = os.getenv("SENTRY_DSN")
    
    return config


# Global config instance
_config: Optional[AppConfig] = None


def get_config() -> AppConfig:
    """Get global configuration instance"""
    global _config
    if _config is None:
        _config = load_config()
    return _config


def reset_config():
    """Reset global configuration (for testing)"""
    global _config
    _config = None
