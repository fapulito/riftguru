"""
Lambda function to create CloudWatch alarms for Clutch Play monitoring.

This function creates alarms for:
- Error rate > 5% over 5 minutes
- Avg impact_score deviation > 0.15
- P99 latency > 10 seconds
- Bedrock 429 errors > 10 in 1 minute
"""

import json
import logging
import os
import boto3
from typing import Dict, Any, List

# Configure logging
logger = logging.getLogger()
logger.setLevel(os.environ.get("LOG_LEVEL", "INFO"))

# Initialize AWS clients
cloudwatch = boto3.client('cloudwatch')
sns = boto3.client('sns')

# Environment variables
AWS_REGION = os.environ.get('AWS_REGION', 'us-east-1')
AWS_ACCOUNT_ID = os.environ.get('AWS_ACCOUNT_ID')
SNS_TOPIC_NAME = os.environ.get('SNS_TOPIC_NAME', 'clutch-play-alerts')
BASELINE_IMPACT_SCORE = float(os.environ.get('BASELINE_IMPACT_SCORE', '0.80'))


def create_sns_topic() -> str:
    """
    Create SNS topic for alarm notifications if it doesn't exist.
    
    Returns:
        SNS topic ARN
    """
    try:
        # Try to create topic (idempotent operation)
        response = sns.create_topic(Name=SNS_TOPIC_NAME)
        topic_arn = response['TopicArn']
        
        logger.info(f"SNS topic created/verified: {topic_arn}")
        return topic_arn
        
    except Exception as e:
        logger.error(f"Error creating SNS topic: {str(e)}")
        raise


def create_error_rate_alarm(topic_arn: str, function_name: str) -> Dict[str, Any]:
    """
    Create alarm for Lambda error rate > 5% over 5 minutes.
    
    Args:
        topic_arn: SNS topic ARN for notifications
        function_name: Lambda function name to monitor
        
    Returns:
        Alarm creation response
    """
    alarm_name = f"ClutchPlay-{function_name}-HighErrorRate"
    
    response = cloudwatch.put_metric_alarm(
        AlarmName=alarm_name,
        AlarmDescription=f"Alert when {function_name} error rate exceeds 5% over 5 minutes",
        ActionsEnabled=True,
        AlarmActions=[topic_arn],
        MetricName="Errors",
        Namespace="AWS/Lambda",
        Statistic="Sum",
        Dimensions=[
            {
                "Name": "FunctionName",
                "Value": function_name
            }
        ],
        Period=300,  # 5 minutes
        EvaluationPeriods=1,
        Threshold=5.0,
        ComparisonOperator="GreaterThanThreshold",
        TreatMissingData="notBreaching",
        Metrics=[
            {
                "Id": "m1",
                "MetricStat": {
                    "Metric": {
                        "Namespace": "AWS/Lambda",
                        "MetricName": "Errors",
                        "Dimensions": [
                            {
                                "Name": "FunctionName",
                                "Value": function_name
                            }
                        ]
                    },
                    "Period": 300,
                    "Stat": "Sum"
                },
                "ReturnData": False
            },
            {
                "Id": "m2",
                "MetricStat": {
                    "Metric": {
                        "Namespace": "AWS/Lambda",
                        "MetricName": "Invocations",
                        "Dimensions": [
                            {
                                "Name": "FunctionName",
                                "Value": function_name
                            }
                        ]
                    },
                    "Period": 300,
                    "Stat": "Sum"
                },
                "ReturnData": False
            },
            {
                "Id": "e1",
                "Expression": "(m1/m2)*100",
                "Label": "Error Rate (%)",
                "ReturnData": True
            }
        ]
    )
    
    logger.info(f"Created error rate alarm: {alarm_name}")
    return response


