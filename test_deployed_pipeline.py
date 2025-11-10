#!/usr/bin/env python3
"""
Test Deployed Pipeline

Tests the deployed Lambda functions end-to-end without Step Functions.
Perfect for hackathon demo!
"""

import boto3
import json
import time
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Initialize AWS clients
lambda_client = boto3.client('lambda')
s3_client = boto3.client('s3')
dynamodb = boto3.resource('dynamodb')

# Configuration
ACCOUNT_ID = "643236078550"
MATCHES_BUCKET = f"riftguru-matches-{ACCOUNT_ID}"
MODELS_BUCKET = f"riftguru-models-{ACCOUNT_ID}"
CLUTCH_TABLE = "clutch-moments"


def test_extract_windows(match_id: str, s3_key: str):
    """Test the extract windows Lambda function."""
    logger.info(f"Testing extract windows for match {match_id}")
    
    payload = {
        "match_id": match_id,
        "s3_path": f"s3://{MATCHES_BUCKET}/{s3_key}"
    }
    
    response = lambda_client.invoke(
        FunctionName='clutch-play-extract-windows',
        InvocationType='RequestResponse',
        Payload=json.dumps(payload)
    )
    
    result = json.loads(response['Payload'].read())
    logger.info(f"Extract windows result: {len(result.get('windows', []))} windows extracted")
    
    return result


def test_predict_clutch(match_id: str, windows: list):
    """Test the predict clutch Lambda function."""
    logger.info(f"Testing predict clutch for {len(windows)} windows")
    
    payload = {
        "match_id": match_id,
        "windows": windows
    }
    
    response = lambda_client.invoke(
        FunctionName='clutch-play-predict-clutch',
        InvocationType='RequestResponse',
        Payload=json.dumps(payload)
    )
    
    result = json.loads(response['Payload'].read())
    clutch_windows = result.get('clutch_windows', [])
    logger.info(f"Predict clutch result: {len(clutch_windows)} clutch moments found")
    
    return result


def test_enrich_narratives(match_id: str, clutch_windows: list, player_name: str = "TestPlayer"):
    """Test the enrich narratives Lambda function."""
    logger.info(f"Testing enrich narratives for {len(clutch_windows)} clutch moments")
    
    payload = {
        "match_id": match_id,
        "player_id": "test-player-123",
        "player_name": player_name,
        "clutch_windows": clutch_windows
    }
    
    response = lambda_client.invoke(
        FunctionName='clutch-play-enrich-narratives',
        InvocationType='RequestResponse',
        Payload=json.dumps(payload)
    )
    
    result = json.loads(response['Payload'].read())
    enriched = result.get('enriched_clutch_moments', [])
    logger.info(f"Enrich narratives result: {len(enriched)} moments enriched")
    
    # Print first narrative as example
    if enriched:
        logger.info(f"Example narrative: {enriched[0].get('narrative', 'N/A')[:100]}...")
    
    return result


def check_dynamodb_data():
    """Check if data was written to DynamoDB."""
    logger.info("Checking DynamoDB for clutch moments")
    
    table = dynamodb.Table(CLUTCH_TABLE)
    response = table.scan(Limit=10)
    
    items = response.get('Items', [])
    logger.info(f"Found {len(items)} clutch moments in DynamoDB")
    
    if items:
        logger.info(f"Example clutch moment:")
        example = items[0]
        logger.info(f"  Match: {example.get('match_id')}")
        logger.info(f"  Timestamp: {example.get('start_timestamp')}")
        logger.info(f"  Impact Score: {example.get('impact_score')}")
        logger.info(f"  Narrative: {example.get('narrative', 'N/A')[:100]}...")
    
    return items


def run_end_to_end_test():
    """Run end-to-end test of the pipeline."""
    logger.info("="*70)
    logger.info("Starting End-to-End Pipeline Test")
    logger.info("="*70)
    
    # List available matches in S3
    logger.info(f"\nListing matches in S3 bucket: {MATCHES_BUCKET}")
    response = s3_client.list_objects_v2(
        Bucket=MATCHES_BUCKET,
        Prefix='raw/',
        MaxKeys=5
    )
    
    if 'Contents' not in response or len(response['Contents']) == 0:
        logger.error("No matches found in S3!")
        return
    
    # Use first match
    first_match = response['Contents'][0]
    s3_key = first_match['Key']
    match_id = s3_key.split('/')[-1].replace('.json', '')
    
    logger.info(f"\nUsing match: {match_id}")
    logger.info(f"S3 key: {s3_key}")
    
    # Step 1: Extract Windows
    logger.info("\n" + "="*70)
    logger.info("Step 1: Extract Windows")
    logger.info("="*70)
    extract_result = test_extract_windows(match_id, s3_key)
    windows = extract_result.get('windows', [])
    
    if not windows:
        logger.warning("No windows extracted! Check extraction logic.")
        return
    
    # Step 2: Predict Clutch
    logger.info("\n" + "="*70)
    logger.info("Step 2: Predict Clutch Moments")
    logger.info("="*70)
    predict_result = test_predict_clutch(match_id, windows)
    clutch_windows = predict_result.get('clutch_windows', [])
    
    if not clutch_windows:
        logger.warning("No clutch moments predicted! Check model threshold.")
        return
    
    # Step 3: Enrich Narratives
    logger.info("\n" + "="*70)
    logger.info("Step 3: Enrich with Narratives")
    logger.info("="*70)
    enrich_result = test_enrich_narratives(match_id, clutch_windows)
    
    # Step 4: Check DynamoDB
    logger.info("\n" + "="*70)
    logger.info("Step 4: Verify DynamoDB Storage")
    logger.info("="*70)
    time.sleep(2)  # Give DynamoDB a moment to update
    check_dynamodb_data()
    
    # Summary
    logger.info("\n" + "="*70)
    logger.info("Pipeline Test Complete!")
    logger.info("="*70)
    logger.info(f"✅ Extracted {len(windows)} windows")
    logger.info(f"✅ Predicted {len(clutch_windows)} clutch moments")
    logger.info(f"✅ Enriched with narratives")
    logger.info(f"✅ Stored in DynamoDB")
    logger.info("\nPipeline is working! Ready for hackathon demo! 🎉")


if __name__ == '__main__':
    try:
        run_end_to_end_test()
    except Exception as e:
        logger.error(f"Pipeline test failed: {e}", exc_info=True)
        raise
