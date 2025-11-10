# Clutch Play Monitoring Guide

This guide explains the monitoring and observability setup for the Clutch Play detection pipeline.

## Overview

The monitoring system provides comprehensive visibility into:
- **Performance**: Latency metrics and execution times
- **Quality**: Impact score distribution and model predictions
- **Reliability**: Error rates and failure patterns
- **Cost**: Bedrock API usage and token consumption
- **Evaluation**: Sampled predictions for model quality assessment

## Components

### 1. CloudWatch Dashboard

A comprehensive dashboard with real-time metrics visualization.

**Widgets:**
- Clutch Prediction Latency (Avg, P50, P95, P99)
- Impact Score Distribution
- Lambda Error Rates
- Bedrock API Call Counts
- Token Usage and Cost
- Step Functions Execution Status

**Access:**
```
https://console.aws.amazon.com/cloudwatch/home?region=<region>#dashboards:name=ClutchPlayMonitoring
```

### 2. CloudWatch Alarms

Automated alerts for critical conditions:

| Alarm | Condition | Threshold | Evaluation Period |
|-------|-----------|-----------|-------------------|
| High Error Rate | Lambda errors > 5% | 5% | 5 minutes |
| Impact Score Deviation | Avg score deviates by > 0.15 | ±0.15 from baseline | 10 minutes (2x5min) |
| High Latency | P99 latency > 10 seconds | 10,000 ms | 5 minutes |
| Bedrock Throttling | 429 errors > 10 | 10 errors | 1 minute |
| Step Functions Failures | Any execution failure | 1 failure | 5 minutes |

### 3. Evaluation Sampling

Automatic sampling of 1% of predictions for quality assessment.

**Sample Data Includes:**
- Match ID
- All window features
- Impact scores
- Clutch classification (true/false)
- Timestamp

**Storage:**
- Location: `s3://riftguru-evaluation-{account}/evaluation-samples/`
- Format: JSON
- Retention: 90 days (automatic deletion)
- Organization: `YYYYMM/match_id_timestamp.json`

## Setup

### Automatic Setup (Recommended)

Run the setup script after CDK deployment:

```bash
# Basic setup (dashboard + alarms)
python scripts/setup_monitoring.py

# With email notifications
python scripts/setup_monitoring.py --email your-email@example.com

# Skip dashboard creation
python scripts/setup_monitoring.py --skip-dashboard

# Skip alarms creation
python scripts/setup_monitoring.py --skip-alarms
```

### Manual Setup

#### Create Dashboard

```bash
aws lambda invoke \
  --function-name clutch-play-create-dashboard \
  --payload '{}' \
  response.json
```

#### Create Alarms

```bash
aws lambda invoke \
  --function-name clutch-play-create-alarms \
  --payload '{}' \
  response.json
```

#### Subscribe to Notifications

```bash
# Get SNS topic ARN from alarms response
TOPIC_ARN=$(cat response.json | jq -r '.body | fromjson | .snsTopicArn')

# Subscribe email
aws sns subscribe \
  --topic-arn $TOPIC_ARN \
  --protocol email \
  --notification-endpoint your-email@example.com

# Confirm subscription via email link
```

## Custom Metrics

The Lambda functions emit custom metrics to the `RiftGuru/ClutchPlay` namespace:

### Prediction Metrics
- `ClutchPredictionLatency`: Time to predict clutch moments (ms)
- `ClutchWindowsDetected`: Number of clutch windows identified
- `ClutchDetectionRate`: Percentage of windows classified as clutch (%)
- `ImpactScore`: ML model impact score (0-1)

### Bedrock Metrics
- `BedrockApiCalls`: Total Bedrock API calls
- `BedrockApiSuccess`: Successful Bedrock calls
- `BedrockApiErrors`: Failed Bedrock calls
- `BedrockThrottling`: Throttled requests (429 errors)
- `BedrockLatency`: Bedrock API response time (ms)
- `BedrockInputTokens`: Input tokens consumed
- `BedrockOutputTokens`: Output tokens generated
- `BedrockCost`: Cost in USD

### Processing Metrics
- `WindowsProcessed`: Total windows analyzed
- `ClutchMomentsDetected`: Number of clutch moments identified
- `EvaluationSamplesStored`: Number of samples stored for evaluation

## Querying Metrics

### Using AWS CLI

```bash
# Get average impact score for last hour
aws cloudwatch get-metric-statistics \
  --namespace RiftGuru/ClutchPlay \
  --metric-name ImpactScore \
  --start-time $(date -u -d '1 hour ago' +%Y-%m-%dT%H:%M:%S) \
  --end-time $(date -u +%Y-%m-%dT%H:%M:%S) \
  --period 300 \
  --statistics Average

# Get P99 latency
aws cloudwatch get-metric-statistics \
  --namespace RiftGuru/ClutchPlay \
  --metric-name ClutchPredictionLatency \
  --start-time $(date -u -d '1 hour ago' +%Y-%m-%dT%H:%M:%S) \
  --end-time $(date -u +%Y-%m-%dT%H:%M:%S) \
  --period 300 \
  --extended-statistics p99
```

### Using CloudWatch Insights

Query Lambda logs:

