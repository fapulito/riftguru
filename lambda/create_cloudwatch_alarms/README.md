# Create CloudWatch Alarms Lambda

This Lambda function creates CloudWatch alarms for monitoring the Clutch Play detection pipeline and sends notifications via SNS.

## Alarms Created

### 1. Lambda Error Rate Alarms
- **Alarm Name**: `ClutchPlay-{function-name}-HighErrorRate`
- **Condition**: Error rate > 5% over 5 minutes
- **Functions Monitored**:
  - clutch-play-extract-windows
  - clutch-play-predict-clutch
  - clutch-play-enrich-narratives
- **Evaluation**: 1 period of 5 minutes

### 2. Impact Score Deviation Alarms
- **Alarm Names**: 
  - `ClutchPlay-ImpactScoreDeviation-Low`
  - `ClutchPlay-ImpactScoreDeviation-High`
- **Condition**: Average impact score deviates by more than 0.15 from baseline
- **Baseline**: 0.80 (configurable via environment variable)
- **Thresholds**:
  - Low: < 0.65 (baseline - 0.15)
  - High: > 0.95 (baseline + 0.15)
- **Evaluation**: 2 consecutive periods of 5 minutes

### 3. Latency Alarm
- **Alarm Name**: `ClutchPlay-HighLatency-P99`
- **Condition**: P99 clutch prediction latency > 10 seconds
- **Metric**: ClutchPredictionLatency (P99)
- **Evaluation**: 1 period of 5 minutes

### 4. Bedrock Throttling Alarm
- **Alarm Name**: `ClutchPlay-BedrockThrottling`
- **Condition**: Bedrock 429 errors > 10 in 1 minute
- **Metric**: BedrockThrottling (Sum)
- **Evaluation**: 1 period of 1 minute

### 5. Step Functions Failure Alarm
- **Alarm Name**: `ClutchPlay-StepFunctionsFailures`
- **Condition**: Any Step Functions execution failure
- **Metric**: ExecutionsFailed (Sum)
- **Evaluation**: 1 period of 5 minutes

## SNS Topic

The function creates an SNS topic for alarm notifications:
- **Topic Name**: `clutch-play-alerts` (configurable)
- **Purpose**: Centralized notification channel for all alarms

### Subscribing to Alerts

After deployment, subscribe to the SNS topic to receive notifications:

```bash
# Subscribe with email
aws sns subscribe \
  --topic-arn arn:aws:sns:us-east-1:ACCOUNT_ID:clutch-play-alerts \
  --protocol email \
  --notification-endpoint your-email@example.com

# Subscribe with SMS
aws sns subscribe \
  --topic-arn arn:aws:sns:us-east-1:ACCOUNT_ID:clutch-play-alerts \
  --protocol sms \
  --notification-endpoint +1234567890

# Subscribe with Lambda
aws sns subscribe \
  --topic-arn arn:aws:sns:us-east-1:ACCOUNT_ID:clutch-play-alerts \
  --protocol lambda \
  --notification-endpoint arn:aws:lambda:us-east-1:ACCOUNT_ID:function:alert-handler
```

## Environment Variables

- `AWS_REGION`: AWS region (default: us-east-1)
- `AWS_ACCOUNT_ID`: AWS account ID (required)
- `SNS_TOPIC_NAME`: SNS topic name for notifications (default: clutch-play-alerts)
- `BASELINE_IMPACT_SCORE`: Baseline impact score for deviation detection (default: 0.80)
- `LOG_LEVEL`: Logging level (default: INFO)

## Usage

### Manual Invocation

```bash
aws lambda invoke \
  --function-name clutch-play-create-alarms \
  --payload '{}' \
  response.json
```

### Automatic Creation

The alarms are automatically created during CDK deployment via a custom resource.

## Alarm Actions

When an alarm triggers:
1. CloudWatch changes alarm state to ALARM
2. SNS notification is sent to all subscribers
3. Notification includes:
   - Alarm name and description
   - Current metric value
   - Threshold that was breached
   - Timestamp of the breach

## Viewing Alarms

Access alarms in the AWS Console:
```
https://console.aws.amazon.com/cloudwatch/home?region=<region>#alarmsV2:
```

Or via CLI:
```bash
aws cloudwatch describe-alarms --alarm-name-prefix "ClutchPlay-"
```

## Testing Alarms

To test alarm notifications:

```bash
# Set alarm state to ALARM manually
aws cloudwatch set-alarm-state \
  --alarm-name ClutchPlay-HighLatency-P99 \
  --state-value ALARM \
  --state-reason "Testing alarm notification"
```

## Requirements

- boto3
- CloudWatch PutMetricAlarm permissions
- SNS CreateTopic and Publish permissions
