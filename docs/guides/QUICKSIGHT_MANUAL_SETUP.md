# QuickSight Manual Setup Guide

## Issue

QuickSight API doesn't support DynamoDB as a direct data source. We need to set up the dashboard manually through the AWS Console.

## Alternative Approaches

### Option 1: Manual Setup (Recommended for Quick Start)

1. **Enable QuickSight** (if not already enabled)
   - Go to AWS QuickSight console
   - Sign up for QuickSight Enterprise Edition
   - Grant access to DynamoDB

2. **Create Athena Data Source**
   - QuickSight → Datasets → New dataset
   - Choose "Athena"
   - Name: "clutch-moments-athena"
   
3. **Create Athena Table for DynamoDB**
   ```sql
   CREATE EXTERNAL TABLE clutch_moments_view (
       match_id string,
       start_timestamp bigint,
       player_id string,
       player_name string,
       champion string,
       impact_score double,
       narrative string,
       created_at string
   )
   STORED BY 'org.apache.hadoop.hive.dynamodb.DynamoDBStorageHandler'
   TBLPROPERTIES (
       "dynamodb.table.name" = "clutch-moments",
       "dynamodb.column.mapping" = "match_id:match_id,start_timestamp:start_timestamp,player_id:player_id,player_name:player_name,champion:champion,impact_score:impact_score,narrative:narrative,created_at:created_at"
   );
   ```

4. **Create QuickSight Dataset**
   - Use the Athena table as source
   - Select DIRECT_QUERY mode
   - Choose all columns

5. **Create Analysis**
   - New Analysis → Use the dataset
   - Add Table visual
   - Fields: player_name, champion, start_timestamp, narrative, impact_score
   - Sort by impact_score descending
   - Filter: Top 5

6. **Publish Dashboard**
   - Publish analysis as dashboard
   - Name: "Clutch Moments Dashboard"
   - Dashboard ID: `clutch-moments-dashboard`

### Option 2: Use S3 + Athena (Automated)

Export DynamoDB data to S3 periodically and query with Athena.

**Lambda Function to Export Data:**

```python
import boto3
import json
from datetime import datetime

dynamodb = boto3.resource('dynamodb')
s3 = boto3.client('s3')

def export_to_s3(event, context):
    table = dynamodb.Table('clutch-moments')
    
    # Scan table
    response = table.scan()
    items = response['Items']
    
    # Continue scanning if there are more items
    while 'LastEvaluatedKey' in response:
        response = table.scan(ExclusiveStartKey=response['LastEvaluatedKey'])
        items.extend(response['Items'])
    
    # Convert to JSON Lines format
    json_lines = '\n'.join([json.dumps(item, default=str) for item in items])
    
    # Upload to S3
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    key = f'clutch-moments/data_{timestamp}.json'
    
    s3.put_object(
        Bucket='riftguru-matches-643236078550',
        Key=key,
        Body=json_lines,
        ContentType='application/json'
    )
    
    return {
        'statusCode': 200,
        'body': json.dumps(f'Exported {len(items)} items to s3://{bucket}/{key}')
    }
```

**Athena Table for S3:**

```sql
CREATE EXTERNAL TABLE clutch_moments_s3 (
    match_id string,
    start_timestamp bigint,
    player_id string,
    player_name string,
    champion string,
    impact_score double,
    narrative string,
    created_at string
)
ROW FORMAT SERDE 'org.openx.data.jsonserde.JsonSerdeWithSingleQuotes'
LOCATION 's3://riftguru-matches-643236078550/clutch-moments/';
```

### Option 3: Use DynamoDB Streams + S3

Set up DynamoDB Streams to automatically export data to S3 in real-time.

## Current Status

✅ **Infrastructure Deployed**:
- All Lambda functions created
- DynamoDB tables ready
- API Gateway configured
- Step Functions state machine deployed

⚠️ **QuickSight Setup Required**:
- Manual setup through AWS Console (Option 1)
- OR implement S3 export approach (Option 2)
- OR use DynamoDB Streams (Option 3)

## API Endpoint

Your API Gateway endpoint is ready for generating embed URLs:

```
https://botabomlh0.execute-api.us-east-1.amazonaws.com/prod/embed-url
```

Once you create the QuickSight dashboard manually, you can use the `generate_embed_url` Lambda function to create embed URLs for your frontend.

## Testing the API

```bash
curl -X POST https://botabomlh0.execute-api.us-east-1.amazonaws.com/prod/embed-url \
  -H "Content-Type: application/json" \
  -d '{
    "user_email": "test@example.com",
    "user_name": "Test User"
  }'
```

## Next Steps

1. **Add Sample Data to DynamoDB**:
   ```bash
   aws dynamodb put-item \
     --table-name clutch-moments \
     --item '{
       "match_id": {"S": "match_001"},
       "start_timestamp": {"N": "1234567890"},
       "player_id": {"S": "player_001"},
       "player_name": {"S": "ProPlayer"},
       "champion": {"S": "Yasuo"},
       "impact_score": {"N": "0.95"},
       "narrative": {"S": "Amazing pentakill secured the game!"},
       "created_at": {"S": "2025-01-10T02:00:00Z"}
     }'
   ```

2. **Set Up QuickSight** (Choose one option above)

3. **Test Embed URL Generation**

4. **Integrate Frontend Component**

## Simplified Approach for Demo

For a quick demo, you can:

1. Add a few sample records to DynamoDB
2. Create a simple QuickSight dashboard manually
3. Use the API to generate embed URLs
4. Test the React component with the embed URL

This avoids the complexity of Athena setup and gets you a working dashboard quickly.

## Support

- QuickSight Console: https://us-east-1.quicksight.aws.amazon.com/
- Athena Console: https://console.aws.amazon.com/athena/
- DynamoDB Console: https://console.aws.amazon.com/dynamodb/

## Cost Note

QuickSight Enterprise Edition costs:
- $18/month per author
- $0.30 per 30-minute reader session

For development/testing, you can use the 30-day free trial.
