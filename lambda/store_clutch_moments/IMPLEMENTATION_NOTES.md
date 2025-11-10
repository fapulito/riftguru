# Store Clutch Moments Lambda - Implementation Notes

## Overview

This Lambda function implements the DynamoDB storage module for the clutch-play integration pipeline. It handles persisting enriched clutch moments with comprehensive error handling and query capabilities.

## Implementation Details

### Subtask 6.1: Create Storage Lambda Function ✓

**Files Created:**
- `lambda/store_clutch_moments/handler.py` - Main Lambda handler
- `lambda/store_clutch_moments/requirements.txt` - Dependencies
- `lambda/store_clutch_moments/README.md` - Documentation

**Key Components:**
- DynamoDB client initialization with environment variable configuration
- Input parsing for enriched clutch moments
- Structured error handling with appropriate status codes

### Subtask 6.2: Implement DynamoDB Write Operations ✓

**Implementation:**

1. **Data Type Conversion** (`convert_to_decimal` function):
   - Recursively converts float values to Decimal for DynamoDB compatibility
   - Handles nested dictionaries and lists
   - Preserves non-numeric types (strings, integers, etc.)

2. **Write Operations** (`store_clutch_moment` function):
   - Converts impact_score and cost_usd to Decimal type
   - Automatically adds `created_at` timestamp in ISO 8601 format
   - Calls `put_item()` for each clutch moment
   - Returns boolean success indicator

3. **Retry Logic for Throttling**:
   - Catches `ProvisionedThroughputExceededException` and `ThrottlingException`
   - Implements exponential backoff: 0.1s, 0.2s, 0.4s
   - Maximum 3 retry attempts
   - Raises exception after max retries exceeded

### Subtask 6.3: Add Query Helper Functions ✓

**Implementation:**

1. **`get_clutch_moments_by_match(match_id)`**:
   - Queries DynamoDB using partition key (match_id)
   - Returns all clutch moments sorted by timestamp ascending
   - Converts Decimal back to float for JSON serialization
   - Returns empty list on error

2. **`get_top_clutch_moments_by_player(player_id, limit=10)`**:
   - Uses GSI `player-clutch-index` for efficient player queries
   - Sorts by impact_score descending (highest scores first)
   - Configurable limit parameter (default: 10)
   - Converts Decimal back to float for JSON serialization
   - Returns empty list on error

## DynamoDB Schema

**Table: clutch-moments**

```
Partition Key: match_id (String)
Sort Key: start_timestamp (Number)

Attributes:
- match_id: String
- start_timestamp: Number (milliseconds)
- player_id: String
- player_name: String
- champion: String
- impact_score: Number (Decimal)
- narrative: String
- features: Map
- experiment_id: String (optional, for A/B testing)
- variant_id: String (optional, for A/B testing)
- model_id: String (optional, for A/B testing)
- input_tokens: Number (optional, for A/B testing)
- output_tokens: Number (optional, for A/B testing)
- latency_ms: Number (optional, for A/B testing)
- cost_usd: Number (Decimal, optional, for A/B testing)
- created_at: String (ISO 8601)

GSI: player-clutch-index
Partition Key: player_id
Sort Key: impact_score (descending)
```

## Error Handling

### Retryable Errors
- `ProvisionedThroughputExceededException`: DynamoDB capacity exceeded
- `ThrottlingException`: Request rate too high
- **Strategy**: Exponential backoff with 3 retry attempts

### Non-Retryable Errors
- Missing required fields: Returns 400 status code
- Invalid data format: Returns 400 status code
- Unexpected errors: Returns 500 status code

### Partial Failures
- Individual item failures don't stop batch processing
- Handler continues processing remaining items
- Returns `stored_count` and `failed_count` in response
- Includes `errors` array with failure details

## A/B Testing Support

The storage module fully supports A/B testing experiment tracking:

**Experiment Metadata Fields:**
- `experiment_id`: Unique experiment identifier
- `variant_id`: "variant_a" or "variant_b"
- `model_id`: Bedrock model identifier
- `input_tokens`: Token count for input
- `output_tokens`: Token count for output
- `latency_ms`: Bedrock API latency
- `cost_usd`: Calculated cost for this narrative

These fields are optional and only stored when present in the input.

## Testing

**Test Coverage:**
- Data type conversion (float to Decimal)
- DynamoDB write operations with retry logic
- Query helper functions
- Handler success and error cases
- A/B testing metadata handling
- Partial failure scenarios

**Run Tests:**
```bash
cd lambda/store_clutch_moments
python -m pytest test_handler.py -v
```

## Performance Characteristics

- **Memory**: 256 MB (sufficient for typical batch sizes of 10-20 items)
- **Timeout**: 30 seconds
- **Throughput**: Can handle 100+ writes/second with on-demand billing
- **Retry Overhead**: Max 0.7 seconds additional latency for throttled requests

## Integration Points

### Upstream (Input)
- Receives enriched clutch moments from `enrich_narratives` Lambda
- Expects match_id, player_id, player_name, and enriched_clutch_moments array

### Downstream (Output)
- Stores data in DynamoDB for QuickSight dashboard
- Enables queries for year-end recap generation
- Supports experiment metrics aggregation

### Step Functions Integration
- Should be invoked after `enrich_with_narratives` state
- Returns success/failure counts for monitoring
- Errors are logged but don't fail the entire pipeline

## Environment Variables

- `CLUTCH_TABLE`: DynamoDB table name (default: "clutch-moments")

## CDK Configuration

```python
store_clutch_fn = lambda_.Function(
    self, "StoreClutchMomentsFunction",
    runtime=lambda_.Runtime.PYTHON_3_12,
    handler="handler.handler",
    code=lambda_.Code.from_asset("./lambda/store_clutch_moments"),
    memory_size=256,
    timeout=Duration.seconds(30),
    environment={
        "CLUTCH_TABLE": clutch_table.table_name
    }
)

# Grant write permissions
clutch_table.grant_write_data(store_clutch_fn)
```

## Requirements Met

✓ **Requirement 3.5**: Store enriched narratives to DynamoDB with match_id and timestamp as composite key
✓ **Requirement 5.1**: Enable queries for clutch moments by match and by player using GSI
✓ **Requirement 8.4**: Store experiment metadata for A/B testing analysis

## Future Enhancements

1. **Batch Write Optimization**: Use `batch_write_item()` for better throughput
2. **Conditional Writes**: Add condition expressions to prevent overwrites
3. **TTL Support**: Add time-to-live for automatic data expiration
4. **Metrics Emission**: Emit CloudWatch metrics for storage latency and success rate
5. **Validation**: Add schema validation for input data
