# Implementation Notes - Generate Shareable Image

## Task 9.3 Implementation Summary

Successfully implemented shareable hero card image generation with clutch moment highlights.

## What Was Implemented

### 1. Core Lambda Function (`handler.py`)
- Query highest impact_score clutch moment from DynamoDB
- Calculate/estimate player win rate
- Build Bedrock Stable Diffusion prompt with player stats and clutch moment
- Generate 800x600 hero card image using Bedrock
- Upload image to S3 with public URL

### 2. Key Functions

**`get_highest_impact_clutch_moment(player_id)`**
- Queries player-clutch-index GSI
- Returns clutch moment with highest impact_score
- Handles missing data gracefully

**`calculate_win_rate(player_id)`**
- Current: Estimates from average impact scores (placeholder)
- Production: Should query Riot API or player stats table
- See README for full Riot API implementation

**`build_image_prompt(player_name, champion, clutch_moment, win_rate)`**
- Creates detailed Stable Diffusion prompt
- Includes player name, champion, win rate, clutch moment details
- Specifies 800x600 resolution and esports aesthetic

**`generate_image_with_bedrock(prompt)`**
- Calls Bedrock Stable Diffusion XL
- CFG scale: 7.0, Steps: 50
- Returns PNG image bytes

**`upload_image_to_s3(image_bytes, player_id, match_id)`**
- Uploads to `hero-cards/{player_id}/{match_id}_hero_card.png`
- Sets 1-year cache control
- Returns public S3 URL

## Requirements Satisfied

✅ **Requirement 5.5**: WHEN a user requests a shareable image, THE Bedrock Image Generation SHALL include the highest impact_score clutch moment in the visual design

## Data Sources

### Current Implementation
- **Clutch moments**: DynamoDB clutch-moments table
- **Win rate**: Estimated from impact scores (placeholder)

### Production Implementation Needed
- **Win rate**: Should come from:
  1. Riot API match history (recommended)
  2. Player stats DynamoDB table
  3. Aggregated from processed match data

See README section "Win Rate Calculation - Full Implementation" for complete Riot API integration code.

## Integration Points

### Input (from Step Functions or API)
```json
{
  "player_id": "abc123xyz",
  "player_name": "SummonerName",
  "win_rate": 65.5,  // optional
  "match_id": "NA1_4567890123"  // optional
}
```

### Output
```json
{
  "statusCode": 200,
  "image_url": "https://riftguru-shareable-images.s3.amazonaws.com/...",
  "win_rate": 65.5,
  "clutch_moment": {...}
}
```

## Environment Variables Required

- `CLUTCH_TABLE`: clutch-moments
- `BEDROCK_IMAGE_MODEL_ID`: stability.stable-diffusion-xl-v1
- `SHAREABLE_IMAGES_BUCKET`: riftguru-shareable-images
- `LOG_LEVEL`: INFO

## IAM Permissions Required

- DynamoDB: Query on clutch-moments table and player-clutch-index
- Bedrock: InvokeModel on Stable Diffusion XL
- S3: PutObject on shareable images bucket
- CloudWatch: Logs

## Known Limitations

1. **Win Rate Calculation**: Currently uses placeholder estimation
   - **Fix**: Implement Riot API integration or player stats table
   
2. **Image Generation Latency**: 10-30 seconds per image
   - **Fix**: Consider async processing with SQS queue
   
3. **No Image Caching**: Regenerates on every request
   - **Fix**: Check S3 for existing image before generating

## Testing Recommendations

1. Unit tests for each function
2. Mock Bedrock responses for faster tests
3. Test error handling (missing data, API failures)
4. Integration test with real DynamoDB Local
5. Manual testing with actual Bedrock (costs money)

## Next Steps for Production

1. Implement proper win rate calculation from Riot API
2. Add image caching logic (check S3 before generating)
3. Implement async processing with SQS
4. Add retry logic for Bedrock throttling
5. Optimize prompt for better image quality
6. Add image validation (check for artifacts)
7. Consider CDN (CloudFront) for image delivery