def create_impact_score_deviation_alarm(topic_arn: str) -> Dict[str, Any]:
    """
    Create alarm for avg impact_score deviation > 0.15 from baseline.
    
    Args:
        topic_arn: SNS topic ARN for notifications
        
    Returns:
        Alarm creation response
    """
    alarm_name = "ClutchPlay-ImpactScoreDeviation"
    
    # Calculate threshold bounds
    lower_threshold = BASELINE_IMPACT_SCORE - 0.15
    upper_threshold = BASELINE_IMPACT_SCORE + 0.15
    
    # Create alarm for low deviation
    response_low = cloudwatch.put_metric_alarm(
        AlarmName=f"{alarm_name}-Low",
        AlarmDescription=f"Alert when average impact score drops below {lower_threshold:.2f} (baseline: {BASELINE_IMPACT_SCORE:.2f})",
        ActionsEnabled=True,
        AlarmActions=[topic_arn],
        MetricName="ImpactScore",
        Namespace="RiftGuru/ClutchPlay",
        Statistic="Average",
        Period=300,  # 5 minutes
        EvaluationPeriods=2,  # 2 consecutive periods
        Threshold=lower_threshold,
        ComparisonOperator="LessThanThreshold",
        TreatMissingData="notBreaching"
    )
    
    # Create alarm for high deviation
    response_high = cloudwatch.put_metric_alarm(
        AlarmName=f"{alarm_name}-High",
        AlarmDescription=f"Alert when average impact score exceeds {upper_threshold:.2f} (baseline: {BASELINE_IMPACT_SCORE:.2f})",
        ActionsEnabled=True,
        AlarmActions=[topic_arn],
        MetricName="ImpactScore",
        Namespace="RiftGuru/ClutchPlay",
        Statistic="Average",
        Period=300,  # 5 minutes
        EvaluationPeriods=2,  # 2 consecutive periods
        Threshold=upper_threshold,
        ComparisonOperator="GreaterThanThreshold",
        TreatMissingData="notBreaching"
    )
    
    logger.info(f"Created impact score deviation alarms: {alarm_name}-Low and {alarm_name}-High")
    return {"low": response_low, "high": response_high}


def create_latency_alarm(topic_arn: str) -> Dict[str, Any]:
    """
    Create alarm for P99 latency > 10 seconds.
    
    Args:
        topic_arn: SNS topic ARN for notifications
        
    Returns:
        Alarm creation response
    """
    alarm_name = "ClutchPlay-HighLatency-P99"
    
    response = cloudwatch.put_metric_alarm(
        AlarmName=alarm_name,
        AlarmDescription="Alert when P99 clutch prediction latency exceeds 10 seconds",
        ActionsEnabled=True,
        AlarmActions=[topic_arn],
        MetricName="ClutchPredictionLatency",
        Namespace="RiftGuru/ClutchPlay",
        ExtendedStatistic="p99",
        Period=300,  # 5 minutes
        EvaluationPeriods=1,
        Threshold=10000,  # 10 seconds in milliseconds
        ComparisonOperator="GreaterThanThreshold",
        TreatMissingData="notBreaching"
    )
    
    logger.info(f"Created latency alarm: {alarm_name}")
    return response


def create_bedrock_throttling_alarm(topic_arn: str) -> Dict[str, Any]:
    """
    Create alarm for Bedrock 429 errors > 10 in 1 minute.
    
    Args:
        topic_arn: SNS topic ARN for notifications
        
    Returns:
        Alarm creation response
    """
    alarm_name = "ClutchPlay-BedrockThrottling"
    
    response = cloudwatch.put_metric_alarm(
        AlarmName=alarm_name,
        AlarmDescription="Alert when Bedrock throttling (429 errors) exceeds 10 in 1 minute",
        ActionsEnabled=True,
        AlarmActions=[topic_arn],
        MetricName="BedrockThrottling",
        Namespace="RiftGuru/ClutchPlay",
        Statistic="Sum",
        Period=60,  # 1 minute
        EvaluationPeriods=1,
        Threshold=10,
        ComparisonOperator="GreaterThanThreshold",
        TreatMissingData="notBreaching"
    )
    
    logger.info(f"Created Bedrock throttling alarm: {alarm_name}")
    return response


