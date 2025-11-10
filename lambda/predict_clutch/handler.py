"""
Predict Clutch Lambda Function

Scores each window using the trained LightGBM model and filters by threshold.
Implements cold start model loading from S3 with in-memory caching for warm starts.
"""

import json
import os
import logging
import pickle
import time
import random
import sys
from datetime import datetime
from typing import Dict, List, Optional
from decimal import Decimal

import boto3
from botocore.exceptions import ClientError
import pandas as pd

# Add lambda directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))

from error_handler import (
    ErrorCode,
    create_error_response,
    log_structured_error,
    handle_exception
)

# Configure logging
logger = logging.getLogger()
logger.setLevel(os.environ.get('LOG_LEVEL', 'INFO'))

# Initialize AWS clients
s3_client = boto3.client('s3')
cloudwatch_client = boto3.client('cloudwatch')

# Environment variables
MODEL_S3_BUCKET = os.environ.get('MODEL_S3_BUCKET', 'riftguru-models-prod')
MODEL_S3_KEY = os.environ.get('MODEL_S3_KEY', 'clutch_lgbm.pkl')
CLUTCH_THRESHOLD = float(os.environ.get('CLUTCH_THRESHOLD', '0.75'))
EVALUATION_BUCKET = os.environ.get('EVALUATION_BUCKET', 'riftguru-evaluation-prod')
EVALUATION_SAMPLE_RATE = float(os.environ.get('EVALUATION_SAMPLE_RATE', '0.01'))  # 1%
MODEL_PATH = '/tmp/clutch_lgbm.pkl'

# Global model cache (persists across warm starts)
_model_cache = None


def load_model():
    """
    Load LightGBM model from S3 with caching.
    
    On cold start, downloads model from S3 to /tmp directory.
    On warm starts, reuses cached model from memory.
    
    Returns:
        Loaded LightGBM model
    
    Raises:
        Exception if model cannot be loaded
    """
    global _model_cache
    
    # Return cached model if available (warm start)
    if _model_cache is not None:
        logger.info("Using cached model from warm start")
        return _model_cache
    
    logger.info("Cold start: Loading model from S3")
    start_time = time.time()
    
    try:
        # Check if model already exists in /tmp (from previous cold start)
        if not os.path.exists(MODEL_PATH):
            logger.info(f"Downloading model from s3://{MODEL_S3_BUCKET}/{MODEL_S3_KEY}")
            
            # Download from S3
            s3_client.download_file(
                Bucket=MODEL_S3_BUCKET,
                Key=MODEL_S3_KEY,
                Filename=MODEL_PATH
            )
            
            download_time = time.time() - start_time
            logger.info(f"Model downloaded in {download_time:.3f}s")
        else:
            logger.info(f"Model already exists in {MODEL_PATH}")
        
        # Load model from file
        with open(MODEL_PATH, 'rb') as f:
            model = pickle.load(f)
        
        # Cache model in memory
        _model_cache = model
        
        load_time = time.time() - start_time
        logger.info(f"Model loaded successfully in {load_time:.3f}s")
        
        return model
        
    except ClientError as e:
        error_code = e.response['Error']['Code']
        log_structured_error(
            error_code=ErrorCode.MODEL_NOT_FOUND if error_code == 'NoSuchKey' else ErrorCode.MODEL_LOAD_FAILED,
            error_message=f"Failed to download model from S3: {error_code}",
            additional_context={
                "model_s3_bucket": MODEL_S3_BUCKET,
                "model_s3_key": MODEL_S3_KEY,
                "aws_error_code": error_code
            },
            exc_info=True
        )
        raise Exception(f"Failed to download model from S3: {error_code}")
    
    except Exception as e:
        log_structured_error(
            error_code=ErrorCode.MODEL_LOAD_FAILED,
            error_message=f"Failed to load model: {str(e)}",
            additional_context={
                "model_path": MODEL_PATH
            },
            exc_info=True
        )
        raise Exception(f"Failed to load model: {str(e)}")


