# Clutch Play Pipeline State Machine

## Overview

The Clutch Play Pipeline is an AWS Step Functions state machine that orchestrates the end-to-end process of detecting and enriching clutch moments from League of Legends match data.

## Architecture

The state machine consists of 7 sequential states:

```
FetchMatches → ProcessMatches → ExtractWindows → PredictClutch → EnrichWithNarratives → GenerateRecap → UpdateDashboard
```

## States

### 1. FetchMatches
- **Purpose**: Retrieve match IDs for a player from Riot API
- **Input**: `player_id`, `start_date` (optional), `end_date` (optional)
- **Output**: `match_ids` (List of match identifiers)
- **Lambda**: `clutch-play-fetch-matches`

### 2. ProcessMatches
- **Purpose**: Download and validate match data from S3
- **Input**: `match_ids`
- **Output**: `processed_matches` (List of match objects with S3 paths)
- **Lambda**: `clutch-play-process-matches`

### 3. ExtractWindows
- **Purpose**: Parse match timelines into 30-second sliding windows with features
- **Input**: `processed_matches`
- **Output**: `windows` (List of feature-enriched windows)
- **Lambda**: `clutch-play-extract-windows`

### 4. PredictClutch
- **Purpose**: Score windows using LightGBM model and filter by threshold (≥0.75)
- **Input**: `windows`
- **Output**: `clutch_windows` (High-impact windows with scores)
- **Lambda**: `clutch-play-predict-clutch`

### 5. EnrichWithNarratives
- **Purpose**: Generate human-readable narratives using Amazon Bedrock
- **Input**: `clutch_windows`
- **Output**: `enriched_moments` (Clutch moments with narratives)
- **Lambda**: `clutch-play-enrich-narratives`

### 6. GenerateRecap
- **Purpose**: Create personalized year-end recap using top clutch moments
- **Input**: `player_id`, `enriched_moments`
- **Output**: `recap` (Personalized coaching text)
- **Lambda**: `clutch-play-generate-recap`

### 7. UpdateDashboard
- **Purpose**: Update QuickSight dashboard with latest data
- **Input**: `player_id`, `recap`, `enriched_moments`
- **Output**: Success confirmation
- **Lambda**: `clutch-play-update-dashboard`

## Error Handling

### Retry Configuration

All states implement retry logic for transient failures:

**Standard Retry (States.TaskFailed)**:
- Max Attempts: 3
- Initial Interval: 2 seconds
- Backoff Rate: 2.0 (exponential)
- Retry Delays: 2s, 4s, 8s

**Bedrock Throttling Retry**:
- Applies to: EnrichWithNarratives, GenerateRecap
- Error: `Bedrock.ThrottlingException`
- Max Attempts: 3
- Initial Interval: 5 seconds
- Backoff Rate: 2.0
- Retry Delays: 5s, 10s, 20s

### Data Flow

The state machine uses `ResultPath` and `ResultSelector` to maintain clean data flow:

```json
{
  "player_id": "abc123",
  "fetch_result": {
    "match_ids": ["NA1_123", "NA1_124"]
  },
  "process_result": {
    "processed_matches": [...]
  },
  "extract_result": {
    "windows": [...]
  },
  "predict_result": {
    "clutch_windows": [...]
  },
  "enrich_result": {
    "enriched_moments": [...]
  },
  "recap_result": {
    "recap": "..."
  },
  "dashboard_result": {...}
}
```

## Execution

### Starting an Execution

```bash
aws stepfunctions start-execution \
  --state-machine-arn arn:aws:states:REGION:ACCOUNT:stateMachine:clutch-play-pipeline \
  --input '{"player_id": "abc123", "start_date": "2024-01-01", "end_date": "2024-12-31"}'
```

### Monitoring

CloudWatch Logs are enabled at the `ALL` level, capturing:
- Execution start/stop events
- State transitions
- Input/output data for each state
- Error details and retry attempts

Log Group: `/aws/states/clutch-play-pipeline`

### Metrics

Key CloudWatch metrics to monitor:
- `ExecutionTime`: Total pipeline duration
- `ExecutionsFailed`: Failed execution count
- `ExecutionsSucceeded`: Successful execution count
- `ExecutionsThrottled`: Throttled execution count

## Deployment

The state machine is deployed via AWS CDK:

```bash
cdk deploy RiftGuruClutchPlayStack
```

The CDK stack (`clutch_play_stack.py`) automatically:
1. Creates all Lambda functions
2. Configures IAM roles and permissions
3. Loads the state machine definition from `state_machine_definition.json`
4. Replaces Lambda ARN placeholders
5. Enables CloudWatch Logs
6. Grants necessary permissions

## Requirements Mapping

This implementation satisfies the following requirements:

- **4.1**: Step Functions state machine with defined states
- **4.2**: State transitions configured
- **4.3**: Input/output paths for data flow
- **4.4**: Lambda integration
- **4.5**: Retry and error handling with exponential backoff
- **4.6**: Bedrock throttling retry logic
- **4.7**: CloudWatch Logs enabled at ALL level

## Testing

To test the state machine:

1. Upload test match data to S3
2. Start execution with test player_id
3. Monitor execution in Step Functions console
4. Verify CloudWatch Logs for detailed execution trace
5. Check DynamoDB for stored clutch moments

## Troubleshooting

### Common Issues

**Execution Fails at FetchMatches**:
- Verify Riot API credentials
- Check network connectivity
- Review Lambda logs

**Execution Fails at PredictClutch**:
- Ensure model file exists in S3: `s3://riftguru-models-{account}/clutch_lgbm.pkl`
- Verify Lambda has sufficient memory (1024 MB)

**Bedrock Throttling**:
- Retry logic handles up to 3 attempts
- Consider reducing concurrent requests in EnrichNarratives Lambda
- Monitor Bedrock quotas in Service Quotas console

**State Machine Permission Errors**:
- Verify IAM role has Lambda invoke permissions
- Check CloudWatch Logs write permissions
- Ensure Lambda execution roles have necessary service permissions
