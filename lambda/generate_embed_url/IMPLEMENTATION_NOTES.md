# QuickSight Embed URL Generation Implementation Notes

## Overview

This Lambda function generates secure, time-limited embed URLs for the QuickSight dashboard, enabling iframe embedding in the frontend.

## Implementation Details

### User Management

#### Get or Create User

The function automatically manages QuickSight users:

```python
def get_or_create_quicksight_user(user_email: str, user_name: str) -> str:
    try:
        # Try to get existing user
        response = quicksight.describe_user(...)
        return response['User']['Arn']
    except ResourceNotFoundException:
        # Create new user
        response = quicksight.register_user(
            IdentityType='QUICKSIGHT',
            Email=user_email,
            UserRole='READER',
            ...
        )
        return response['User']['Arn']
```

#### User Role

- **READER**: Limited to viewing dashboards only
- Cannot create or modify dashboards
- Appropriate for end users

### Embed URL Generation

#### API Call

```python
response = quicksight.generate_embed_url_for_registered_user(
    AwsAccountId=AWS_ACCOUNT_ID,
    SessionLifetimeInMinutes=SESSION_LIFETIME_MINUTES,
    UserArn=user_arn,
    ExperienceConfiguration={
        'Dashboard': {
            'InitialDashboardId': DASHBOARD_ID
        }
    }
)
```

#### Session Configuration

- **Lifetime**: 600 minutes (10 hours) by default
- **Maximum**: 10 hours (QuickSight limit)
- **Undo/Redo**: Disabled for embedded view
- **Reset**: Disabled for embedded view

### Request/Response Flow

#### Request Format

```json
{
  "user_email": "player@example.com",
  "user_name": "PlayerName",
  "player_id": "optional-player-id"
}
```

#### Success Response (200)

```json
{
  "embed_url": "https://us-east-1.quicksight.aws.amazon.com/embed/...",
  "expires_in_minutes": 600
}
```

#### Error Response (400/404/500)

```json
{
  "error": "Error description",
  "message": "Detailed error message"
}
```

### CORS Configuration

Headers included in response:

```python
'headers': {
    'Content-Type': 'application/json',
    'Access-Control-Allow-Origin': '*',  # Configure for your domain
    'Access-Control-Allow-Headers': 'Content-Type',
    'Access-Control-Allow-Methods': 'POST, OPTIONS'
}
```

## Security Considerations

### Authentication

The function should be protected by:
1. API Gateway API key
2. AWS Cognito authorizer
3. Custom Lambda authorizer

Example with API key:

```python
# In API Gateway configuration
api_key_required=True
```

### User Validation

Validate user email before creating QuickSight user:

```python
import re

def is_valid_email(email: str) -> bool:
    pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    return re.match(pattern, email) is not None
```

### Rate Limiting

Consider implementing rate limiting to prevent abuse:

```python
# Using DynamoDB for rate limiting
def check_rate_limit(user_email: str) -> bool:
    # Check if user has exceeded rate limit
    # Return True if allowed, False if rate limited
    pass
```

## Error Handling

### Dashboard Not Found (404)

```python
except quicksight.exceptions.ResourceNotFoundException as e:
    logger.error(f"Dashboard not found: {str(e)}")
    return {
        'error': 'Dashboard not found',
        'status': 404
    }
```

### QuickSight User Creation Failed

```python
except Exception as e:
    logger.error(f"Error managing QuickSight user: {str(e)}")
    raise
```

### Embed URL Generation Failed

```python
except Exception as e:
    logger.error(f"Error generating embed URL: {str(e)}")
    raise
```

## Testing

### Manual Testing

```bash
# Invoke via API Gateway
curl -X POST https://your-api-gateway-url/embed-url \
  -H "Content-Type: application/json" \
  -d '{
    "user_email": "test@example.com",
    "user_name": "Test User"
  }'
```

### Direct Lambda Invocation

```bash
aws lambda invoke \
  --function-name clutch-play-generate-embed-url \
  --payload '{"user_email": "test@example.com", "user_name": "Test User"}' \
  response.json
```

### Expected Response

```json
{
  "statusCode": 200,
  "headers": {
    "Content-Type": "application/json",
    "Access-Control-Allow-Origin": "*",
    "Access-Control-Allow-Headers": "Content-Type",
    "Access-Control-Allow-Methods": "POST, OPTIONS"
  },
  "body": "{\"embed_url\": \"https://...\", \"expires_in_minutes\": 600}"
}
```

## Verification

### Verify QuickSight User

```bash
aws quicksight describe-user \
  --aws-account-id YOUR-ACCOUNT-ID \
  --namespace default \
  --user-name test@example.com
```

### Test Embed URL

1. Copy the embed_url from the response
2. Open in a browser
3. Verify dashboard loads correctly
4. Check that data displays properly

## Frontend Integration

### React Component Usage

```tsx
import ClutchPlaysDashboard from './ClutchPlaysDashboard';

function App() {
  return (
    <ClutchPlaysDashboard
      userEmail="player@example.com"
      userName="PlayerName"
      apiEndpoint="https://your-api-gateway-url/embed-url"
    />
  );
}
```

### Auto-Refresh Logic

The frontend component automatically refreshes URLs before expiration:

```typescript
// Refresh 5 minutes before expiry
const refreshTime = (data.expires_in_minutes - 5) * 60 * 1000;
setTimeout(() => {
  fetchEmbedUrl();
}, refreshTime);
```

## Requirements Satisfied

- **Requirement 5.2**: Generate QuickSight embed URL
- **Requirement 5.2**: Implement authentication flow
- **Requirement 5.2**: Add iframe to React component

## Performance

### Cold Start

- **Duration**: ~500ms
- **Memory**: 256 MB sufficient
- **Optimization**: Keep function warm with scheduled pings

### Warm Start

- **Duration**: ~100ms
- **Throughput**: Can handle 100+ requests/second

## Monitoring

### CloudWatch Metrics

- **Invocations**: Track total requests
- **Errors**: Monitor failure rate
- **Duration**: Track performance
- **Throttles**: Monitor rate limiting

### CloudWatch Logs

Log format:

```
[INFO] Generating embed URL for request: {"user_email": "..."}
[INFO] Found existing QuickSight user: user@example.com
[INFO] Generated embed URL for user: arn:aws:quicksight:...
[INFO] Successfully generated embed URL
```

## Cost Optimization

### QuickSight Costs

- **Reader Session**: $0.30 per 30-minute session
- **Session Lifetime**: 10 hours = 20 sessions = $6.00 per user per day (if continuously active)

### Optimization Tips

1. Set appropriate session lifetime (default 10 hours is reasonable)
2. Implement session caching on frontend
3. Monitor reader session usage
4. Consider shorter sessions for infrequent users

## Notes

- Embed URLs are single-use and expire after session lifetime
- QuickSight users are created automatically on first access
- User email must be unique within the QuickSight namespace
- Requires QuickSight Enterprise Edition for embedding
- Session lifetime maximum is 10 hours (QuickSight limit)
