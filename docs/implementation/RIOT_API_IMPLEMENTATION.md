# Riot API Implementation Summary

## Overview

Successfully integrated Riot Games API v5 into the RiftGuru clutch play detection system. The system now fetches real player data, match history, and statistics directly from Riot's servers.

## What Was Implemented

### 1. Riot API Client (`lambda/riot_api_client.py`)

A comprehensive Python client for Riot API v5 with:

- **Summoner Lookup**: Get player data by name or PUUID
- **Match History**: Fetch match IDs with filtering (date range, queue type, count)
- **Match Data**: Retrieve full match details and timelines
- **Win Rate Calculation**: Automatically calculate player win rates from recent matches
- **Player Stats**: Get comprehensive statistics (KDA, champion pool, win/loss record)
- **Rate Limiting**: Built-in retry logic with exponential backoff
- **Regional Routing**: Automatic regional endpoint selection for all platforms
- **Error Handling**: Graceful handling of 404s, rate limits, and network errors

### 2. Updated Lambda Functions

#### `fetch_matches/handler.py`
- Now fetches **real match IDs** from Riot API
- Supports lookup by summoner name or PUUID
- Filters by date range, queue type, and match count
- Returns player PUUID and name for downstream processing

**Input:**
```json
{
  "summoner_name": "Doublelift",
  "platform": "na1",
  "count": 20,
  "queue": 420
}
```

**Output:**
```json
{
  "statusCode": 200,
  "match_ids": ["NA1_4567890123", ...],
  "puuid": "abc123...",
  "player_name": "Doublelift",
  "platform": "na1"
}
```

#### `generate_shareable_image/handler.py`
- Now calculates **real win rate** from Riot API
- Fetches last 20 matches and calculates actual win percentage
- Includes real win rate in hero card image generation
- Supports both PUUID and legacy player_id

**Input:**
```json
{
  "puuid": "abc123...",
  "player_name": "Doublelift",
  "platform": "na1"
}
```

### 3. Dependencies

Created `lambda/requirements.txt`:
- `requests>=2.31.0` - HTTP client for Riot API
- `boto3>=1.28.0` - AWS SDK
- `lightgbm>=4.0.0` - ML model for clutch prediction
- `numpy>=1.24.0` - Numerical computing
- `scikit-learn>=1.3.0` - ML utilities

### 4. Documentation

- **`lambda/RIOT_API_INTEGRATION.md`**: Complete integration guide
- **`RIOT_API_IMPLEMENTATION.md`**: This summary document
- Updated READMEs for affected Lambda functions

### 5. Testing

Created `scripts/test_riot_api.py` - comprehensive test script that validates:
- Summoner lookup by name
- Match history fetching
- Match data retrieval
- Win rate calculation
- Player stats aggregation

## API Endpoints Used

### Summoner-V4
- `GET /lol/summoner/v4/summoners/by-name/{summonerName}`
- `GET /lol/summoner/v4/summoners/by-puuid/{encryptedPUUID}`

### Match-V5
- `GET /lol/match/v5/matches/by-puuid/{puuid}/ids`
- `GET /lol/match/v5/matches/{matchId}`
- `GET /lol/match/v5/matches/{matchId}/timeline`

## Setup Instructions

### 1. Get Riot API Key

1. Visit https://developer.riotgames.com/
2. Sign in with your Riot account
3. Register your application
4. Copy your API key (starts with `RGAPI-`)

### 2. Set Environment Variable

```bash
export RIOT_API_KEY="RGAPI-xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx"
```

### 3. Install Dependencies

```bash
cd lambda
pip install -r requirements.txt -t python/
```

Or create a Lambda layer:
```bash
mkdir -p python
pip install -r requirements.txt -t python/
zip -r lambda-layer.zip python/
```

### 4. Test Integration

```bash
# Test with your summoner name
python scripts/test_riot_api.py "YourSummonerName" na1
```

## Usage Examples

### Fetch Matches for a Player

