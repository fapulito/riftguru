# Predict Clutch Lambda Function

## Overview

The Predict Clutch Lambda function scores match windows using a trained LightGBM model to identify high-impact clutch moments. It implements efficient cold start model loading from S3 with in-memory caching for warm starts.

## Functionality

### Input

```json
{
  "match_id": "NA1_4567890123",
  "windows": [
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
      }
    }
  ]
}
```

### Output

```json
{
  "match_id": "NA1_4567890123",
  "clutch_windows": [
    {
      "start_timestamp": 720000,
      "impact_score": 0.87,
      "features": { ... }
    }
  ]
}
```

## Model Loading Strategy

### Cold Start
- Downloads model from S3 to `/tmp/clutch_lgbm.pkl`
- Loads model into memory
- Caches model in global variable
- Duration: ~500ms

### Warm Start
- Reuses cached model from memory
- No S3 download required
- Duration: ~0ms (instant)

## Prediction Logic

1. **Feature Extraction**: Converts window features dict to pandas DataFrame
2. **Model Inference**: Calls `model.predict()` for each window
3. **Filtering**: Keeps windows with `impact_score ≥ CLUTCH_THRESHOLD` (default: 0.75)
4. **Sorting**: Returns clutch windows sorted by impact_score (descending)

## CloudWatch Metrics

The function emits the following metrics to the `RiftGuru/ClutchPlay` namespace:

| Metric | Unit | Description |
|--------|------|-------------|
| `ClutchPredictionLatency` | Milliseconds | Total handler execution time |
| `ClutchWindowsDetected` | Count | Number of clutch windows identified |
| `ClutchDetectionRate` | Percent | Percentage of windows classified as clutch |

## CloudWatch Logs

Logs include:
- Model loading status (cold start vs warm start)
- Prediction results for each window
- Error details for failed predictions
- Performance metrics (duration per window)

## Configuration

### Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `MODEL_S3_BUCKET` | `riftguru-models-prod` | S3 bucket containing trained model |
| `MODEL_S3_KEY` | `clutch_lgbm.pkl` | S3 key for model file |
| `CLUTCH_THRESHOLD` | `0.75` | Minimum impact score to classify as clutch |
| `LOG_LEVEL` | `INFO` | Logging level (DEBUG, INFO, WARNING, ERROR) |

### Lambda Configuration

- **Runtime**: Python 3.12
- **Memory**: 1024 MB (required for LightGBM + pandas)
- **Timeout**: 30 seconds
- **Package Size**: ~100-120 MB

## IAM Permissions Required

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "s3:GetObject"
      ],
      "Resource": "arn:aws:s3:::riftguru-models-prod/*"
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

## Performance

### Latency Targets

- **Cold Start**: < 2 seconds (including model download)
- **Warm Start**: < 1 second for 10 windows
- **Per Window**: < 100ms prediction time

### Optimization Strategies

1. **Model Caching**: Global variable persists across warm starts
2. **Batch Processing**: Processes all windows in single invocation
3. **Error Isolation**: Failed predictions don't block remaining windows
4. **Efficient Logging**: Debug logs only when LOG_LEVEL=DEBUG

## Error Handling

### Transient Errors
- S3 download failures → Retry via Step Functions
- Model loading errors → Fail fast with clear error message

### Permanent Errors
- Missing features in window → Skip window, log warning
- Invalid feature values → Skip window, log error
- Model prediction failure → Skip window, continue processing

### Error Response Format

```json
{
  "error_code": "PREDICTION_FAILED",
  "error_message": "Failed to load model: NoSuchKey",
  "match_id": "NA1_4567890123",
  "recoverable": false
}
```

## Testing

### Unit Tests

```python
# Test model loading
def test_load_model_cold_start()
def test_load_model_warm_start()

# Test prediction logic
def test_predict_high_score_window()
def test_predict_low_score_window()
def test_predict_empty_windows()

# Test error handling
def test_missing_model_file()
def test_invalid_features()
```

### Integration Tests

```python
# Test with real model
def test_end_to_end_prediction()

# Test CloudWatch metrics
def test_metrics_emission()
```

## Deployment

### Using CDK

```python
predict_clutch_fn = lambda_.Function(
    self, "PredictClutchFunction",
    runtime=lambda_.Runtime.PYTHON_3_12,
    handler="handler.lambda_handler",
    code=lambda_.Code.from_asset("./lambda/predict_clutch"),
    memory_size=1024,
    timeout=Duration.seconds(30),
    environment={
        "MODEL_S3_BUCKET": model_bucket.bucket_name,
        "MODEL_S3_KEY": "clutch_lgbm.pkl",
        "CLUTCH_THRESHOLD": "0.75"
    }
)

# Grant S3 read permissions
model_bucket.grant_read(predict_clutch_fn)
```

### Manual Deployment

```bash
# Install dependencies
cd lambda/predict_clutch
pip install -r requirements.txt -t .

# Create deployment package
zip -r predict_clutch.zip .

# Upload to Lambda
aws lambda update-function-code \
  --function-name predict-clutch \
  --zip-file fileb://predict_clutch.zip
```

## Monitoring

### CloudWatch Dashboard

Create a dashboard with:
- Latency graph (ClutchPredictionLatency)
- Detection rate graph (ClutchDetectionRate)
- Error rate graph (from Lambda metrics)
- Invocation count graph

### Alarms

```python
# High latency alarm
latency_alarm = cloudwatch.Alarm(
    self, "HighLatencyAlarm",
    metric=predict_clutch_fn.metric_duration(),
    threshold=5000,  # 5 seconds
    evaluation_periods=2
)

# High error rate alarm
error_alarm = cloudwatch.Alarm(
    self, "HighErrorRateAlarm",
    metric=predict_clutch_fn.metric_errors(),
    threshold=5,  # 5 errors
    evaluation_periods=1
)
```

## Troubleshooting

### Model Not Found

**Symptom**: `Failed to download model from S3: NoSuchKey`

**Solution**: 
1. Verify model exists in S3: `aws s3 ls s3://riftguru-models-prod/clutch_lgbm.pkl`
2. Check IAM permissions for S3 read access
3. Verify MODEL_S3_BUCKET and MODEL_S3_KEY environment variables

### High Latency

**Symptom**: Predictions taking > 5 seconds

**Solution**:
1. Check if cold starts are frequent (increase memory or use provisioned concurrency)
2. Verify model size is reasonable (< 100 MB)
3. Check CloudWatch logs for slow predictions
4. Consider reducing number of windows processed per invocation

### Low Detection Rate

**Symptom**: Very few clutch windows detected (< 1%)

**Solution**:
1. Verify CLUTCH_THRESHOLD is appropriate (default: 0.75)
2. Check model performance metrics (AUC, precision, recall)
3. Review training data quality
4. Consider retraining model with updated data

## Related Components

- **Extract Windows Lambda**: Provides input windows with features
- **Enrich Narratives Lambda**: Consumes clutch windows for narrative generation
- **ML Training Pipeline**: Trains and uploads model to S3
- **Step Functions**: Orchestrates pipeline execution
