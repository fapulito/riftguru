from aws_cdk import (
    Stack,
    Duration,
    RemovalPolicy,
    aws_s3 as s3,
    aws_dynamodb as dynamodb,
    aws_logs as logs,
    aws_lambda as lambda_,
    aws_stepfunctions as sfn,
    aws_iam as iam,
    aws_apigateway as apigw,
    Tags
)
from constructs import Construct
import json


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
                    id="DeleteOldEvaluationSamples",
                    enabled=True,
                    prefix="evaluation-samples/",
                    expiration=Duration.days(90)
                ),
                s3.LifecycleRule(
                    id="DeleteOldManualEvaluations",
                    enabled=True,
                    prefix="manual-evaluations/",
                    expiration=Duration.days(180)
                )
            ],
            removal_policy=RemovalPolicy.RETAIN
        )

        # Lambda execution role with necessary permissions
        lambda_role = iam.Role(
            self,
            "ClutchPlayLambdaRole",
            assumed_by=iam.ServicePrincipal("lambda.amazonaws.com"),
            managed_policies=[
                iam.ManagedPolicy.from_aws_managed_policy_name("service-role/AWSLambdaBasicExecutionRole")
            ]
        )
        
        # Grant permissions to Lambda role
        self.matches_bucket.grant_read(lambda_role)
        self.models_bucket.grant_read(lambda_role)
        self.clutch_table.grant_read_write_data(lambda_role)
        self.experiments_table.grant_read_write_data(lambda_role)
        self.experiment_metrics_table.grant_read_write_data(lambda_role)
        self.evaluation_bucket.grant_read_write(lambda_role)
        
        # Grant Bedrock permissions
        lambda_role.add_to_policy(
            iam.PolicyStatement(
                effect=iam.Effect.ALLOW,
                actions=[
                    "bedrock:InvokeModel",
                    "bedrock:InvokeModelWithResponseStream"
                ],
                resources=["*"]
            )
        )
        
        # Grant CloudWatch metrics permissions
        lambda_role.add_to_policy(
            iam.PolicyStatement(
                effect=iam.Effect.ALLOW,
                actions=[
                    "cloudwatch:PutMetricData",
                    "cloudwatch:PutDashboard",
                    "cloudwatch:GetDashboard",
                    "cloudwatch:DeleteDashboards",
                    "cloudwatch:PutMetricAlarm",
                    "cloudwatch:DescribeAlarms",
                    "cloudwatch:DeleteAlarms"
                ],
                resources=["*"]
            )
        )
        
        # Grant SNS permissions for alarm notifications
        lambda_role.add_to_policy(
            iam.PolicyStatement(
                effect=iam.Effect.ALLOW,
                actions=[
                    "sns:CreateTopic",
                    "sns:Subscribe",
                    "sns:Publish",
                    "sns:GetTopicAttributes",
                    "sns:SetTopicAttributes"
                ],
                resources=[f"arn:aws:sns:{self.region}:{self.account}:clutch-play-alerts"]
            )
        )
        
        # Grant QuickSight permissions for dashboard embedding
        lambda_role.add_to_policy(
            iam.PolicyStatement(
                effect=iam.Effect.ALLOW,
                actions=[
                    "quicksight:CreateDataSource",
                    "quicksight:DescribeDataSource",
                    "quicksight:CreateDataSet",
                    "quicksight:DescribeDataSet",
                    "quicksight:CreateRefreshSchedule",
                    "quicksight:DescribeRefreshSchedule",
                    "quicksight:CreateAnalysis",
                    "quicksight:DescribeAnalysis",
                    "quicksight:CreateDashboard",
                    "quicksight:DescribeDashboard",
                    "quicksight:UpdateDashboard",
                    "quicksight:UpdateDashboardPublishedVersion",
                    "quicksight:GenerateEmbedUrlForRegisteredUser",
                    "quicksight:DescribeUser",
                    "quicksight:RegisterUser"
                ],
                resources=["*"]
            )
        )
        
        # Lambda function: Fetch Matches (placeholder)
        self.fetch_matches_fn = lambda_.Function(
            self,
            "FetchMatchesFunction",
            function_name="clutch-play-fetch-matches",
            runtime=lambda_.Runtime.PYTHON_3_12,
            handler="handler.lambda_handler",
            code=lambda_.Code.from_asset("./lambda/fetch_matches"),
            role=lambda_role,
            memory_size=512,
            timeout=Duration.seconds(30),
            environment={
                "MATCHES_BUCKET": self.matches_bucket.bucket_name,
                "LOG_LEVEL": "INFO"
            },
            log_group=self.lambda_log_group
        )
        
        # Lambda function: Process Matches (placeholder)
        self.process_matches_fn = lambda_.Function(
            self,
            "ProcessMatchesFunction",
            function_name="clutch-play-process-matches",
            runtime=lambda_.Runtime.PYTHON_3_12,
            handler="handler.lambda_handler",
            code=lambda_.Code.from_asset("./lambda/process_matches"),
            role=lambda_role,
            memory_size=512,
            timeout=Duration.seconds(30),
            environment={
                "MATCHES_BUCKET": self.matches_bucket.bucket_name,
                "LOG_LEVEL": "INFO"
            },
            log_group=self.lambda_log_group
        )
        
        # Lambda function: Extract Windows
        self.extract_windows_fn = lambda_.Function(
            self,
            "ExtractWindowsFunction",
            function_name="clutch-play-extract-windows",
            runtime=lambda_.Runtime.PYTHON_3_12,
            handler="handler.lambda_handler",
            code=lambda_.Code.from_asset("./lambda/extract_windows"),
            role=lambda_role,
            memory_size=512,
            timeout=Duration.seconds(30),
            environment={
                "MATCHES_BUCKET": self.matches_bucket.bucket_name,
                "LOG_LEVEL": "INFO"
            },
            log_group=self.lambda_log_group
        )
        
        # Lambda function: Predict Clutch
        self.predict_clutch_fn = lambda_.Function(
            self,
            "PredictClutchFunction",
            function_name="clutch-play-predict-clutch",
            runtime=lambda_.Runtime.PYTHON_3_12,
            handler="handler.lambda_handler",
            code=lambda_.Code.from_asset("./lambda/predict_clutch"),
            role=lambda_role,
            memory_size=1024,
            timeout=Duration.seconds(30),
            environment={
                "MODEL_S3_BUCKET": self.models_bucket.bucket_name,
                "MODEL_S3_KEY": "clutch_lgbm.pkl",
                "CLUTCH_THRESHOLD": "0.75",
                "EVALUATION_BUCKET": self.evaluation_bucket.bucket_name,
                "EVALUATION_SAMPLE_RATE": "0.01",
                "LOG_LEVEL": "INFO"
            },
            log_group=self.lambda_log_group
        )
        
        # Lambda function: Enrich Narratives
        self.enrich_narratives_fn = lambda_.Function(
            self,
            "EnrichNarrativesFunction",
            function_name="clutch-play-enrich-narratives",
            runtime=lambda_.Runtime.PYTHON_3_12,
            handler="handler.lambda_handler",
            code=lambda_.Code.from_asset("./lambda/enrich_narratives"),
            role=lambda_role,
            memory_size=512,
            timeout=Duration.seconds(60),
            environment={
                "CLUTCH_TABLE": self.clutch_table.table_name,
                "EXPERIMENTS_TABLE": self.experiments_table.table_name,
                "EXPERIMENT_METRICS_TABLE": self.experiment_metrics_table.table_name,
                "EVALUATION_BUCKET": self.evaluation_bucket.bucket_name,
                "BEDROCK_MODEL_ID": "anthropic.claude-3-sonnet-20240229-v1:0",
                "BEDROCK_MAX_TOKENS": "200",
                "MAX_CLUTCH_MOMENTS": "10",
                "CONCURRENT_REQUESTS": "5",
                "LOG_LEVEL": "INFO"
            },
            log_group=self.lambda_log_group
        )
        
        # Lambda function: Generate Recap (placeholder)
        self.generate_recap_fn = lambda_.Function(
            self,
            "GenerateRecapFunction",
            function_name="clutch-play-generate-recap",
            runtime=lambda_.Runtime.PYTHON_3_12,
            handler="handler.lambda_handler",
            code=lambda_.Code.from_asset("./lambda/generate_recap"),
            role=lambda_role,
            memory_size=512,
            timeout=Duration.seconds(60),
            environment={
                "CLUTCH_TABLE": self.clutch_table.table_name,
                "BEDROCK_MODEL_ID": "anthropic.claude-3-sonnet-20240229-v1:0",
                "LOG_LEVEL": "INFO"
            },
            log_group=self.lambda_log_group
        )
        
        # Lambda function: Update Dashboard (placeholder)
        self.update_dashboard_fn = lambda_.Function(
            self,
            "UpdateDashboardFunction",
            function_name="clutch-play-update-dashboard",
            runtime=lambda_.Runtime.PYTHON_3_12,
            handler="handler.lambda_handler",
            code=lambda_.Code.from_asset("./lambda/update_dashboard"),
            role=lambda_role,
            memory_size=256,
            timeout=Duration.seconds(30),
            environment={
                "CLUTCH_TABLE": self.clutch_table.table_name,
                "LOG_LEVEL": "INFO"
            },
            log_group=self.lambda_log_group
        )
        
        # Lambda function: Setup QuickSight
        self.setup_quicksight_fn = lambda_.Function(
            self,
            "SetupQuickSightFunction",
            function_name="clutch-play-setup-quicksight",
            runtime=lambda_.Runtime.PYTHON_3_12,
            handler="handler.lambda_handler",
            code=lambda_.Code.from_asset("./lambda/setup_quicksight"),
            role=lambda_role,
            memory_size=512,
            timeout=Duration.seconds(60),
            environment={
                "AWS_ACCOUNT_ID": self.account,
                "CLUTCH_TABLE": self.clutch_table.table_name,
                "QUICKSIGHT_NAMESPACE": "default",
                "LOG_LEVEL": "INFO"
            },
            log_group=self.lambda_log_group
        )
        
        # Lambda function: Create QuickSight Dashboard
        self.create_dashboard_fn = lambda_.Function(
            self,
            "CreateQuickSightDashboardFunction",
            function_name="clutch-play-create-dashboard",
            runtime=lambda_.Runtime.PYTHON_3_12,
            handler="handler.lambda_handler",
            code=lambda_.Code.from_asset("./lambda/create_quicksight_dashboard"),
            role=lambda_role,
            memory_size=512,
            timeout=Duration.seconds(60),
            environment={
                "AWS_ACCOUNT_ID": self.account,
                "QUICKSIGHT_NAMESPACE": "default",
                "LOG_LEVEL": "INFO"
            },
            log_group=self.lambda_log_group
        )
        
        # Lambda function: Generate Embed URL
        self.generate_embed_url_fn = lambda_.Function(
            self,
            "GenerateEmbedUrlFunction",
            function_name="clutch-play-generate-embed-url",
            runtime=lambda_.Runtime.PYTHON_3_12,
            handler="handler.lambda_handler",
            code=lambda_.Code.from_asset("./lambda/generate_embed_url"),
            role=lambda_role,
            memory_size=256,
            timeout=Duration.seconds(30),
            environment={
                "AWS_ACCOUNT_ID": self.account,
                "DASHBOARD_ID": "clutch-moments-dashboard",
                "QUICKSIGHT_NAMESPACE": "default",
                "SESSION_LIFETIME_MINUTES": "600",
                "LOG_LEVEL": "INFO"
            },
            log_group=self.lambda_log_group
        )
        
        # Lambda function: Create CloudWatch Dashboard
        self.create_dashboard_fn = lambda_.Function(
            self,
            "CreateCloudWatchDashboardFunction",
            function_name="clutch-play-create-dashboard",
            runtime=lambda_.Runtime.PYTHON_3_12,
            handler="handler.lambda_handler",
            code=lambda_.Code.from_asset("./lambda/create_cloudwatch_dashboard"),
            role=lambda_role,
            memory_size=256,
            timeout=Duration.seconds(60),
            environment={
                "DASHBOARD_NAME": "ClutchPlayMonitoring",
                "LOG_LEVEL": "INFO"
            },
            log_group=self.lambda_log_group
        )
        
        # Lambda function: Create CloudWatch Alarms
        self.create_alarms_fn = lambda_.Function(
            self,
            "CreateCloudWatchAlarmsFunction",
            function_name="clutch-play-create-alarms",
            runtime=lambda_.Runtime.PYTHON_3_12,
            handler="handler.lambda_handler",
            code=lambda_.Code.from_asset("./lambda/create_cloudwatch_alarms"),
            role=lambda_role,
            memory_size=256,
            timeout=Duration.seconds(60),
            environment={
                "AWS_ACCOUNT_ID": self.account,
                "SNS_TOPIC_NAME": "clutch-play-alerts",
                "BASELINE_IMPACT_SCORE": "0.80",
                "LOG_LEVEL": "INFO"
            },
            log_group=self.lambda_log_group
        )
        
        # API Gateway for embed URL generation
        self.api = apigw.RestApi(
            self,
            "ClutchPlayApi",
            rest_api_name="clutch-play-api",
            description="API for Clutch Play dashboard embedding",
            default_cors_preflight_options=apigw.CorsOptions(
                allow_origins=apigw.Cors.ALL_ORIGINS,  # Configure for your domain in production
                allow_methods=apigw.Cors.ALL_METHODS,
                allow_headers=["Content-Type", "Authorization"]
            )
        )
        
        # API Gateway integration for embed URL
        embed_url_integration = apigw.LambdaIntegration(
            self.generate_embed_url_fn,
            proxy=True
        )
        
        # Add /embed-url endpoint
        embed_url_resource = self.api.root.add_resource("embed-url")
        embed_url_resource.add_method("POST", embed_url_integration)
        
        # Output API endpoint
        from aws_cdk import CfnOutput
        CfnOutput(
            self,
            "ApiEndpoint",
            value=self.api.url,
            description="API Gateway endpoint for embed URL generation"
        )
        
        CfnOutput(
            self,
            "DashboardId",
            value="clutch-moments-dashboard",
            description="QuickSight dashboard ID"
        )
        
        # Load state machine definition
        with open("state_machine_definition.json", "r") as f:
            state_machine_def = json.load(f)
        
        # Replace Lambda ARN placeholders
        state_machine_def_str = json.dumps(state_machine_def)
        state_machine_def_str = state_machine_def_str.replace(
            "${FetchMatchesLambdaArn}", self.fetch_matches_fn.function_arn
        )
        state_machine_def_str = state_machine_def_str.replace(
            "${ProcessMatchesLambdaArn}", self.process_matches_fn.function_arn
        )
        state_machine_def_str = state_machine_def_str.replace(
            "${ExtractWindowsLambdaArn}", self.extract_windows_fn.function_arn
        )
        state_machine_def_str = state_machine_def_str.replace(
            "${PredictClutchLambdaArn}", self.predict_clutch_fn.function_arn
        )
        state_machine_def_str = state_machine_def_str.replace(
            "${EnrichNarrativesLambdaArn}", self.enrich_narratives_fn.function_arn
        )
        state_machine_def_str = state_machine_def_str.replace(
            "${GenerateRecapLambdaArn}", self.generate_recap_fn.function_arn
        )
        state_machine_def_str = state_machine_def_str.replace(
            "${UpdateDashboardLambdaArn}", self.update_dashboard_fn.function_arn
        )
        
        # Create Step Functions state machine
        self.state_machine = sfn.CfnStateMachine(
            self,
            "ClutchPlayStateMachine",
            state_machine_name="clutch-play-pipeline",
            definition_string=state_machine_def_str,
            role_arn=self.create_state_machine_role().role_arn,
            logging_configuration=sfn.CfnStateMachine.LoggingConfigurationProperty(
                level="ALL",
                include_execution_data=True,
                destinations=[
                    sfn.CfnStateMachine.LogDestinationProperty(
                        cloud_watch_logs_log_group=sfn.CfnStateMachine.CloudWatchLogsLogGroupProperty(
                            log_group_arn=self.state_machine_log_group.log_group_arn
                        )
                    )
                ]
            )
        )
        
        # Grant Lambda invoke permissions to state machine
        self.fetch_matches_fn.grant_invoke(iam.ServicePrincipal("states.amazonaws.com"))
        self.process_matches_fn.grant_invoke(iam.ServicePrincipal("states.amazonaws.com"))
        self.extract_windows_fn.grant_invoke(iam.ServicePrincipal("states.amazonaws.com"))
        self.predict_clutch_fn.grant_invoke(iam.ServicePrincipal("states.amazonaws.com"))
        self.enrich_narratives_fn.grant_invoke(iam.ServicePrincipal("states.amazonaws.com"))
        self.generate_recap_fn.grant_invoke(iam.ServicePrincipal("states.amazonaws.com"))
        self.update_dashboard_fn.grant_invoke(iam.ServicePrincipal("states.amazonaws.com"))
    
    def create_state_machine_role(self) -> iam.Role:
        """Create IAM role for Step Functions state machine."""
        role = iam.Role(
            self,
            "StateMachineRole",
            assumed_by=iam.ServicePrincipal("states.amazonaws.com"),
            description="Execution role for Clutch Play pipeline state machine"
        )
        
        # Grant Lambda invoke permissions
        role.add_to_policy(
            iam.PolicyStatement(
                effect=iam.Effect.ALLOW,
                actions=["lambda:InvokeFunction"],
                resources=[
                    self.fetch_matches_fn.function_arn,
                    self.process_matches_fn.function_arn,
                    self.extract_windows_fn.function_arn,
                    self.predict_clutch_fn.function_arn,
                    self.enrich_narratives_fn.function_arn,
                    self.generate_recap_fn.function_arn,
                    self.update_dashboard_fn.function_arn
                ]
            )
        )
        
        # Grant CloudWatch Logs permissions
        role.add_to_policy(
            iam.PolicyStatement(
                effect=iam.Effect.ALLOW,
                actions=[
                    "logs:CreateLogDelivery",
                    "logs:GetLogDelivery",
                    "logs:UpdateLogDelivery",
                    "logs:DeleteLogDelivery",
                    "logs:ListLogDeliveries",
                    "logs:PutResourcePolicy",
                    "logs:DescribeResourcePolicies",
                    "logs:DescribeLogGroups"
                ],
                resources=["*"]
            )
        )
        
        return role
