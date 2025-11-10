# QuickSight Embed URL Generator Lambda

This Lambda function generates signed embed URLs for the QuickSight dashboard.

## Purpose

Provides secure, time-limited URLs for embedding the QuickSight dashboard in the frontend application.

## Features

- **User Management**: Automatically creates QuickSight users if they don't exist
- **Signed URLs**: Generates secure, time-limited embed URLs
- **Player Filtering**: Optional player-specific data filtering
- **CORS Support**: Configured for frontend API calls

## Environment Variables

- `AWS_ACCOUNT_ID`: AWS account ID for QuickSight resources
- `DASHBOARD_ID`: QuickSight dashboard ID (default: `clutch-moments-dashboard`)
- `QUICKSIGHT_NAMESPACE`: QuickSight namespace (default: `default`)
- `SESSION_LIFETIME_MINUTES`: Embed URL expiration time (default: `600` = 10 hours)
- `LOG_LEVEL`: Logging level (default: `INFO`)

## Request Format

```json
{
  "user_email": "player@example.com",
  "user_name": "PlayerName",
  "player_id": "optional-player-id-for-filtering"
}
```

## Response Format

### Success (200)

```json
{
  "embed_url": "https://us-east-1.quicksight.aws.amazon.com/embed/...",
  "expires_in_minutes": 600
}
```

### Error (400/404/500)

```json
{
  "error": "Error description",
  "message": "Detailed error message"
}
```

## Usage

### Via API Gateway

```bash
curl -X POST https://api.example.com/embed-url \
  -H "Content-Type: application/json" \
  -d '{
    "user_email": "player@example.com",
    "user_name": "PlayerName"
  }'
```

### Direct Lambda Invocation

```bash
aws lambda invoke \
  --function-name clutch-play-generate-embed-url \
  --payload '{"user_email": "player@example.com", "user_name": "PlayerName"}' \
  response.json
```

## IAM Permissions Required

The Lambda execution role needs:

- `quicksight:GenerateEmbedUrlForRegisteredUser`
- `quicksight:DescribeUser`
- `quicksight:RegisterUser`
- `quicksight:DescribeDashboard`

## Security Considerations

1. **Authentication**: Implement proper authentication before calling this function
2. **CORS**: Configure `Access-Control-Allow-Origin` for your specific domain
3. **Rate Limiting**: Consider implementing rate limiting to prevent abuse
4. **User Validation**: Validate user email and permissions before generating URLs

## QuickSight User Roles

- **READER**: Default role for dashboard viewers
- Limited to viewing dashboards only
- Cannot create or modify dashboards

## Session Lifetime

- Default: 10 hours (600 minutes)
- Maximum: 10 hours (QuickSight limit)
- Configurable via `SESSION_LIFETIME_MINUTES` environment variable

## Notes

- Embed URLs are single-use and expire after the session lifetime
- QuickSight users are created automatically on first access
- Requires QuickSight Enterprise Edition for embedding
- User email must be unique within the QuickSight namespace
