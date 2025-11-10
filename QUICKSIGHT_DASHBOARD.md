# QuickSight Dashboard Integration

This document describes the QuickSight dashboard integration for displaying top clutch plays in the RiftGuru frontend.

## Overview

The QuickSight dashboard provides real-time visualization of clutch moments stored in DynamoDB. The integration includes:

1. **Data Source**: DynamoDB clutch-moments table
2. **Dataset**: Schema definition for clutch plays
3. **Dashboard**: "Top Clutch Plays" visualization
4. **Embedding**: Secure iframe embedding in React frontend

## Architecture

```
DynamoDB (clutch-moments)
    ↓
QuickSight Data Source
    ↓
QuickSight Dataset (DIRECT_QUERY)
    ↓
QuickSight Dashboard
    ↓
API Gateway → Lambda (generate_embed_url)
    ↓
React Frontend (iframe)
```

## Components

### 1. Lambda Functions

#### setup_quicksight
- **Purpose**: Creates QuickSight data source and dataset
- **Trigger**: Manual invocation during deployment
- **Output**: Data source ARN, dataset ARN

#### create_quicksight_dashboard
- **Purpose**: Creates QuickSight analysis and dashboard
- **Trigger**: Manual invocation after dataset creation
- **Output**: Dashboard ARN

#### generate_embed_url
- **Purpose**: Generates signed embed URLs for frontend
- **Trigger**: API Gateway POST /embed-url
- **Output**: Signed embed URL with expiration

### 2. Frontend Components

#### ClutchPlaysDashboard.tsx
- **Purpose**: React component for embedding dashboard
- **Features**: Auto-refresh, error handling, loading states
- **Props**: userEmail, userName, playerId, apiEndpoint

### 3. API Gateway

#### POST /embed-url
- **Purpose**: Endpoint for generating embed URLs
- **Authentication**: Should be protected with API key or Cognito
- **CORS**: Configured for frontend domain

## Setup Instructions

### Prerequisites

1. AWS account with QuickSight Enterprise Edition
2. CDK stack deployed
3. DynamoDB table with clutch moments data

### Step 1: Deploy Infrastructure

```bash
# Deploy CDK stack
cdk deploy ClutchPlayStack
```

### Step 2: Set Up QuickSight

```bash
# Run setup script
python scripts/setup_quicksight.py
```

This script will:
1. Create QuickSight data source pointing to DynamoDB
2. Create QuickSight dataset with schema
3. Create QuickSight dashboard with "Top Clutch Plays" table
4. Output the dashboard URL and API endpoint

### Step 3: Configure Frontend

Add the component to your React application:

```tsx
import ClutchPlaysDashboard from './components/ClutchPlaysDashboard';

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

### Step 4: Test Integration

1. Open your frontend application
2. Navigate to the clutch plays page
3. Verify the dashboard loads correctly
4. Check that data displays properly

## Dashboard Features

### Top Clutch Plays Table

Displays the top 5 clutch moments with:

- **Player Name**: Who made the play
- **Champion**: Champion used
- **Timestamp**: When it occurred (milliseconds)
- **Narrative**: AI-generated description
- **Impact Score**: ML-predicted score (0.0-1.0)

### Sorting and Filtering

- **Sort**: Descending by impact_score
- **Filter**: Top 5 records only
- **Real-time**: DIRECT_QUERY mode for live data

### Interactive Features

- **Ad-hoc Filtering**: Users can filter by player, champion, etc.
- **Export to CSV**: Download data for analysis
- **Responsive**: Works on desktop and mobile

## Security

### Authentication Flow

1. User authenticates with your application
2. Frontend requests embed URL from API Gateway
3. API Gateway validates authentication (API key/Cognito)
4. Lambda creates/retrieves QuickSight user
5. Lambda generates signed embed URL
6. Frontend embeds dashboard in iframe

### IAM Permissions

Lambda execution role needs:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "quicksight:GenerateEmbedUrlForRegisteredUser",
        "quicksight:DescribeUser",
        "quicksight:RegisterUser",
        "quicksight:DescribeDashboard"
      ],
      "Resource": "*"
    }
  ]
}
```

### CORS Configuration

Configure API Gateway CORS for your domain:

