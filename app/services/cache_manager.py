"""Advanced backend caching strategy with TTL, invalidation, and warming."""

from datetime import datetime, timedelta
from typing import Any, Dict, Optional, Callable
import hashlib
import json
from functools import wraps
import threading
import logging

logger = logging.getLogger(__name__)


class CacheEntry:
    """Single cache entry with TTL and metadata."""
    
    def __init__(self, value: Any, ttl_seconds: int = 300):
        self.value = value
        self.created_at = datetime.now()
        self.ttl_seconds = ttl_seconds
        self.hits = 0
        self.last_accessed = self.created_at
    
    def is_expired(self) -> bool:
        """Check if entry has expired."""
        age = (datetime.now() - self.created_at).total_seconds()
        return age > self.ttl_seconds
    
    def access(self) -> Any:
        """Access entry and update stats."""
        self.hits += 1
        self.last_accessed = datetime.now()
        return self.value
    
    def get_stats(self) -> dict:
        """Get cache entry statistics."""
        return {
            "hits": self.hits,
            "age_seconds": (datetime.now() - self.created_at).total_seconds(),
            "expires_in_seconds": max(0, self.ttl_seconds - (datetime.now() - self.created_at).total_seconds()),
        }


class AdvancedCacheManager:
    """Thread-safe cache with TTL, warming, and metrics."""
    
    def __init__(self, max_size: int = 1000, default_ttl: int = 300):
        self._cache: Dict[str, CacheEntry] = {}
        self._max_size = max_size
        self._default_ttl = default_ttl
        self._lock = threading.RLock()
        self._stats = {"hits": 0, "misses": 0, "evictions": 0}
    
    def _make_key(self, namespace: str, *args, **kwargs) -> str:
        """Generate cache key from namespace and arguments."""
        key_data = {
            "namespace": namespace,
            "args": args,
            "kwargs": {k: v for k, v in sorted(kwargs.items())},
        }
        key_str = json.dumps(key_data, sort_keys=True, default=str)
        return hashlib.md5(key_str.encode()).hexdigest()
    
    def set(self, key: str, value: Any, ttl: Optional[int] = None) -> None:
        """Set cache value with optional TTL override."""
        with self._lock:
            ttl = ttl or self._default_ttl
            
            # Evict if at capacity
            if len(self._cache) >= self._max_size and key not in self._cache:
                self._evict_lru()
            
            self._cache[key] = CacheEntry(value, ttl)
    
    def get(self, key: str) -> Optional[Any]:
        """Get cache value if exists and not expired."""
        with self._lock:
            if key not in self._cache:
                self._stats["misses"] += 1
                return None
            
            entry = self._cache[key]
            if entry.is_expired():
                del self._cache[key]
                self._stats["misses"] += 1
                return None
            
            self._stats["hits"] += 1
            return entry.access()
    
    def delete(self, key: str) -> None:
        """Delete cache entry."""
        with self._lock:
            self._cache.pop(key, None)
    
    def clear(self) -> None:
        """Clear all cache entries."""
        with self._lock:
            self._cache.clear()
            self._stats["evictions"] = 0
    
    def _evict_lru(self) -> None:
        """Evict least recently used entry."""
        if not self._cache:
            return
        
        lru_key = min(self._cache.keys(), 
                     key=lambda k: self._cache[k].last_accessed)
        del self._cache[lru_key]
        self._stats["evictions"] += 1
    
    def get_stats(self) -> dict:
        """Get cache statistics."""
        with self._lock:
            total_requests = self._stats["hits"] + self._stats["misses"]
            hit_rate = (self._stats["hits"] / total_requests * 100) if total_requests > 0 else 0
            
            return {
                "size": len(self._cache),
                "max_size": self._max_size,
                "hits": self._stats["hits"],
                "misses": self._stats["misses"],
                "hit_rate_percent": round(hit_rate, 2),
                "evictions": self._stats["evictions"],
                "total_requests": total_requests,
            }
    
    def get_entry_stats(self, key: str) -> Optional[dict]:
        """Get stats for a specific entry."""
        with self._lock:
            entry = self._cache.get(key)
            if entry:
                return entry.get_stats()
            return None


