# Store Clutch Moments Lambda

Lambda function for persisting enriched clutch moments to DynamoDB.

## Purpose

This Lambda function handles storage of clutch moments after narrative enrichment, including:
- Converting data types for DynamoDB compatibility (float to Decimal)
- Writing clutch moments with retry logic for throttling
- Adding timestamps and metadata
- Supporting A/B testing experiment tracking

## Input Format

```json
{
  "match_id": "NA1_4567890123",
  "player_id": "abc123",
  "player_name": "SummonerXYZ",
  "enriched_clutch_moments": [
    {
      "start_timestamp": 720000,
      "champion": "Yasuo",
      "impact_score": 0.87,
      "narrative": "At 12:00, SummonerXYZ on Yasuo executed a game-changing triple kill...",
      "features": {
        "kill_count": 3,
        "death_count": 0,
        "objective_flag": 1
      },
      "experiment_id": "haiku-vs-sonnet-2025-01",
      "variant_id": "variant_a",
      "model_id": "anthropic.claude-3-haiku-20240307-v1:0",
      "input_tokens": 150,
      "output_tokens": 75,
      "latency_ms": 450,
      "cost_usd": 0.00015
    }
  ]
}
```

## Output Format

```json
{
  "statusCode": 200,
  "match_id": "NA1_4567890123",
  "stored_count": 5,
  "failed_count": 0
}
```

## Environment Variables

- `CLUTCH_TABLE`: DynamoDB table name (default: `clutch-moments`)

## DynamoDB Schema

**Table: clutch-moments**

- Partition Key: `match_id` (String)
- Sort Key: `start_timestamp` (Number)

**Attributes:**
- `match_id`: String
- `start_timestamp`: Number (milliseconds)
- `player_id`: String
- `player_name`: String
- `champion`: String
- `impact_score`: Number (Decimal, 0.0-1.0)
- `narrative`: String
- `features`: Map
- `experiment_id`: String (optional)
- `variant_id`: String (optional)
- `model_id`: String (optional)
- `input_tokens`: Number (optional)
- `output_tokens`: Number (optional)
- `latency_ms`: Number (optional)
- `cost_usd`: Number (Decimal, optional)
- `created_at`: String (ISO 8601)

**GSI: player-clutch-index**
- Partition Key: `player_id`
- Sort Key: `impact_score` (descending)

## Query Helper Functions

### get_clutch_moments_by_match(match_id)

Retrieves all clutch moments for a specific match, sorted by timestamp.

```python
from handler import get_clutch_moments_by_match

moments = get_clutch_moments_by_match("NA1_4567890123")
```

### get_top_clutch_moments_by_player(player_id, limit=10)

Retrieves top clutch moments for a player using the GSI, sorted by impact_score descending.

```python
from handler import get_top_clutch_moments_by_player

top_moments = get_top_clutch_moments_by_player("abc123", limit=5)
```

## Error Handling

- **DynamoDB Throttling**: Automatic retry with exponential backoff (3 attempts)
- **Missing Fields**: Returns 400 status code with error message
- **Individual Item Failures**: Continues processing remaining items, reports failed_count
- **Unexpected Errors**: Returns 500 status code with error message

## Performance

- **Memory**: 256 MB (sufficient for typical batch sizes)
- **Timeout**: 30 seconds
- **Retry Strategy**: Exponential backoff (0.1s, 0.2s, 0.4s)

## Testing

Run unit tests:
```bash
python -m pytest test_handler.py -v
```

## Requirements

See `requirements.txt`:
- boto3>=1.28.0
