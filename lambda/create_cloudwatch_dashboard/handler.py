"""
Lambda function to create CloudWatch dashboard for Clutch Play monitoring.

This function creates a comprehensive dashboard with widgets for:
- ClutchPredictionLatency metric
- Impact score distribution
- Lambda error rates
- Bedrock API call counts
"""

import json
import logging
import os
import boto3
from typing import Dict, Any

# Configure logging
logger = logging.getLogger()
logger.setLevel(os.environ.get("LOG_LEVEL", "INFO"))

# Initialize AWS clients
cloudwatch = boto3.client('cloudwatch')

# Environment variables
AWS_REGION = os.environ.get('AWS_REGION', 'us-east-1')
DASHBOARD_NAME = os.environ.get('DASHBOARD_NAME', 'ClutchPlayMonitoring')


def create_dashboard_body() -> Dict[str, Any]:
    """
    Create the CloudWatch dashboard JSON definition.
    
    Returns:
        Dashboard body as a dictionary
    """
    return {
        "widgets": [
            # Row 1: Latency Metrics
            {
                "type": "metric",
                "x": 0,
                "y": 0,
                "width": 12,
                "height": 6,
                "properties": {
                    "metrics": [
                        ["AWS/Lambda", "ClutchPredictionLatency", {"stat": "Average", "label": "Avg Latency"}],
                        ["...", {"stat": "p50", "label": "P50 Latency"}],
                        ["...", {"stat": "p95", "label": "P95 Latency"}],
                        ["...", {"stat": "p99", "label": "P99 Latency"}]
                    ],
                    "view": "timeSeries",
                    "stacked": False,
                    "region": AWS_REGION,
                    "title": "Clutch Prediction Latency",
                    "period": 300,
                    "yAxis": {
                        "left": {
                            "label": "Milliseconds",
                            "showUnits": False
                        }
                    },
                    "annotations": {
                        "horizontal": [
                            {
                                "label": "Target P99 < 10s",
                                "value": 10000,
                                "fill": "above",
                                "color": "#d62728"
                            }
                        ]
                    }
                }
            },
            {
                "type": "metric",
                "x": 12,
                "y": 0,
                "width": 12,
                "height": 6,
                "properties": {
                    "metrics": [
                        ["RiftGuru/ClutchPlay", "ImpactScore", {"stat": "Average", "label": "Avg Impact Score"}],
                        ["...", {"stat": "p50", "label": "Median Impact Score"}],
                        ["...", {"stat": "Maximum", "label": "Max Impact Score"}],
                        ["...", {"stat": "Minimum", "label": "Min Impact Score"}]
                    ],
                    "view": "timeSeries",
                    "stacked": False,
                    "region": AWS_REGION,
                    "title": "Impact Score Distribution",
                    "period": 300,
                    "yAxis": {
                        "left": {
                            "label": "Score (0-1)",
                            "showUnits": False,
                            "min": 0,
                            "max": 1
                        }
                    },
                    "annotations": {
                        "horizontal": [
                            {
                                "label": "Clutch Threshold (0.75)",
                                "value": 0.75,
                                "color": "#2ca02c"
                            }
                        ]
                    }
                }
            },
            
            # Row 2: Lambda Error Rates
            {
                "type": "metric",
                "x": 0,
                "y": 6,
                "width": 8,
                "height": 6,
                "properties": {
                    "metrics": [
                        ["AWS/Lambda", "Errors", {"stat": "Sum", "label": "Extract Windows Errors"}, {"FunctionName": "clutch-play-extract-windows"}],
                        ["...", {"FunctionName": "clutch-play-predict-clutch"}],
                        ["...", {"FunctionName": "clutch-play-enrich-narratives"}]
                    ],
                    "view": "timeSeries",
                    "stacked": False,
                    "region": AWS_REGION,
                    "title": "Lambda Error Count",
                    "period": 300,
                    "yAxis": {
                        "left": {
                            "label": "Count",
                            "showUnits": False
                        }
                    }
                }
            },
            {
                "type": "metric",
                "x": 8,
                "y": 6,
                "width": 8,
                "height": 6,
                "properties": {
                    "metrics": [
                        [{"expression": "m1/(m1+m2)*100", "label": "Extract Windows Error Rate", "id": "e1"}],
                        [{"expression": "m3/(m3+m4)*100", "label": "Predict Clutch Error Rate", "id": "e2"}],
                        [{"expression": "m5/(m5+m6)*100", "label": "Enrich Narratives Error Rate", "id": "e3"}],
                        ["AWS/Lambda", "Errors", {"stat": "Sum", "id": "m1", "visible": False}, {"FunctionName": "clutch-play-extract-windows"}],
                        [".", "Invocations", {"stat": "Sum", "id": "m2", "visible": False}, {"FunctionName": "clutch-play-extract-windows"}],
                        [".", "Errors", {"stat": "Sum", "id": "m3", "visible": False}, {"FunctionName": "clutch-play-predict-clutch"}],
                        [".", "Invocations", {"stat": "Sum", "id": "m4", "visible": False}, {"FunctionName": "clutch-play-predict-clutch"}],
                        [".", "Errors", {"stat": "Sum", "id": "m5", "visible": False}, {"FunctionName": "clutch-play-enrich-narratives"}],
                        [".", "Invocations", {"stat": "Sum", "id": "m6", "visible": False}, {"FunctionName": "clutch-play-enrich-narratives"}]
                    ],
                    "view": "timeSeries",
                    "stacked": False,
                    "region": AWS_REGION,
                    "title": "Lambda Error Rate (%)",
                    "period": 300,
                    "yAxis": {
                        "left": {
                            "label": "Percentage",
                            "showUnits": False
                        }
                    },
                    "annotations": {
                        "horizontal": [
                            {
                                "label": "Alert Threshold (5%)",
                                "value": 5,
                                "fill": "above",
                                "color": "#d62728"
                            }
                        ]
                    }
                }
            },
            {
                "type": "metric",
                "x": 16,
                "y": 6,
                "width": 8,
                "height": 6,
                "properties": {
                    "metrics": [
                        ["AWS/Lambda", "Duration", {"stat": "Average", "label": "Extract Windows"}, {"FunctionName": "clutch-play-extract-windows"}],
                        ["...", {"FunctionName": "clutch-play-predict-clutch"}],
                        ["...", {"FunctionName": "clutch-play-enrich-narratives"}]
                    ],
                    "view": "timeSeries",
                    "stacked": False,
                    "region": AWS_REGION,
                    "title": "Lambda Duration (Avg)",
                    "period": 300,
                    "yAxis": {
                        "left": {
                            "label": "Milliseconds",
                            "showUnits": False
                        }
                    }
                }
            },
            
            # Row 3: Bedrock API Metrics
            {
                "type": "metric",
                "x": 0,
                "y": 12,
                "width": 12,
                "height": 6,
                "properties": {
                    "metrics": [
                        ["RiftGuru/ClutchPlay", "BedrockApiCalls", {"stat": "Sum", "label": "Total API Calls"}],
                        [".", "BedrockApiSuccess", {"stat": "Sum", "label": "Successful Calls"}],
                        [".", "BedrockApiErrors", {"stat": "Sum", "label": "Failed Calls"}],
                        [".", "BedrockThrottling", {"stat": "Sum", "label": "Throttled (429)"}]
                    ],
                    "view": "timeSeries",
                    "stacked": False,
                    "region": AWS_REGION,
                    "title": "Bedrock API Call Counts",
                    "period": 300,
                    "yAxis": {
                        "left": {
                            "label": "Count",
                            "showUnits": False
                        }
                    }
                }
            },
            {
                "type": "metric",
                "x": 12,
                "y": 12,
                "width": 12,
                "height": 6,
                "properties": {
                    "metrics": [
                        ["RiftGuru/ClutchPlay", "BedrockLatency", {"stat": "Average", "label": "Avg Latency"}],
                        ["...", {"stat": "p50", "label": "P50 Latency"}],
                        ["...", {"stat": "p95", "label": "P95 Latency"}]
                    ],
                    "view": "timeSeries",
                    "stacked": False,
                    "region": AWS_REGION,
                    "title": "Bedrock API Latency",
                    "period": 300,
                    "yAxis": {
                        "left": {
                            "label": "Milliseconds",
                            "showUnits": False
                        }
                    },
                    "annotations": {
                        "horizontal": [
                            {
                                "label": "Target < 5s",
                                "value": 5000,
                                "fill": "above",
                                "color": "#ff7f0e"
                            }
                        ]
                    }
                }
            },
            
            # Row 4: Cost and Token Metrics
            {
                "type": "metric",
                "x": 0,
                "y": 18,
                "width": 8,
                "height": 6,
                "properties": {
                    "metrics": [
                        ["RiftGuru/ClutchPlay", "BedrockInputTokens", {"stat": "Sum", "label": "Input Tokens"}],
                        [".", "BedrockOutputTokens", {"stat": "Sum", "label": "Output Tokens"}]
                    ],
                    "view": "timeSeries",
                    "stacked": True,
                    "region": AWS_REGION,
                    "title": "Bedrock Token Usage",
                    "period": 300,
                    "yAxis": {
                        "left": {
                            "label": "Tokens",
                            "showUnits": False
                        }
                    }
                }
            },
            {
                "type": "metric",
                "x": 8,
                "y": 18,
                "width": 8,
                "height": 6,
                "properties": {
                    "metrics": [
                        ["RiftGuru/ClutchPlay", "BedrockCost", {"stat": "Sum", "label": "Total Cost"}]
                    ],
                    "view": "timeSeries",
                    "stacked": False,
                    "region": AWS_REGION,
                    "title": "Bedrock API Cost (USD)",
                    "period": 300,
                    "yAxis": {
                        "left": {
                            "label": "USD",
                            "showUnits": False
                        }
                    }
                }
            },
            {
                "type": "metric",
                "x": 16,
                "y": 18,
                "width": 8,
                "height": 6,
                "properties": {
                    "metrics": [
                        ["RiftGuru/ClutchPlay", "ClutchMomentsDetected", {"stat": "Sum", "label": "Clutch Moments"}],
                        [".", "WindowsProcessed", {"stat": "Sum", "label": "Windows Processed"}]
                    ],
                    "view": "timeSeries",
                    "stacked": False,
                    "region": AWS_REGION,
                    "title": "Processing Volume",
                    "period": 300,
                    "yAxis": {
                        "left": {
                            "label": "Count",
                            "showUnits": False
                        }
                    }
                }
            },
            
            # Row 5: Step Functions Metrics
            {
                "type": "metric",
                "x": 0,
                "y": 24,
                "width": 12,
                "height": 6,
                "properties": {
                    "metrics": [
                        ["AWS/States", "ExecutionsFailed", {"stat": "Sum", "label": "Failed Executions"}],
                        [".", "ExecutionsSucceeded", {"stat": "Sum", "label": "Successful Executions"}],
                        [".", "ExecutionsTimedOut", {"stat": "Sum", "label": "Timed Out"}]
                    ],
                    "view": "timeSeries",
                    "stacked": False,
                    "region": AWS_REGION,
                    "title": "Step Functions Execution Status",
                    "period": 300,
                    "yAxis": {
                        "left": {
                            "label": "Count",
                            "showUnits": False
                        }
                    }
                }
            },
            {
                "type": "metric",
                "x": 12,
                "y": 24,
                "width": 12,
                "height": 6,
                "properties": {
                    "metrics": [
                        ["AWS/States", "ExecutionTime", {"stat": "Average", "label": "Avg Execution Time"}],
                        ["...", {"stat": "p95", "label": "P95 Execution Time"}]
                    ],
                    "view": "timeSeries",
                    "stacked": False,
                    "region": AWS_REGION,
                    "title": "Step Functions Execution Time",
                    "period": 300,
                    "yAxis": {
                        "left": {
                            "label": "Milliseconds",
                            "showUnits": False
                        }
                    }
                }
            }
        ]
    }


