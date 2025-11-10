#!/usr/bin/env python3
"""
Quick Demo Test - Uses Local Data

Tests the pipeline with data we already have locally.
Perfect for hackathon demo when time is tight!
"""

import json
import boto3
import logging
from decimal import Decimal

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Initialize clients
dynamodb = boto3.resource('dynamodb')
lambda_client = boto3.client('lambda')

def convert_floats_to_decimal(obj):
    """Convert all floats in a dict/list to Decimal for DynamoDB."""
    if isinstance(obj, list):
        return [convert_floats_to_decimal(i) for i in obj]
    elif isinstance(obj, dict):
        return {k: convert_floats_to_decimal(v) for k, v in obj.items()}
    elif isinstance(obj, float):
        return Decimal(str(obj))
    else:
        return obj

def upload_sample_clutch_moments():
    """Upload sample clutch moments directly to DynamoDB for demo."""
    logger.info("Uploading sample clutch moments to DynamoDB")
    
    table = dynamodb.Table('clutch-moments')
    
    # Load our labeled windows
    with open('data/labeled_windows.json', 'r') as f:
        windows = json.load(f)
    
    # Take top 10 clutch moments
    clutch_windows = [w for w in windows if w['label'] == 1][:10]
    
    logger.info(f"Found {len(clutch_windows)} clutch moments to upload")
    
    for i, window in enumerate(clutch_windows):
        item = {
            'match_id': window['match_id'],
            'start_timestamp': window['start_timestamp'],
            'player_id': 'demo-player-123',
            'player_name': 'DemoPlayer',
            'champion': 'Yasuo',  # Example
            'impact_score': Decimal(str(0.85 + (i * 0.01))),  # Vary scores
            'narrative': f"At {window['start_timestamp']//60000}:{(window['start_timestamp']%60000)//1000:02d}, DemoPlayer executed a game-changing play with {window['features']['kill_count']} kills" + (f" while securing a major objective" if window['features']['objective_flag'] else "") + ". This clutch moment demonstrated exceptional skill and game sense.",
            'features': convert_floats_to_decimal(window['features']),
            'created_at': '2025-11-10T18:00:00Z'
        }
        
        table.put_item(Item=item)
        logger.info(f"Uploaded clutch moment {i+1}/{len(clutch_windows)}")
    
    logger.info("✅ Sample data uploaded successfully!")
    return len(clutch_windows)

def verify_dynamodb_data():
    """Verify data in DynamoDB."""
    logger.info("\nVerifying DynamoDB data...")
    
    table = dynamodb.Table('clutch-moments')
    response = table.scan(Limit=10)
    
    items = response.get('Items', [])
    logger.info(f"Found {len(items)} clutch moments in DynamoDB")
    
    if items:
        logger.info("\nExample clutch moments:")
        for i, item in enumerate(items[:3], 1):
            logger.info(f"\n{i}. Match: {item.get('match_id')}")
            logger.info(f"   Time: {item.get('start_timestamp')}ms")
            logger.info(f"   Impact Score: {item.get('impact_score')}")
            logger.info(f"   Narrative: {item.get('narrative', 'N/A')[:100]}...")
    
    return items

def main():
    logger.info("="*70)
    logger.info("Quick Demo Test - Uploading Sample Data")
    logger.info("="*70)
    
    # Upload sample data
    count = upload_sample_clutch_moments()
    
    # Verify
    items = verify_dynamodb_data()
    
    logger.info("\n" + "="*70)
    logger.info("Demo Data Ready!")
    logger.info("="*70)
    logger.info(f"✅ Uploaded {count} clutch moments")
    logger.info(f"✅ Verified {len(items)} moments in DynamoDB")
    logger.info("\n🎉 Ready for QuickSight dashboard and frontend demo!")
    logger.info("\nNext steps:")
    logger.info("1. Set up QuickSight dashboard: python scripts/setup_quicksight.py")
    logger.info("2. Deploy React frontend")
    logger.info("3. Record demo video")

if __name__ == '__main__':
    try:
        main()
    except Exception as e:
        logger.error(f"Demo test failed: {e}", exc_info=True)
        raise