def lambda_handler(event: Dict, context) -> Dict:
    """
    Lambda handler for predicting clutch moments.
    
    Supports both single match and batch processing modes:
    
    Single match mode:
        Input: {
            "match_id": "NA1_4567890123",
            "windows": [...]
        }
        Output: {
            "match_id": "NA1_4567890123",
            "clutch_windows": [...]
        }
    
    Batch mode:
        Input: {
            "matches": [
                {"match_id": "NA1_123", "windows": [...]},
                {"match_id": "NA1_456", "windows": [...]}
            ]
        }
        Output: {
            "results": [...],
            "errors": [...]
        }
    """
    # Check if this is batch processing mode
    if 'matches' in event:
        return process_batch_predictions(event.get('matches', []))
    else:
        # Single match mode
        return process_single_prediction(event)


def process_single_prediction(event: Dict) -> Dict:
    """
    Process a single match for clutch prediction.
    
    Args:
        event: Single match event with match_id and windows
    
    Returns:
        Result dict with match_id and clutch_windows, or error response
    """
    handler_start_time = time.time()
    
    try:
        # Parse input event
        match_id = event.get('match_id')
        windows = event.get('windows', [])
        
        if not match_id:
            raise ValueError("Missing required field: match_id")
        
        logger.info(f"Processing {len(windows)} windows for match {match_id}")
        
        # Handle empty windows
        if not windows:
            logger.info(f"No windows to process for match {match_id}")
            return {
                "match_id": match_id,
                "clutch_windows": []
            }
        
        # Load model (cached on warm starts)
        model = load_model()
        
        # Predict clutch moments
        clutch_windows = predict_clutch_windows(
            windows=windows,
            model=model,
            match_id=match_id
        )
        
        # Sample predictions for evaluation (1% of predictions)
        sample_predictions_for_evaluation(
            match_id=match_id,
            windows=windows,
            clutch_windows=clutch_windows
        )
        
        # Emit CloudWatch metrics
        handler_duration_ms = int((time.time() - handler_start_time) * 1000)
        emit_metrics(
            match_id=match_id,
            total_windows=len(windows),
            clutch_windows=len(clutch_windows),
            duration_ms=handler_duration_ms
        )
        
        logger.info(
            f"Identified {len(clutch_windows)} clutch windows from {len(windows)} "
            f"candidates for match {match_id} in {handler_duration_ms}ms"
        )
        
        return {
            "match_id": match_id,
            "clutch_windows": clutch_windows
        }
        
    except Exception as e:
        # Use structured error handling
        return handle_exception(
            exception=e,
            match_id=event.get('match_id', 'unknown'),
            default_error_code=ErrorCode.PREDICTION_FAILED,
            additional_context={
                "total_windows": len(event.get('windows', [])),
                "lambda_function": "predict_clutch"
            }
        )


def process_batch_predictions(matches: List[Dict]) -> Dict:
    """
    Process multiple matches with resilience.
    
    Implements batch processing resilience:
    - Catches exceptions for individual matches
    - Continues processing remaining matches
    - Aggregates errors in final response
    
    Args:
        matches: List of match dicts with match_id and windows
    
    Returns:
        Dict with results array (successful) and errors array (failed)
    """
    logger.info(f"Processing batch of {len(matches)} matches for prediction")
    
    # Load model once for all predictions (shared across batch)
    try:
        model = load_model()
    except Exception as e:
        # If model loading fails, all predictions will fail
        error_response = handle_exception(
            exception=e,
            default_error_code=ErrorCode.MODEL_LOAD_FAILED,
            additional_context={
                "lambda_function": "predict_clutch",
                "batch_processing": True,
                "total_matches": len(matches)
            }
        )
        return {
            "results": [],
            "errors": [error_response],
            "summary": {
                "total_matches": len(matches),
                "successful": 0,
                "failed": len(matches)
            }
        }
    
    results = []
    errors = []
    
    for match in matches:
        match_id = match.get('match_id', 'unknown')
        
        try:
            # Process single match
            result = process_single_prediction(match)
            
            # Check if result is an error response
            if 'error_code' in result:
                # This match failed, add to errors
                errors.append(result)
                logger.warning(
                    f"Match {match_id} prediction failed with error: {result.get('error_code')} - "
                    f"{result.get('error_message')}"
                )
            else:
                # Success, add to results
                results.append(result)
                logger.info(
                    f"Successfully predicted match {match_id}: "
                    f"{len(result.get('clutch_windows', []))} clutch windows identified"
                )
        
        except Exception as e:
            # Catch any unexpected exceptions and continue processing
            error_response = handle_exception(
                exception=e,
                match_id=match_id,
                default_error_code=ErrorCode.PREDICTION_FAILED,
                additional_context={
                    "total_windows": len(match.get('windows', [])),
                    "lambda_function": "predict_clutch",
                    "batch_processing": True
                }
            )
            errors.append(error_response)
            
            logger.error(
                f"Unexpected error predicting match {match_id}: {str(e)}. "
                f"Continuing with remaining matches.",
                exc_info=True
            )
    
    # Log batch processing summary
    logger.info(
        f"Batch prediction complete: {len(results)} successful, "
        f"{len(errors)} failed out of {len(matches)} total matches"
    )
    
    return {
        "results": results,
        "errors": errors,
        "summary": {
            "total_matches": len(matches),
            "successful": len(results),
            "failed": len(errors)
        }
    }