def lambda_handler(event, context):
    """
    Lambda handler to create or update CloudWatch dashboard.
    
    Args:
        event: Lambda event (can be empty or contain dashboard configuration)
        context: Lambda context
        
    Returns:
        Response with dashboard ARN and status
    """
    try:
        logger.info(f"Creating CloudWatch dashboard: {DASHBOARD_NAME}")
        
        # Create dashboard body
        dashboard_body = create_dashboard_body()
        
        # Create or update dashboard
        response = cloudwatch.put_dashboard(
            DashboardName=DASHBOARD_NAME,
            DashboardBody=json.dumps(dashboard_body)
        )
        
        logger.info(f"Dashboard created successfully: {DASHBOARD_NAME}")
        
        # Get dashboard ARN
        dashboard_arn = f"arn:aws:cloudwatch::{context.invoked_function_arn.split(':')[4]}:dashboard/{DASHBOARD_NAME}"
        
        return {
            "statusCode": 200,
            "body": json.dumps({
                "message": "Dashboard created successfully",
                "dashboardName": DASHBOARD_NAME,
                "dashboardArn": dashboard_arn,
                "region": AWS_REGION
            })
        }
        
    except Exception as e:
        logger.error(f"Error creating dashboard: {str(e)}", exc_info=True)
        return {
            "statusCode": 500,
            "body": json.dumps({
                "error": str(e),
                "message": "Failed to create dashboard"
            })
        }
