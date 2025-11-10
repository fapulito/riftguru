# Enrich Narratives Lambda Function

## Overview

The Enrich Narratives Lambda function generates human-readable descriptions of clutch moments using Amazon Bedrock. It processes clutch windows identified by the Predict Clutch Lambda and creates engaging narratives that describe the impact and skill demonstrated in each moment.

## Features

- **Bedrock Integration**: Uses Claude-3 Sonnet to generate compelling narratives
- **Concurrent Processing**: Processes up to 5 clutch moments in parallel using asyncio
- **Retry Logic**: Implements exponential backoff for Bedrock API throttling (429 errors)
- **Fallback Narratives**: Generates template-based narratives when Bedrock fails
- **CloudWatch Metrics**: Tracks latency, success rate, and fallback usage

## Input Event

```json
{
  "match_id": "NA1_4567890123",
  "player_name": "SummonerXYZ",
  "player_id": "abc123",
  "clutch_windows": [
    {
      "start_timestamp": 720000,
      "impact_score": 0.87,
      "features": {
        "champion": "Yasuo",
        "kill_count": 3,
        "death_count": 0,
        "objective_flag": 1,
        "objective_type": "BARON_NASHOR",
        "team_tactic": 1,
        "crowd_control_time": 8.5
      }
    }
  ]
}
```

## Output

```json
{
  "match_id": "NA1_4567890123",
  "enriched_clutch_moments": [
    {
      "start_timestamp": 720000,
      "impact_score": 0.87,
      "narrative": "At 12:00, SummonerXYZ on Yasuo executed a game-changing triple kill while securing Baron Nashor...",
      "champion": "Yasuo"
    }
  ]
}
```

## Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `MAX_CLUTCH_MOMENTS` | `10` | Maximum number of clutch moments to process |
| `BEDROCK_MAX_TOKENS` | `200` | Maximum tokens for Bedrock response |
| `BEDROCK_TEMPERATURE` | `0.7` | Sampling temperature for narrative generation |
| `DEFAULT_MODEL_ID` | `anthropic.claude-3-sonnet-20240229-v1:0` | Bedrock model identifier |
| `MAX_CONCURRENT_REQUESTS` | `5` | Maximum concurrent Bedrock API calls |
| `LOG_LEVEL` | `INFO` | Logging level |

## Configuration

### Lambda Settings

- **Runtime**: Python 3.12
- **Memory**: 512 MB (recommended)
- **Timeout**: 60 seconds
- **Concurrency**: Reserved concurrency recommended for production

### IAM Permissions

The Lambda execution role requires:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "bedrock:InvokeModel"
      ],
      "Resource": [
        "arn:aws:bedrock:*::foundation-model/anthropic.claude-3-sonnet-20240229-v1:0"
      ]
    },
    {
      "Effect": "Allow",
      "Action": [
        "cloudwatch:PutMetricData"
      ],
      "Resource": "*"
    },
    {
      "Effect": "Allow",
      "Action": [
        "logs:CreateLogGroup",
        "logs:CreateLogStream",
        "logs:PutLogEvents"
      ],
      "Resource": "arn:aws:logs:*:*:*"
    }
  ]
}
```

## Retry Strategy

The function implements exponential backoff for Bedrock API throttling:

1. **Attempt 1**: Immediate call
2. **Attempt 2**: 5-second delay
3. **Attempt 3**: 10-second delay
4. **Attempt 4**: 20-second delay

After 3 failed attempts, the function falls back to template-based narratives.

## Fallback Narratives

When Bedrock API fails, the function generates simple template-based narratives:

**With Objective:**
```
{player_name} secured a {kill_count}-kill at {timestamp} with {objective_type} on {champion}.
```

**Without Objective:**
```
{player_name} secured a {kill_count}-kill at {timestamp} on {champion}.
```

## CloudWatch Metrics

The function emits the following metrics to the `RiftGuru/ClutchPlay` namespace:

| Metric | Unit | Description |
|--------|------|-------------|
| `NarrativeEnrichmentLatency` | Milliseconds | Total handler duration |
| `NarrativesGenerated` | Count | Number of narratives successfully generated |
| `NarrativeSuccessRate` | Percent | Percentage of moments successfully enriched |
| `FallbackNarrativeUsed` | Count | Number of times fallback was used |

## Performance

- **Target Latency**: < 5 seconds for 10 clutch moments
- **Bedrock Latency**: ~300-500ms per request
- **Concurrent Processing**: Up to 5 parallel requests
- **Expected Throughput**: ~2 seconds for 10 moments with concurrency

## Error Handling

The function handles errors gracefully:

1. **Bedrock Throttling (429)**: Retry with exponential backoff
2. **Bedrock Errors**: Fall back to template narratives
3. **Individual Window Failures**: Continue processing remaining windows
4. **Complete Failure**: Return error response with error_code

## Testing

### Local Testing

```python
import json
from handler import lambda_handler

event = {
    "match_id": "TEST_123",
    "player_name": "TestPlayer",
    "player_id": "test_id",
    "clutch_windows": [
        {
            "start_timestamp": 720000,
            "impact_score": 0.87,
            "features": {
                "champion": "Yasuo",
                "kill_count": 3,
                "objective_flag": 1,
                "objective_type": "BARON_NASHOR"
            }
        }
    ]
}

result = lambda_handler(event, None)
print(json.dumps(result, indent=2))
```

### Integration Testing

The function integrates with:
- **Upstream**: Predict Clutch Lambda (provides clutch_windows)
- **Downstream**: DynamoDB storage (stores enriched moments)
- **External**: Amazon Bedrock (generates narratives)

## Deployment

Deploy using AWS CDK:

```python
enrich_narratives_fn = lambda_.Function(
    self, "EnrichNarrativesFunction",
    runtime=lambda_.Runtime.PYTHON_3_12,
    handler="handler.lambda_handler",
    code=lambda_.Code.from_asset("./lambda/enrich_narratives"),
    memory_size=512,
    timeout=Duration.seconds(60),
    environment={
        "MAX_CLUTCH_MOMENTS": "10",
        "BEDROCK_MAX_TOKENS": "200",
        "DEFAULT_MODEL_ID": "anthropic.claude-3-sonnet-20240229-v1:0",
        "MAX_CONCURRENT_REQUESTS": "5"
    }
)

# Grant Bedrock permissions
enrich_narratives_fn.add_to_role_policy(
    iam.PolicyStatement(
        actions=["bedrock:InvokeModel"],
        resources=["arn:aws:bedrock:*::foundation-model/anthropic.claude-3-*"]
    )
)
```

## Monitoring

Monitor the function using:

1. **CloudWatch Logs**: Check for errors and warnings
2. **CloudWatch Metrics**: Track latency and success rate
3. **X-Ray Tracing**: Analyze Bedrock API call performance
4. **CloudWatch Alarms**: Alert on high error rates or latency spikes

### Recommended Alarms

- **High Error Rate**: > 5% over 5 minutes
- **High Latency**: P99 > 10 seconds
- **Frequent Fallbacks**: > 10% fallback usage
- **Bedrock Throttling**: > 10 throttling errors in 1 minute

## Future Enhancements

- **A/B Testing**: Compare Claude-3 Haiku vs Sonnet for cost optimization
- **Caching**: Cache narratives for similar clutch moments
- **Quality Scoring**: Implement narrative quality metrics
- **Multi-language**: Support narrative generation in multiple languages