```python
default_cors_preflight_options=apigw.CorsOptions(
    allow_origins=["https://yourdomain.com"],
    allow_methods=["POST", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization"]
)
```

## Data Schema

### DynamoDB Table: clutch-moments

| Field | Type | Description |
|-------|------|-------------|
| match_id | String | Match identifier (partition key) |
| start_timestamp | Number | Timestamp in milliseconds (sort key) |
| player_id | String | Player identifier |
| player_name | String | Player display name |
| champion | String | Champion name |
| impact_score | Number | ML-predicted score (0.0-1.0) |
| narrative | String | AI-generated description |
| experiment_id | String | A/B test experiment ID (nullable) |
| variant_id | String | A/B test variant ID (nullable) |
| model_id | String | Bedrock model identifier |
| input_tokens | Number | Bedrock input tokens |
| output_tokens | Number | Bedrock output tokens |
| latency_ms | Number | Generation latency |
| cost_usd | Number | Generation cost |
| created_at | String | ISO 8601 timestamp |

### QuickSight Dataset

Uses DIRECT_QUERY mode for real-time data access from DynamoDB.

## Monitoring

### CloudWatch Metrics

- **Lambda Invocations**: Track embed URL generation
- **Lambda Errors**: Monitor failures
- **Lambda Duration**: Track performance

### CloudWatch Logs

- **Lambda Logs**: `/aws/lambda/clutch-play-generate-embed-url`
- **API Gateway Logs**: API request/response logs

### QuickSight Usage

Monitor QuickSight usage in the AWS Console:
- Dashboard views
- User sessions
- Query performance

## Troubleshooting

### Dashboard Not Loading

**Symptom**: Blank iframe or loading spinner

**Solutions**:
1. Check API Gateway endpoint is correct
2. Verify CORS configuration
3. Check browser console for errors
4. Verify QuickSight dashboard exists
5. Check Lambda function logs

### Authentication Errors

**Symptom**: 403 Forbidden or authentication errors

**Solutions**:
1. Verify user email format
2. Check QuickSight user permissions
3. Verify Lambda IAM permissions
4. Check QuickSight namespace configuration

### Data Not Displaying

**Symptom**: Dashboard loads but shows no data

**Solutions**:
1. Verify DynamoDB table has data
2. Check dataset configuration
3. Verify data source connection
4. Check QuickSight dataset permissions

### Embed URL Expired

**Symptom**: Dashboard stops working after some time

**Solutions**:
1. Component auto-refreshes URLs before expiration
2. Check SESSION_LIFETIME_MINUTES configuration
3. Verify auto-refresh logic in frontend

## Cost Optimization

### QuickSight Costs

- **Enterprise Edition**: Required for embedding
- **Reader Sessions**: $0.30 per session (up to 30 minutes)
- **SPICE Capacity**: Not used (DIRECT_QUERY mode)

### Optimization Tips

1. Use DIRECT_QUERY to avoid SPICE costs
2. Set appropriate session lifetime (default: 10 hours)
3. Implement caching for embed URLs
4. Monitor reader session usage

## Advanced Features

### Player-Specific Filtering

Filter dashboard data by player:

```tsx
<ClutchPlaysDashboard
  userEmail="player@example.com"
  userName="PlayerName"
  playerId="abc123"  // Filter by this player
  apiEndpoint="https://api.example.com/embed-url"
/>
```

### Custom Styling

Customize dashboard appearance:

```tsx
<ClutchPlaysDashboard
  height="600px"
  width="100%"
  // ... other props
/>
```

### Row-Level Security

Implement row-level security in QuickSight dataset to restrict data access per user.

## References

- [QuickSight Embedding Documentation](https://docs.aws.amazon.com/quicksight/latest/user/embedding-dashboards.html)
- [QuickSight API Reference](https://docs.aws.amazon.com/quicksight/latest/APIReference/)
- [CDK QuickSight Constructs](https://docs.aws.amazon.com/cdk/api/v2/docs/aws-cdk-lib.aws_quicksight-readme.html)

## Support

For issues or questions:
1. Check CloudWatch logs
2. Review this documentation
3. Check AWS QuickSight console
4. Contact AWS Support for QuickSight-specific issues