class PredictionCacheManager(AdvancedCacheManager):
    """Specialized cache manager for predictions."""
    
    def cache_prediction(self, symbol: str, timeframe: str, prediction: dict, ttl: int = 300) -> None:
        """Cache a prediction with structured key."""
        key = self._make_key("prediction", symbol, timeframe)
        self.set(key, prediction, ttl)
    
    def get_prediction(self, symbol: str, timeframe: str) -> Optional[dict]:
        """Retrieve cached prediction."""
        key = self._make_key("prediction", symbol, timeframe)
        return self.get(key)
    
    def cache_indicators(self, symbol: str, indicators: dict, ttl: int = 600) -> None:
        """Cache computed indicators (longer TTL as they're stable)."""
        key = self._make_key("indicators", symbol)
        self.set(key, indicators, ttl)
    
    def get_indicators(self, symbol: str) -> Optional[dict]:
        """Retrieve cached indicators."""
        key = self._make_key("indicators", symbol)
        return self.get(key)
    
    def invalidate_symbol(self, symbol: str) -> None:
        """Invalidate all cache entries for a symbol."""
        with self._lock:
            # Pattern match keys containing the symbol
            keys_to_delete = [k for k in self._cache.keys() if symbol in k]
            for key in keys_to_delete:
                del self._cache[key]
            logger.info(f"Invalidated {len(keys_to_delete)} cache entries for {symbol}")


def cached_prediction(timeframe_key: str, ttl: int = 300):
    """Decorator to cache prediction results.
    
    Usage:
        @cached_prediction("daily_30", ttl=300)
        def predict_daily(symbol: str, days: int):
            ...
    """
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(self, symbol: str, *args, **kwargs):
            cache_mgr = getattr(self, '_cache_manager', None)
            if cache_mgr is None:
                return func(self, symbol, *args, **kwargs)
            
            # Try to get from cache
            cached_result = cache_mgr.get_prediction(symbol, timeframe_key)
            if cached_result is not None:
                logger.debug(f"Cache hit: {symbol} {timeframe_key}")
                return cached_result
            
            # Compute and cache
            result = func(self, symbol, *args, **kwargs)
            cache_mgr.cache_prediction(symbol, timeframe_key, result, ttl)
            logger.debug(f"Cache miss: {symbol} {timeframe_key} - stored")
            return result
        
        return wrapper
    return decorator


class CachePrewarmer:
    """Pre-warm cache with predictions for fast initial loads."""
    
    def __init__(self, prediction_service, cache_mgr: PredictionCacheManager):
        self.prediction_service = prediction_service
        self.cache_mgr = cache_mgr
    
    def warm_symbol(self, symbol: str, timeframes: list = None) -> None:
        """Pre-compute and cache predictions for a symbol."""
        if timeframes is None:
            timeframes = ["daily_5", "daily_30", "hourly"]
        
        logger.info(f"Warming cache for {symbol}")
        
        try:
            # Pre-compute daily predictions
            if "daily_5" in timeframes:
                self.prediction_service.predict_daily_fast(symbol, 5)
            
            if "daily_30" in timeframes:
                self.prediction_service.predict_daily_fast(symbol, 30)
            
            # Pre-compute hourly
            if "hourly" in timeframes:
                self.prediction_service.predict_hourly_fast(symbol)
            
            logger.info(f"Cache warming complete for {symbol}")
        except Exception as e:
            logger.error(f"Error warming cache for {symbol}: {e}")
    
    def warm_all_symbols(self, symbols: list) -> None:
        """Warm cache for multiple symbols."""
        for symbol in symbols:
            self.warm_symbol(symbol)


# Global cache instance
_global_cache = PredictionCacheManager(max_size=10000, default_ttl=300)


def get_cache_manager() -> PredictionCacheManager:
    """Get the global cache manager instance."""
    return _global_cache
