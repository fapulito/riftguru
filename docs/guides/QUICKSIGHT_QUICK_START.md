# QuickSight Dashboard Quick Start Guide

Get your QuickSight dashboard up and running in 5 minutes.

## Prerequisites

- AWS account with QuickSight Enterprise Edition enabled
- CDK stack deployed
- DynamoDB table with clutch moments data

## Step 1: Deploy Infrastructure (2 minutes)

```bash
# Deploy the CDK stack
cdk deploy ClutchPlayStack

# Note the API endpoint from the output
# Example: https://abc123.execute-api.us-east-1.amazonaws.com/prod/
```

## Step 2: Set Up QuickSight (2 minutes)

```bash
# Run the automated setup script
python scripts/setup_quicksight.py

# This will:
# - Create QuickSight data source
# - Create QuickSight dataset
# - Create QuickSight dashboard
# - Output the dashboard URL and API endpoint
```

## Step 3: Integrate Frontend (1 minute)

Add the component to your React app:

```tsx
import ClutchPlaysDashboard from './components/ClutchPlaysDashboard';

function App() {
  return (
    <ClutchPlaysDashboard
      userEmail="player@example.com"
      userName="PlayerName"
      apiEndpoint="https://YOUR-API-ENDPOINT/embed-url"
    />
  );
}
```

## Step 4: Test

1. Open your frontend application
2. Navigate to the clutch plays page
3. Verify the dashboard loads
4. Check that data displays correctly

## Troubleshooting

### Dashboard Not Loading?

```bash
# Check Lambda logs
aws logs tail /aws/lambda/clutch-play-generate-embed-url --follow

# Verify QuickSight dashboard exists
aws quicksight describe-dashboard \
  --aws-account-id YOUR-ACCOUNT-ID \
  --dashboard-id clutch-moments-dashboard
```

### No Data Showing?

```bash
# Check DynamoDB table has data
aws dynamodb scan \
  --table-name clutch-moments \
  --limit 5

# Verify QuickSight dataset
aws quicksight describe-data-set \
  --aws-account-id YOUR-ACCOUNT-ID \
  --data-set-id clutch-moments-dataset
```

### CORS Errors?

Update the API Gateway CORS configuration in `clutch_play_stack.py`:

```python
default_cors_preflight_options=apigw.CorsOptions(
    allow_origins=["https://yourdomain.com"],  # Your domain
    allow_methods=["POST", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization"]
)
```

## Next Steps

- Configure authentication for the API endpoint
- Customize dashboard styling
- Add more visualizations
- Set up monitoring and alerts

## Support

For detailed documentation, see:
- `QUICKSIGHT_DASHBOARD.md` - Complete integration guide
- `frontend/README.md` - Frontend component documentation
- `TASK_8_IMPLEMENTATION_SUMMARY.md` - Implementation details
