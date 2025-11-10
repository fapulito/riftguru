# QuickSight Setup Implementation Notes

## Overview

This Lambda function sets up the QuickSight infrastructure for the Clutch Play dashboard by creating the data source and dataset.

## Implementation Details

### Data Source Configuration

- **Type**: DynamoDB
- **Table**: clutch-moments
- **Mode**: DIRECT_QUERY (real-time access)
- **Permissions**: Configured for Admin user in default namespace

### Dataset Schema

The dataset includes 15 fields from the clutch-moments table:

1. **match_id** (STRING): Partition key
2. **start_timestamp** (INTEGER): Sort key, timestamp in milliseconds
3. **player_id** (STRING): Player identifier
4. **player_name** (STRING): Display name
5. **champion** (STRING): Champion name
6. **impact_score** (DECIMAL): ML score (0.0-1.0)
7. **narrative** (STRING): AI-generated description
8. **experiment_id** (STRING): A/B test experiment ID
9. **variant_id** (STRING): A/B test variant
10. **model_id** (STRING): Bedrock model identifier
11. **input_tokens** (INTEGER): Bedrock input tokens
12. **output_tokens** (INTEGER): Bedrock output tokens
13. **latency_ms** (INTEGER): Generation latency
14. **cost_usd** (DECIMAL): Generation cost
15. **created_at** (DATETIME): Record creation timestamp

### Refresh Schedule

- **Interval**: Every 60 seconds (MINUTE interval)
- **Type**: INCREMENTAL_REFRESH
- **Note**: For DIRECT_QUERY mode, this is optional as data is always current

## Error Handling

### Idempotency

The function checks if resources already exist before creating them:

```python
try:
    response = quicksight.describe_data_source(...)
    return {'status': 'EXISTS'}
except ResourceNotFoundException:
    # Create new resource
    pass
```

### Non-Critical Errors

Refresh schedule creation errors are logged but don't fail the function, as DIRECT_QUERY mode doesn't strictly require scheduled refreshes.

## Testing

### Manual Testing

```bash
# Invoke the function
aws lambda invoke \
  --function-name clutch-play-setup-quicksight \
  --payload '{}' \
  response.json

# Check the response
cat response.json
```

### Expected Response

```json
{
  "statusCode": 200,
  "body": {
    "message": "QuickSight setup completed successfully",
    "data_source": {
      "arn": "arn:aws:quicksight:...",
      "status": "CREATED"
    },
    "dataset": {
      "arn": "arn:aws:quicksight:...",
      "status": "CREATED"
    },
    "refresh_schedule": {
      "schedule_id": "clutch-moments-refresh-schedule",
      "status": "CREATED"
    }
  }
}
```

## Verification

### Verify Data Source

```bash
aws quicksight describe-data-source \
  --aws-account-id YOUR-ACCOUNT-ID \
  --data-source-id clutch-moments-dynamodb-source
```

### Verify Dataset

```bash
aws quicksight describe-data-set \
  --aws-account-id YOUR-ACCOUNT-ID \
  --data-set-id clutch-moments-dataset
```

## Requirements Satisfied

- **Requirement 5.1**: Dataset configured with DynamoDB as data source
- **Requirement 5.1**: Schema includes match_id, player_id, impact_score, narrative
- **Requirement 5.1**: Refresh schedule set to 60 seconds (via DIRECT_QUERY)

## Notes

- Function is idempotent and can be run multiple times
- Uses CustomSql for flexible schema definition
- DIRECT_QUERY mode provides real-time data access
- No SPICE capacity required or charged
