"""
Centralized Logging Configuration

Sets up logging for both file and console output with proper formatting.
"""

import logging
import logging.handlers
from pathlib import Path
from typing import Optional
from config.environment import get_config


class LoggerSetup:
    """Centralized logger configuration"""
    
    _loggers = {}
    
    @staticmethod
    def setup_root_logger() -> logging.Logger:
        """
        Configure root logger with file and console handlers
        
        Returns:
            logging.Logger: Configured root logger
        """
        config = get_config()
        
        # Get or create root logger
        logger = logging.getLogger("stockgenie")
        logger.setLevel(getattr(logging, config.logging.level))
        
        # Clear existing handlers to avoid duplicates
        logger.handlers.clear()
        
        # Create formatters
        detailed_formatter = logging.Formatter(
            fmt="%(asctime)s - %(name)s - %(levelname)s - [%(filename)s:%(lineno)d] - %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S"
        )
        
        simple_formatter = logging.Formatter(
            fmt="%(asctime)s - %(levelname)s - %(message)s",
            datefmt="%H:%M:%S"
        )
        
        # Console handler (always enabled)
        console_handler = logging.StreamHandler()
        console_handler.setLevel(
            logging.DEBUG if config.debug else getattr(logging, config.logging.level)
        )
        console_handler.setFormatter(detailed_formatter if config.debug else simple_formatter)
        logger.addHandler(console_handler)
        
        # File handler (if enabled)
        if config.logging.log_to_file:
            log_file = config.logging.log_dir / config.logging.log_file
            
            # Rotating file handler (rotate based on size)
            file_handler = logging.handlers.RotatingFileHandler(
                filename=log_file,
                maxBytes=config.logging.max_log_size_mb * 1024 * 1024,
                backupCount=config.logging.backup_count
            )
            file_handler.setLevel(getattr(logging, config.logging.level))
            file_handler.setFormatter(detailed_formatter)
            logger.addHandler(file_handler)
        
        LoggerSetup._loggers["root"] = logger
        return logger
    
    @staticmethod
    def get_logger(name: str) -> logging.Logger:
        """
        Get a named logger
        
        Args:
            name: Logger name (typically __name__)
        
        Returns:
            logging.Logger: Named logger
        """
        if name not in LoggerSetup._loggers:
            parent_logger = LoggerSetup.get_logger("stockgenie")
            logger = parent_logger.getChild(name.replace("stockgenie.", ""))
            LoggerSetup._loggers[name] = logger
        
        return LoggerSetup._loggers[name]


class RequestLogger:
    """Log HTTP requests and responses"""
    
    @staticmethod
    def log_request(method: str, path: str, status_code: int, duration_ms: float):
        """Log HTTP request"""
        logger = LoggerSetup.get_logger("stockgenie.http")
        
        # Color code status
        if status_code < 400:
            msg = f"✓ {method:6} {path:40} {status_code} ({duration_ms:.1f}ms)"
        elif status_code < 500:
            msg = f"⚠ {method:6} {path:40} {status_code} ({duration_ms:.1f}ms)"
        else:
            msg = f"✗ {method:6} {path:40} {status_code} ({duration_ms:.1f}ms)"
        
        logger.info(msg)


class ErrorLogger:
    """Log errors with context"""
    
    @staticmethod
    def log_error(error: Exception, context: str = "", level: str = "ERROR"):
        """
        Log error with traceback
        
        Args:
            error: Exception to log
            context: Additional context information
            level: Logging level (ERROR, WARNING, CRITICAL)
        """
        logger = LoggerSetup.get_logger("stockgenie.error")
        log_func = getattr(logger, level.lower())
        
        msg = f"{context}: {type(error).__name__}: {str(error)}"
        log_func(msg, exc_info=True)
    
    @staticmethod
    def log_training_error(symbol: str, epoch: int, error: Exception):
        """Log training-specific errors"""
        logger = LoggerSetup.get_logger("stockgenie.training")
        msg = f"Training error for {symbol} at epoch {epoch}: {type(error).__name__}: {str(error)}"
        logger.error(msg, exc_info=True)


class DatabaseLogger:
    """Log database operations (if enabled)"""
    
    @staticmethod
    def log_query(query: str, duration_ms: float):
        """Log database query"""
        config = get_config()
        if not config.logging.log_database:
            return
        
        logger = LoggerSetup.get_logger("stockgenie.database")
        if duration_ms > 100:
            logger.warning(f"Slow query ({duration_ms:.1f}ms): {query[:100]}...")
        else:
            logger.debug(f"Query ({duration_ms:.1f}ms): {query[:100]}...")


class PerformanceLogger:
    """Log performance metrics"""
    
    @staticmethod
    def log_slow_operation(operation: str, duration_ms: float):
        """Log slow operations"""
        config = get_config()
        if duration_ms > config.monitoring.slow_request_threshold * 1000:
            logger = LoggerSetup.get_logger("stockgenie.performance")
            logger.warning(f"Slow operation: {operation} ({duration_ms:.1f}ms)")


# Initialize logger on import
logger = LoggerSetup.setup_root_logger()


def get_logger(name: str) -> logging.Logger:
    """Convenience function to get logger"""
    return LoggerSetup.get_logger(name)