def predict_clutch_windows(
    windows: List[Dict],
    model,
    match_id: str
) -> List[Dict]:
    """
    Predict impact scores for windows and filter by threshold.
    
    Converts window features to DataFrame, runs model prediction,
    and filters windows with impact_score ≥ CLUTCH_THRESHOLD.
    
    Args:
        windows: List of window dicts with features
        model: Loaded LightGBM model
        match_id: Match identifier for logging
    
    Returns:
        List of clutch windows with impact_score ≥ threshold
    """
    clutch_windows = []
    prediction_start_time = time.time()
    
    for window in windows:
        try:
            # Extract features
            features = window.get('features', {})
            start_timestamp = window.get('start_timestamp')
            
            if not features:
                logger.warning(f"Window at {start_timestamp} has no features, skipping")
                continue
            
            # Convert features dict to DataFrame
            # Model expects specific feature order
            feature_df = pd.DataFrame([{
                'kill_count': features.get('kill_count', 0),
                'death_count': features.get('death_count', 0),
                'damage_taken': features.get('damage_taken', 0.0),
                'damage_received': features.get('damage_received', 0.0),
                'objective_flag': features.get('objective_flag', 0),
                'crowd_control_time': features.get('crowd_control_time', 0.0),
                'position_score': features.get('position_score', 0.5),
                'role_score': features.get('role_score', 3),
                'team_tactic': features.get('team_tactic', 0)
            }])
            
            # Predict probability (returns array of probabilities for class 1)
            impact_score = float(model.predict(feature_df)[0])
            
            # Log prediction
            logger.debug(
                f"Match {match_id}, timestamp {start_timestamp}: "
                f"impact_score={impact_score:.4f}"
            )
            
            # Filter by threshold
            if impact_score >= CLUTCH_THRESHOLD:
                clutch_windows.append({
                    'start_timestamp': start_timestamp,
                    'impact_score': impact_score,
                    'features': features
                })
                
                logger.info(
                    f"Clutch moment detected: match_id={match_id}, "
                    f"timestamp={start_timestamp}, impact_score={impact_score:.4f}"
                )
        
        except Exception as e:
            logger.error(
                f"Error predicting window at {window.get('start_timestamp')}: {str(e)}",
                exc_info=True
            )
            # Continue processing remaining windows
            continue
    
    prediction_duration_ms = int((time.time() - prediction_start_time) * 1000)
    
    logger.info(
        f"Predicted {len(windows)} windows in {prediction_duration_ms}ms "
        f"({prediction_duration_ms / len(windows):.1f}ms per window)"
    )
    
    # Sort by impact_score descending
    clutch_windows.sort(key=lambda w: w['impact_score'], reverse=True)
    
    return clutch_windows


