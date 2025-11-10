from aws_cdk import (
    Stack,
    Duration,
    RemovalPolicy,
    aws_s3 as s3,
    aws_dynamodb as dynamodb,
    aws_logs as logs,
    Tags
)
from constructs import Construct


class ClutchPlayStack(Stack):
    def __init__(self, scope: Construct, construct_id: str, **kwargs) -> None:
        super().__init__(scope, construct_id, **kwargs)
        
        # Add resource tagging for hackathon
        Tags.of(self).add("rift-rewind-hackathon", "2025")
        
        # S3 bucket for raw match data
        self.matches_bucket = s3.Bucket(
            self,
            "MatchesBucket",
            bucket_name=f"riftguru-matches-{self.account}",
            versioned=False,
            encryption=s3.BucketEncryption.S3_MANAGED,
            block_public_access=s3.BlockPublicAccess.BLOCK_ALL,
            lifecycle_rules=[
                s3.LifecycleRule(
                    id="DeleteOldMatches",
                    enabled=True,
                    expiration=Duration.days(90)
                )
            ],
            removal_policy=RemovalPolicy.RETAIN
        )
        
        # S3 bucket for ML models
        self.models_bucket = s3.Bucket(
            self,
            "ModelsBucket",
            bucket_name=f"riftguru-models-{self.account}",
            versioned=True,
            encryption=s3.BucketEncryption.S3_MANAGED,
            block_public_access=s3.BlockPublicAccess.BLOCK_ALL,
            removal_policy=RemovalPolicy.RETAIN
        )
        
        # DynamoDB table for clutch moments
        self.clutch_table = dynamodb.Table(
            self,
            "ClutchMomentsTable",
            table_name="clutch-moments",
            partition_key=dynamodb.Attribute(
                name="match_id",
                type=dynamodb.AttributeType.STRING
            ),
            sort_key=dynamodb.Attribute(
                name="start_timestamp",
                type=dynamodb.AttributeType.NUMBER
            ),
            billing_mode=dynamodb.BillingMode.PAY_PER_REQUEST,
            point_in_time_recovery=True,
            removal_policy=RemovalPolicy.RETAIN
        )
        
        # Add Global Secondary Index for player queries
        self.clutch_table.add_global_secondary_index(
            index_name="player-clutch-index",
            partition_key=dynamodb.Attribute(
                name="player_id",
                type=dynamodb.AttributeType.STRING
            ),
            sort_key=dynamodb.Attribute(
                name="impact_score",
                type=dynamodb.AttributeType.NUMBER
            ),
            projection_type=dynamodb.ProjectionType.ALL
        )
        
        # Add Global Secondary Index for experiment queries
        self.clutch_table.add_global_secondary_index(
            index_name="experiment-variant-index",
            partition_key=dynamodb.Attribute(
                name="experiment_id",
                type=dynamodb.AttributeType.STRING
            ),
            sort_key=dynamodb.Attribute(
                name="variant_id",
                type=dynamodb.AttributeType.STRING
            ),
            projection_type=dynamodb.ProjectionType.ALL
        )
        
        # CloudWatch Log Group for application logs
        self.app_log_group = logs.LogGroup(
            self,
            "ClutchPlayAppLogs",
            log_group_name="/aws/riftguru/clutch-play",
            retention=logs.RetentionDays.ONE_WEEK,
            removal_policy=RemovalPolicy.DESTROY
        )
        
        # CloudWatch Log Group for Step Functions
        self.state_machine_log_group = logs.LogGroup(
            self,
            "StateMachineLogs",
            log_group_name="/aws/states/clutch-play-pipeline",
            retention=logs.RetentionDays.ONE_WEEK,
            removal_policy=RemovalPolicy.DESTROY
        )
        
        # CloudWatch Log Group for Lambda functions
        self.lambda_log_group = logs.LogGroup(
            self,
            "LambdaLogs",
            log_group_name="/aws/lambda/clutch-play",
            retention=logs.RetentionDays.ONE_WEEK,
            removal_policy=RemovalPolicy.DESTROY
        )
        
        # DynamoDB table for A/B test experiments
        self.experiments_table = dynamodb.Table(
            self,
            "ExperimentsTable",
            table_name="experiments",
            partition_key=dynamodb.Attribute(
                name="experiment_id",
                type=dynamodb.AttributeType.STRING
            ),
            billing_mode=dynamodb.BillingMode.PAY_PER_REQUEST,
            point_in_time_recovery=True,
            removal_policy=RemovalPolicy.RETAIN
        )
        
        # Add GSI for querying active experiments
        self.experiments_table.add_global_secondary_index(
            index_name="status-index",
            partition_key=dynamodb.Attribute(
                name="status",
                type=dynamodb.AttributeType.STRING
            ),
            sort_key=dynamodb.Attribute(
                name="start_date",
                type=dynamodb.AttributeType.STRING
            ),
            projection_type=dynamodb.ProjectionType.ALL
        )
        
        # DynamoDB table for experiment metrics
        self.experiment_metrics_table = dynamodb.Table(
            self,
            "ExperimentMetricsTable",
            table_name="experiment-metrics",
            partition_key=dynamodb.Attribute(
                name="experiment_id",
                type=dynamodb.AttributeType.STRING
            ),
            sort_key=dynamodb.Attribute(
                name="timestamp",
                type=dynamodb.AttributeType.STRING
            ),
            billing_mode=dynamodb.BillingMode.PAY_PER_REQUEST,
            removal_policy=RemovalPolicy.RETAIN
        )
        
        # S3 bucket for evaluation samples
        self.evaluation_bucket = s3.Bucket(
            self,
            "EvaluationBucket",
            bucket_name=f"riftguru-evaluation-{self.account}",
            versioned=False,
            encryption=s3.BucketEncryption.S3_MANAGED,
            block_public_access=s3.BlockPublicAccess.BLOCK_ALL,
            lifecycle_rules=[
                s3.LifecycleRule(
                    id="DeleteOldSamples",
                    enabled=True,
                    expiration=Duration.days(180)
                )
            ],
            removal_policy=RemovalPolicy.RETAIN
        )
