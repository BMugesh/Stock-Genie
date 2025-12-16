"""
Hyperparameter tuning for StockGenie using Optuna.

Usage:
    python -m StockGenie.tune_hyperparameters --n-trials 50
"""

import argparse
import optuna
from optuna.pruners import MedianPruner
import torch
import torch.nn as nn
import yaml
from pathlib import Path
from typing import Dict, Any

from StockGenie.data.data_loader import load_stock_data, build_dataloaders
from StockGenie.models.factory import build_model
from StockGenie.utils.config import load_config
from StockGenie.utils.seed import set_seed, get_device


def objective(trial: optuna.Trial, base_config: Dict[str, Any]) -> float:
    """
    Objective function for Optuna optimization.
    Returns validation RMSE (lower is better).
    """
    # Suggest hyperparameters
    config = base_config.copy()
    
    # Model hyperparameters
    config['model']['dnn']['hidden_dims'] = [
        trial.suggest_categorical('dnn_hidden_1', [64, 128, 256]),
        trial.suggest_categorical('dnn_hidden_2', [32, 64, 128]),
    ]
    config['model']['dnn']['dropout'] = trial.suggest_float('dnn_dropout', 0.0, 0.3)
    config['model']['temporal']['hidden_dim'] = trial.suggest_categorical('temporal_hidden', [32, 64, 128])
    config['model']['temporal']['num_layers'] = trial.suggest_int('temporal_layers', 1, 3)
    config['model']['temporal']['dropout'] = trial.suggest_float('temporal_dropout', 0.0, 0.3)
    
    # Training hyperparameters
    config['training']['learning_rate'] = trial.suggest_float('learning_rate', 1e-5, 1e-3, log=True)
    config['training']['batch_size'] = trial.suggest_categorical('batch_size', [16, 32, 64])
    config['training']['weight_decay'] = trial.suggest_float('weight_decay', 1e-6, 1e-4, log=True)
    
    # Feature engineering
    config['data']['features']['window_size'] = trial.suggest_int('window_size', 20, 60, step=10)
    
    # Set seed and device
    set_seed(config['training']['seed'])
    device = get_device(config['training']['device'])
    
    try:
        # Load data
        sequences, targets, trend_labels = load_stock_data(config)
        train_loader, val_loader, _ = build_dataloaders(
            sequences=sequences,
            targets=targets,
            trend_labels=trend_labels,
            val_split=config['training']['val_split'],
            test_split=config['training']['test_split'],
            batch_size=config['training']['batch_size'],
            num_workers=0,
        )
        
        # Build model
        model = build_model(
            input_size=sequences.shape[-1],
            config=config,
        ).to(device)
        
        # Training setup
        criterion = nn.MSELoss()
        optimizer = torch.optim.Adam(
            model.parameters(),
            lr=config['training']['learning_rate'],
            weight_decay=config['training']['weight_decay'],
        )
        
        # Training loop (limited epochs for tuning)
        max_epochs_for_tuning = 30
        best_val_loss = float('inf')
        patience_counter = 0
        early_stop_patience = 5
        
        for epoch in range(max_epochs_for_tuning):
            # Train
            model.train()
            train_loss = 0.0
            for batch in train_loader:
                optimizer.zero_grad()
                sequences_batch = batch['sequences'].to(device)
                targets_batch = batch['targets'].to(device)
                
                # Forward pass
                outputs = model(sequences_batch)
                
                # Loss computation (handle dict or tensor output)
                if isinstance(outputs, dict):
                    predictions = outputs['price']
                else:
                    predictions = outputs
                
                loss = criterion(predictions, targets_batch)
                loss.backward()
                
                # Gradient clipping
                if 'gradient_clip' in config['training']:
                    torch.nn.utils.clip_grad_norm_(
                        model.parameters(), 
                        config['training']['gradient_clip']
                    )
                
                optimizer.step()
                train_loss += loss.item()
            
            # Validate
            model.eval()
            val_loss = 0.0
            with torch.no_grad():
                for batch in val_loader:
                    sequences_batch = batch['sequences'].to(device)
                    targets_batch = batch['targets'].to(device)
                    
                    outputs = model(sequences_batch)
                    
                    if isinstance(outputs, dict):
                        predictions = outputs['price']
                    else:
                        predictions = outputs
                    
                    loss = criterion(predictions, targets_batch)
                    val_loss += loss.item()
            
            val_loss = val_loss / len(val_loader)
            
            # Early stopping
            if val_loss < best_val_loss:
                best_val_loss = val_loss
                patience_counter = 0
            else:
                patience_counter += 1
                if patience_counter >= early_stop_patience:
                    break
            
            # Report to Optuna for pruning
            trial.report(val_loss, epoch)
            
            # Handle pruning
            if trial.should_prune():
                raise optuna.TrialPruned()
        
        return best_val_loss
    
    except Exception as e:
        print(f"Trial failed with error: {e}")
        raise optuna.TrialPruned()


