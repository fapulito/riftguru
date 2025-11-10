# RiftGuru Clutch Play Infrastructure

## Overview

This document describes the AWS infrastructure created for the RiftGuru Clutch Play Detection module.

## Resources Created

### S3 Buckets

#### 1. Matches Bucket (`riftguru-matches-{account}`)
- **Purpose**: Store raw match JSON data from Riot API
- **Encryption**: S3-managed encryption (SSE-S3)
- **Lifecycle Policy**: Automatic deletion after 90 days
- **Versioning**: Disabled
- **Public Access**: Blocked
- **Retention**: RETAIN on stack deletion

#### 2. Models Bucket (`riftguru-models-{account}`)
- **Purpose**: Store trained ML models (LightGBM)
- **Encryption**: S3-managed encryption (SSE-S3)
- **Versioning**: Enabled for model version tracking
- **Public Access**: Blocked
- **Retention**: RETAIN on stack deletion

#### 3. Evaluation Bucket (`riftguru-evaluation-{account}`)
- **Purpose**: Store narrative samples for A/B test quality evaluation
- **Encryption**: S3-managed encryption (SSE-S3)
- **Lifecycle Policy**: Automatic deletion after 180 days
- **Versioning**: Disabled
- **Public Access**: Blocked
- **Retention**: RETAIN on stack deletion

### DynamoDB Table

#### clutch-moments
- **Purpose**: Store enriched clutch moment metadata and narratives
- **Partition Key**: `match_id` (String)
- **Sort Key**: `start_timestamp` (Number - milliseconds)
- **Billing Mode**: Pay-per-request (on-demand)
- **Point-in-Time Recovery**: Enabled
- **Retention**: RETAIN on stack deletion

**Attributes**:
- `match_id`: Match identifier
- `start_timestamp`: Window start time in milliseconds
- `player_id`: Player identifier
- `player_name`: Player display name
- `champion`: Champion name
- `impact_score`: ML model score (0.0-1.0)
- `narrative`: Bedrock-generated description
- `features`: Map of extracted features
- `created_at`: ISO 8601 timestamp

**Global Secondary Index 1**: `player-clutch-index`
- **Partition Key**: `player_id` (String)
- **Sort Key**: `impact_score` (Number)
- **Projection**: ALL attributes
- **Purpose**: Query top clutch moments by player

**Global Secondary Index 2**: `experiment-variant-index`
- **Partition Key**: `experiment_id` (String)
- **Sort Key**: `variant_id` (String)
- **Projection**: ALL attributes
- **Purpose**: Query clutch moments by A/B test experiment and variant

### Additional DynamoDB Tables

#### experiments
- **Purpose**: Store A/B test experiment configurations
- **Partition Key**: `experiment_id` (String)
- **Billing Mode**: Pay-per-request (on-demand)
- **Point-in-Time Recovery**: Enabled
- **Retention**: RETAIN on stack deletion

**Attributes**:
- `experiment_id`: Unique experiment identifier
- `name`: Human-readable experiment name
- `description`: Experiment description
- `status`: Current status (active, paused, completed)
- `start_date`: Experiment start timestamp (ISO 8601)
- `end_date`: Experiment end timestamp (ISO 8601, nullable)
- `variant_a`: Map containing variant A configuration
- `variant_b`: Map containing variant B configuration
- `traffic_split`: Decimal (0.0-1.0) for traffic allocation
- `enable_manual_evaluation`: Boolean flag
- `sample_rate`: Decimal (0.0-1.0) for evaluation sampling

**Global Secondary Index**: `status-index`
- **Partition Key**: `status` (String)
- **Sort Key**: `start_date` (String)
- **Projection**: ALL attributes
- **Purpose**: Query experiments by status

#### experiment-metrics
- **Purpose**: Store aggregated metrics for A/B test experiments
- **Partition Key**: `experiment_id` (String)
- **Sort Key**: `timestamp` (String - ISO 8601)
- **Billing Mode**: Pay-per-request (on-demand)
- **Retention**: RETAIN on stack deletion

**Attributes**:
- `experiment_id`: Reference to experiment
- `timestamp`: Metrics calculation timestamp
- `variant_a_metrics`: Map of aggregated metrics for variant A
- `variant_b_metrics`: Map of aggregated metrics for variant B