def create_step_functions_failure_alarm(topic_arn: str) -> Dict[str, Any]:
    """
    Create alarm for Step Functions execution failures.
    
    Args:
        topic_arn: SNS topic ARN for notifications
        
    Returns:
        Alarm creation response
    """
    alarm_name = "ClutchPlay-StepFunctionsFailures"
    
    response = cloudwatch.put_metric_alarm(
        AlarmName=alarm_name,
        AlarmDescription="Alert when Step Functions executions fail",
        ActionsEnabled=True,
        AlarmActions=[topic_arn],
        MetricName="ExecutionsFailed",
        Namespace="AWS/States",
        Statistic="Sum",
        Dimensions=[
            {
                "Name": "StateMachineArn",
                "Value": f"arn:aws:states:{AWS_REGION}:{AWS_ACCOUNT_ID}:stateMachine:clutch-play-pipeline"
            }
        ],
        Period=300,  # 5 minutes
        EvaluationPeriods=1,
        Threshold=1,
        ComparisonOperator="GreaterThanOrEqualToThreshold",
        TreatMissingData="notBreaching"
    )
    
    logger.info(f"Created Step Functions failure alarm: {alarm_name}")
    return response


def lambda_handler(event, context):
    """
    Lambda handler to create CloudWatch alarms.
    
    Args:
        event: Lambda event (can contain custom configuration)
        context: Lambda context
        
    Returns:
        Response with created alarms
    """
    try:
        logger.info("Creating CloudWatch alarms for Clutch Play monitoring")
        
        # Create SNS topic for notifications
        topic_arn = create_sns_topic()
        
        # List of Lambda functions to monitor
        lambda_functions = [
            "clutch-play-extract-windows",
            "clutch-play-predict-clutch",
            "clutch-play-enrich-narratives"
        ]
        
        created_alarms = []
        
        # Create error rate alarms for each Lambda function
        for function_name in lambda_functions:
            try:
                create_error_rate_alarm(topic_arn, function_name)
                created_alarms.append(f"ClutchPlay-{function_name}-HighErrorRate")
            except Exception as e:
                logger.error(f"Error creating alarm for {function_name}: {str(e)}")
        
        # Create impact score deviation alarm
        try:
            create_impact_score_deviation_alarm(topic_arn)
            created_alarms.extend([
                "ClutchPlay-ImpactScoreDeviation-Low",
                "ClutchPlay-ImpactScoreDeviation-High"
            ])
        except Exception as e:
            logger.error(f"Error creating impact score alarm: {str(e)}")
        
        # Create latency alarm
        try:
            create_latency_alarm(topic_arn)
            created_alarms.append("ClutchPlay-HighLatency-P99")
        except Exception as e:
            logger.error(f"Error creating latency alarm: {str(e)}")
        
        # Create Bedrock throttling alarm
        try:
            create_bedrock_throttling_alarm(topic_arn)
            created_alarms.append("ClutchPlay-BedrockThrottling")
        except Exception as e:
            logger.error(f"Error creating Bedrock throttling alarm: {str(e)}")
        
        # Create Step Functions failure alarm
        try:
            create_step_functions_failure_alarm(topic_arn)
            created_alarms.append("ClutchPlay-StepFunctionsFailures")
        except Exception as e:
            logger.error(f"Error creating Step Functions alarm: {str(e)}")
        
        logger.info(f"Successfully created {len(created_alarms)} alarms")
        
        return {
            "statusCode": 200,
            "body": json.dumps({
                "message": "Alarms created successfully",
                "snsTopicArn": topic_arn,
                "alarmsCreated": created_alarms,
                "totalAlarms": len(created_alarms)
            })
        }
        
    except Exception as e:
        logger.error(f"Error creating alarms: {str(e)}", exc_info=True)
        return {
            "statusCode": 500,
            "body": json.dumps({
                "error": str(e),
                "message": "Failed to create alarms"
            })
        }
