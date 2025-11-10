#!/usr/bin/env python3
"""
SageMaker-compatible training script.
Reads from S3, trains LightGBM model, saves to S3.
"""

import argparse
import os
import json
import pickle
import pandas as pd
import lightgbm as lgb
from sklearn.model_selection import train_test_split
from sklearn.metrics import roc_auc_score, precision_recall_curve, f1_score
import logging

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def train():
    """Main training function for SageMaker."""
    parser = argparse.ArgumentParser()
    
    # SageMaker-specific parameters
    parser.add_argument('--model-dir', type=str, default=os.environ.get('SM_MODEL_DIR', '/opt/ml/model'))
    parser.add_argument('--train', type=str, default=os.environ.get('SM_CHANNEL_TRAIN', '/opt/ml/input/data/train'))
    parser.add_argument('--output-data-dir', type=str, default=os.environ.get('SM_OUTPUT_DATA_DIR', '/opt/ml/output'))
    
    # Hyperparameters
    parser.add_argument('--learning-rate', type=float, default=0.05)
    parser.add_argument('--num-leaves', type=int, default=31)
    parser.add_argument('--min-data-in-leaf', type=int, default=20)
    parser.add_argument('--feature-fraction', type=float, default=0.8)
    parser.add_argument('--bagging-fraction', type=float, default=0.8)
    parser.add_argument('--bagging-freq', type=int, default=5)
    parser.add_argument('--max-depth', type=int, default=-1)
    parser.add_argument('--num-iterations', type=int, default=1000)
    parser.add_argument('--test-size', type=float, default=0.2)
    parser.add_argument('--random-state', type=int, default=42)
    
    args = parser.parse_args()
    
    logger.info("="*60)
    logger.info("Starting SageMaker Training Job")
    logger.info("="*60)
    
    # Load training data
    logger.info(f"Loading training data from {args.train}")
    train_file = os.path.join(args.train, 'match_windows.csv')
    
    if not os.path.exists(train_file):
        raise FileNotFoundError(f"Training file not found: {train_file}")
    
    df = pd.read_csv(train_file)
    logger.info(f"Loaded {len(df)} samples")
    
    # Validate data
    required_columns = [
        'kill_count', 'death_count', 'damage_taken', 'damage_received',
        'objective_flag', 'crowd_control_time', 'position_score',
        'role_score', 'team_tactic', 'label'
    ]
    
    missing_columns = set(required_columns) - set(df.columns)
    if missing_columns:
        raise ValueError(f"Missing required columns: {missing_columns}")
    
    # Prepare features and labels
    feature_columns = [col for col in required_columns if col != 'label']
    
    X = df[feature_columns]
    y = df['label']
    
    logger.info(f"Features: {feature_columns}")
    logger.info(f"Label distribution:\n{y.value_counts()}")
    
    # Train/validation split
    X_train, X_val, y_train, y_val = train_test_split(
        X, y,
        test_size=args.test_size,
        random_state=args.random_state,
        stratify=y
    )
    
    logger.info(f"Training set: {len(X_train)} samples")
    logger.info(f"Validation set: {len(X_val)} samples")
    
    # Create LightGBM datasets
    train_data = lgb.Dataset(X_train, label=y_train)
    val_data = lgb.Dataset(X_val, label=y_val, reference=train_data)
    
    # Training parameters
    params = {
        'objective': 'binary',
        'metric': 'auc',
        'boosting_type': 'gbdt',
        'learning_rate': args.learning_rate,
        'num_leaves': args.num_leaves,
        'min_data_in_leaf': args.min_data_in_leaf,
        'feature_fraction': args.feature_fraction,
        'bagging_fraction': args.bagging_fraction,
        'bagging_freq': args.bagging_freq,
        'max_depth': args.max_depth,
        'verbose': 1,
        'seed': args.random_state
    }
    
    logger.info("Training parameters:")
    for key, value in params.items():
        logger.info(f"  {key}: {value}")
    
    # Train model
    logger.info("\nTraining model...")
    model = lgb.train(
        params,
        train_data,
        num_boost_round=args.num_iterations,
        valid_sets=[train_data, val_data],
        valid_names=['train', 'validation'],
        callbacks=[
            lgb.early_stopping(stopping_rounds=30),
            lgb.log_evaluation(period=10)
        ]
    )
    
    logger.info(f"\nBest iteration: {model.best_iteration}")
    
    # Evaluate on validation set
    logger.info("\nEvaluating model...")
    y_pred_proba = model.predict(X_val)
    auc_score = roc_auc_score(y_val, y_pred_proba)
    
    # Find optimal threshold
    precision, recall, thresholds = precision_recall_curve(y_val, y_pred_proba)
    f1_scores = 2 * (precision * recall) / (precision + recall + 1e-10)
    optimal_idx = f1_scores.argmax()
    optimal_threshold = thresholds[optimal_idx] if optimal_idx < len(thresholds) else 0.5
    optimal_f1 = f1_scores[optimal_idx]
    
    # Predict with optimal threshold
    y_pred = (y_pred_proba >= optimal_threshold).astype(int)
    
    logger.info(f"\nValidation Metrics:")
    logger.info(f"  AUC Score: {auc_score:.4f}")
    logger.info(f"  Optimal Threshold: {optimal_threshold:.4f}")
    logger.info(f"  Optimal F1 Score: {optimal_f1:.4f}")
    
    # Check requirement
    if auc_score < 0.80:
        error_msg = f"Model AUC {auc_score:.4f} is below required threshold of 0.80"
        logger.error(error_msg)
        raise ValueError(error_msg)
    
    logger.info("✓ Model meets AUC requirement (≥ 0.80)")
    
    # Feature importance
    feature_importance = dict(zip(feature_columns, model.feature_importance(importance_type='gain')))
    logger.info("\nFeature Importance (by gain):")
    for feature, importance in sorted(feature_importance.items(), key=lambda x: x[1], reverse=True):
        logger.info(f"  {feature}: {importance:.2f}")
    
    # Save model
    logger.info(f"\nSaving model to {args.model_dir}")
    os.makedirs(args.model_dir, exist_ok=True)
    
    model_path = os.path.join(args.model_dir, 'clutch_lgbm.pkl')
    with open(model_path, 'wb') as f:
        pickle.dump(model, f)
    
    logger.info(f"Model saved to {model_path}")
    
    # Save metadata
    metadata = {
        'auc_score': float(auc_score),
        'optimal_threshold': float(optimal_threshold),
        'optimal_f1_score': float(optimal_f1),
        'best_iteration': int(model.best_iteration),
        'hyperparameters': params,
        'feature_columns': feature_columns,
        'feature_importance': {k: float(v) for k, v in feature_importance.items()},
        'training_samples': int(len(X_train)),
        'validation_samples': int(len(X_val)),
        'label_distribution': {
            'train': {
                'clutch': int((y_train == 1).sum()),
                'non_clutch': int((y_train == 0).sum())
            },
            'validation': {
                'clutch': int((y_val == 1).sum()),
                'non_clutch': int((y_val == 0).sum())
            }
        }
    }
    
    os.makedirs(args.output_data_dir, exist_ok=True)
    metadata_path = os.path.join(args.output_data_dir, 'metadata.json')
    with open(metadata_path, 'w') as f:
        json.dump(metadata, f, indent=2)
    
    logger.info(f"Metadata saved to {metadata_path}")
    
    logger.info("\n" + "="*60)
    logger.info("Training Complete!")
    logger.info("="*60)


if __name__ == '__main__':
    try:
        train()
    except Exception as e:
        logger.error(f"Training failed: {str(e)}", exc_info=True)
        raise