```python
from riot_api_client import RiotAPIClient

client = RiotAPIClient()

# Get summoner data
summoner = client.get_summoner_by_name("Doublelift", "na1")
puuid = summoner['puuid']

# Fetch last 20 ranked solo matches
match_ids = client.get_match_ids_by_puuid(
    puuid=puuid,
    platform="na1",
    count=20,
    queue=420  # Ranked Solo/Duo
)

print(f"Found {len(match_ids)} matches")
```

### Calculate Win Rate

```python
win_rate_data = client.calculate_win_rate(
    puuid=puuid,
    platform="na1",
    match_count=20
)

print(f"Win Rate: {win_rate_data['win_rate']:.1f}%")
print(f"Record: {win_rate_data['wins']}-{win_rate_data['losses']}")
```

### Get Comprehensive Stats

```python
stats = client.get_player_stats(
    puuid=puuid,
    platform="na1",
    match_count=20
)

print(f"KDA: {stats['kda']}")
print(f"Most played: {stats['champions']}")
```

## Rate Limiting

Riot API has rate limits:
- **Development Key**: 20 requests/second, 100 requests/2 minutes
- **Production Key**: Higher limits (varies by tier)

The client handles rate limiting automatically:
- Respects `Retry-After` headers (429 responses)
- Implements exponential backoff on failures
- Logs rate limit warnings to CloudWatch

## Regional Support

Supports all Riot platforms with automatic regional routing:

| Platform | Region | Examples |
|----------|--------|----------|
| Americas | americas | na1, br1, la1, la2 |
| Europe | europe | euw1, eun1, tr1, ru |
| Asia | asia | kr, jp1 |
| SEA | sea | oc1, ph2, sg2, th2, tw2, vn2 |

## Error Handling

The client gracefully handles:
- **404 Not Found**: Returns `None` for missing resources
- **429 Rate Limited**: Automatically retries with backoff
- **Network Errors**: Retries up to 3 times with exponential backoff
- **Invalid API Key**: Raises `ValueError` on initialization
- **Timeout**: 10-second timeout per request

## Next Steps

### Immediate
1. ✅ Set up Riot API key in environment
2. ✅ Test integration with real summoner names
3. ✅ Deploy updated Lambda functions

### Short-term
1. Update `process_matches` Lambda to fetch match data from Riot API
2. Store match results in S3 or DynamoDB for caching
3. Implement player stats table for faster lookups
4. Add CloudWatch metrics for API usage monitoring

### Long-term
1. Implement caching layer (ElastiCache) for frequently accessed data
2. Add batch processing for multiple players
3. Create scheduled jobs to refresh player data
4. Implement webhook for real-time match updates (if available)
5. Add support for tournament API endpoints

## Benefits

### Before (Placeholder Data)
- ❌ Fake match IDs
- ❌ Estimated win rates based on impact scores
- ❌ No real player validation
- ❌ Limited testing capability

### After (Real Riot API)
- ✅ Real match IDs from Riot servers
- ✅ Accurate win rates from actual match results
- ✅ Player validation and lookup
- ✅ Full testing with real data
- ✅ Support for all regions and platforms
- ✅ Production-ready error handling

## Testing

Run the test script to validate your setup:

```bash
# Set your API key
export RIOT_API_KEY="your-key-here"

# Test with a known summoner
python scripts/test_riot_api.py "Doublelift" na1
```

Expected output:
```
✓ Summoner found!
✓ Found 20 matches
✓ Match data retrieved
✓ Win rate calculated: 55.0%
✓ Player stats retrieved
✓ All tests completed!
```

## Resources

- [Riot Developer Portal](https://developer.riotgames.com/)
- [API Documentation](https://developer.riotgames.com/apis)
- [Rate Limiting Guide](https://developer.riotgames.com/docs/portal#web-apis_rate-limiting)
- [Regional Routing](https://developer.riotgames.com/docs/lol#routing-values)
- [Queue IDs](https://static.developer.riotgames.com/docs/lol/queues.json)

## Support

For issues or questions:
1. Check CloudWatch logs for Lambda errors
2. Verify API key is valid and not expired
3. Check rate limit status in Riot Developer Portal
4. Review error messages in Lambda execution logs
