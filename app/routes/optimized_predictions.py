"""Optimized API endpoints with caching and fast inference."""

from fastapi import FastAPI, HTTPException, Query, Request
from app.services.prediction_optimizer import OptimizedPredictorService, OptimizedPredictionCache
from app.services.cache_manager import PredictionCacheManager, CachePrewarmer
from app.core.config import logger

# Initialize optimized services
optimized_cache = OptimizedPredictionCache(max_symbols=50, ttl_seconds=300)
prediction_cache_mgr = PredictionCacheManager(max_size=10000, default_ttl=300)


def setup_optimized_routes(app: FastAPI, data_service, original_limiter):
    """Add optimized prediction endpoints to the app."""
    
    optimized_predictor = OptimizedPredictorService(data_service, optimized_cache)
    cache_warmer = CachePrewarmer(optimized_predictor, prediction_cache_mgr)
    
    @app.on_event("startup")
    async def startup_warming():
        """Warm cache on startup with top symbols."""
        try:
            available = data_service.find_available_symbols()
            if available:
                logger.info(f"Pre-warming cache for top {min(5, len(available))} symbols...")
                cache_warmer.warm_all_symbols(available[:5])
        except Exception as e:
            logger.warning(f"Cache warming skipped: {e}")
    
    # Fast prediction endpoints - these replace the slower originals
    
    @app.get("/predict_latest_fast")
    @original_limiter.limit("120/minute")
    async def predict_latest_fast(request: Request, symbol: str = Query(default="AAPL")):
        """Ultra-fast prediction endpoint (<20ms)."""
        try:
            return optimized_predictor.predict_latest_fast(symbol)
        except Exception as e:
            logger.error(f"Fast prediction error: {e}")
            raise HTTPException(status_code=500, detail=str(e))
    
    @app.get("/daily_predictions_fast")
    @original_limiter.limit("60/minute")
    async def daily_predictions_fast(
        request: Request,
        symbol: str = Query(default="AAPL"),
        days: int = Query(default=30, ge=1, le=365),
    ):
        """Fast daily predictions with caching."""
        try:
            return optimized_predictor.predict_daily_fast(symbol.upper(), days)
        except Exception as e:
            logger.error(f"Daily prediction error: {e}")
            raise HTTPException(status_code=500, detail=str(e))
    
    @app.get("/hourly_predictions_fast")
    @original_limiter.limit("60/minute")
    async def hourly_predictions_fast(request: Request, symbol: str = Query(default="AAPL")):
        """Fast hourly predictions with caching."""
        try:
            return optimized_predictor.predict_hourly_fast(symbol.upper())
        except Exception as e:
            logger.error(f"Hourly prediction error: {e}")
            raise HTTPException(status_code=500, detail=str(e))
    
    @app.get("/cache_stats")
    async def get_cache_stats(request: Request):
        """Get cache performance metrics."""
        return {
            "prediction_cache": prediction_cache_mgr.get_stats(),
            "indicator_cache_size": len(optimized_cache._indicator_cache),
        }
    
    @app.post("/cache_warmup")
    @original_limiter.limit("10/minute")
    async def warmup_cache(request: Request, symbols: list = Query(default=None)):
        """Manually warm cache for specified symbols."""
        try:
            if symbols is None:
                symbols = data_service.find_available_symbols()[:5]
            
            cache_warmer.warm_all_symbols(symbols)
            return {"status": "warmed", "symbols": symbols}
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))
    
    @app.post("/cache_invalidate")
    async def invalidate_cache(request: Request, symbol: str = Query(...)):
        """Invalidate cache for a symbol (call after retraining)."""
        try:
            optimized_predictor.invalidate_cache(symbol)
            prediction_cache_mgr.invalidate_symbol(symbol)
            logger.info(f"Cache invalidated for {symbol}")
            return {"status": "invalidated", "symbol": symbol}
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))
    
    return optimized_predictor, prediction_cache_mgr
