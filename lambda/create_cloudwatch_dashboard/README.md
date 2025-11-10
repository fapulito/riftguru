# Create CloudWatch Dashboard Lambda

This Lambda function creates a comprehensive CloudWatch dashboard for monitoring the Clutch Play detection pipeline.

## Dashboard Widgets

The dashboard includes the following monitoring widgets:

### Row 1: Latency Metrics
- **Clutch Prediction Latency**: Average, P50, P95, P99 latency with 10s threshold annotation
- **Impact Score Distribution**: Average, median, min, max impact scores with 0.75 threshold line

### Row 2: Lambda Error Rates
- **Lambda Error Count**: Total errors for Extract Windows, Predict Clutch, and Enrich Narratives functions
- **Lambda Error Rate (%)**: Calculated error percentage with 5% alert threshold
- **Lambda Duration**: Average execution time for each Lambda function

### Row 3: Bedrock API Metrics
- **Bedrock API Call Counts**: Total calls, successful calls, failed calls, and throttled requests
- **Bedrock API Latency**: Average, P50, P95 latency with 5s target threshold

### Row 4: Cost and Token Metrics
- **Bedrock Token Usage**: Input and output tokens (stacked)
- **Bedrock API Cost**: Total cost in USD
- **Processing Volume**: Clutch moments detected and windows processed

### Row 5: Step Functions Metrics
- **Step Functions Execution Status**: Failed, successful, and timed out executions
- **Step Functions Execution Time**: Average and P95 execution time

## Environment Variables

- `AWS_REGION`: AWS region for the dashboard (default: us-east-1)
- `DASHBOARD_NAME`: Name of the CloudWatch dashboard (default: ClutchPlayMonitoring)
- `LOG_LEVEL`: Logging level (default: INFO)

## Usage

### Manual Invocation

```bash
aws lambda invoke \
  --function-name clutch-play-create-dashboard \
  --payload '{}' \
  response.json
```

### Automatic Creation

The dashboard is automatically created during CDK deployment via a custom resource.

## Dashboard Access

After creation, access the dashboard at:
```
https://console.aws.amazon.com/cloudwatch/home?region=<region>#dashboards:name=ClutchPlayMonitoring
```

## Metrics Reference

### Custom Metrics (RiftGuru/ClutchPlay namespace)

These metrics are emitted by the Lambda functions:

- `ClutchPredictionLatency`: Time to predict clutch moments (ms)
- `ImpactScore`: ML model impact score (0-1)
- `BedrockApiCalls`: Total Bedrock API calls
- `BedrockApiSuccess`: Successful Bedrock calls
- `BedrockApiErrors`: Failed Bedrock calls
- `BedrockThrottling`: Throttled requests (429 errors)
- `BedrockLatency`: Bedrock API response time (ms)
- `BedrockInputTokens`: Input tokens consumed
- `BedrockOutputTokens`: Output tokens generated
- `BedrockCost`: Cost in USD
- `ClutchMomentsDetected`: Number of clutch moments identified
- `WindowsProcessed`: Total windows analyzed

### AWS Service Metrics

- `AWS/Lambda`: Standard Lambda metrics (Errors, Invocations, Duration)
- `AWS/States`: Step Functions metrics (ExecutionsFailed, ExecutionsSucceeded, ExecutionTime)

## Requirements

- boto3
- CloudWatch PutDashboard permissions
