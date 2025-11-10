#!/usr/bin/env python3
"""
Model Evaluation and Metrics Script

Evaluates trained LightGBM model, calculates validation AUC, precision-recall curve,
optimal threshold, feature importance, and logs metrics to CloudWatch.

Requirements: 2.3
"""

import lightgbm as lgb
import pandas as pd
import numpy as np
import argparse
import logging
import json
import boto3
from pathlib import Path
from sklearn.metrics import (
    roc_auc_score, 
    precision_recall_curve, 
    roc_curve,
    confusion_matrix,
    classification_report,
    f1_score,
    accuracy_score
)
from datetime import datetime
from typing import Dict, Tuple
import matplotlib
matplotlib.use('Agg')  # Non-interactive backend
import matplotlib.pyplot as plt

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class ModelEvaluator:
    """Evaluates trained clutch detection model."""
    
    def __init__(self, model_path: str, enable_cloudwatch: bool = False):
        """
        Initialize the model evaluator.
        
        Args:
            model_path: Path to trained LightGBM model
            enable_cloudwatch: Whether to log metrics to CloudWatch
        """
        self.model_path = model_path
        self.enable_cloudwatch = enable_cloudwatch
        self.model = None
        self.cloudwatch_client = None
        
        if enable_cloudwatch:
            self.cloudwatch_client = boto3.client('logs')
        
    def load_model(self) -> lgb.Booster:
        """
        Load trained LightGBM model.
        
        Returns:
            Loaded LightGBM model
        """
        logger.info(f"Loading model from {self.model_path}")
        self.model = lgb.Booster(model_file=self.model_path)
        logger.info("Model loaded successfully")
        return self.model
    
    def load_validation_data(self, csv_path: str) -> Tuple[pd.DataFrame, pd.Series]:
        """
        Load validation data from CSV.
        
        Args:
            csv_path: Path to validation data CSV
            
        Returns:
            Tuple of (X_val, y_val)
        """
        logger.info(f"Loading validation data from {csv_path}")
        
        df = pd.read_csv(csv_path)
        
        feature_columns = [
            'kill_count', 'death_count', 'damage_taken', 'damage_received',
            'objective_flag', 'crowd_control_time', 'position_score',
            'role_score', 'team_tactic'
        ]
        
        X_val = df[feature_columns]
        y_val = df['label']
        
        logger.info(f"Loaded {len(X_val)} validation samples")
        return X_val, y_val
    
    def calculate_auc_score(self, y_true: pd.Series, y_pred: np.ndarray) -> float:
        """
        Calculate validation AUC score.
        
        Args:
            y_true: True labels
            y_pred: Predicted probabilities
            
        Returns:
            AUC score
        """
        auc = roc_auc_score(y_true, y_pred)
        logger.info(f"Validation AUC: {auc:.4f}")
        return auc
    
    def compute_precision_recall_curve(
        self,
        y_true: pd.Series,
        y_pred: np.ndarray,
        output_dir: str = "evaluation"
    ) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
        """
        Compute and plot precision-recall curve.
        
        Args:
            y_true: True labels
            y_pred: Predicted probabilities
            output_dir: Directory to save plot
            
        Returns:
            Tuple of (precision, recall, thresholds)
        """
        logger.info("Computing precision-recall curve")
        
        precision, recall, thresholds = precision_recall_curve(y_true, y_pred)
        
        # Plot precision-recall curve
        plt.figure(figsize=(10, 6))
        plt.plot(recall, precision, linewidth=2, label='Precision-Recall curve')
        plt.xlabel('Recall')
        plt.ylabel('Precision')
        plt.title('Precision-Recall Curve')
        plt.legend()
        plt.grid(True)
        
        # Save plot
        output_path = Path(output_dir)
        output_path.mkdir(parents=True, exist_ok=True)
        plot_file = output_path / 'precision_recall_curve.png'
        plt.savefig(plot_file, dpi=300, bbox_inches='tight')
        plt.close()
        
        logger.info(f"Precision-recall curve saved to {plot_file}")
        
        return precision, recall, thresholds
    
    def find_optimal_threshold(
        self,
        y_true: pd.Series,
        y_pred: np.ndarray
    ) -> Tuple[float, float]:
        """
        Find optimal threshold for F1 score.
        
        Args:
            y_true: True labels
            y_pred: Predicted probabilities
            
        Returns:
            Tuple of (optimal_threshold, optimal_f1)
        """
        logger.info("Finding optimal threshold for F1 score")
        
        precision, recall, thresholds = precision_recall_curve(y_true, y_pred)
        
        # Calculate F1 scores for each threshold
        f1_scores = 2 * (precision * recall) / (precision + recall + 1e-10)
        
        # Find optimal threshold
        optimal_idx = np.argmax(f1_scores)
        optimal_threshold = thresholds[optimal_idx] if optimal_idx < len(thresholds) else 0.5
        optimal_f1 = f1_scores[optimal_idx]
        
        logger.info(f"Optimal threshold: {optimal_threshold:.4f}")
        logger.info(f"Optimal F1 score: {optimal_f1:.4f}")
        
        return optimal_threshold, optimal_f1
    
    def generate_feature_importance_report(
        self,
        output_dir: str = "evaluation"
    ) -> Dict[str, float]:
        """
        Generate feature importance report.
        
        Args:
            output_dir: Directory to save report
            
        Returns:
            Dictionary of feature importances
        """
        if self.model is None:
            raise ValueError("Model not loaded. Call load_model() first.")
        
        logger.info("Generating feature importance report")
        
        # Get feature importance
        importance = self.model.feature_importance(importance_type='gain')
        feature_names = self.model.feature_name()
        
        # Create importance dictionary
        importance_dict = dict(zip(feature_names, importance))
        
        # Sort by importance
        sorted_importance = sorted(
            importance_dict.items(),
            key=lambda x: x[1],
            reverse=True
        )
        
        # Log feature importance
        logger.info("Feature Importance (by gain):")
        for feature, imp in sorted_importance:
            logger.info(f"  {feature}: {imp:.2f}")
        
        # Plot feature importance
        plt.figure(figsize=(10, 8))
        features = [item[0] for item in sorted_importance]
        importances = [item[1] for item in sorted_importance]
        
        plt.barh(features, importances)
        plt.xlabel('Importance (Gain)')
        plt.title('Feature Importance')
        plt.tight_layout()
        
        # Save plot
        output_path = Path(output_dir)
        output_path.mkdir(parents=True, exist_ok=True)
        plot_file = output_path / 'feature_importance.png'
        plt.savefig(plot_file, dpi=300, bbox_inches='tight')
        plt.close()
        
        logger.info(f"Feature importance plot saved to {plot_file}")
        
        # Save to JSON
        json_file = output_path / 'feature_importance.json'
        with open(json_file, 'w') as f:
            json.dump(importance_dict, f, indent=2)
        logger.info(f"Feature importance JSON saved to {json_file}")
        
        return importance_dict
    
    def generate_classification_report(
        self,
        y_true: pd.Series,
        y_pred: np.ndarray,
        threshold: float = 0.75
    ) -> str:
        """
        Generate classification report with confusion matrix.
        
        Args:
            y_true: True labels
            y_pred: Predicted probabilities
            threshold: Classification threshold
            
        Returns:
            Classification report as string
        """
        logger.info(f"Generating classification report (threshold={threshold})")
        
        # Convert probabilities to binary predictions
        y_pred_binary = (y_pred >= threshold).astype(int)
        
        # Calculate metrics
        accuracy = accuracy_score(y_true, y_pred_binary)
        f1 = f1_score(y_true, y_pred_binary)
        
        # Confusion matrix
        cm = confusion_matrix(y_true, y_pred_binary)
        
        # Classification report
        report = classification_report(y_true, y_pred_binary, target_names=['Non-Clutch', 'Clutch'])
        
        logger.info(f"Accuracy: {accuracy:.4f}")
        logger.info(f"F1 Score: {f1:.4f}")
        logger.info(f"Confusion Matrix:\n{cm}")
        logger.info(f"Classification Report:\n{report}")
        
        return report
    
    def log_metrics_to_cloudwatch(
        self,
        metrics: Dict,
        log_group: str = '/riftguru/model-training',
        log_stream: str = None
    ):
        """
        Log metrics to CloudWatch Logs.
        
        Args:
            metrics: Dictionary of metrics to log
            log_group: CloudWatch log group name
            log_stream: CloudWatch log stream name (auto-generated if None)
        """
        if not self.enable_cloudwatch:
            logger.info("CloudWatch logging disabled, skipping")
            return
        
        if log_stream is None:
            log_stream = f"evaluation-{datetime.utcnow().strftime('%Y%m%d-%H%M%S')}"
        
        logger.info(f"Logging metrics to CloudWatch: {log_group}/{log_stream}")
        
        try:
            # Create log group if it doesn't exist
            try:
                self.cloudwatch_client.create_log_group(logGroupName=log_group)
            except self.cloudwatch_client.exceptions.ResourceAlreadyExistsException:
                pass
            
            # Create log stream
            try:
                self.cloudwatch_client.create_log_stream(
                    logGroupName=log_group,
                    logStreamName=log_stream
                )
            except self.cloudwatch_client.exceptions.ResourceAlreadyExistsException:
                pass
            
            # Put log events
            log_events = [
                {
                    'timestamp': int(datetime.utcnow().timestamp() * 1000),
                    'message': json.dumps(metrics)
                }
            ]
            
            self.cloudwatch_client.put_log_events(
                logGroupName=log_group,
                logStreamName=log_stream,
                logEvents=log_events
            )
            
            logger.info("Metrics logged to CloudWatch successfully")
            
        except Exception as e:
            logger.error(f"Failed to log metrics to CloudWatch: {e}")
    
    def evaluate(
        self,
        validation_csv: str,
        output_dir: str = "evaluation",
        threshold: float = 0.75
    ) -> Dict:
        """
        Complete evaluation pipeline.
        
        Args:
            validation_csv: Path to validation data CSV
            output_dir: Directory to save evaluation outputs
            threshold: Classification threshold
            
        Returns:
            Dictionary with all evaluation metrics
        """
        # Load model
        self.load_model()
        
        # Load validation data
        X_val, y_val = self.load_validation_data(validation_csv)
        
        # Make predictions
        logger.info("Making predictions on validation set")
        y_pred = self.model.predict(X_val)
        
        # Calculate AUC
        auc = self.calculate_auc_score(y_val, y_pred)
        
        # Compute precision-recall curve
        precision, recall, thresholds = self.compute_precision_recall_curve(
            y_val, y_pred, output_dir
        )
        
        # Find optimal threshold
        optimal_threshold, optimal_f1 = self.find_optimal_threshold(y_val, y_pred)
        
        # Generate feature importance report
        feature_importance = self.generate_feature_importance_report(output_dir)
        
        # Generate classification report
        classification_report = self.generate_classification_report(
            y_val, y_pred, threshold
        )
        
        # Compile metrics
        metrics = {
            "evaluation_date": datetime.utcnow().isoformat(),
            "model_path": self.model_path,
            "validation_samples": len(X_val),
            "validation_auc": float(auc),
            "optimal_threshold": float(optimal_threshold),
            "optimal_f1": float(optimal_f1),
            "classification_threshold": float(threshold),
            "feature_importance": feature_importance
        }
        
        # Save metrics to JSON
        output_path = Path(output_dir)
        output_path.mkdir(parents=True, exist_ok=True)
        metrics_file = output_path / 'evaluation_metrics.json'
        with open(metrics_file, 'w') as f:
            json.dump(metrics, f, indent=2)
        logger.info(f"Evaluation metrics saved to {metrics_file}")
        
        # Log to CloudWatch
        self.log_metrics_to_cloudwatch(metrics)
        
        return metrics


