"""
Lambda function to create QuickSight dashboard with "Top Clutch Plays" visualization.

This function creates:
1. QuickSight analysis with table visual showing top 5 clutch moments
2. QuickSight dashboard published from the analysis
3. Configured with proper sorting and column selection
"""

import boto3
import json
import os
import logging
from typing import Dict, Any, List

# Configure logging
logger = logging.getLogger()
logger.setLevel(os.environ.get("LOG_LEVEL", "INFO"))

# AWS clients
quicksight = boto3.client('quicksight')

# Environment variables
AWS_ACCOUNT_ID = os.environ.get('AWS_ACCOUNT_ID')
QUICKSIGHT_NAMESPACE = os.environ.get('QUICKSIGHT_NAMESPACE', 'default')
DATASET_ID = 'clutch-moments-dataset'
ANALYSIS_ID = 'clutch-moments-analysis'
DASHBOARD_ID = 'clutch-moments-dashboard'


def create_analysis(dataset_arn: str) -> Dict[str, Any]:
    """
    Create QuickSight analysis with Top Clutch Plays visualization.
    
    Args:
        dataset_arn: ARN of the clutch moments dataset
        
    Returns:
        Dict containing analysis ARN and status
    """
    try:
        # Check if analysis already exists
        try:
            response = quicksight.describe_analysis(
                AwsAccountId=AWS_ACCOUNT_ID,
                AnalysisId=ANALYSIS_ID
            )
            logger.info(f"Analysis {ANALYSIS_ID} already exists")
            return {
                'arn': response['Analysis']['Arn'],
                'status': 'EXISTS'
            }
        except quicksight.exceptions.ResourceNotFoundException:
            pass
        
        # Define analysis definition with Top Clutch Plays table
        analysis_definition = {
            'DataSetIdentifierDeclarations': [
                {
                    'Identifier': 'clutch-moments',
                    'DataSetArn': dataset_arn
                }
            ],
            'Sheets': [
                {
                    'SheetId': 'top-clutch-plays-sheet',
                    'Name': 'Top Clutch Plays',
                    'Visuals': [
                        {
                            'TableVisual': {
                                'VisualId': 'top-clutch-table',
                                'Title': {
                                    'Visibility': 'VISIBLE',
                                    'FormatText': {
                                        'PlainText': 'Top 5 Clutch Plays'
                                    }
                                },
                                'Subtitle': {
                                    'Visibility': 'VISIBLE',
                                    'FormatText': {
                                        'PlainText': 'Highest impact moments ranked by ML score'
                                    }
                                },
                                'ChartConfiguration': {
                                    'FieldWells': {
                                        'TableAggregatedFieldWells': {
                                            'GroupBy': [
                                                {
                                                    'CategoricalDimensionField': {
                                                        'FieldId': 'player_name',
                                                        'Column': {
                                                            'DataSetIdentifier': 'clutch-moments',
                                                            'ColumnName': 'player_name'
                                                        }
                                                    }
                                                },
                                                {
                                                    'CategoricalDimensionField': {
                                                        'FieldId': 'champion',
                                                        'Column': {
                                                            'DataSetIdentifier': 'clutch-moments',
                                                            'ColumnName': 'champion'
                                                        }
                                                    }
                                                },
                                                {
                                                    'NumericalDimensionField': {
                                                        'FieldId': 'timestamp',
                                                        'Column': {
                                                            'DataSetIdentifier': 'clutch-moments',
                                                            'ColumnName': 'start_timestamp'
                                                        },
                                                        'FormatConfiguration': {
                                                            'FormatConfiguration': {
                                                                'NumberDisplayFormatConfiguration': {
                                                                    'DecimalPlacesConfiguration': {
                                                                        'DecimalPlaces': 0
                                                                    }
                                                                }
                                                            }
                                                        }
                                                    }
                                                },
                                                {
                                                    'CategoricalDimensionField': {
                                                        'FieldId': 'narrative',
                                                        'Column': {
                                                            'DataSetIdentifier': 'clutch-moments',
                                                            'ColumnName': 'narrative'
                                                        }
                                                    }
                                                }
                                            ],
                                            'Values': [
                                                {
                                                    'NumericalMeasureField': {
                                                        'FieldId': 'impact_score',
                                                        'Column': {
                                                            'DataSetIdentifier': 'clutch-moments',
                                                            'ColumnName': 'impact_score'
                                                        },
                                                        'AggregationFunction': {
                                                            'SimpleNumericalAggregation': 'MAX'
                                                        },
                                                        'FormatConfiguration': {
                                                            'FormatConfiguration': {
                                                                'NumberDisplayFormatConfiguration': {
                                                                    'DecimalPlacesConfiguration': {
                                                                        'DecimalPlaces': 2
                                                                    }
                                                                }
                                                            }
                                                        }
                                                    }
                                                }
                                            ]
                                        }
                                    },
                                    'SortConfiguration': {
                                        'RowSort': [
                                            {
                                                'FieldSort': {
                                                    'FieldId': 'impact_score',
                                                    'Direction': 'DESC'
                                                }
                                            }
                                        ]
                                    },
                                    'TableOptions': {
                                        'HeaderStyle': {
                                            'TextBoxOptions': {
                                                'Visibility': 'VISIBLE'
                                            },
                                            'Height': 25
                                        },
                                        'CellStyle': {
                                            'Height': 40
                                        }
                                    }
                                }
                            }
                        }
                    ],
                    'Layouts': [
                        {
                            'Configuration': {
                                'GridLayout': {
                                    'Elements': [
                                        {
                                            'ElementId': 'top-clutch-table',
                                            'ElementType': 'VISUAL',
                                            'ColumnIndex': 0,
                                            'ColumnSpan': 12,
                                            'RowIndex': 0,
                                            'RowSpan': 12
                                        }
                                    ]
                                }
                            }
                        }
                    ]
                }
            ],
            'CalculatedFields': [],
            'ParameterDeclarations': [],
            'FilterGroups': [
                {
                    'FilterGroupId': 'top-5-filter',
                    'Filters': [
                        {
                            'TopBottomFilter': {
                                'FilterId': 'top-5',
                                'Column': {
                                    'DataSetIdentifier': 'clutch-moments',
                                    'ColumnName': 'impact_score'
                                },
                                'Limit': 5,
                                'AggregationSortConfigurations': [
                                    {
                                        'Column': {
                                            'DataSetIdentifier': 'clutch-moments',
                                            'ColumnName': 'impact_score'
                                        },
                                        'SortDirection': 'DESC',
                                        'AggregationFunction': {
                                            'NumericalAggregationFunction': {
                                                'SimpleNumericalAggregation': 'MAX'
                                            }
                                        }
                                    }
                                ],
                                'TimeGranularity': 'YEAR'
                            }
                        }
                    ],
                    'ScopeConfiguration': {
                        'SelectedSheets': {
                            'SheetVisualScopingConfigurations': [
                                {
                                    'SheetId': 'top-clutch-plays-sheet',
                                    'Scope': 'ALL_VISUALS'
                                }
                            ]
                        }
                    },
                    'Status': 'ENABLED'
                }
            ]
        }
        
        # Create analysis
        response = quicksight.create_analysis(
            AwsAccountId=AWS_ACCOUNT_ID,
            AnalysisId=ANALYSIS_ID,
            Name='Clutch Moments Analysis',
            Definition=analysis_definition,
            Permissions=[
                {
                    'Principal': f'arn:aws:quicksight:us-east-1:{AWS_ACCOUNT_ID}:user/{QUICKSIGHT_NAMESPACE}/Admin',
                    'Actions': [
                        'quicksight:RestoreAnalysis',
                        'quicksight:UpdateAnalysisPermissions',
                        'quicksight:DeleteAnalysis',
                        'quicksight:DescribeAnalysisPermissions',
                        'quicksight:QueryAnalysis',
                        'quicksight:DescribeAnalysis',
                        'quicksight:UpdateAnalysis'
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
        
        logger.info(f"Created analysis: {response['Arn']}")
        return {
            'arn': response['Arn'],
            'status': 'CREATED'
        }
        
    except Exception as e:
        logger.error(f"Error creating analysis: {str(e)}")
        raise


def create_dashboard(analysis_arn: str, dataset_arn: str) -> Dict[str, Any]:
    """
    Create QuickSight dashboard from analysis.
    
    Args:
        analysis_arn: ARN of the source analysis
        dataset_arn: ARN of the clutch moments dataset
        
    Returns:
        Dict containing dashboard ARN and status
    """
    try:
        # Check if dashboard already exists
        try:
            response = quicksight.describe_dashboard(
                AwsAccountId=AWS_ACCOUNT_ID,
                DashboardId=DASHBOARD_ID
            )
            logger.info(f"Dashboard {DASHBOARD_ID} already exists")
            return {
                'arn': response['Dashboard']['Arn'],
                'status': 'EXISTS'
            }
        except quicksight.exceptions.ResourceNotFoundException:
            pass
        
        # Create dashboard from analysis
        response = quicksight.create_dashboard(
            AwsAccountId=AWS_ACCOUNT_ID,
            DashboardId=DASHBOARD_ID,
            Name='Clutch Moments Dashboard',
            SourceEntity={
                'SourceTemplate': {
                    'DataSetReferences': [
                        {
                            'DataSetPlaceholder': 'clutch-moments',
                            'DataSetArn': dataset_arn
                        }
                    ],
                    'Arn': analysis_arn
                }
            },
            Permissions=[
                {
                    'Principal': f'arn:aws:quicksight:us-east-1:{AWS_ACCOUNT_ID}:user/{QUICKSIGHT_NAMESPACE}/Admin',
                    'Actions': [
                        'quicksight:DescribeDashboard',
                        'quicksight:ListDashboardVersions',
                        'quicksight:UpdateDashboardPermissions',
                        'quicksight:QueryDashboard',
                        'quicksight:UpdateDashboard',
                        'quicksight:DeleteDashboard',
                        'quicksight:DescribeDashboardPermissions',
                        'quicksight:UpdateDashboardPublishedVersion'
                    ]
                }
            ],
            DashboardPublishOptions={
                'AdHocFilteringOption': {
                    'AvailabilityStatus': 'ENABLED'
                },
                'ExportToCSVOption': {
                    'AvailabilityStatus': 'ENABLED'
                },
                'SheetControlsOption': {
                    'VisibilityState': 'EXPANDED'
                }
            },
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
        
        logger.info(f"Created dashboard: {response['Arn']}")
        return {
            'arn': response['Arn'],
            'status': 'CREATED'
        }
        
    except Exception as e:
        logger.error(f"Error creating dashboard: {str(e)}")
        raise


def lambda_handler(event, context):
    """
    Lambda handler to create QuickSight dashboard with Top Clutch Plays visualization.
    
    Args:
        event: Lambda event containing dataset_arn
        context: Lambda context
        
    Returns:
        Dict with creation results
    """
    try:
        logger.info("Starting QuickSight dashboard creation")
        
        # Get dataset ARN from event or construct it
        dataset_arn = event.get('dataset_arn')
        if not dataset_arn:
            dataset_arn = f"arn:aws:quicksight:us-east-1:{AWS_ACCOUNT_ID}:dataset/{DATASET_ID}"
        
        # Step 1: Create analysis
        logger.info("Creating analysis...")
        analysis_result = create_analysis(dataset_arn)
        
        # Step 2: Create dashboard
        logger.info("Creating dashboard...")
        dashboard_result = create_dashboard(analysis_result['arn'], dataset_arn)
        
        result = {
            'statusCode': 200,
            'body': {
                'message': 'QuickSight dashboard created successfully',
                'analysis': analysis_result,
                'dashboard': dashboard_result
            }
        }
        
        logger.info(f"Dashboard creation completed: {json.dumps(result)}")
        return result
        
    except Exception as e:
        logger.error(f"Error in dashboard creation: {str(e)}", exc_info=True)
        return {
            'statusCode': 500,
            'body': {
                'message': 'Dashboard creation failed',
                'error': str(e)
            }
        }