**Metrics Included**:
- `sample_size`: Number of narratives generated
- `avg_cost_usd`: Average cost per narrative
- `total_cost_usd`: Total cost for variant
- `avg_latency_ms`: Average latency
- `p50_latency_ms`: Median latency
- `p95_latency_ms`: 95th percentile latency
- `avg_input_tokens`: Average input tokens
- `avg_output_tokens`: Average output tokens
- `avg_narrative_length`: Average word count

### CloudWatch Log Groups

#### 1. Application Logs (`/aws/riftguru/clutch-play`)
- **Purpose**: General application logging
- **Retention**: 7 days
- **Removal Policy**: DESTROY on stack deletion

#### 2. Step Functions Logs (`/aws/states/clutch-play-pipeline`)
- **Purpose**: State machine execution logs
- **Retention**: 7 days
- **Removal Policy**: DESTROY on stack deletion

#### 3. Lambda Logs (`/aws/lambda/clutch-play`)
- **Purpose**: Lambda function execution logs
- **Retention**: 7 days
- **Removal Policy**: DESTROY on stack deletion

## Resource Tagging

All resources are tagged with:
- **Key**: `rift-rewind-hackathon`
- **Value**: `2025`

This enables easy cost tracking and resource management for the hackathon project.

## Environment Configuration

The infrastructure supports multiple environments through the `config.py` module:

- **Development** (`dev`): Debug logging, relaxed settings
- **Staging** (`staging`): Info logging, production-like settings
- **Production** (`prod`): Warning logging, optimized settings

Set the environment using the `ENV` environment variable:
```bash
export ENV=prod
cdk deploy
```

## Security Features

1. **Encryption at Rest**: All S3 buckets use SSE-S3 encryption
2. **Public Access**: All S3 buckets block public access
3. **Point-in-Time Recovery**: DynamoDB table has PITR enabled
4. **Versioning**: Models bucket has versioning for audit trail
5. **Least Privilege**: IAM roles will be scoped to minimum required permissions

## Cost Optimization

1. **S3 Lifecycle**: Automatic deletion of old match data after 90 days
2. **DynamoDB On-Demand**: Pay only for actual usage
3. **CloudWatch Retention**: 7-day log retention to minimize storage costs
4. **Lambda**: Serverless compute with per-invocation billing

## Monitoring and Observability

CloudWatch log groups are pre-configured for:
- Lambda function execution logs
- Step Functions state machine traces
- Application-level logging

Custom metrics will be published to the `RiftGuru/ClutchPlay` namespace.

## A/B Testing Infrastructure

The infrastructure includes comprehensive support for A/B testing different Bedrock models:

### Experiment Management
- **experiments table**: Stores experiment configurations
- **experiment-metrics table**: Stores aggregated performance metrics
- **evaluation bucket**: Stores narrative samples for quality assessment

### Variant Assignment
- Deterministic hash-based assignment ensures consistency
- Configurable traffic split (default 50/50)
- No temporal or player bias in assignment

### Metrics Tracked
- **Cost**: Per-narrative and total cost by variant
- **Latency**: Average, P50, P95 latency
- **Token Usage**: Input/output token consumption
- **Quality**: Manual evaluation scores (optional)

### Management Tools
- **experiment_manager.py**: CLI for experiment lifecycle
- **cost_calculator.py**: Cost estimation and comparison
- **aggregate_metrics.py**: Lambda for metrics aggregation

See [AB_TESTING.md](../AB_TESTING.md) for complete documentation.

## Requirements Satisfied

This infrastructure implementation satisfies:

- **Requirement 2.4**: Model deployment infrastructure (S3 models bucket)
- **Requirement 2.5**: Infrastructure as code with environment support
- **Requirement 4.1**: Step Functions integration foundation (log groups)
- **Requirement 8**: A/B testing framework for model comparison

## Next Steps

1. Implement Lambda functions in the `lambda/` directory
2. Create ML training pipeline in the `scripts/` directory
3. Deploy trained model to models bucket
4. Configure Step Functions state machine
5. Set up CloudWatch dashboards and alarms
6. Create your first A/B test experiment
