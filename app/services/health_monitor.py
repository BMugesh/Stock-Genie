"""
Health Monitoring and System Status Tracking

Provides system health checks and detailed status information.
"""

import os
import psutil
import threading
from typing import Dict, Any, Optional
from datetime import datetime
from dataclasses import dataclass, asdict, field
from enum import Enum
from config.environment import get_config
from config.logging import LoggerSetup


logger = LoggerSetup.get_logger("stockgenie.health")


class HealthStatus(Enum):
    """Health status levels"""
    HEALTHY = "healthy"
    DEGRADED = "degraded"
    UNHEALTHY = "unhealthy"


@dataclass
class ComponentHealth:
    """Health information for a single component"""
    name: str
    status: HealthStatus
    message: str = ""
    details: Dict[str, Any] = field(default_factory=dict)
    timestamp: datetime = field(default_factory=datetime.utcnow)
    
    def to_dict(self) -> dict:
        """Convert to dictionary"""
        return {
            "name": self.name,
            "status": self.status.value,
            "message": self.message,
            "details": self.details,
            "timestamp": self.timestamp.isoformat()
        }


@dataclass
class SystemMetrics:
    """System resource metrics"""
    cpu_percent: float
    memory_percent: float
    memory_mb: float
    disk_percent: float
    disk_free_gb: float
    uptime_seconds: int
    timestamp: datetime = field(default_factory=datetime.utcnow)
    
    def to_dict(self) -> dict:
        """Convert to dictionary"""
        return asdict(self)


class HealthMonitor:
    """Monitor system and component health"""
    
    def __init__(self):
        self.components: Dict[str, ComponentHealth] = {}
        self.metrics: Optional[SystemMetrics] = None
        self.start_time = datetime.utcnow()
        self._lock = threading.RLock()
        self._update_metrics()
    
    def register_component(self, name: str):
        """Register a component for health monitoring"""
        with self._lock:
            self.components[name] = ComponentHealth(
                name=name,
                status=HealthStatus.HEALTHY,
                message="Initialized"
            )
            logger.debug(f"Registered component for health monitoring: {name}")
    
    def set_component_status(
        self,
        name: str,
        status: HealthStatus,
        message: str = "",
        details: Optional[Dict[str, Any]] = None
    ):
        """Update component health status"""
        with self._lock:
            if name not in self.components:
                self.register_component(name)
            
            self.components[name] = ComponentHealth(
                name=name,
                status=status,
                message=message,
                details=details or {}
            )
            
            if status != HealthStatus.HEALTHY:
                logger.warning(f"Component {name} status: {status.value} - {message}")
    
    def _update_metrics(self):
        """Update system metrics"""
        try:
            # CPU
            cpu_percent = psutil.cpu_percent(interval=1)
            
            # Memory
            memory = psutil.virtual_memory()
            memory_mb = memory.used / 1024 / 1024
            
            # Disk
            disk = psutil.disk_usage("/")
            disk_free_gb = disk.free / 1024 / 1024 / 1024
            
            # Uptime
            uptime_seconds = int((datetime.utcnow() - self.start_time).total_seconds())
            
            with self._lock:
                self.metrics = SystemMetrics(
                    cpu_percent=cpu_percent,
                    memory_percent=memory.percent,
                    memory_mb=memory_mb,
                    disk_percent=disk.percent,
                    disk_free_gb=disk_free_gb,
                    uptime_seconds=uptime_seconds
                )
        
        except Exception as e:
            logger.error(f"Failed to update metrics: {e}")
    
    def get_health_status(self) -> Dict[str, Any]:
        """
        Get overall health status
        
        Returns:
            Dictionary with health status and details
        """
        self._update_metrics()
        config = get_config()
        
        with self._lock:
            # Determine overall status
            component_statuses = [c.status for c in self.components.values()]
            
            if any(s == HealthStatus.UNHEALTHY for s in component_statuses):
                overall_status = HealthStatus.UNHEALTHY
            elif any(s == HealthStatus.DEGRADED for s in component_statuses):
                overall_status = HealthStatus.DEGRADED
            else:
                overall_status = HealthStatus.HEALTHY
            
            # Check system resources
            system_warnings = []
            if self.metrics.cpu_percent > 80:
                system_warnings.append(f"High CPU: {self.metrics.cpu_percent}%")
            if self.metrics.memory_percent > 85:
                system_warnings.append(f"High Memory: {self.metrics.memory_percent}%")
            if self.metrics.disk_percent > 90:
                system_warnings.append(f"Low Disk Space: {self.metrics.disk_free_gb:.1f}GB free")
        
        return {
            "status": overall_status.value,
            "timestamp": datetime.utcnow().isoformat(),
            "version": "1.0.0",
            "environment": config.env.value,
            "debug": config.debug,
            "components": [c.to_dict() for c in self.components.values()],
            "metrics": self.metrics.to_dict() if self.metrics else {},
            "warnings": system_warnings,
            "uptime_seconds": int((datetime.utcnow() - self.start_time).total_seconds())
        }
    
    def get_detailed_status(self) -> Dict[str, Any]:
        """Get detailed health information"""
        base_status = self.get_health_status()
        
        with self._lock:
            base_status["component_count"] = len(self.components)
            base_status["components_by_status"] = {
                HealthStatus.HEALTHY.value: len([c for c in self.components.values() if c.status == HealthStatus.HEALTHY]),
                HealthStatus.DEGRADED.value: len([c for c in self.components.values() if c.status == HealthStatus.DEGRADED]),
                HealthStatus.UNHEALTHY.value: len([c for c in self.components.values() if c.status == HealthStatus.UNHEALTHY])
            }
        
        return base_status


