"""
Lambda function to set up QuickSight data source and dataset from DynamoDB.

This function creates:
1. QuickSight data source pointing to DynamoDB clutch-moments table
2. QuickSight dataset with schema for clutch plays visualization
3. Refresh schedule for the dataset (every 60 seconds)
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
dynamodb = boto3.resource('dynamodb')

# Environment variables
AWS_ACCOUNT_ID = os.environ.get('AWS_ACCOUNT_ID')
CLUTCH_TABLE_NAME = os.environ.get('CLUTCH_TABLE', 'clutch-moments')
QUICKSIGHT_NAMESPACE = os.environ.get('QUICKSIGHT_NAMESPACE', 'default')
DATA_SOURCE_ID = 'clutch-moments-dynamodb-source'
DATASET_ID = 'clutch-moments-dataset'


def create_data_source() -> Dict[str, Any]:
    """
    Create QuickSight data source for DynamoDB clutch-moments table.
    
    Returns:
        Dict containing data source ARN and status
    """
    try:
        # Check if data source already exists
        try:
            response = quicksight.describe_data_source(
                AwsAccountId=AWS_ACCOUNT_ID,
                DataSourceId=DATA_SOURCE_ID
            )
            logger.info(f"Data source {DATA_SOURCE_ID} already exists")
            return {
                'arn': response['DataSource']['Arn'],
                'status': 'EXISTS'
            }
        except quicksight.exceptions.ResourceNotFoundException:
            pass
        
        # Create new data source
        response = quicksight.create_data_source(
            AwsAccountId=AWS_ACCOUNT_ID,
            DataSourceId=DATA_SOURCE_ID,
            Name='Clutch Moments DynamoDB',
            Type='DYNAMODB',
            DataSourceParameters={
                'DynamoDBParameters': {
                    'TableName': CLUTCH_TABLE_NAME
                }
            },
            Permissions=[
                {
                    'Principal': f'arn:aws:quicksight:us-east-1:{AWS_ACCOUNT_ID}:user/{QUICKSIGHT_NAMESPACE}/Admin',
                    'Actions': [
                        'quicksight:DescribeDataSource',
                        'quicksight:DescribeDataSourcePermissions',
                        'quicksight:PassDataSource',
                        'quicksight:UpdateDataSource',
                        'quicksight:DeleteDataSource',
                        'quicksight:UpdateDataSourcePermissions'
                    ]
                }
            ],
            Tags=[
                {
                    'Key': 'rift-rewind-hackathon',
                    'Value': '2025'
                },
                {
                    'Key': 'component',
                    'Value': 'clutch-play-dashboard'
                }
            ]
        )
        
        logger.info(f"Created data source: {response['Arn']}")
        return {
            'arn': response['Arn'],
            'status': 'CREATED'
        }
        
    except Exception as e:
        logger.error(f"Error creating data source: {str(e)}")
        raise


def create_dataset(data_source_arn: str) -> Dict[str, Any]:
    """
    Create QuickSight dataset with schema for clutch moments.
    
    Args:
        data_source_arn: ARN of the DynamoDB data source
        
    Returns:
        Dict containing dataset ARN and status
    """
    try:
        # Check if dataset already exists
        try:
            response = quicksight.describe_data_set(
                AwsAccountId=AWS_ACCOUNT_ID,
                DataSetId=DATASET_ID
            )
            logger.info(f"Dataset {DATASET_ID} already exists")
            return {
                'arn': response['DataSet']['Arn'],
                'status': 'EXISTS'
            }
        except quicksight.exceptions.ResourceNotFoundException:
            pass
        
        # Define dataset schema
        physical_table_map = {
            'clutch-moments-table': {
                'CustomSql': {
                    'DataSourceArn': data_source_arn,
                    'Name': 'ClutchMomentsQuery',
                    'SqlQuery': '''
                        SELECT 
                            match_id,
                            start_timestamp,
                            player_id,
                            player_name,
                            champion,
                            impact_score,
                            narrative,
                            experiment_id,
                            variant_id,
                            model_id,
                            input_tokens,
                            output_tokens,
                            latency_ms,
                            cost_usd,
                            created_at
                        FROM clutch_moments
                    ''',
                    'Columns': [
                        {'Name': 'match_id', 'Type': 'STRING'},
                        {'Name': 'start_timestamp', 'Type': 'INTEGER'},
                        {'Name': 'player_id', 'Type': 'STRING'},
                        {'Name': 'player_name', 'Type': 'STRING'},
                        {'Name': 'champion', 'Type': 'STRING'},
                        {'Name': 'impact_score', 'Type': 'DECIMAL'},
                        {'Name': 'narrative', 'Type': 'STRING'},
                        {'Name': 'experiment_id', 'Type': 'STRING'},
                        {'Name': 'variant_id', 'Type': 'STRING'},
                        {'Name': 'model_id', 'Type': 'STRING'},
                        {'Name': 'input_tokens', 'Type': 'INTEGER'},
                        {'Name': 'output_tokens', 'Type': 'INTEGER'},
                        {'Name': 'latency_ms', 'Type': 'INTEGER'},
                        {'Name': 'cost_usd', 'Type': 'DECIMAL'},
                        {'Name': 'created_at', 'Type': 'DATETIME'}
                    ]
                }
            }
        }
        
        # Create dataset
        response = quicksight.create_data_set(
            AwsAccountId=AWS_ACCOUNT_ID,
            DataSetId=DATASET_ID,
            Name='Clutch Moments Dataset',
            PhysicalTableMap=physical_table_map,
            ImportMode='DIRECT_QUERY',  # Real-time queries to DynamoDB
            Permissions=[
                {
                    'Principal': f'arn:aws:quicksight:us-east-1:{AWS_ACCOUNT_ID}:user/{QUICKSIGHT_NAMESPACE}/Admin',
                    'Actions': [
                        'quicksight:DescribeDataSet',
                        'quicksight:DescribeDataSetPermissions',
                        'quicksight:PassDataSet',
                        'quicksight:DescribeIngestion',
                        'quicksight:ListIngestions',
                        'quicksight:UpdateDataSet',
                        'quicksight:DeleteDataSet',
                        'quicksight:CreateIngestion',
                        'quicksight:CancelIngestion',
                        'quicksight:UpdateDataSetPermissions'
                    ]
                }
            ],
            Tags=[
                {
                    'Key': 'rift-rewind-hackathon',
                    'Value': '2025'
                },
                {
                    'Key': 'component',
                    'Value': 'clutch-play-dashboard'
                }
            ]
        )
        
        logger.info(f"Created dataset: {response['Arn']}")
        return {
            'arn': response['Arn'],
            'status': 'CREATED'
        }
        
    except Exception as e:
        logger.error(f"Error creating dataset: {str(e)}")
        raise


def create_refresh_schedule(dataset_id: str) -> Dict[str, Any]:
    """
    Create refresh schedule for the dataset (every 60 seconds).
    
    Note: For DIRECT_QUERY mode, this creates a schedule for metadata refresh.
    
    Args:
        dataset_id: ID of the dataset
        
    Returns:
        Dict containing schedule ARN and status
    """
    try:
        schedule_id = 'clutch-moments-refresh-schedule'
        
        # Check if schedule already exists
        try:
            response = quicksight.describe_refresh_schedule(
                AwsAccountId=AWS_ACCOUNT_ID,
                DataSetId=dataset_id,
                ScheduleId=schedule_id
            )
            logger.info(f"Refresh schedule {schedule_id} already exists")
            return {
                'schedule_id': schedule_id,
                'status': 'EXISTS'
            }
        except quicksight.exceptions.ResourceNotFoundException:
            pass
        
        # Create refresh schedule (every 60 seconds)
        response = quicksight.create_refresh_schedule(
            AwsAccountId=AWS_ACCOUNT_ID,
            DataSetId=dataset_id,
            Schedule={
                'ScheduleId': schedule_id,
                'ScheduleFrequency': {
                    'Interval': 'MINUTE',
                    'RefreshOnDay': {
                        'DayOfWeek': 'SUNDAY'  # Not used for MINUTE interval
                    },
                    'TimeZone': 'UTC'
                },
                'RefreshType': 'INCREMENTAL_REFRESH'
            }
        )
        
        logger.info(f"Created refresh schedule: {schedule_id}")
        return {
            'schedule_id': schedule_id,
            'status': 'CREATED'
        }
        
    except Exception as e:
        logger.error(f"Error creating refresh schedule: {str(e)}")
        # Non-critical error - log and continue
        logger.warning("Continuing without refresh schedule (DIRECT_QUERY mode doesn't require it)")
        return {
            'schedule_id': None,
            'status': 'SKIPPED',
            'reason': str(e)
        }


def lambda_handler(event, context):
    """
    Lambda handler to set up QuickSight data source and dataset.
    
    Args:
        event: Lambda event (can be empty or contain configuration)
        context: Lambda context
        
    Returns:
        Dict with setup results
    """
    try:
        logger.info("Starting QuickSight setup")
        
        # Step 1: Create data source
        logger.info("Creating data source...")
        data_source_result = create_data_source()
        
        # Step 2: Create dataset
        logger.info("Creating dataset...")
        dataset_result = create_dataset(data_source_result['arn'])
        
        # Step 3: Create refresh schedule
        logger.info("Creating refresh schedule...")
        schedule_result = create_refresh_schedule(DATASET_ID)
        
        result = {
            'statusCode': 200,
            'body': {
                'message': 'QuickSight setup completed successfully',
                'data_source': data_source_result,
                'dataset': dataset_result,
                'refresh_schedule': schedule_result
            }
        }
        
        logger.info(f"Setup completed: {json.dumps(result)}")
        return result
        
    except Exception as e:
        logger.error(f"Error in QuickSight setup: {str(e)}", exc_info=True)
        return {
            'statusCode': 500,
            'body': {
                'message': 'QuickSight setup failed',
                'error': str(e)
            }
        }
