"""Robust training service with failure recovery and persistence.

Features:
- State persistence across crashes/restarts
- Automatic error recovery
- Epoch-level logging
- Resume from checkpoints
- Production-safe error handling
"""

import logging
import torch
import numpy as np
from typing import Dict, Any, Optional, Tuple
from pathlib import Path

from app.core.config import ROOT_DIR, train_cfg, model_cfg, data_cfg, device, logger
from app.services.training_state_manager import TrainingStateManager, TrainingStatus
from data.data_loader import load_price_dataframe, train_val_test_split, create_dataloaders
from data.indicators import add_technical_indicators
from data.sequence_builder import build_sequences
from models.factory import build_hybrid_model
from utils.data_fetcher import fetch_and_save_stock_data
from metrics import aggregate_price_metrics

# State persistence directory
STATE_DIR = ROOT_DIR / ".training_states"
STATE_DIR.mkdir(parents=True, exist_ok=True)

# Global state manager (singleton)
_state_manager: Optional[TrainingStateManager] = None


def get_state_manager() -> TrainingStateManager:
    """Get or create global training state manager."""
    global _state_manager
    if _state_manager is None:
        _state_manager = TrainingStateManager(STATE_DIR)
    return _state_manager


class RobustTrainerService:
    """Training service with failure recovery and persistence.
    
    Features:
    - Persists training state to disk
    - Recovers from crashes via checkpoint resume
    - Tracks epoch-level metrics
    - Handles network/browser refresh
    - Production-safe error handling
    """

    def __init__(self, data_service):
        """Initialize robust trainer.
        
        Args:
            data_service: DataProviderService for data loading
        """
        self.data_service = data_service
        self.state_manager = get_state_manager()
        self.logger = logger
    
    def get_training_status(self, symbol: str) -> Dict[str, Any]:
        """Get current training status and history.
        
        Allows frontend to reconnect after refresh.
        """
        symbol = symbol.upper()
        state = self.state_manager.get_state(symbol)
        
        if not state:
            return {
                "symbol": symbol,
                "status": "idle",
                "message": "No training in progress",
            }
        
        # Last 10 epochs for frontend display
        recent_logs = state.epoch_logs[-10:] if state.epoch_logs else []
        
        return {
            "symbol": symbol,
            "status": state.status.value,
            "current_epoch": state.current_epoch,
            "total_epochs": state.total_epochs,
            "best_rmse": round(state.best_val_rmse, 6) if state.best_val_rmse != float("inf") else None,
            "best_epoch": state.best_epoch,
            "error_message": state.error_message,
            "error_count": state.error_count,
            "started_at": state.started_at,
            "last_updated_at": state.last_updated_at,
            "completed_at": state.completed_at,
            "can_resume": state.resumable,
            "recent_epochs": [
                {
                    "epoch": log.epoch,
                    "train_loss": round(log.train_loss, 6),
                    "val_loss": round(log.val_loss, 6),
                    "val_rmse": round(log.val_rmse, 6),
                    "duration_seconds": round(log.duration_seconds, 2),
                }
                for log in recent_logs
            ],
        }
    
    def get_training_history(self, symbol: str, limit: int = 100) -> Dict[str, Any]:
        """Get complete training history (all epochs).
        
        Useful for detailed analysis and charts.
        """
        symbol = symbol.upper()
        state = self.state_manager.get_state(symbol)
        
        if not state or not state.epoch_logs:
            return {"symbol": symbol, "epochs": []}
        
        # Return latest N epochs
        logs = state.epoch_logs[-limit:]
        
        return {
            "symbol": symbol,
            "total_epochs_stored": len(state.epoch_logs),
            "epochs": [
                {
                    "epoch": log.epoch,
                    "timestamp": log.timestamp,
                    "train_loss": round(log.train_loss, 6),
                    "val_loss": round(log.val_loss, 6),
                    "val_rmse": round(log.val_rmse, 6),
                    "learning_rate": log.learning_rate,
                    "duration_seconds": round(log.duration_seconds, 2),
                }
                for log in logs
            ],
        }
    
    def train_model_robust(
        self,
        symbol: str,
        resume: bool = False,
    ) -> Dict[str, Any]:
        """Train model with full error recovery.
        
        Args:
            symbol: Stock symbol (e.g., "AAPL")
            resume: If True, resume from last checkpoint
        
        Returns:
            Training result with status and metrics
        """
        symbol = symbol.upper()
        
        try:
            # Initialize or get training state
            num_epochs = int(train_cfg.get("num_epochs", 50))
            state = self.state_manager.create_or_get_state(symbol, num_epochs)
            
            # Check if we can/should resume
            should_resume = resume and self.state_manager.can_resume(symbol)
            if should_resume:
                self.logger.info(f"Resuming training for {symbol} from checkpoint")
                state.status = TrainingStatus.RECOVERING
                start_epoch = state.last_checkpoint_epoch
            else:
                self.logger.info(f"Starting new training for {symbol}")
                self.state_manager.start_training(symbol, num_epochs)
                start_epoch = 0
            
            # Load/prepare data
            self.logger.info(f"Loading data for {symbol}")
            csv_path = self.data_service.get_csv_path(symbol)
            if not csv_path.is_file():
                self.logger.info(f"Fetching data for {symbol}")
                fetch_and_save_stock_data(symbol, csv_path, period="5y")
            
            df = load_price_dataframe(str(csv_path))
            
            features_cfg = data_cfg.get("features", {})
            if bool(features_cfg.get("use_technical_indicators", True)):
                df = add_technical_indicators(df)
            
            window_size = int(features_cfg.get("window_size", 30))
            forecast_horizon = int(features_cfg.get("forecast_horizon", 1))
            
            numeric_cols = [c for c in df.columns if np.issubdtype(df[c].dtype, np.number)]
            if not numeric_cols:
                raise ValueError("No numeric feature columns found")
            
            # Build sequences
            X, y_price, y_trend = build_sequences(
                df,
                feature_columns=tuple(numeric_cols),
                window_size=window_size,
                forecast_horizon=forecast_horizon,
            )
            
            # Split and load
            splits = train_val_test_split(
                X, y_price, y_trend,
                val_ratio=float(train_cfg.get("val_split", 0.15)),
                test_ratio=float(train_cfg.get("test_split", 0.1)),
            )
            loaders = create_dataloaders(
                splits,
                batch_size=int(train_cfg.get("batch_size", 32)),
                num_workers=int(train_cfg.get("num_workers", 0)),
            )
            
            train_loader, val_loader, _ = loaders
            numeric_input_dim = splits.X_train.shape[-1]
            
            # Build or load model
            self.logger.info(f"Building model for {symbol}")
            model = build_hybrid_model(model_cfg, numeric_input_dim=numeric_input_dim).to(device)
            
            checkpoint_path = self.data_service.get_checkpoint_path(symbol)
            
            # Resume from checkpoint if applicable
            if should_resume and checkpoint_path.is_file():
                try:
                    ckpt = torch.load(checkpoint_path, map_location=device)
                    model.load_state_dict(ckpt["model_state_dict"])
                    self.logger.info(f"Loaded checkpoint for {symbol} at epoch {start_epoch}")
                except Exception as e:
                    self.logger.warning(f"Failed to load checkpoint: {e}. Starting fresh.")
                    start_epoch = 0
            
            # Setup training
            optimizer = torch.optim.AdamW(
                model.parameters(),
                lr=float(train_cfg.get("learning_rate", 0.0005)),
                weight_decay=float(train_cfg.get("weight_decay", 0.00005)),
            )
            
            criterion_price = torch.nn.MSELoss()
            criterion_trend = torch.nn.BCEWithLogitsLoss()
            
            # Training loop
            state.status = TrainingStatus.RUNNING
            best_val_rmse = state.best_val_rmse if state.best_val_rmse != float("inf") else float("inf")
            
            for epoch in range(start_epoch + 1, num_epochs + 1):
                try:
                    # Training phase
                    model.train()
                    epoch_loss = 0.0
                    num_batches = 0
                    
                    for x, yp, yt in train_loader:
                        x, yp, yt = x.to(device), yp.to(device), yt.to(device)
                        
                        optimizer.zero_grad()
                        outputs = model(x_numeric=x)
                        loss = (
                            0.01 * criterion_price(outputs["price"], yp) +
                            criterion_trend(
                                outputs.get("trend_logit", outputs.get("p_upside")),
                                yt
                            )
                        )
                        loss.backward()
                        torch.nn.utils.clip_grad_norm_(model.parameters(), max_norm=1.0)
                        optimizer.step()
                        
                        epoch_loss += loss.item() * x.size(0)
                        num_batches += 1
                    
                    train_loss = epoch_loss / len(train_loader.dataset)
                    
                    # Validation phase
                    model.eval()
                    all_y_true, all_y_pred = [], []
                    
                    with torch.no_grad():
                        for x, yp, yt in val_loader:
                            x, yp = x.to(device), yp.to(device)
                            outputs = model(x_numeric=x)
                            all_y_true.append(yp)
                            all_y_pred.append(outputs["price"])
                    
                    if all_y_true:
                        metrics = aggregate_price_metrics(
                            torch.cat(all_y_true),
                            torch.cat(all_y_pred),
                        )
                        val_rmse = metrics.get("rmse", 0.0)
                    else:
                        val_rmse = 0.0
                    
                    # Save best checkpoint
                    if val_rmse < best_val_rmse:
                        best_val_rmse = val_rmse
                        self._save_checkpoint(symbol, epoch, model, numeric_input_dim, checkpoint_path)
                    
                    # Log epoch progress
                    self.state_manager.log_epoch(
                        symbol=symbol,
                        epoch=epoch,
                        train_loss=train_loss,
                        val_loss=0.0,
                        val_rmse=val_rmse,
                        learning_rate=float(train_cfg.get("learning_rate", 0.0005)),
                        duration_seconds=0.0,  # Would need timer for accuracy
                    )
                    
                    self.logger.info(
                        f"{symbol} Epoch {epoch}/{num_epochs}: "
                        f"train_loss={train_loss:.6f}, val_rmse={val_rmse:.6f}"
                    )
                    
                except Exception as e:
                    # Handle epoch error
                    self.logger.error(f"Error in epoch {epoch}: {e}")
                    self.state_manager.mark_error(symbol, f"Epoch {epoch} error: {str(e)}")
                    
                    # Continue to next epoch if possible
                    continue
            
            # Mark as completed
            self.state_manager.mark_completed(symbol)
            self.logger.info(f"Training completed for {symbol}")
            
            return {
                "status": "success",
                "symbol": symbol,
                "message": f"Training completed for {symbol}",
                "best_rmse": round(best_val_rmse, 6),
                "epochs_completed": num_epochs,
            }
        
        except Exception as e:
            # Fatal error
            error_msg = str(e)
            self.logger.error(f"Fatal training error for {symbol}: {error_msg}")
            self.state_manager.mark_error(symbol, error_msg)
            
            return {
                "status": "error",
                "symbol": symbol,
                "message": error_msg,
                "can_resume": self.state_manager.can_resume(symbol),
            }
    
    def _save_checkpoint(
        self,
        symbol: str,
        epoch: int,
        model: torch.nn.Module,
        numeric_input_dim: int,
        checkpoint_path: Path,
    ) -> None:
        """Save model checkpoint and record in state."""
        try:
            from api.core.config import load_config
            
            torch.save(
                {
                    "model_state_dict": model.state_dict(),
                    "config": load_config().raw,
                    "numeric_input_dim": int(numeric_input_dim),
                    "epoch": epoch,
                },
                checkpoint_path,
            )
            
            # Record checkpoint in state
            self.state_manager.save_checkpoint(
                symbol=symbol,
                epoch=epoch,
                checkpoint_path=str(checkpoint_path),
            )
            
            self.logger.info(f"Saved checkpoint for {symbol} at epoch {epoch}")
        except Exception as e:
            self.logger.error(f"Failed to save checkpoint: {e}")
    
    def list_all_trainings(self) -> Dict[str, Dict[str, Any]]:
        """Get status of all training jobs."""
        return self.state_manager.get_all_states()
    
    def reset_training(self, symbol: str) -> Dict[str, str]:
        """Reset training state (for restarting)."""
        symbol = symbol.upper()
        self.state_manager.reset_training(symbol)
        self.logger.info(f"Reset training state for {symbol}")
        return {
            "status": "reset",
            "symbol": symbol,
            "message": f"Training state reset for {symbol}. Ready to train.",
        }