def main():
    """Main entry point for the script."""
    parser = argparse.ArgumentParser(
        description='Evaluate trained LightGBM model'
    )
    parser.add_argument(
        '--model',
        type=str,
        default='models/clutch_lgbm.txt',
        help='Path to trained model file (default: models/clutch_lgbm.txt)'
    )
    parser.add_argument(
        '--validation-data',
        type=str,
        default='data/match_windows.csv',
        help='Path to validation data CSV (default: data/match_windows.csv)'
    )
    parser.add_argument(
        '--output-dir',
        type=str,
        default='evaluation',
        help='Output directory for evaluation results (default: evaluation)'
    )
    parser.add_argument(
        '--threshold',
        type=float,
        default=0.75,
        help='Classification threshold (default: 0.75)'
    )
    parser.add_argument(
        '--enable-cloudwatch',
        action='store_true',
        help='Enable logging to CloudWatch'
    )
    
    args = parser.parse_args()
    
    try:
        # Initialize evaluator
        evaluator = ModelEvaluator(
            model_path=args.model,
            enable_cloudwatch=args.enable_cloudwatch
        )
        
        # Run evaluation
        metrics = evaluator.evaluate(
            validation_csv=args.validation_data,
            output_dir=args.output_dir,
            threshold=args.threshold
        )
        
        logger.info("Model evaluation completed successfully")
        logger.info(f"Validation AUC: {metrics['validation_auc']:.4f}")
        logger.info(f"Optimal F1: {metrics['optimal_f1']:.4f}")
        logger.info(f"Results saved to: {args.output_dir}")
        
    except Exception as e:
        logger.error(f"Model evaluation failed: {e}")
        raise


if __name__ == '__main__':
    main()
