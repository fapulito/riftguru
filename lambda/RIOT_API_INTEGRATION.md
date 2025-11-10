# Riot API Integration Guide

## Overview

The RiftGuru system now integrates with the Riot Games API to fetch real player data, match history, and statistics.

## Setup

### 1. Get Riot API Key

1. Visit https://developer.riotgames.com/
2. Sign in with your Riot account
3. Register your application
4. Copy your API key

### 2. Configure API Key

Set the API key as an environment variable in your Lambda functions:

```bash
export RIOT_API_KEY="RGAPI-xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx"
```

Or add it to your CDK stack:

```python
lambda_function.add_environment("RIOT_API_KEY", riot_api_key)
```

### 3. Install Dependencies

```bash
cd lambda
pip install -r requirements.txt -t python/
```

## Riot API Client

The `riot_api_client.py` module provides a Python client for Riot API v5.

### Key Features

- **Summoner Lookup**: Get summoner data by name or PUUID
- **Match History**: Fetch match IDs with filtering (date range, queue type)
- **Match Data**: Get full match details and timelines
- **Win Rate Calculation**: Automatically calculate player win rates
- **Player Stats**: Get comprehensive stats (KDA, champion pool, etc.)
- **Rate Limiting**: Built-in retry logic with exponential backoff
- **Regional Routing**: Automatic regional endpoint selection

### Usage Examples

#### Get Summoner by Name

```python
from riot_api_client import RiotAPIClient

client = RiotAPIClient()
summoner = client.get_summoner_by_name("SummonerName", platform="na1")

print(f"PUUID: {summoner['puuid']}")
print(f"Level: {summoner['summonerLevel']}")
```

#### Fetch Match History

```python
match_ids = client.get_match_ids_by_puuid(
    puuid="abc123...",
    platform="na1",
    count=20,
    queue=420  # Ranked Solo/Duo
)

print(f"Found {len(match_ids)} matches")
```

#### Calculate Win Rate

```python
win_rate_data = client.calculate_win_rate(
    puuid="abc123...",
    platform="na1",
    match_count=20
)

print(f"Win Rate: {win_rate_data['win_rate']:.1f}%")
print(f"Record: {win_rate_data['wins']}-{win_rate_data['losses']}")
```

#### Get Player Stats

```python
stats = client.get_player_stats(
    puuid="abc123...",
    platform="na1",
    match_count=20
)

print(f"Win Rate: {stats['win_rate']:.1f}%")
print(f"KDA: {stats['kda']}")
print(f"Avg K/D/A: {stats['avg_kills']}/{stats['avg_deaths']}/{stats['avg_assists']}")
print(f"Champions: {stats['champions']}")
```

## Updated Lambda Functions

### fetch_matches

Now fetches real match IDs from Riot API.

**Input:**
```json
{
  "summoner_name": "SummonerName",
  "platform": "na1",
  "count": 20,
  "queue": 420
}
```

**Output:**
```json
{
  "statusCode": 200,
  "match_ids": ["NA1_4567890123", "NA1_4567890124", ...],
  "puuid": "abc123...",
  "player_name": "SummonerName",
  "platform": "na1"
}
```

### generate_shareable_image

Now calculates real win rate from Riot API.

**Input:**
```json
{
  "puuid": "abc123...",
  "player_name": "SummonerName",
  "platform": "na1"
}
```

The Lambda will automatically:
1. Fetch last 20 matches from Riot API
2. Calculate actual win rate
3. Include real win rate in hero card image

## API Endpoints Used

### Summoner-V4
- `GET /lol/summoner/v4/summoners/by-name/{summonerName}`
- `GET /lol/summoner/v4/summoners/by-puuid/{encryptedPUUID}`

### Match-V5
- `GET /lol/match/v5/matches/by-puuid/{puuid}/ids`
- `GET /lol/match/v5/matches/{matchId}`
- `GET /lol/match/v5/matches/{matchId}/timeline`

## Regional Routing

The client automatically routes requests to the correct regional endpoint:

| Platform | Region |
|----------|--------|
| na1, br1, la1, la2 | americas |
| euw1, eun1, tr1, ru | europe |
| kr, jp1 | asia |
| oc1, ph2, sg2, th2, tw2, vn2 | sea |

## Rate Limiting

Riot API has rate limits:
- **Development Key**: 20 requests/second, 100 requests/2 minutes
- **Production Key**: Higher limits (varies by tier)

The client handles rate limiting automatically:
- Respects `Retry-After` headers
- Implements exponential backoff
- Logs rate limit warnings

## Error Handling

The client handles common errors:
- **404 Not Found**: Returns `None` for missing resources
- **429 Rate Limited**: Automatically retries with backoff
- **Network Errors**: Retries up to 3 times with exponential backoff
- **Invalid API Key**: Raises `ValueError` on initialization

## Queue IDs

Common queue IDs for filtering:
- `420`: Ranked Solo/Duo
- `440`: Ranked Flex
- `400`: Normal Draft
- `430`: Normal Blind
- `450`: ARAM

## Testing

### Local Testing

```python
# Test summoner lookup
python -c "
from lambda.riot_api_client import RiotAPIClient
client = RiotAPIClient()
summoner = client.get_summoner_by_name('SummonerName', 'na1')
print(summoner)
"
```

### Lambda Testing

```bash
# Test fetch_matches Lambda
aws lambda invoke \
  --function-name fetch-matches \
  --payload '{"summoner_name": "SummonerName", "platform": "na1"}' \
  response.json

cat response.json
```

## Best Practices

1. **Cache Results**: Store summoner data and match results in DynamoDB to reduce API calls
2. **Batch Processing**: Process multiple matches in parallel when possible
3. **Monitor Rate Limits**: Track API usage to avoid hitting limits
4. **Use PUUID**: Always use PUUID for player identification (summoner names can change)
5. **Regional Awareness**: Store platform with player data for correct API routing

## Next Steps

1. Update `process_matches` Lambda to fetch match data from Riot API
2. Store match results in S3 or DynamoDB for caching
3. Implement player stats table for faster win rate lookups
4. Add CloudWatch metrics for API usage monitoring
5. Consider implementing a caching layer (ElastiCache) for frequently accessed data

## Resources

- [Riot Developer Portal](https://developer.riotgames.com/)
- [API Documentation](https://developer.riotgames.com/apis)
- [Rate Limiting Guide](https://developer.riotgames.com/docs/portal#web-apis_rate-limiting)
- [Regional Routing](https://developer.riotgames.com/docs/lol#routing-values)
