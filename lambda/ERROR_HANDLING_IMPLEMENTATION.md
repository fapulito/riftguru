# Error Handling and Resilience Implementation

## Overview

This document describes the error handling and resilience features implemented for the clutch-play detection pipeline. The implementation follows requirements 6.1, 6.2, 6.4, and 6.5 from the requirements document.

## Components

### 1. Common Error Handler Module (`lambda/error_handler.py`)

A centralized error handling module that provides:

#### Error Codes
Standard error codes for all pipeline stages:
- **Extract Windows**: `TIMELINE_MISSING`, `EXTRACTION_FAILED`, `S3_DOWNLOAD_FAILED`, `JSON_PARSE_FAILED`
- **Predict Clutch**: `MODEL_NOT_FOUND`, `MODEL_LOAD_FAILED`, `PREDICTION_FAILED`
- **Enrich Narratives**: `BEDROCK_THROTTLED`, `BEDROCK_FAILED`, `ENRICHMENT_FAILED`
- **Storage**: `DYNAMODB_WRITE_FAILED`, `STORAGE_FAILED`
- **Generic**: `INVALID_INPUT`, `UNKNOWN_ERROR`

#### Structured Error Response Schema
```json
{
  "error_code": "TIMELINE_MISSING",
  "error_message": "Human-readable error description",
  "match_id": "NA1_4567890123",
  "timestamp": "2025-01-15T10:30:00Z",
  "recoverable": false,
  "context": {
    "additional_key": "additional_value"
  }
}
```

#### Key Functions
- `create_error_response()`: Creates structured error responses
- `log_structured_error()`: Logs errors to CloudWatch in structured JSON format
- `handle_exception()`: Maps exceptions to error codes and creates responses

### 2. Graceful Degradation for Missing Data

Implemented in `lambda/extract_windows/handler.py`:

#### Timeline Missing Handling
- Logs warning when timeline data is missing
- Returns empty windows array instead of failing
- Allows pipeline to continue execution
- Detailed logging at each level (info, timeline, frames)

#### Example Behavior
```python
# When timeline is missing:
logger.warning(
    f"Timeline data is missing for match {match_id}. "
    f"This match will be skipped. Returning empty windows array to continue pipeline execution."
)
return {
    "match_id": match_id,
    "windows": []
}
```

### 3. Batch Processing Resilience

Implemented in all three main Lambda functions:

#### Extract Windows (`lambda/extract_windows/handler.py`)
- Supports both single match and batch processing modes
- `process_batch()` function catches exceptions for individual matches
- Continues processing remaining matches even if some fail
- Aggregates results and errors separately

#### Predict Clutch (`lambda/predict_clutch/handler.py`)
- Batch processing with shared model loading
- Individual match failures don't stop the batch
- Comprehensive error tracking per match

#### Enrich Narratives (`lambda/enrich_narratives/handler.py`)
- Batch processing with concurrent narrative generation
- Resilient to individual match failures
- Maintains throughput even with partial failures

#### Batch Response Format
```json
{
  "results": [
    {"match_id": "NA1_123", "windows": [...]},
    {"match_id": "NA1_456", "windows": [...]}
  ],
  "errors": [
    {
      "match_id": "NA1_789",
      "error_code": "TIMELINE_MISSING",
      "error_message": "...",
      "timestamp": "...",
      "recoverable": false
    }
  ],
  "summary": {
    "total_matches": 3,
    "successful": 2,
    "failed": 1
  }
}
```

## Usage Examples

### Single Match Processing
```python
# Input
event = {
    "match_id": "NA1_4567890123",
    "s3_path": "s3://bucket/match.json"
}

# Output (success)
{
    "match_id": "NA1_4567890123",
    "windows": [...]
}

# Output (error)
{
    "error_code": "TIMELINE_MISSING",
    "error_message": "Timeline data is missing",
    "match_id": "NA1_4567890123",
    "timestamp": "2025-01-15T10:30:00Z",
    "recoverable": false
}
```

### Batch Processing
```python
# Input
event = {
    "matches": [
        {"match_id": "NA1_123", "s3_path": "s3://..."},
        {"match_id": "NA1_456", "s3_path": "s3://..."},
        {"match_id": "NA1_789", "s3_path": "s3://..."}
    ]
}

# Output
{
    "results": [
        {"match_id": "NA1_123", "windows": [...]},
        {"match_id": "NA1_456", "windows": [...]}
    ],
    "errors": [
        {
            "match_id": "NA1_789",
            "error_code": "TIMELINE_MISSING",
            "error_message": "Timeline data is missing for match NA1_789",
            "timestamp": "2025-01-15T10:30:00Z",
            "recoverable": false
        }
    ],
    "summary": {
        "total_matches": 3,
        "successful": 2,
        "failed": 1
    }
}
```

## CloudWatch Logs Integration

All errors are logged in structured format for easy querying:

### CloudWatch Logs Insights Query Example
```
fields @timestamp, structured_error.error_code, structured_error.match_id, structured_error.error_message
| filter ispresent(structured_error.error_code)
| stats count() by structured_error.error_code
```

### Structured Log Format
```json
{
  "error_code": "BEDROCK_THROTTLED",
  "error_message": "Bedrock throttled (429), retrying in 5s (attempt 1/3)",
  "timestamp": "2025-01-15T10:30:00Z",
  "recoverable": true,
  "context": {
    "model_id": "anthropic.claude-3-sonnet-20240229-v1:0",
    "attempt": 1,
    "max_attempts": 3,
    "retry_delay": 5
  }
}
```

## Error Recoverability

Errors are classified as recoverable or non-recoverable:

### Recoverable Errors (retry recommended)
- `S3_DOWNLOAD_FAILED`: Transient S3 issues
- `BEDROCK_THROTTLED`: Rate limiting (handled with exponential backoff)
- `DYNAMODB_WRITE_FAILED`: DynamoDB throttling

### Non-Recoverable Errors (skip and continue)
- `TIMELINE_MISSING`: Data not available
- `MODEL_NOT_FOUND`: Configuration issue
- `INVALID_INPUT`: Bad request data
- `JSON_PARSE_FAILED`: Malformed data

## Benefits

1. **Resilience**: Pipeline continues even when individual matches fail
2. **Observability**: Structured logging enables easy debugging and monitoring
3. **Consistency**: Standardized error responses across all Lambda functions
4. **Graceful Degradation**: Missing data doesn't crash the pipeline
5. **Batch Efficiency**: Process multiple matches with partial failure tolerance
6. **CloudWatch Integration**: Easy to query and analyze errors

## Testing Recommendations

1. Test with missing timeline data
2. Test with malformed JSON
3. Test batch processing with mixed success/failure
4. Test Bedrock throttling scenarios
5. Test S3 download failures
6. Verify CloudWatch structured logging
7. Test error aggregation in batch mode

## Requirements Coverage

- ✅ **6.1**: Graceful degradation when timeline data is missing
- ✅ **6.2**: Logging warnings and continuing pipeline execution
- ✅ **6.4**: Structured error responses with error codes
- ✅ **6.5**: Batch processing resilience with error aggregation
