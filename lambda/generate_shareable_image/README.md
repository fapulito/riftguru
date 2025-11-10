# Generate Shareable Image Lambda Function

## Overview

The Generate Shareable Image Lambda function creates shareable hero card images (800x600) featuring a player's top clutch moment using Amazon Bedrock Stable Diffusion. The image includes player name, champion, win rate, and the highest impact_score clutch moment.

## Requirements

Implements requirement:
- **5.5**: WHEN a user requests a shareable image, THE Bedrock Image Generation SHALL include the highest impact_score clutch moment in the visual design

## Input

```json
{
  "player_id": "abc123xyz",
  "player_name": "SummonerName",
  "win_rate": 65.5,
  "match_id": "NA1_4567890123"
}
```

### Parameters

- `player_id` (required): Unique identifier for the player
- `player_name` (required): Display name for the player
- `win_rate` (optional): Player win rate percentage - will be calculated if not provided
- `match_id` (optional): Match identifier for S3 key naming (default: "latest")

## Output

```json
{
  "statusCode": 200,
  "image_url": "https://riftguru-shareable-images.s3.amazonaws.com/hero-cards/abc123xyz/NA1_4567890123_hero_card.png",
  "win_rate": 65.5,
  "clutch_moment": {
    "champion": "Yasuo",
    "impact_score": 0.87,
    "timestamp": 720000,
    "narrative": "At 12:00, SummonerName on Yasuo..."
  }
}
```

### Response Fields

- `statusCode`: HTTP status code (200 for success, 400/404/500 for errors)
- `image_url`: S3 URL of the generated hero card image
- `win_rate`: Player win rate percentage used in the image
- `clutch_moment`: Details of the clutch moment featured in the image

## Functionality

### 1. Query Highest Impact Clutch Moment

Queries DynamoDB using the `player-clutch-index` GSI to retrieve the clutch moment with the highest `impact_score` for the player.

### 2. Calculate Win Rate

If win rate is not provided in the input:
- Queries all clutch moments for the player
- **Current Implementation**: Estimates win rate based on average impact scores (placeholder)
- **Proper Implementation**: Should query match results from:
  - Riot API match history endpoint
  - Or a dedicated player stats DynamoDB table
  - Calculate: (wins / total_matches) * 100

### 3. Build Image Generation Prompt

Creates a detailed prompt for Bedrock Stable Diffusion including:
- Champion name and visual style
- Player name overlay
- Win rate statistic
- Top clutch moment description (kills, objective, timestamp)
- Impact score
- Professional esports card aesthetic

### 4. Generate Image with Bedrock

Calls Amazon Bedrock Stable Diffusion XL to generate an 800x600 hero card with:
- CFG scale: 7.0
- Steps: 50
- Negative prompt to avoid artifacts
- PNG format output

### 5. Upload to S3

Uploads the generated image to S3 with:
- Path: `hero-cards/{player_id}/{match_id}_hero_card.png`
- Content-Type: image/png
- Cache-Control: 1 year
- Returns public URL

## Environment Variables

- `CLUTCH_TABLE`: DynamoDB table name (default: "clutch-moments")
- `BEDROCK_IMAGE_MODEL_ID`: Bedrock image model (default: "stability.stable-diffusion-xl-v1")
- `SHAREABLE_IMAGES_BUCKET`: S3 bucket for images (default: "riftguru-shareable-images")
- `LOG_LEVEL`: Logging level (default: "INFO")

## Win Rate Calculation - Full Implementation

For a production system, win rate should be calculated from actual match data:

```python
def calculate_win_rate_from_riot_api(player_id: str, puuid: str) -> float:
    """
    Calculate win rate from Riot API match history.
    
    Steps:
    1. Call Riot API: GET /lol/match/v5/matches/by-puuid/{puuid}/ids
    2. For each match_id, call: GET /lol/match/v5/matches/{matchId}
    3. Find player's participantId in match.info.participants
    4. Check participant.win field (True/False)
    5. Calculate: (total_wins / total_matches) * 100
    """
    riot_api_key = os.getenv("RIOT_API_KEY")
    region = "americas"  # or extract from player_id
    
    # Fetch match IDs
    match_ids_url = f"https://{region}.api.riotgames.com/lol/match/v5/matches/by-puuid/{puuid}/ids"
    headers = {"X-Riot-Token": riot_api_key}
    
    response = requests.get(match_ids_url, headers=headers, params={"count": 20})
    match_ids = response.json()
    
    wins = 0
    total = 0
    
    for match_id in match_ids:
        match_url = f"https://{region}.api.riotgames.com/lol/match/v5/matches/{match_id}"
        match_response = requests.get(match_url, headers=headers)
        match_data = match_response.json()
        
        # Find player in participants
        for participant in match_data['info']['participants']:
            if participant['puuid'] == puuid:
                total += 1
                if participant['win']:
                    wins += 1
                break
    
    return (wins / total * 100) if total > 0 else 0.0
```

Alternatively, maintain a player stats table in DynamoDB:

```
Table: player-stats
Partition Key: player_id

Attributes:
- player_id: String
- puuid: String
- total_matches: Number
- total_wins: Number
- win_rate: Number
- last_updated: String (ISO 8601)
```

This table would be updated by the `process_matches` Lambda after each match is processed.

## Error Handling

- **Missing player_id or player_name**: Returns 400 error
- **No clutch moments found**: Returns 404 error
- **DynamoDB query failure**: Logs error, returns 500
- **Bedrock API failure**: Logs error with full traceback, returns 500
- **S3 upload failure**: Logs error, returns 500

## Dependencies

- `boto3`: AWS SDK for DynamoDB, Bedrock, and S3
- `json`: JSON parsing
- `base64`: Image decoding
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
      "Resource": "arn:aws:bedrock:*::foundation-model/stability.stable-diffusion-xl-v1"
    },
    {
      "Effect": "Allow",
      "Action": [
        "s3:PutObject"
      ],
      "Resource": "arn:aws:s3:::riftguru-shareable-images/*"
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

Unit tests should cover:
- Successful image generation with all data
- Handling missing clutch moments
- Win rate calculation logic
- Prompt construction
- Error handling for Bedrock and S3 failures

## Example Usage

```python
import boto3
import json

lambda_client = boto3.client('lambda')

response = lambda_client.invoke(
    FunctionName='generate-shareable-image',
    InvocationType='RequestResponse',
    Payload=json.dumps({
        "player_id": "abc123xyz",
        "player_name": "SummonerName",
        "win_rate": 65.5
    })
)

result = json.loads(response['Payload'].read())
print(f"Hero card URL: {result['image_url']}")
```

## Notes

- Image generation takes 10-30 seconds depending on Bedrock load
- Generated images are cached in S3 with 1-year expiration
- Consider implementing image generation as an async process with SQS queue for better UX
- For high volume, consider pre-generating images during off-peak hours
