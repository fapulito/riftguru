#!/usr/bin/env python3
"""
LightGBM Model Training Script

Trains a binary classifier to predict clutch moments from match window features.
Uses 80/20 train/validation split with stratification and early stopping.

Requirements: 2.1, 2.2
"""

import lightgbm as lgb
import pandas as pd
import numpy as np
import argparse
import logging
import json
from pathlib import Path
from sklearn.model_selection import train_test_split
from sklearn.metrics import roc_auc_score, precision_recall_curve, f1_score
from datetime import datetime
from typing import Tuple, Dict

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class ClutchModelTrainer:
    """Trains LightGBM model for clutch moment detection."""
    
    def __init__(
        self,
        learning_rate: float = 0.05,
        num_leaves: int = 31,
        min_data_in_leaf: int = 20,
        feature_fraction: float = 0.8,
        bagging_fraction: float = 0.8,
        bagging_freq: int = 5,
        num_boost_round: int = 500,
        early_stopping_rounds: int = 30
    ):
        """
        Initialize the model trainer with hyperparameters.
        
        Args:
            learning_rate: Learning rate for gradient boosting
            num_leaves: Maximum number of leaves in one tree
            min_data_in_leaf: Minimum number of data points in a leaf
            feature_fraction: Fraction of features to use per iteration
            bagging_fraction: Fraction of data to use per iteration
            bagging_freq: Frequency of bagging
            num_boost_round: Maximum number of boosting rounds
            early_stopping_rounds: Stop if no improvement for N rounds
        """
        self.params = {
            "objective": "binary",
            "metric": "auc",
            "learning_rate": learning_rate,
            "num_leaves": num_leaves,
            "min_data_in_leaf": min_data_in_leaf,
            "feature_fraction": feature_fraction,
            "bagging_fraction": bagging_fraction,
            "bagging_freq": bagging_freq,
            "verbose": -1
        }
        self.num_boost_round = num_boost_round
        self.early_stopping_rounds = early_stopping_rounds
        self.model = None
        self.training_history = {}
        
    def load_training_data(self, csv_path: str) -> pd.DataFrame:
        """
        Load training data from CSV file.
        
        Args:
            csv_path: Path to CSV file with training data
            
        Returns:
            DataFrame with features and labels
        """
        logger.info(f"Loading training data from {csv_path}")
        
        df = pd.read_csv(csv_path)
        logger.info(f"Loaded {len(df)} samples with {len(df.columns)} columns")
        
        # Validate required columns
        required_columns = [
            'kill_count', 'death_count', 'damage_taken', 'damage_received',
            'objective_flag', 'crowd_control_time', 'position_score',
            'role_score', 'team_tactic', 'label'
        ]
        
        missing_columns = set(required_columns) - set(df.columns)
        if missing_columns:
            raise ValueError(f"Missing required columns: {missing_columns}")
        
        # Log label distribution
        label_counts = df['label'].value_counts()
        logger.info(f"Label distribution:\n{label_counts}")
        logger.info(f"Clutch ratio: {label_counts.get(1, 0) / len(df):.2%}")
        
        return df
    
    def prepare_train_val_split(
        self,
        df: pd.DataFrame,
        test_size: float = 0.2,
        random_state: int = 42
    ) -> Tuple[pd.DataFrame, pd.DataFrame, pd.Series, pd.Series]:
        """
        Split data into training and validation sets with stratification.
        
        Args:
            df: DataFrame with features and labels
            test_size: Fraction of data to use for validation
            random_state: Random seed for reproducibility
            
        Returns:
            Tuple of (X_train, X_val, y_train, y_val)
        """
        logger.info(f"Splitting data with test_size={test_size}, stratified by label")
        
        # Separate features and labels
        feature_columns = [
            'kill_count', 'death_count', 'damage_taken', 'damage_received',
            'objective_flag', 'crowd_control_time', 'position_score',
            'role_score', 'team_tactic'
        ]
        
        X = df[feature_columns]
        y = df['label']
        
        # Split with stratification
        X_train, X_val, y_train, y_val = train_test_split(
            X, y,
            test_size=test_size,
            random_state=random_state,
            stratify=y
        )
        
        logger.info(f"Training set: {len(X_train)} samples")
        logger.info(f"Validation set: {len(X_val)} samples")
        logger.info(f"Training clutch ratio: {y_train.sum() / len(y_train):.2%}")
        logger.info(f"Validation clutch ratio: {y_val.sum() / len(y_val):.2%}")
        
        return X_train, X_val, y_train, y_val
    
    def train(
        self,
        X_train: pd.DataFrame,
        y_train: pd.Series,
        X_val: pd.DataFrame,
        y_val: pd.Series
    ) -> lgb.Booster:
        """
        Train LightGBM model with early stopping.
        
        Args:
            X_train: Training features
            y_train: Training labels
            X_val: Validation features
            y_val: Validation labels
            
        Returns:
            Trained LightGBM model
        """
        logger.info("Creating LightGBM datasets")
        
        # Create LightGBM datasets
        train_data = lgb.Dataset(X_train, label=y_train)
        valid_data = lgb.Dataset(X_val, label=y_val, reference=train_data)
        
        logger.info("Starting model training")
        logger.info(f"Hyperparameters: {json.dumps(self.params, indent=2)}")
        logger.info(f"Max boosting rounds: {self.num_boost_round}")
        logger.info(f"Early stopping rounds: {self.early_stopping_rounds}")
        
        # Train model with early stopping
        evals_result = {}
        self.model = lgb.train(
            self.params,
            train_data,
            valid_sets=[train_data, valid_data],
            valid_names=['train', 'valid'],
            num_boost_round=self.num_boost_round,
            callbacks=[
                lgb.early_stopping(stopping_rounds=self.early_stopping_rounds),
                lgb.log_evaluation(period=50)
            ],
            evals_result=evals_result
        )
        
        # Store training history
        self.training_history = evals_result
        
        logger.info(f"Training completed. Best iteration: {self.model.best_iteration}")
        logger.info(f"Best validation AUC: {self.model.best_score['valid']['auc']:.4f}")
        
        return self.model
    
    def save_model(self, output_path: str, metadata: Dict = None):
        """
        Save trained model to file.
        
        Args:
            output_path: Path to save model file
            metadata: Optional metadata to save alongside model
        """
        if self.model is None:
            raise ValueError("No model to save. Train a model first.")
        
        logger.info(f"Saving model to {output_path}")
        
        # Create output directory if it doesn't exist
        output_file = Path(output_path)
        output_file.parent.mkdir(parents=True, exist_ok=True)
        
        # Save model
        self.model.save_model(output_path)
        logger.info(f"Model saved successfully to {output_path}")
        
        # Save metadata if provided
        if metadata:
            metadata_path = output_file.with_suffix('.json')
            with open(metadata_path, 'w') as f:
                json.dump(metadata, f, indent=2)
            logger.info(f"Metadata saved to {metadata_path}")
    
    def train_pipeline(
        self,
        csv_path: str,
        output_path: str,
        test_size: float = 0.2,
        random_state: int = 42
    ) -> Dict:
        """
        Complete training pipeline: load data, split, train, save.
        
        Args:
            csv_path: Path to training data CSV
            output_path: Path to save trained model
            test_size: Fraction of data for validation
            random_state: Random seed
            
        Returns:
            Dictionary with training metrics
        """
        # Load data
        df = self.load_training_data(csv_path)
        
        # Split data
        X_train, X_val, y_train, y_val = self.prepare_train_val_split(
            df, test_size=test_size, random_state=random_state
        )
        
        # Train model
        model = self.train(X_train, y_train, X_val, y_val)
        
        # Calculate final metrics
        y_pred_train = model.predict(X_train)
        y_pred_val = model.predict(X_val)
        
        train_auc = roc_auc_score(y_train, y_pred_train)
        val_auc = roc_auc_score(y_val, y_pred_val)
        
        # Find optimal threshold
        precision, recall, thresholds = precision_recall_curve(y_val, y_pred_val)
        f1_scores = 2 * (precision * recall) / (precision + recall + 1e-10)
        optimal_idx = np.argmax(f1_scores)
        optimal_threshold = thresholds[optimal_idx] if optimal_idx < len(thresholds) else 0.5
        optimal_f1 = f1_scores[optimal_idx]
        
        # Prepare metadata
        metadata = {
            "training_date": datetime.utcnow().isoformat(),
            "model_type": "LightGBM",
            "hyperparameters": self.params,
            "num_boost_round": self.num_boost_round,
            "early_stopping_rounds": self.early_stopping_rounds,
            "best_iteration": int(model.best_iteration),
            "training_samples": len(X_train),
            "validation_samples": len(X_val),
            "train_auc": float(train_auc),
            "validation_auc": float(val_auc),
            "optimal_threshold": float(optimal_threshold),
            "optimal_f1": float(optimal_f1),
            "feature_names": list(X_train.columns)
        }
        
        logger.info(f"Training AUC: {train_auc:.4f}")
        logger.info(f"Validation AUC: {val_auc:.4f}")
        logger.info(f"Optimal threshold: {optimal_threshold:.4f}")
        logger.info(f"Optimal F1 score: {optimal_f1:.4f}")
        
        # Save model with metadata
        self.save_model(output_path, metadata)
        
        return metadata


