"""Automatic failure recovery and system restart handling.

Provides:
- Automatic checkpoint-based recovery on startup
- Pending training detection
- Recovery status endpoints
- Safe restart procedures
"""

import logging
from pathlib import Path
from typing import List, Dict, Any

from api.core.config import logger
from api.services.training_state_manager import TrainingStateManager, TrainingStatus

logger_recovery = logging.getLogger(__name__)


class RecoveryManager:
    """Manages recovery of interrupted training jobs.
    
    Handles:
    - Detection of incomplete training on startup
    - Automatic checkpoint-based recovery
    - User-driven manual recovery
    - Safety checks before resume
    """
    
    def __init__(self, state_manager: TrainingStateManager):
        """Initialize recovery manager.
        
        Args:
            state_manager: TrainingStateManager instance
        """
        self.state_manager = state_manager
    
    def get_recoverable_jobs(self) -> List[str]:
        """Find all training jobs that can be recovered.
        
        Returns:
            List of symbols with resumable training
        """
        all_states = self.state_manager._states
        
        recoverable = []
        for symbol, state in all_states.items():
            # Check if training was interrupted (not completed, not idle)
            if (
                state.status in [TrainingStatus.RUNNING, TrainingStatus.RECOVERING, TrainingStatus.FAILED] and
                state.resumable and
                state.checkpoint_path
            ):
                recoverable.append(symbol)
        
        return recoverable
    
    def get_recovery_info(self, symbol: str) -> Dict[str, Any]:
        """Get detailed recovery information for a symbol.
        
        Returns:
            Info about checkpoint, progress, last error, etc.
        """
        symbol = symbol.upper()
        state = self.state_manager.get_state(symbol)
        
        if not state:
            return {"error": "No training state found"}
        
        return {
            "symbol": symbol,
            "status": state.status.value,
            "resumable": state.resumable,
            "checkpoint_path": state.checkpoint_path,
            "checkpoint_epoch": state.checkpoint_epoch,
            "last_checkpoint_epoch": state.last_checkpoint_epoch,
            "current_epoch": state.current_epoch,
            "total_epochs": state.total_epochs,
            "error_message": state.error_message,
            "error_count": state.error_count,
            "started_at": state.started_at,
            "last_updated_at": state.last_updated_at,
        }
    
    def automatic_recovery_on_startup(self) -> List[str]:
        """On system startup, detect and prepare jobs for recovery.
        
        Called automatically when service starts to check for incomplete trainings.
        
        Returns:
            List of symbols with auto-recovery pending
        """
        recoverable = self.get_recoverable_jobs()
        
        if recoverable:
            logger_recovery.info(
                f"Found {len(recoverable)} incomplete training jobs: {', '.join(recoverable)}"
            )
            
            # Mark as recovering status
            for symbol in recoverable:
                state = self.state_manager.get_state(symbol)
                if state:
                    state.status = TrainingStatus.RECOVERING
                    self.state_manager._save_state(symbol)
                    logger_recovery.info(f"Marked {symbol} for recovery")
        
        return recoverable
    
    def should_auto_recover_symbol(self, symbol: str) -> bool:
        """Check if a symbol should be auto-recovered on startup.
        
        Args:
            symbol: Stock symbol
        
        Returns:
            True if should auto-recover, False otherwise
        """
        symbol = symbol.upper()
        info = self.get_recovery_info(symbol)
        
        if "error" in info:
            return False
        
        # Auto-recover if:
        # 1. Was running/recovering
        # 2. Has checkpoint
        # 3. Error count < 3 (reasonable limit)
        return (
            info.get("status") in [TrainingStatus.RUNNING.value, TrainingStatus.RECOVERING.value] and
            info.get("resumable") and
            info.get("error_count", 0) < 3
        )
    
    def report_recovery_status(self) -> Dict[str, Any]:
        """Generate recovery status report.
        
        Returns:
            Statistics and details about recoverable jobs
        """
        recoverable = self.get_recoverable_jobs()
        
        details = [
            self.get_recovery_info(symbol)
            for symbol in recoverable
        ]
        
        return {
            "recoverable_count": len(recoverable),
            "recoverable_symbols": recoverable,
            "details": details,
        }


class AutoRecoveryBootstrap:
    """Bootstrap automatic recovery on system startup.
    
    Called once at FastAPI startup to:
    1. Detect interrupted trainings
    2. Prepare for recovery
    3. Log recovery opportunities
    """
    
    def __init__(self, state_manager: TrainingStateManager):
        self.recovery_manager = RecoveryManager(state_manager)
    
    def initialize(self):
        """Initialize recovery system on startup."""
        logger_recovery.info("=" * 60)
        logger_recovery.info("TRAINING RECOVERY SYSTEM BOOTSTRAP")
        logger_recovery.info("=" * 60)
        
        # Detect incomplete trainings
        recoverable = self.recovery_manager.automatic_recovery_on_startup()
        
        if recoverable:
            logger_recovery.warning(
                f"⚠️  Found {len(recoverable)} incomplete training(s) that can be recovered:"
            )
            for symbol in recoverable:
                info = self.recovery_manager.get_recovery_info(symbol)
                logger_recovery.warning(
                    f"   - {symbol}: {info['status']} "
                    f"(epoch {info['current_epoch']}/{info['total_epochs']}, "
                    f"checkpoint: {info['last_checkpoint_epoch']})"
                )
            logger_recovery.warning(
                f"Call POST /train_resume?symbol=SYMBOL to recover"
            )
        else:
            logger_recovery.info("✓ No incomplete trainings found")
        
        logger_recovery.info("=" * 60)
        logger_recovery.info("RECOVERY SYSTEM READY")
        logger_recovery.info("=" * 60)
    
    def get_startup_report(self) -> Dict[str, Any]:
        """Get detailed startup recovery report."""
        return self.recovery_manager.report_recovery_status()
