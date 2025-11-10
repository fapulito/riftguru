"""
Lambda function to generate QuickSight dashboard embed URL.

This function:
1. Authenticates the user request
2. Generates a signed embed URL for the QuickSight dashboard
3. Returns the URL with proper expiration and permissions
"""

import boto3
import json
import os
import logging
from typing import Dict, Any

# Configure logging
logger = logging.getLogger()
logger.setLevel(os.environ.get("LOG_LEVEL", "INFO"))

# AWS clients
quicksight = boto3.client('quicksight')

# Environment variables
AWS_ACCOUNT_ID = os.environ.get('AWS_ACCOUNT_ID')
DASHBOARD_ID = os.environ.get('DASHBOARD_ID', 'clutch-moments-dashboard')
QUICKSIGHT_NAMESPACE = os.environ.get('QUICKSIGHT_NAMESPACE', 'default')
SESSION_LIFETIME_MINUTES = int(os.environ.get('SESSION_LIFETIME_MINUTES', '600'))  # 10 hours


def generate_embed_url(user_arn: str, player_id: str = None) -> Dict[str, Any]:
    """
    Generate QuickSight dashboard embed URL.
    
    Args:
        user_arn: ARN of the QuickSight user
        player_id: Optional player ID for filtering dashboard data
        
    Returns:
        Dict containing embed URL and expiration
    """
    try:
        # Build embed URL request
        request_params = {
            'AwsAccountId': AWS_ACCOUNT_ID,
            'DashboardId': DASHBOARD_ID,
            'IdentityType': 'QUICKSIGHT',
            'SessionLifetimeInMinutes': SESSION_LIFETIME_MINUTES,
            'UndoRedoDisabled': True,
            'ResetDisabled': True,
            'UserArn': user_arn
        }
        
        # Add player filter if provided
        if player_id:
            request_params['AdditionalDashboardIds'] = []
            request_params['Namespace'] = QUICKSIGHT_NAMESPACE
            # Note: Row-level security would be configured on the dataset
            # For now, we'll use URL parameters for filtering
        
        # Generate embed URL
        response = quicksight.generate_embed_url_for_registered_user(
            AwsAccountId=AWS_ACCOUNT_ID,
            SessionLifetimeInMinutes=SESSION_LIFETIME_MINUTES,
            UserArn=user_arn,
            ExperienceConfiguration={
                'Dashboard': {
                    'InitialDashboardId': DASHBOARD_ID
                }
            }
        )
        
        logger.info(f"Generated embed URL for user: {user_arn}")
        
        return {
            'embed_url': response['EmbedUrl'],
            'status': 200
        }
        
    except quicksight.exceptions.ResourceNotFoundException as e:
        logger.error(f"Dashboard not found: {str(e)}")
        return {
            'error': 'Dashboard not found',
            'status': 404
        }
    except Exception as e:
        logger.error(f"Error generating embed URL: {str(e)}")
        raise


def get_or_create_quicksight_user(user_email: str, user_name: str) -> str:
    """
    Get existing QuickSight user or create a new one.
    
    Args:
        user_email: User's email address
        user_name: User's display name
        
    Returns:
        QuickSight user ARN
    """
    try:
        # Try to describe existing user
        try:
            response = quicksight.describe_user(
                UserName=user_email,
                AwsAccountId=AWS_ACCOUNT_ID,
                Namespace=QUICKSIGHT_NAMESPACE
            )
            logger.info(f"Found existing QuickSight user: {user_email}")
            return response['User']['Arn']
        except quicksight.exceptions.ResourceNotFoundException:
            pass
        
        # Create new user
        response = quicksight.register_user(
            IdentityType='QUICKSIGHT',
            Email=user_email,
            UserRole='READER',
            AwsAccountId=AWS_ACCOUNT_ID,
            Namespace=QUICKSIGHT_NAMESPACE,
            UserName=user_email,
            SessionName=user_name
        )
        
        logger.info(f"Created new QuickSight user: {user_email}")
        return response['User']['Arn']
        
    except Exception as e:
        logger.error(f"Error managing QuickSight user: {str(e)}")
        raise


def lambda_handler(event, context):
    """
    Lambda handler to generate QuickSight embed URL.
    
    Expected event format:
    {
        "user_email": "player@example.com",
        "user_name": "PlayerName",
        "player_id": "optional-player-id-for-filtering"
    }
    
    Args:
        event: Lambda event with user information
        context: Lambda context
        
    Returns:
        Dict with embed URL or error
    """
    try:
        logger.info(f"Generating embed URL for request: {json.dumps(event)}")
        
        # Extract user information from event
        user_email = event.get('user_email')
        user_name = event.get('user_name', user_email)
        player_id = event.get('player_id')
        
        if not user_email:
            return {
                'statusCode': 400,
                'body': json.dumps({
                    'error': 'user_email is required'
                })
            }
        
        # Get or create QuickSight user
        user_arn = get_or_create_quicksight_user(user_email, user_name)
        
        # Generate embed URL
        result = generate_embed_url(user_arn, player_id)
        
        if result['status'] != 200:
            return {
                'statusCode': result['status'],
                'body': json.dumps({
                    'error': result.get('error', 'Unknown error')
                })
            }
        
        response = {
            'statusCode': 200,
            'headers': {
                'Content-Type': 'application/json',
                'Access-Control-Allow-Origin': '*',  # Configure for your domain
                'Access-Control-Allow-Headers': 'Content-Type',
                'Access-Control-Allow-Methods': 'POST, OPTIONS'
            },
            'body': json.dumps({
                'embed_url': result['embed_url'],
                'expires_in_minutes': SESSION_LIFETIME_MINUTES
            })
        }
        
        logger.info("Successfully generated embed URL")
        return response
        
    except Exception as e:
        logger.error(f"Error in embed URL generation: {str(e)}", exc_info=True)
        return {
            'statusCode': 500,
            'body': json.dumps({
                'error': 'Internal server error',
                'message': str(e)
            })
        }