def main():
    """Main entry point for the script."""
    parser = argparse.ArgumentParser(
        description='Train LightGBM model for clutch moment detection'
    )
    parser.add_argument(
        '--input',
        type=str,
        default='data/match_windows.csv',
        help='Input CSV file with training data (default: data/match_windows.csv)'
    )
    parser.add_argument(
        '--output',
        type=str,
        default='models/clutch_lgbm.txt',
        help='Output model file path (default: models/clutch_lgbm.txt)'
    )
    parser.add_argument(
        '--test-size',
        type=float,
        default=0.2,
        help='Validation set size (default: 0.2)'
    )
    parser.add_argument(
        '--learning-rate',
        type=float,
        default=0.05,
        help='Learning rate (default: 0.05)'
    )
    parser.add_argument(
        '--num-leaves',
        type=int,
        default=31,
        help='Number of leaves (default: 31)'
    )
    parser.add_argument(
        '--random-state',
        type=int,
        default=42,
        help='Random seed (default: 42)'
    )
    
    args = parser.parse_args()
    
    try:
        # Initialize trainer
        trainer = ClutchModelTrainer(
            learning_rate=args.learning_rate,
            num_leaves=args.num_leaves
        )
        
        # Run training pipeline
        metadata = trainer.train_pipeline(
            csv_path=args.input,
            output_path=args.output,
            test_size=args.test_size,
            random_state=args.random_state
        )
        
        logger.info("Model training completed successfully")
        logger.info(f"Model saved to: {args.output}")
        logger.info(f"Validation AUC: {metadata['validation_auc']:.4f}")
        
    except Exception as e:
        logger.error(f"Model training failed: {e}")
        raise


if __name__ == '__main__':
    main()
