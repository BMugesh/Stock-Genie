"""Robust FastAPI training endpoints with recovery support.

Endpoints:
- POST /train_robust - Start training with recovery capability
- GET /train_status - Get current training status and history
- GET /train_history - Get complete training epoch history
- POST /train_resume - Resume interrupted training
- POST /train_reset - Reset training state
- GET /train_list - List all training jobs
"""

from fastapi import FastAPI, HTTPException, Query, Request, BackgroundTasks
from typing import Optional, Dict, Any

from api.core.config import logger
from api.services.robust_trainer import RobustTrainerService


def setup_robust_training_routes(app: FastAPI, data_service, limiter):
    """Add robust training endpoints to FastAPI app.
    
    Args:
        app: FastAPI application
        data_service: DataProviderService instance
        limiter: Slowapi rate limiter
    """
    
    trainer_service = RobustTrainerService(data_service)
    
    # Track background training tasks globally
    _active_trainings: Dict[str, bool] = {}
    
    # ──────────────────────────────────────────────────────────────────
    # Training Control Endpoints
    # ──────────────────────────────────────────────────────────────────
    
    @app.post("/train_robust")
    @limiter.limit("30/minute")
    async def train_robust(
        request: Request,
        symbol: str = Query(..., description="Stock symbol (e.g., AAPL)"),
        background_tasks: BackgroundTasks = None,
    ):
        """Start robust training with persistence and recovery.
        
        Features:
        - Persists state to disk
        - Can resume if interrupted
        - Tracks epoch metrics
        - Returns immediately, runs in background
        
        Args:
            symbol: Stock symbol to train
        
        Returns:
            Job ID and status URL for polling
        
        Example:
            POST /train_robust?symbol=AAPL
            Response: {
                "status": "started",
                "symbol": "AAPL",
                "job_id": "AAPL_1712400000",
                "status_url": "/train_status?symbol=AAPL"
            }
        """
        try:
            symbol = symbol.upper()
            
            # Check if training already running
            if _active_trainings.get(symbol):
                return {
                    "status": "already_running",
                    "symbol": symbol,
                    "message": f"Training already in progress for {symbol}",
                    "status_url": f"/train_status?symbol={symbol}",
                }
            
            # Check if can resume
            status = trainer_service.get_training_status(symbol)
            can_resume = status.get("can_resume", False)
            
            # Start training in background
            _active_trainings[symbol] = True
            
            def run_training():
                try:
                    trainer_service.train_model_robust(symbol, resume=can_resume)
                finally:
                    _active_trainings[symbol] = False
            
            if background_tasks:
                background_tasks.add_task(run_training)
            else:
                # Fallback: run synchronously
                import threading
                threading.Thread(target=run_training, daemon=True).start()
            
            logger.info(f"Started training for {symbol} (resume={can_resume})")
            
            return {
                "status": "started",
                "symbol": symbol,
                "resumed": can_resume,
                "message": f"Training started for {symbol}",
                "status_url": f"/train_status?symbol={symbol}",
                "history_url": f"/train_history?symbol={symbol}",
            }
        
        except Exception as e:
            logger.error(f"Error starting training: {e}")
            raise HTTPException(status_code=500, detail=str(e))
    
    # ──────────────────────────────────────────────────────────────────
    # Status & Monitoring Endpoints
    # ──────────────────────────────────────────────────────────────────
    
    @app.get("/train_status")
    @limiter.limit("120/minute")
    async def train_status(
        request: Request,
        symbol: str = Query(..., description="Stock symbol"),
    ) -> Dict[str, Any]:
        """Get current training status and recent epoch history.
        
        Allows frontend to reconnect after browser refresh.
        
        Returns:
            Current status, progress, error info, and last 10 epochs
        
        Example:
            GET /train_status?symbol=AAPL
            Response: {
                "symbol": "AAPL",
                "status": "running",
                "current_epoch": 25,
                "total_epochs": 50,
                "best_rmse": 2.541820,
                "best_epoch": 20,
                "error_message": null,
                "error_count": 0,
                "started_at": "2026-04-06T10:00:00.000000",
                "last_updated_at": "2026-04-06T10:15:00.000000",
                "can_resume": true,
                "recent_epochs": [
                    {
                        "epoch": 24,
                        "train_loss": 0.123456,
                        "val_rmse": 2.541820,
                        "duration_seconds": 12.34
                    }
                ]
            }
        """
        try:
            return trainer_service.get_training_status(symbol)
        except Exception as e:
            logger.error(f"Error getting training status: {e}")
            raise HTTPException(status_code=500, detail=str(e))
    
    @app.get("/train_history")
    @limiter.limit("60/minute")
    async def train_history(
        request: Request,
        symbol: str = Query(..., description="Stock symbol"),
        limit: int = Query(100, ge=1, le=1000, description="Max epochs to return"),
    ) -> Dict[str, Any]:
        """Get complete training epoch history for analysis.
        
        Useful for plotting training curves in frontend.
        
        Returns:
            All logged epochs (up to limit)
        
        Example:
            GET /train_history?symbol=AAPL&limit=50
            Response: {
                "symbol": "AAPL",
                "total_epochs_stored": 50,
                "epochs": [
                    {
                        "epoch": 1,
                        "timestamp": "2026-04-06T10:00:10.123456",
                        "train_loss": 0.543200,
                        "val_rmse": 5.123456,
                        "duration_seconds": 12.50
                    },
                    ...
                ]
            }
        """
        try:
            return trainer_service.get_training_history(symbol, limit=limit)
        except Exception as e:
            logger.error(f"Error getting training history: {e}")
            raise HTTPException(status_code=500, detail=str(e))
    
    @app.get("/train_list")
    @limiter.limit("60/minute")
    async def train_list(request: Request) -> Dict[str, Any]:
        """List all training jobs and their status.
        
        Useful for dashboard showing multiple training runs.
        
        Returns:
            Summary of all training jobs
        
        Example:
            GET /train_list
            Response: {
                "AAPL": {
                    "symbol": "AAPL",
                    "status": "completed",
                    "progress": "50/50",
                    "best_rmse": 2.541820,
                    ...
                },
                "MSFT": {
                    "symbol": "MSFT",
                    "status": "running",
                    "progress": "25/50",
                    ...
                }
            }
        """
        try:
            return trainer_service.list_all_trainings()
        except Exception as e:
            logger.error(f"Error listing trainings: {e}")
            raise HTTPException(status_code=500, detail=str(e))
    
    # ──────────────────────────────────────────────────────────────────
    # Recovery & Management Endpoints
    # ──────────────────────────────────────────────────────────────────
    
    @app.post("/train_resume")
    @limiter.limit("30/minute")
    async def train_resume(
        request: Request,
        symbol: str = Query(..., description="Stock symbol"),
        background_tasks: BackgroundTasks = None,
    ) -> Dict[str, Any]:
        """Resume interrupted training from checkpoint.
        
        Automatically called by /train_robust if training interrupted.
        Can be called manually to resume after error.
        
        Returns:
            Status and job info
        
        Example:
            POST /train_resume?symbol=AAPL
            Response: {
                "status": "resumed",
                "symbol": "AAPL",
                "from_checkpoint": 25,
                "status_url": "/train_status?symbol=AAPL"
            }
        """
        try:
            symbol = symbol.upper()
            
            if _active_trainings.get(symbol):
                return {
                    "status": "already_running",
                    "symbol": symbol,
                    "message": "Training already in progress",
                }
            
            # Verify resumable
            if not trainer_service.state_manager.can_resume(symbol):
                return {
                    "status": "not_resumable",
                    "symbol": symbol,
                    "message": "No checkpoint found. Start new training instead.",
                }
            
            checkpoint_epoch = trainer_service.state_manager.get_state(symbol).last_checkpoint_epoch
            
            # Start training in background with resume=True
            _active_trainings[symbol] = True
            
            def run_training():
                try:
                    trainer_service.train_model_robust(symbol, resume=True)
                finally:
                    _active_trainings[symbol] = False
            
            if background_tasks:
                background_tasks.add_task(run_training)
            else:
                import threading
                threading.Thread(target=run_training, daemon=True).start()
            
            logger.info(f"Resumed training for {symbol} from epoch {checkpoint_epoch}")
            
            return {
                "status": "resumed",
                "symbol": symbol,
                "from_checkpoint": checkpoint_epoch,
                "status_url": f"/train_status?symbol={symbol}",
            }
        
        except Exception as e:
            logger.error(f"Error resuming training: {e}")
            raise HTTPException(status_code=500, detail=str(e))
    
    @app.post("/train_reset")
    @limiter.limit("10/minute")
    async def train_reset(
        request: Request,
        symbol: str = Query(..., description="Stock symbol"),
    ) -> Dict[str, str]:
        """Reset training state and start fresh.
        
        Use this to abandon interrupted training and start over.
        Clears all history and checkpoints.
        
        Example:
            POST /train_reset?symbol=AAPL
            Response: {
                "status": "reset",
                "symbol": "AAPL",
                "message": "Training state reset. Ready to train."
            }
        """
        try:
            symbol = symbol.upper()
            
            if _active_trainings.get(symbol):
                return {
                    "status": "error",
                    "message": "Cannot reset while training is in progress",
                }
            
            result = trainer_service.reset_training(symbol)
            logger.info(f"Reset training state for {symbol}")
            
            return result
        
        except Exception as e:
            logger.error(f"Error resetting training: {e}")
            raise HTTPException(status_code=500, detail=str(e))
    
    # ──────────────────────────────────────────────────────────────────
    # Health Check Endpoint
    # ──────────────────────────────────────────────────────────────────
    
    @app.get("/train_health")
    @limiter.limit("60/minute")
    async def train_health(request: Request) -> Dict[str, Any]:
        """Check training system health.
        
        Returns:
            Health status and stats
        
        Example:
            GET /train_health
            Response: {
                "status": "healthy",
                "active_trainings": 1,
                "total_jobs": 3,
                "failed_jobs": 0,
                "pending_resume": 1
            }
        """
        try:
            states = trainer_service.list_all_trainings()
            
            from api.services.training_state_manager import TrainingStatus
            
            active = sum(1 for s in states.values() if s.get("status") == TrainingStatus.RUNNING.value)
            failed = sum(1 for s in states.values() if s.get("status") == TrainingStatus.FAILED.value)
            pending_resume = sum(1 for s in states.values() if s.get("resumable") and s.get("status") != TrainingStatus.COMPLETED.value)
            
            return {
                "status": "healthy",
                "active_trainings": active,
                "total_jobs": len(states),
                "completed_jobs": sum(1 for s in states.values() if s.get("status") == TrainingStatus.COMPLETED.value),
                "failed_jobs": failed,
                "pending_resume": pending_resume,
            }
        
        except Exception as e:
            logger.error(f"Error in health check: {e}")
            return {
                "status": "error",
                "message": str(e),
            }
    
    return trainer_service
