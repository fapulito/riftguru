# QuickSight Setup Lambda

This Lambda function sets up the QuickSight infrastructure for the Clutch Play dashboard.

## Purpose

Creates and configures:
1. **QuickSight Data Source**: Connects to DynamoDB clutch-moments table
2. **QuickSight Dataset**: Defines schema for clutch plays visualization
3. **Refresh Schedule**: Configures real-time data refresh (DIRECT_QUERY mode)

## Environment Variables

- `AWS_ACCOUNT_ID`: AWS account ID for QuickSight resources
- `CLUTCH_TABLE`: DynamoDB table name (default: `clutch-moments`)
- `QUICKSIGHT_NAMESPACE`: QuickSight namespace (default: `default`)
- `LOG_LEVEL`: Logging level (default: `INFO`)

## Dataset Schema

The dataset includes the following fields from the clutch-moments table:

- `match_id` (STRING): Match identifier
- `start_timestamp` (INTEGER): Clutch moment timestamp in milliseconds
- `player_id` (STRING): Player identifier
- `player_name` (STRING): Player display name
- `champion` (STRING): Champion name
- `impact_score` (DECIMAL): ML-predicted impact score (0.0-1.0)
- `narrative` (STRING): AI-generated narrative description
- `experiment_id` (STRING): A/B test experiment ID (nullable)
- `variant_id` (STRING): A/B test variant ID (nullable)
- `model_id` (STRING): Bedrock model identifier
- `input_tokens` (INTEGER): Bedrock input token count
- `output_tokens` (INTEGER): Bedrock output token count
- `latency_ms` (INTEGER): Narrative generation latency
- `cost_usd` (DECIMAL): Narrative generation cost
- `created_at` (DATETIME): Record creation timestamp

## Usage

This function is typically invoked once during initial deployment or when updating the dataset schema.

```bash
# Invoke via AWS CLI
aws lambda invoke \
  --function-name clutch-play-setup-quicksight \
  --payload '{}' \
  response.json
```

## IAM Permissions Required

The Lambda execution role needs:

- `quicksight:CreateDataSource`
- `quicksight:DescribeDataSource`
- `quicksight:CreateDataSet`
- `quicksight:DescribeDataSet`
- `quicksight:CreateRefreshSchedule`
- `quicksight:DescribeRefreshSchedule`
- `dynamodb:DescribeTable` (for DynamoDB data source)

## Notes

- Uses DIRECT_QUERY mode for real-time data access
- Idempotent: Can be run multiple times safely
- Refresh schedule is optional for DIRECT_QUERY mode
- Requires QuickSight Enterprise Edition for embedding