class DatabaseHealthChecker:
    """Check database health"""
    
    @staticmethod
    def check() -> ComponentHealth:
        """Check database connectivity and perform basic query"""
        try:
            # Try to import and check database
            # This is a placeholder - implement based on your DB
            import sqlite3
            conn = sqlite3.connect(":memory:")
            cursor = conn.cursor()
            cursor.execute("SELECT 1")
            conn.close()
            
            return ComponentHealth(
                name="database",
                status=HealthStatus.HEALTHY,
                message="Database connection OK"
            )
        except Exception as e:
            logger.error(f"Database health check failed: {e}")
            return ComponentHealth(
                name="database",
                status=HealthStatus.UNHEALTHY,
                message=f"Database error: {str(e)}"
            )


class CacheHealthChecker:
    """Check cache/Redis health"""
    
    @staticmethod
    def check() -> ComponentHealth:
        """Check cache health"""
        try:
            import redis
            redis_url = os.getenv("REDIS_URL", "redis://localhost:6379")
            redis_client = redis.from_url(redis_url)
            redis_client.ping()
            
            return ComponentHealth(
                name="cache",
                status=HealthStatus.HEALTHY,
                message="Cache connection OK"
            )
        except Exception as e:
            logger.debug(f"Cache not available: {e}")
            return ComponentHealth(
                name="cache",
                status=HealthStatus.DEGRADED,
                message="Cache unavailable (optional)"
            )


class ExternalServicesHealthChecker:
    """Check external service health"""
    
    @staticmethod
    async def check() -> ComponentHealth:
        """Check external services (API dependencies)"""
        try:
            import aiohttp
            async with aiohttp.ClientSession() as session:
                # Check example external service
                endpoints = [
                    ("Finance API", "https://finance.yahoo.com"),
                ]
                
                for name, url in endpoints:
                    try:
                        async with session.get(url, timeout=aiohttp.ClientTimeout(total=5)) as resp:
                            if resp.status >= 500:
                                return ComponentHealth(
                                    name="external_services",
                                    status=HealthStatus.DEGRADED,
                                    message=f"{name} returning {resp.status}"
                                )
                    except Exception as e:
                        logger.warning(f"External service check failed for {name}: {e}")
                
                return ComponentHealth(
                    name="external_services",
                    status=HealthStatus.HEALTHY,
                    message="External services OK"
                )
        except Exception as e:
            logger.error(f"External services health check error: {e}")
            return ComponentHealth(
                name="external_services",
                status=HealthStatus.DEGRADED,
                message="Unable to verify external services"
            )


# Global health monitor instance
_health_monitor: Optional[HealthMonitor] = None


def get_health_monitor() -> HealthMonitor:
    """Get or create global health monitor"""
    global _health_monitor
    if _health_monitor is None:
        _health_monitor = HealthMonitor()
        # Register default components
        _health_monitor.register_component("database")
        _health_monitor.register_component("cache")
        _health_monitor.register_component("external_services")
    
    return _health_monitor
