"""
Health Check Endpoints

Provides /health and /health/detailed endpoints for monitoring.
"""

from typing import Optional
from fastapi import APIRouter, HTTPException, status
from app.services.health_monitor import (
    get_health_monitor,
    DatabaseHealthChecker,
    CacheHealthChecker,
    ExternalServicesHealthChecker
)
from config.logging import LoggerSetup


logger = LoggerSetup.get_logger("stockgenie.health")

router = APIRouter(tags=["health"])


@router.get("/health", tags=["monitoring"])
async def health_check():
    """
    Health check endpoint (lightweight)
    
    Used by load balancers and monitoring services.
    Returns quickly with overall status.
    
    Response: 200 OK if healthy, 503 Service Unavailable if down
    """
    monitor = get_health_monitor()
    status = monitor.get_health_status()
    
    if status["status"] == "unhealthy":
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Service unhealthy"
        )
    
    return status


@router.get("/health/ready", tags=["monitoring"])
async def readiness_check():
    """
    Readiness check - is service ready to accept traffic?
    
    Used during deployment to wait for service startup.
    Returns 200 when ready, 503 when not ready.
    """
    monitor = get_health_monitor()
    
    # Check minimum components
    required_components = ["database"]
    
    for component_name in required_components:
        if component_name not in monitor.components:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=f"Component {component_name} not initialized"
            )
    
    return {"status": "ready", "message": "Service ready for traffic"}


@router.get("/health/live", tags=["monitoring"])
async def liveness_check():
    """
    Liveness check - is service still running?
    
    Used by Kubernetes/container orchestration.
    Should return 200 if alive, 500 if dead.
    """
    monitor = get_health_monitor()
    status = monitor.get_health_status()
    
    # Check if process is still running
    return {
        "status": status["status"],
        "uptime_seconds": status["uptime_seconds"],
        "timestamp": status["timestamp"]
    }


@router.get("/health/detailed", tags=["monitoring"])
async def detailed_health_check():
    """
    Detailed health check (more expensive)
    
    Used for debugging and monitoring dashboards.
    Includes component status, system metrics, and external services.
    """
    monitor = get_health_monitor()
    
    # Run detailed checks
    db_health = DatabaseHealthChecker.check()
    monitor.set_component_status(
        db_health.name,
        db_health.status,
        db_health.message,
        db_health.details
    )
    
    cache_health = CacheHealthChecker.check()
    monitor.set_component_status(
        cache_health.name,
        cache_health.status,
        cache_health.message,
        cache_health.details
    )
    
    ext_health = await ExternalServicesHealthChecker.check()
    monitor.set_component_status(
        ext_health.name,
        ext_health.status,
        ext_health.message,
        ext_health.details
    )
    
    status = monitor.get_detailed_status()
    
    if status["status"] == "unhealthy":
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Service unhealthy"
        )
    
    return status


@router.get("/health/metrics", tags=["monitoring"])
async def metrics_endpoint():
    """
    System metrics (CPU, memory, disk)
    
    Lightweight metrics endpoint for monitoring.
    """
    monitor = get_health_monitor()
    monitor._update_metrics()
    
    if not monitor.metrics:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Metrics unavailable"
        )
    
    metrics = monitor.metrics.to_dict()
    
    # Add alerts if thresholds exceeded
    alerts = []
    if metrics["cpu_percent"] > 80:
        alerts.append(f"High CPU usage: {metrics['cpu_percent']}%")
    if metrics["memory_percent"] > 85:
        alerts.append(f"High memory usage: {metrics['memory_percent']}%")
    if metrics["disk_percent"] > 90:
        alerts.append(f"Low disk space: {metrics['disk_free_gb']:.1f}GB free")
    
    return {
        "metrics": metrics,
        "alerts": alerts,
        "status": "degraded" if alerts else "healthy"
    }


@router.get("/health/info", tags=["monitoring"])
async def info_endpoint():
    """
    Service information endpoint
    
    Returns version, environment, and configuration info.
    """
    from config.environment import get_config
    
    config = get_config()
    monitor = get_health_monitor()
    
    return {
        "service": "StockGenie",
        "version": "1.0.0",
        "environment": config.env.value,
        "debug": config.debug,
        "uptime_seconds": int((monitor.start_time).total_seconds()),
        "port": config.port,
        "workers": config.workers,
        "security": {
            "https_only": config.security.https_only,
            "rate_limiting_enabled": config.security.rate_limit_enabled,
            "cors_enabled": len(config.security.cors_origins) > 0,
            "api_key_required": config.security.require_api_key
        },
        "logging": {
            "level": config.logging.level,
            "file_logging_enabled": config.logging.log_to_file
        },
        "monitoring": {
            "error_tracking_enabled": config.monitoring.track_errors
        }
    }


def setup_health_routes(app):
    """Setup health check routes on FastAPI app"""
    app.include_router(router)
    logger.info("Health check routes registered")