```
# Find high-latency predictions
fields @timestamp, match_id, impact_score, @message
| filter @message like /Clutch moment detected/
| parse @message /impact_score=(?<score>[0-9.]+)/
| filter score > 0.9
| sort @timestamp desc
| limit 20

# Count errors by type
fields @timestamp, @message
| filter @message like /Error/
| stats count() by @message
| sort count desc
```

## Evaluation Samples

### Accessing Samples

```bash
# List recent samples
aws s3 ls s3://riftguru-evaluation-{account}/evaluation-samples/ --recursive

# Download a sample
aws s3 cp s3://riftguru-evaluation-{account}/evaluation-samples/202501/match_id_timestamp.json .

# Download all samples for a month
aws s3 sync s3://riftguru-evaluation-{account}/evaluation-samples/202501/ ./samples/
```

### Sample Format

```json
{
  "match_id": "NA1_4567890123",
  "sampled_at": "2025-01-15T10:30:00Z",
  "total_windows": 45,
  "clutch_windows": 3,
  "predictions": [
    {
      "start_timestamp": 720000,
      "features": {
        "kill_count": 3,
        "death_count": 0,
        "damage_taken": 4500,
        "damage_received": 1200,
        "objective_flag": 1,
        "crowd_control_time": 8.5,
        "position_score": 0.75,
        "role_score": 3,
        "team_tactic": 1
      },
      "impact_score": 0.87,
      "is_clutch": true
    }
  ]
}
```

### Analyzing Samples

Use samples for:
1. **Model Quality Assessment**: Review predictions vs ground truth
2. **Feature Analysis**: Identify important features
3. **Threshold Tuning**: Optimize clutch threshold (0.75)
4. **Error Analysis**: Find false positives/negatives
5. **Retraining**: Collect labeled data for model updates

## Alarm Response

### When an Alarm Triggers

1. **Check CloudWatch Dashboard**: Identify the issue
2. **Review Lambda Logs**: Find error details
3. **Check Step Functions**: View execution history
4. **Investigate Root Cause**: Use metrics and logs

### Common Issues

#### High Error Rate
- **Cause**: Lambda failures, missing data, API errors
- **Action**: Check Lambda logs, verify S3 data, check Bedrock quotas

#### Impact Score Deviation
- **Cause**: Model drift, data quality issues, feature changes
- **Action**: Review evaluation samples, check feature distributions, consider retraining

#### High Latency
- **Cause**: Cold starts, large payloads, Bedrock delays
- **Action**: Increase Lambda memory, optimize payload size, check Bedrock performance

#### Bedrock Throttling
- **Cause**: Exceeding API rate limits
- **Action**: Implement backoff, request quota increase, reduce concurrency

## Best Practices

### Monitoring
1. Review dashboard daily
2. Set up email notifications for critical alarms
3. Monitor cost metrics to control spending
4. Track impact score trends for model drift

### Evaluation
1. Review evaluation samples weekly
2. Label samples for retraining dataset
3. Track false positive/negative rates
4. Update threshold based on analysis

### Optimization
1. Use metrics to identify bottlenecks
2. Optimize Lambda memory based on duration metrics
3. Tune Bedrock concurrency based on throttling
4. Adjust sampling rate based on storage costs

## Troubleshooting

### Dashboard Not Showing Data

```bash
# Check if metrics are being emitted
aws cloudwatch list-metrics --namespace RiftGuru/ClutchPlay

# Verify Lambda is running
aws lambda get-function --function-name clutch-play-predict-clutch
```

### Alarms Not Triggering

```bash
# Check alarm state
aws cloudwatch describe-alarms --alarm-name-prefix "ClutchPlay-"

# Test alarm manually
aws cloudwatch set-alarm-state \
  --alarm-name ClutchPlay-HighLatency-P99 \
  --state-value ALARM \
  --state-reason "Testing"
```

### Not Receiving Email Notifications

```bash
# Check SNS subscription status
aws sns list-subscriptions-by-topic \
  --topic-arn arn:aws:sns:us-east-1:ACCOUNT_ID:clutch-play-alerts

# Resend confirmation
aws sns subscribe \
  --topic-arn arn:aws:sns:us-east-1:ACCOUNT_ID:clutch-play-alerts \
  --protocol email \
  --notification-endpoint your-email@example.com
```

## Cost Considerations

### Monitoring Costs

- **CloudWatch Metrics**: ~$0.30 per metric per month
- **CloudWatch Alarms**: $0.10 per alarm per month
- **CloudWatch Dashboard**: $3.00 per dashboard per month
- **S3 Storage (Evaluation)**: ~$0.023 per GB per month
- **SNS Notifications**: $0.50 per 1M requests

### Estimated Monthly Cost

For typical usage (1000 matches/day):
- Custom Metrics: ~$3.00
- Alarms: ~$0.60
- Dashboard: $3.00
- S3 Storage: ~$0.10
- SNS: ~$0.01
- **Total: ~$6.71/month**

## Additional Resources

- [CloudWatch Documentation](https://docs.aws.amazon.com/cloudwatch/)
- [CloudWatch Alarms Best Practices](https://docs.aws.amazon.com/AmazonCloudWatch/latest/monitoring/Best_Practice_Recommended_Alarms_AWS_Services.html)
- [CloudWatch Logs Insights Query Syntax](https://docs.aws.amazon.com/AmazonCloudWatch/latest/logs/CWL_QuerySyntax.html)
