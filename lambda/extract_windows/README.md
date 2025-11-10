# Extract Windows Lambda Function

## Overview

This Lambda function extracts 30-second sliding windows from League of Legends match timelines and applies rule-based filtering to identify potential clutch moments. It's the first stage in the clutch-play detection pipeline.

## Functionality

1. **S3 Integration**: Downloads match JSON files from S3
2. **Timeline Parsing**: Extracts timeline frames and events from Riot API data
3. **Window Extraction**: Creates 30-second sliding windows with 30-second steps
4. **Feature Engineering**: Calculates 9 features per window:
   - `kill_count`: Number of champion kills
   - `death_count`: Number of deaths
   - `damage_taken`: Total damage dealt to enemies
   - `damage_received`: Total damage received
   - `objective_flag`: 1 if major objective secured (Baron, Dragon, Tower)
   - `crowd_control_time`: Total CC duration in seconds
   - `position_score`: Average distance to enemy structures (0-1)
   - `role_score`: Encoded role (1=TOP, 2=JUNGLE, 3=MID, 4=ADC, 5=SUPPORT)
   - `team_tactic`: 1 if ≥3 teammates within 1000 units
5. **Rule-Based Filter**: Filters windows where:
   - `kill_count ≥ 3` OR
   - `objective_flag = 1` OR
   - `crowd_control_time ≥ 5`

## Input Event

```json
{
  "match_id": "NA1_4567890123",
  "s3_path": "s3://riftguru-matches-prod/raw/NA1_4567890123.json"
}
```

## Output

```json
{
  "match_id": "NA1_4567890123",
  "windows": [
    {
      "start_timestamp": 720000,
      "end_timestamp": 750000,
      "features": {
        "kill_count": 3,
        "death_count": 0,
        "damage_taken": 4500.0,
        "damage_received": 1200.0,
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

## Configuration

- **Memory**: 512 MB
- **Timeout**: 30 seconds
- **Runtime**: Python 3.12

## Environment Variables

- `MATCHES_BUCKET`: S3 bucket containing match JSON files (default: `riftguru-matches-prod`)
- `LOG_LEVEL`: Logging level (default: `INFO`)

## Error Handling

The function handles the following error scenarios:

1. **Missing S3 Object**: Returns empty windows array with warning log
2. **Invalid JSON**: Returns empty windows array with error log
3. **Missing Timeline**: Returns empty windows array with warning log
4. **Short Matches**: Creates single window for matches < 30 seconds
5. **General Errors**: Returns error response with error_code and error_message

## Dependencies

- `boto3`: AWS SDK for S3 operations

## Performance

- Target: < 2 seconds per match
- Typical match: 30-40 minutes = 60-80 windows
- Processing time: ~20-30ms per window

## Testing

See `tests/test_extract_windows.py` for unit tests covering:
- S3 download and error handling
- Timeline parsing
- Window extraction logic
- Feature calculation
- Rule-based filtering

## Integration

This Lambda is invoked by the Step Functions state machine after the `process_matches` state. Output is passed to the `predict_clutch` Lambda for ML-based scoring.
