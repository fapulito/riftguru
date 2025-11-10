#!/usr/bin/env python3
"""
Training Data Preparation Script

Loads match windows from S3, parses features into pandas DataFrame,
adds label column, and saves to CSV format for model training.

Requirements: 2.1
"""

import boto3
import json
import pandas as pd
import argparse
import logging
from typing import List, Dict
from pathlib import Path

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class TrainingDataPreparer:
    """Prepares training data from S3 match windows."""
    
    def __init__(self, bucket_name: str, prefix: str = "training-windows/"):
        """
        Initialize the data preparer.
        
        Args:
            bucket_name: S3 bucket containing match window data
            prefix: S3 prefix for training window files
        """
        self.s3_client = boto3.client('s3')
        self.bucket_name = bucket_name
        self.prefix = prefix
        
    def load_windows_from_s3(self) -> List[Dict]:
        """
        Load all match windows from S3.
        
        Returns:
            List of window dictionaries with features and labels
        """
        logger.info(f"Loading windows from s3://{self.bucket_name}/{self.prefix}")
        
        windows = []
        paginator = self.s3_client.get_paginator('list_objects_v2')
        
        for page in paginator.paginate(Bucket=self.bucket_name, Prefix=self.prefix):
            if 'Contents' not in page:
                logger.warning(f"No objects found in s3://{self.bucket_name}/{self.prefix}")
                continue
                
            for obj in page['Contents']:
                key = obj['Key']
                
                # Skip directories
                if key.endswith('/'):
                    continue
                    
                # Only process JSON files
                if not key.endswith('.json'):
                    continue
                
                try:
                    # Download and parse JSON
                    response = self.s3_client.get_object(Bucket=self.bucket_name, Key=key)
                    data = json.loads(response['Body'].read().decode('utf-8'))
                    
                    # Extract windows from the file
                    if isinstance(data, list):
                        windows.extend(data)
                    elif isinstance(data, dict) and 'windows' in data:
                        windows.extend(data['windows'])
                    else:
                        logger.warning(f"Unexpected data format in {key}")
                        
                except Exception as e:
                    logger.error(f"Error loading {key}: {e}")
                    continue
        
        logger.info(f"Loaded {len(windows)} windows from S3")
        return windows
    
    def parse_features_to_dataframe(self, windows: List[Dict]) -> pd.DataFrame:
        """
        Parse window features into a pandas DataFrame.
        
        Args:
            windows: List of window dictionaries
            
        Returns:
            DataFrame with feature columns and label column
        """
        logger.info("Parsing features into DataFrame")
        
        rows = []
        for window in windows:
            # Extract metadata
            match_id = window.get('match_id', 'unknown')
            start_timestamp = window.get('start_timestamp', 0)
            
            # Extract features
            features = window.get('features', {})
            
            # Extract label (1 for clutch, 0 for non-clutch)
            label = window.get('label', window.get('is_clutch', 0))
            
            # Build row with all features
            row = {
                'match_id': match_id,
                'start_timestamp': start_timestamp,
                'kill_count': features.get('kill_count', 0),
                'death_count': features.get('death_count', 0),
                'damage_taken': features.get('damage_taken', 0.0),
                'damage_received': features.get('damage_received', 0.0),
                'objective_flag': features.get('objective_flag', 0),
                'crowd_control_time': features.get('crowd_control_time', 0.0),
                'position_score': features.get('position_score', 0.0),
                'role_score': features.get('role_score', 0),
                'team_tactic': features.get('team_tactic', 0),
                'label': int(label)
            }
            
            rows.append(row)
        
        df = pd.DataFrame(rows)
        logger.info(f"Created DataFrame with {len(df)} rows and {len(df.columns)} columns")
        
        # Log label distribution
        if 'label' in df.columns:
            label_counts = df['label'].value_counts()
            logger.info(f"Label distribution:\n{label_counts}")
            logger.info(f"Clutch ratio: {label_counts.get(1, 0) / len(df):.2%}")
        
        return df
    
    def save_to_csv(self, df: pd.DataFrame, output_path: str):
        """
        Save DataFrame to CSV format.
        
        Args:
            df: DataFrame to save
            output_path: Path to output CSV file
        """
        logger.info(f"Saving DataFrame to {output_path}")
        
        # Create output directory if it doesn't exist
        output_file = Path(output_path)
        output_file.parent.mkdir(parents=True, exist_ok=True)
        
        # Save to CSV
        df.to_csv(output_path, index=False)
        logger.info(f"Successfully saved {len(df)} rows to {output_path}")
        
        # Log basic statistics
        logger.info(f"DataFrame shape: {df.shape}")
        logger.info(f"Feature columns: {list(df.columns)}")
        
    def prepare_training_data(self, output_path: str) -> pd.DataFrame:
        """
        Complete pipeline: load from S3, parse features, save to CSV.
        
        Args:
            output_path: Path to output CSV file
            
        Returns:
            Prepared DataFrame
        """
        # Load windows from S3
        windows = self.load_windows_from_s3()
        
        if not windows:
            raise ValueError("No windows loaded from S3. Check bucket and prefix.")
        
        # Parse to DataFrame
        df = self.parse_features_to_dataframe(windows)
        
        # Validate DataFrame
        if df.empty:
            raise ValueError("DataFrame is empty after parsing")
        
        # Check for required columns
        required_columns = [
            'kill_count', 'death_count', 'damage_taken', 'damage_received',
            'objective_flag', 'crowd_control_time', 'position_score',
            'role_score', 'team_tactic', 'label'
        ]
        
        missing_columns = set(required_columns) - set(df.columns)
        if missing_columns:
            raise ValueError(f"Missing required columns: {missing_columns}")
        
        # Save to CSV
        self.save_to_csv(df, output_path)
        
        return df


def main():
    """Main entry point for the script."""
    parser = argparse.ArgumentParser(
        description='Prepare training data from S3 match windows'
    )
    parser.add_argument(
        '--bucket',
        type=str,
        required=True,
        help='S3 bucket name containing match windows'
    )
    parser.add_argument(
        '--prefix',
        type=str,
        default='training-windows/',
        help='S3 prefix for training window files (default: training-windows/)'
    )
    parser.add_argument(
        '--output',
        type=str,
        default='data/match_windows.csv',
        help='Output CSV file path (default: data/match_windows.csv)'
    )
    
    args = parser.parse_args()
    
    try:
        # Initialize preparer
        preparer = TrainingDataPreparer(
            bucket_name=args.bucket,
            prefix=args.prefix
        )
        
        # Prepare training data
        df = preparer.prepare_training_data(output_path=args.output)
        
        logger.info("Training data preparation completed successfully")
        logger.info(f"Output file: {args.output}")
        logger.info(f"Total samples: {len(df)}")
        
    except Exception as e:
        logger.error(f"Training data preparation failed: {e}")
        raise


if __name__ == '__main__':
    main()
