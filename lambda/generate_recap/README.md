# Generate Recap Lambda Function

## Overview

The Generate Recap Lambda function creates personalized year-end recaps for League of Legends players using Amazon Bedrock. It queries the player's top clutch moments from DynamoDB and incorporates them into a compelling narrative that celebrates their achievements.

## Requirements

Implements requirements:
- **5.3**: WHEN the Bedrock Coach generates the year-end recap, THE Prompt SHALL include clutch play narratives as context
- **5.4**: THE Generated Recap SHALL reference at least 2 clutch moments in the personalized coaching text

## Input

```json
{
  "player_id": "abc123xyz",
  "player_name": "SummonerName"
}
```

### Parameters

- `player_id` (required): Unique identifier for the player
- `player_name` (optional): Display name for the player
- `enriched_moments` (optional): Legacy parameter for backward compatibility

## Output

```json
{
  "statusCode": 200,
  "recap": "Your year has been incredible! That triple kill at Baron...",
  "clutch_moments_count": 5
}
```

### Response Fields

- `statusCode`: HTTP status code (200 for success, 400 for bad request)
- `recap`: Generated year-end recap text (200-300 words)
- `clutch_moments_count`: Number of clutch moments found for the player
- `fallback` (optional): True if fallback recap was used due to errors

## Functionality

### 1. Query Top Clutch Moments

Queries DynamoDB using the `player-clutch-index` GSI to retrieve the top 5 clutch moments sorted by `impact_score` descending.

### 2. Extract Narratives

Extracts narrative text from at least 2 clutch moments to include in the recap prompt.

### 3. Build Bedrock Prompt

Creates a structured prompt that includes:
- Player identification
- "Your Top Clutch Moments" section with narratives
- Instructions for recap generation
- Requirements to reference at least 2 clutch moments

### 4. Generate Recap

Calls Amazon Bedrock (Claude-3 Sonnet) to generate a 200-300 word personalized recap that:
- Highlights impactful clutch plays
- Provides encouraging feedback
- Celebrates game-changing contributions
- Suggests areas for growth
- Maintains an enthusiastic tone

## Environment Variables

- `CLUTCH_TABLE`: DynamoDB table name (default: "clutch-moments")
- `BEDROCK_MODEL_ID`: Bedrock model identifier (default: "anthropic.claude-3-sonnet-20240229-v1:0")
- `BEDROCK_MAX_TOKENS`: Maximum tokens for generation (default: 500)
- `LOG_LEVEL`: Logging level (default: "INFO")

## Error Handling

- **Missing player_id**: Returns 400 error
- **DynamoDB query failure**: Logs error, continues with empty clutch moments
- **No clutch moments found**: Generates recap without clutch context
- **Bedrock API failure**: Returns fallback generic recap

## Dependencies

- `boto3`: AWS SDK for DynamoDB and Bedrock
- `json`: JSON parsing
- `logging`: Logging functionality

## IAM Permissions Required

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "dynamodb:Query"
      ],
      "Resource": [
        "arn:aws:dynamodb:*:*:table/clutch-moments",
        "arn:aws:dynamodb:*:*:table/clutch-moments/index/player-clutch-index"
      ]
    },
    {
      "Effect": "Allow",
      "Action": [
        "bedrock:InvokeModel"
      ],
      "Resource": "arn:aws:bedrock:*::foundation-model/anthropic.claude-3-sonnet-20240229-v1:0"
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

## Testing

See `test_handler.py` for unit tests covering:
- Successful recap generation with clutch moments
- Handling missing clutch moments
- Error handling and fallback behavior
- Prompt construction validation

## Example Usage

```python
import boto3
import json

lambda_client = boto3.client('lambda')

response = lambda_client.invoke(
    FunctionName='generate-recap',
    InvocationType='RequestResponse',
    Payload=json.dumps({
        "player_id": "abc123xyz",
        "player_name": "SummonerName"
    })
)

result = json.loads(response['Payload'].read())
print(result['recap'])
```