def main():
    parser = argparse.ArgumentParser(description='Hyperparameter tuning for StockGenie')
    parser.add_argument('--n-trials', type=int, default=50, help='Number of Optuna trials')
    parser.add_argument('--config', type=str, default=None, help='Path to config file')
    parser.add_argument('--study-name', type=str, default='stockgenie_tuning', help='Optuna study name')
    parser.add_argument('--storage', type=str, default=None, help='Optuna storage URL (e.g., sqlite:///optuna.db)')
    args = parser.parse_args()
    
    # Load base config
    if args.config:
        with open(args.config, 'r') as f:
            base_config = yaml.safe_load(f)
    else:
        base_config = load_config()
    
    # Create Optuna study
    study = optuna.create_study(
        study_name=args.study_name,
        storage=args.storage,
        direction='minimize',
        pruner=MedianPruner(n_startup_trials=5, n_warmup_steps=10),
        load_if_exists=True,
    )
    
    print(f"Starting hyperparameter optimization with {args.n_trials} trials...")
    print(f"Study name: {args.study_name}")
    
    # Optimize
    study.optimize(
        lambda trial: objective(trial, base_config),
        n_trials=args.n_trials,
        n_jobs=1,  # Sequential to avoid resource conflicts
        show_progress_bar=True,
    )
    
    # Results
    print("\n" + "="*60)
    print("OPTIMIZATION RESULTS")
    print("="*60)
    print(f"\nBest trial:")
    print(f"  Value (Val RMSE): {study.best_trial.value:.6f}")
    print(f"\nBest hyperparameters:")
    for key, value in study.best_trial.params.items():
        print(f"  {key}: {value}")
    
    # Save best config
    best_config = base_config.copy()
    best_params = study.best_trial.params
    
    # Update config with best params
    best_config['model']['dnn']['hidden_dims'] = [
        best_params['dnn_hidden_1'],
        best_params['dnn_hidden_2'],
    ]
    best_config['model']['dnn']['dropout'] = best_params['dnn_dropout']
    best_config['model']['temporal']['hidden_dim'] = best_params['temporal_hidden']
    best_config['model']['temporal']['num_layers'] = best_params['temporal_layers']
    best_config['model']['temporal']['dropout'] = best_params['temporal_dropout']
    best_config['training']['learning_rate'] = best_params['learning_rate']
    best_config['training']['batch_size'] = best_params['batch_size']
    best_config['training']['weight_decay'] = best_params['weight_decay']
    best_config['data']['features']['window_size'] = best_params['window_size']
    
    # Save optimized config
    output_path = Path(__file__).parent / 'configs' / 'config_optimized.yaml'
    with open(output_path, 'w') as f:
        yaml.dump(best_config, f, default_flow_style=False)
    
    print(f"\n✅ Optimized config saved to: {output_path}")
    print("\nTo use the optimized config, run:")
    print("  python -m StockGenie.train")
    print("  (then manually copy config_optimized.yaml to config.yaml)")


if __name__ == '__main__':
    main()