def emit_metrics(
    match_id: str,
    total_windows: int,
    clutch_windows: int,
    duration_ms: int
):
    """
    Emit CloudWatch metrics for monitoring.
    
    Emits:
    - ClutchPredictionLatency: Total handler duration in milliseconds
    - ClutchWindowsDetected: Number of clutch windows identified
    - ClutchDetectionRate: Percentage of windows classified as clutch
    
    Args:
        match_id: Match identifier
        total_windows: Total number of windows processed
        clutch_windows: Number of clutch windows detected
        duration_ms: Handler duration in milliseconds
    """
    try:
        metrics = [
            {
                'MetricName': 'ClutchPredictionLatency',
                'Value': duration_ms,
                'Unit': 'Milliseconds',
                'Dimensions': [
                    {'Name': 'MatchId', 'Value': match_id}
                ]
            },
            {
                'MetricName': 'ClutchWindowsDetected',
                'Value': clutch_windows,
                'Unit': 'Count',
                'Dimensions': [
                    {'Name': 'MatchId', 'Value': match_id}
                ]
            }
        ]
        
        # Add detection rate if we have windows
        if total_windows > 0:
            detection_rate = (clutch_windows / total_windows) * 100
            metrics.append({
                'MetricName': 'ClutchDetectionRate',
                'Value': detection_rate,
                'Unit': 'Percent',
                'Dimensions': [
                    {'Name': 'MatchId', 'Value': match_id}
                ]
            })
        
        # Emit metrics to CloudWatch
        cloudwatch_client.put_metric_data(
            Namespace='RiftGuru/ClutchPlay',
            MetricData=metrics
        )
        
        logger.debug(f"Emitted {len(metrics)} CloudWatch metrics for match {match_id}")
        
    except Exception as e:
        # Don't fail the Lambda if metrics emission fails
        logger.warning(f"Failed to emit CloudWatch metrics: {str(e)}")


def sample_predictions_for_evaluation(
    match_id: str,
    windows: List[Dict],
    clutch_windows: List[Dict]
):
    """
    Sample 1% of predictions randomly and store to S3 for evaluation.
    
    Stores sampled predictions with match_id, features, impact_score, and timestamp
    to S3 with 90-day lifecycle policy (configured in CDK stack).
    
    Args:
        match_id: Match identifier
        windows: All processed windows
        clutch_windows: Windows classified as clutch
    """
    try:
        # Randomly decide whether to sample this match (1% probability)
        if random.random() > EVALUATION_SAMPLE_RATE:
            return
        
        logger.info(f"Sampling predictions for evaluation: match_id={match_id}")
        
        # Create impact_score lookup from clutch_windows
        clutch_scores = {
            w['start_timestamp']: w['impact_score']
            for w in clutch_windows
        }
        
        # Build evaluation sample data
        sample_data = {
            "match_id": match_id,
            "sampled_at": datetime.utcnow().isoformat(),
            "total_windows": len(windows),
            "clutch_windows": len(clutch_windows),
            "predictions": []
        }
        
        # Include all windows with their predictions
        for window in windows:
            timestamp = window.get('start_timestamp')
            features = window.get('features', {})
            impact_score = clutch_scores.get(timestamp, 0.0)  # 0.0 if not clutch
            
            sample_data["predictions"].append({
                "start_timestamp": timestamp,
                "features": features,
                "impact_score": impact_score,
                "is_clutch": impact_score >= CLUTCH_THRESHOLD
            })
        
        # Generate S3 key with timestamp for uniqueness
        timestamp_str = datetime.utcnow().strftime('%Y%m%d-%H%M%S')
        s3_key = f"evaluation-samples/{timestamp_str[:6]}/{match_id}_{timestamp_str}.json"
        
        # Upload to S3
        s3_client.put_object(
            Bucket=EVALUATION_BUCKET,
            Key=s3_key,
            Body=json.dumps(sample_data, indent=2),
            ContentType='application/json',
            Metadata={
                'match_id': match_id,
                'sampled_at': sample_data['sampled_at'],
                'total_windows': str(len(windows)),
                'clutch_windows': str(len(clutch_windows))
            }
        )
        
        logger.info(
            f"Evaluation sample stored: s3://{EVALUATION_BUCKET}/{s3_key} "
            f"({len(windows)} windows, {len(clutch_windows)} clutch)"
        )
        
        # Emit metric for sampling
        cloudwatch_client.put_metric_data(
            Namespace='RiftGuru/ClutchPlay',
            MetricData=[
                {
                    'MetricName': 'EvaluationSamplesStored',
                    'Value': 1,
                    'Unit': 'Count'
                }
            ]
        )
        
    except Exception as e:
        # Don't fail the Lambda if sampling fails
        logger.warning(f"Failed to sample predictions for evaluation: {str(e)}", exc_info=True)
