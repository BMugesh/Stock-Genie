"""Persistent training state management with failure recovery.

Provides:
- State persistence (JSON + checkpoint)
- Error recovery and resume capability
- Epoch-level logging and history
- Thread-safe operations
"""

import json
import logging
import threading
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, asdict, field
from enum import Enum

logger = logging.getLogger(__name__)


class TrainingStatus(str, Enum):
    """Training job status codes."""
    IDLE = "idle"
    PENDING = "pending"  # Queued to start
    RUNNING = "running"
    PAUSED = "paused"
    COMPLETED = "completed"
    FAILED = "failed"
    RECOVERING = "recovering"  # Resuming from checkpoint


@dataclass
class EpochLog:
    """Single epoch training log entry."""
    epoch: int
    timestamp: str
    train_loss: float
    val_loss: float = 0.0
    val_rmse: float = 0.0
    learning_rate: float = 0.0
    duration_seconds: float = 0.0
    notes: str = ""

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class TrainingState:
    """Complete training job state."""
    symbol: str
    status: TrainingStatus = TrainingStatus.IDLE
    
    # Progress
    current_epoch: int = 0
    total_epochs: int = 0
    
    # Metrics
    best_val_rmse: float = float("inf")
    best_epoch: int = 0
    
    # Timing
    started_at: Optional[str] = None
    last_updated_at: Optional[str] = None
    completed_at: Optional[str] = None
    
    # Error handling
    error_message: Optional[str] = None
    error_count: int = 0
    
    # Checkpoint info
    checkpoint_path: Optional[str] = None
    checkpoint_epoch: int = 0
    
    # Detailed logs
    epoch_logs: List[EpochLog] = field(default_factory=list)
    
    # Resume info
    resumable: bool = False
    last_checkpoint_epoch: int = 0

    def to_dict(self) -> dict:
        """Convert to JSON-serializable dict."""
        return {
            "symbol": self.symbol,
            "status": self.status.value,
            "current_epoch": self.current_epoch,
            "total_epochs": self.total_epochs,
            "best_val_rmse": self.best_val_rmse,
            "best_epoch": self.best_epoch,
            "started_at": self.started_at,
            "last_updated_at": self.last_updated_at,
            "completed_at": self.completed_at,
            "error_message": self.error_message,
            "error_count": self.error_count,
            "checkpoint_path": self.checkpoint_path,
            "checkpoint_epoch": self.checkpoint_epoch,
            "epoch_logs": [log.to_dict() for log in self.epoch_logs],
            "resumable": self.resumable,
            "last_checkpoint_epoch": self.last_checkpoint_epoch,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "TrainingState":
        """Restore from JSON dict."""
        data_copy = data.copy()
        # Convert status string back to enum
        if isinstance(data_copy.get("status"), str):
            data_copy["status"] = TrainingStatus(data_copy["status"])
        # Restore epoch logs
        epoch_logs = data_copy.pop("epoch_logs", [])
        data_copy["epoch_logs"] = [
            EpochLog(**log) for log in epoch_logs
        ]
        return cls(**data_copy)


class TrainingStateManager:
    """Manages persistent training state with recovery.
    
    Features:
    - Persists state to disk (JSON)
    - Maintains checkpoint metadata
    - Tracks epoch-level history
    - Thread-safe operations
    - Failure detection and recovery support
    """

    def __init__(self, state_dir: Path):
        """Initialize state manager.
        
        Args:
            state_dir: Directory for storing training state files
        """
        self.state_dir = state_dir
        self.state_dir.mkdir(parents=True, exist_ok=True)
        
        self._states: Dict[str, TrainingState] = {}
        self._lock = threading.RLock()
        
        # Load existing states
        self._load_all_states()
    
    def _get_state_file(self, symbol: str) -> Path:
        """Get path to state file for symbol."""
        return self.state_dir / f"{symbol.upper()}_training_state.json"
    
    def _load_all_states(self) -> None:
        """Load all saved training states from disk."""
        for state_file in self.state_dir.glob("*_training_state.json"):
            try:
                with open(state_file, "r") as f:
                    data = json.load(f)
                    state = TrainingState.from_dict(data)
                    self._states[state.symbol] = state
                    logger.info(f"Loaded training state for {state.symbol}: {state.status.value}")
            except Exception as e:
                logger.error(f"Failed to load state from {state_file}: {e}")
    
    def _save_state(self, symbol: str) -> None:
        """Persist state to disk."""
        if symbol not in self._states:
            return
        
        state_file = self._get_state_file(symbol)
        try:
            with open(state_file, "w") as f:
                json.dump(self._states[symbol].to_dict(), f, indent=2)
        except Exception as e:
            logger.error(f"Failed to save state for {symbol}: {e}")
    
    def create_or_get_state(self, symbol: str, total_epochs: int) -> TrainingState:
        """Create new training state or get existing."""
        with self._lock:
            symbol = symbol.upper()
            
            if symbol not in self._states:
                state = TrainingState(symbol=symbol, total_epochs=total_epochs)
                self._states[symbol] = state
            
            return self._states[symbol]
    
    def get_state(self, symbol: str) -> Optional[TrainingState]:
        """Get training state for symbol."""
        with self._lock:
            return self._states.get(symbol.upper())
    
    def start_training(self, symbol: str, total_epochs: int) -> TrainingState:
        """Mark training as started."""
        with self._lock:
            symbol = symbol.upper()
            state = self.create_or_get_state(symbol, total_epochs)
            
            state.status = TrainingStatus.RUNNING
            state.started_at = datetime.now().isoformat()
            state.last_updated_at = state.started_at
            state.current_epoch = 0
            state.error_message = None
            state.error_count = 0
            
            self._save_state(symbol)
            return state
    
    def log_epoch(
        self,
        symbol: str,
        epoch: int,
        train_loss: float,
        val_loss: float = 0.0,
        val_rmse: float = 0.0,
        learning_rate: float = 0.0,
        duration_seconds: float = 0.0,
    ) -> None:
        """Log epoch completion."""
        with self._lock:
            symbol = symbol.upper()
            if symbol not in self._states:
                return
            
            state = self._states[symbol]
            
            # Update progress
            state.current_epoch = epoch
            state.last_updated_at = datetime.now().isoformat()
            
            # Track best validation metric
            if val_rmse > 0 and val_rmse < state.best_val_rmse:
                state.best_val_rmse = val_rmse
                state.best_epoch = epoch
            
            # Add epoch log
            log = EpochLog(
                epoch=epoch,
                timestamp=state.last_updated_at,
                train_loss=train_loss,
                val_loss=val_loss,
                val_rmse=val_rmse,
                learning_rate=learning_rate,
                duration_seconds=duration_seconds,
            )
            state.epoch_logs.append(log)
            
            # Keep only last 100 logs to limit file size
            if len(state.epoch_logs) > 100:
                state.epoch_logs = state.epoch_logs[-100:]
            
            self._save_state(symbol)
    
    def save_checkpoint(
        self,
        symbol: str,
        epoch: int,
        checkpoint_path: str,
    ) -> None:
        """Record successful checkpoint."""
        with self._lock:
            symbol = symbol.upper()
            if symbol not in self._states:
                return
            
            state = self._states[symbol]
            state.checkpoint_epoch = epoch
            state.checkpoint_path = checkpoint_path
            state.last_checkpoint_epoch = epoch
            state.resumable = True  # Can resume from this checkpoint
            state.last_updated_at = datetime.now().isoformat()
            
            self._save_state(symbol)
    
    def mark_error(self, symbol: str, error_message: str) -> None:
        """Record training error."""
        with self._lock:
            symbol = symbol.upper()
            if symbol not in self._states:
                return
            
            state = self._states[symbol]
            state.error_message = error_message
            state.error_count += 1
            state.last_updated_at = datetime.now().isoformat()
            
            # Mark as recoverable if we have a checkpoint
            if state.resumable and state.error_count <= 3:
                state.status = TrainingStatus.RECOVERING
            else:
                state.status = TrainingStatus.FAILED
            
            self._save_state(symbol)
    
    def mark_completed(self, symbol: str) -> None:
        """Mark training as completed."""
        with self._lock:
            symbol = symbol.upper()
            if symbol not in self._states:
                return
            
            state = self._states[symbol]
            state.status = TrainingStatus.COMPLETED
            state.completed_at = datetime.now().isoformat()
            state.last_updated_at = state.completed_at
            
            self._save_state(symbol)
    
    def reset_training(self, symbol: str) -> TrainingState:
        """Reset training state (for restart)."""
        with self._lock:
            symbol = symbol.upper()
            
            if symbol in self._states:
                old_state = self._states[symbol]
                total_epochs = old_state.total_epochs
            else:
                total_epochs = 100
            
            state = TrainingState(
                symbol=symbol,
                total_epochs=total_epochs,
                status=TrainingStatus.IDLE,
            )
            self._states[symbol] = state
            self._save_state(symbol)
            
            return state
    
    def get_all_states(self) -> Dict[str, Dict]:
        """Get summary of all training states."""
        with self._lock:
            return {
                symbol: state.to_dict()
                for symbol, state in self._states.items()
            }
    
    def get_stats_summary(self, symbol: str) -> Dict[str, Any]:
        """Get summary statistics for training."""
        with self._lock:
            symbol = symbol.upper()
            state = self._states.get(symbol)
            
            if not state:
                return {"error": "No training state found"}
            
            elapsed = None
            if state.started_at:
                start = datetime.fromisoformat(state.started_at)
                end = datetime.fromisoformat(state.last_updated_at or state.started_at)
                elapsed = (end - start).total_seconds()
            
            return {
                "symbol": symbol,
                "status": state.status.value,
                "progress": f"{state.current_epoch}/{state.total_epochs}",
                "best_rmse": round(state.best_val_rmse, 6),
                "best_epoch": state.best_epoch,
                "elapsed_seconds": elapsed,
                "error_count": state.error_count,
                "resumable": state.resumable,
                "last_checkpoint_epoch": state.last_checkpoint_epoch,
            }
    
    def can_resume(self, symbol: str) -> bool:
        """Check if training can be resumed."""
        with self._lock:
            state = self._states.get(symbol.upper())
            return bool(state and state.resumable and state.checkpoint_path)
    
    def get_resume_checkpoint(self, symbol: str) -> Optional[str]:
        """Get checkpoint path for resuming training."""
        with self._lock:
            state = self._states.get(symbol.upper())
            if state and state.resumable:
                return state.checkpoint_path
            return None
