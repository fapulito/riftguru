"""
Lambda function for storing enriched clutch moments to DynamoDB.

This module handles:
- Parsing enriched clutch moments from input
- Converting data types for DynamoDB compatibility
- Writing clutch moments to DynamoDB with retry logic
- Query helper functions for retrieving clutch moments

Requirements: 3.5, 5.1
"""

import boto3
import os
import json
import time
from datetime import datetime, timezone
from decimal import Decimal
from typing import Dict, List, Optional
from botocore.exceptions import ClientError

# Initialize DynamoDB client
dynamodb = boto3.resource('dynamodb')
table_name = os.environ.get('CLUTCH_TABLE', 'clutch-moments')
clutch_table = dynamodb.Table(table_name)


def convert_to_decimal(obj):
    """
    Recursively convert float values to Decimal for DynamoDB compatibility.
    
    Args:
        obj: Object to convert (dict, list, float, or other)
        
    Returns:
        Object with floats converted to Decimal
    """
    if isinstance(obj, float):
        return Decimal(str(obj))
    elif isinstance(obj, dict):
        return {k: convert_to_decimal(v) for k, v in obj.items()}
    elif isinstance(obj, list):
        return [convert_to_decimal(item) for item in obj]
    else:
        return obj


def store_clutch_moment(moment: Dict, max_retries: int = 3) -> bool:
    """
    Store a single clutch moment to DynamoDB with retry logic.
    
    Args:
        moment: Clutch moment data to store
        max_retries: Maximum number of retry attempts for throttling
        
    Returns:
        True if successful, False otherwise
        
    Raises:
        ClientError: If non-retryable error occurs
    """
    # Convert impact_score and other floats to Decimal
    item = convert_to_decimal(moment)
    
    # Add created_at timestamp if not present
    if 'created_at' not in item:
        item['created_at'] = datetime.now(timezone.utc).isoformat()
    
    # Retry logic for DynamoDB throttling
    for attempt in range(max_retries):
        try:
            clutch_table.put_item(Item=item)
            return True
            
        except ClientError as e:
            error_code = e.response['Error']['Code']
            
            # Retry on throttling errors
            if error_code in ['ProvisionedThroughputExceededException', 'ThrottlingException']:
                if attempt < max_retries - 1:
                    # Exponential backoff: 0.1s, 0.2s, 0.4s
                    wait_time = 0.1 * (2 ** attempt)
                    time.sleep(wait_time)
                    continue
                else:
                    # Max retries exceeded
                    raise
            else:
                # Non-retryable error
                raise
    
    return False


def get_clutch_moments_by_match(match_id: str) -> List[Dict]:
    """
    Retrieve all clutch moments for a specific match.
    
    Args:
        match_id: Match identifier
        
    Returns:
        List of clutch moments sorted by timestamp
    """
    try:
        response = clutch_table.query(
            KeyConditionExpression=boto3.dynamodb.conditions.Key('match_id').eq(match_id),
            ScanIndexForward=True  # Sort by timestamp ascending
        )
        
        items = response.get('Items', [])
        
        # Convert Decimal back to float for JSON serialization
        return json.loads(json.dumps(items, default=str))
        
    except ClientError as e:
        print(f"Error querying clutch moments for match {match_id}: {e}")
        return []


def get_top_clutch_moments_by_player(player_id: str, limit: int = 10) -> List[Dict]:
    """
    Retrieve top clutch moments for a player using GSI.
    
    Args:
        player_id: Player identifier
        limit: Maximum number of moments to return (default: 10)
        
    Returns:
        List of top clutch moments sorted by impact_score descending
    """
    try:
        response = clutch_table.query(
            IndexName='player-clutch-index',
            KeyConditionExpression=boto3.dynamodb.conditions.Key('player_id').eq(player_id),
            ScanIndexForward=False,  # Sort by impact_score descending
            Limit=limit
        )
        
        items = response.get('Items', [])
        
        # Convert Decimal back to float for JSON serialization
        return json.loads(json.dumps(items, default=str))
        
    except ClientError as e:
        print(f"Error querying top clutch moments for player {player_id}: {e}")
        return []


def handler(event, context):
    """
    Lambda handler for storing enriched clutch moments to DynamoDB.
    
    Input event format:
    {
        "match_id": "NA1_4567890123",
        "player_id": "abc123",
        "player_name": "SummonerXYZ",
        "enriched_clutch_moments": [
            {
                "start_timestamp": 720000,
                "champion": "Yasuo",
                "impact_score": 0.87,
                "narrative": "...",
                "features": {...},
                "experiment_id": "haiku-vs-sonnet-2025-01",
                "variant_id": "variant_a",
                "model_id": "anthropic.claude-3-haiku-20240307-v1:0",
                "input_tokens": 150,
                "output_tokens": 75,
                "latency_ms": 450,
                "cost_usd": 0.00015
            }
        ]
    }
    
    Returns:
    {
        "statusCode": 200,
        "match_id": "NA1_4567890123",
        "stored_count": 5,
        "failed_count": 0
    }
    """
    try:
        match_id = event['match_id']
        player_id = event['player_id']
        player_name = event['player_name']
        enriched_moments = event['enriched_clutch_moments']
        
        stored_count = 0
        failed_count = 0
        errors = []
        
        # Store each clutch moment
        for moment in enriched_moments:
            try:
                # Build complete item
                item = {
                    'match_id': match_id,
                    'start_timestamp': moment['start_timestamp'],
                    'player_id': player_id,
                    'player_name': player_name,
                    'champion': moment.get('champion', 'Unknown'),
                    'impact_score': moment['impact_score'],
                    'narrative': moment['narrative'],
                    'features': moment.get('features', {}),
                }
                
                # Add experiment metadata if present
                if 'experiment_id' in moment:
                    item['experiment_id'] = moment['experiment_id']
                if 'variant_id' in moment:
                    item['variant_id'] = moment['variant_id']
                if 'model_id' in moment:
                    item['model_id'] = moment['model_id']
                if 'input_tokens' in moment:
                    item['input_tokens'] = moment['input_tokens']
                if 'output_tokens' in moment:
                    item['output_tokens'] = moment['output_tokens']
                if 'latency_ms' in moment:
                    item['latency_ms'] = moment['latency_ms']
                if 'cost_usd' in moment:
                    item['cost_usd'] = moment['cost_usd']
                
                # Store to DynamoDB
                if store_clutch_moment(item):
                    stored_count += 1
                else:
                    failed_count += 1
                    errors.append(f"Failed to store moment at {moment['start_timestamp']}")
                    
            except Exception as e:
                failed_count += 1
                error_msg = f"Error storing moment at {moment.get('start_timestamp', 'unknown')}: {str(e)}"
                errors.append(error_msg)
                print(error_msg)
        
        # Return success response
        response = {
            'statusCode': 200,
            'match_id': match_id,
            'stored_count': stored_count,
            'failed_count': failed_count
        }
        
        if errors:
            response['errors'] = errors
        
        return response
        
    except KeyError as e:
        error_msg = f"Missing required field: {str(e)}"
        print(error_msg)
        return {
            'statusCode': 400,
            'error': error_msg
        }
        
    except Exception as e:
        error_msg = f"Unexpected error: {str(e)}"
        print(error_msg)
        return {
            'statusCode': 500,
            'error': error_msg
        }
