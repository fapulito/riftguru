# Complete QuickSight Dashboard Setup Guide

## Current Status ✅

- ✅ AWS Infrastructure deployed
- ✅ DynamoDB table created (`clutch-moments`)
- ✅ Sample data added to DynamoDB
- ✅ QuickSight permissions configured
- ✅ Athena workgroup configured

## Next: Create the Dashboard

### Step 1: Create QuickSight Dataset

1. **Go to QuickSight Console**:
   ```
   https://us-east-1.quicksight.aws.amazon.com/
   ```

2. **Click "Datasets"** (left sidebar) → **"New dataset"**

3. **Choose "DynamoDB"** as the data source
   - Name: `clutch-moments-source`
   - Table: `clutch-moments`
   - Click **"Create data source"**

4. **Select import mode**:
   - Choose **"Directly query your data"** (SPICE is optional)
   - Click **"Visualize"**

### Step 2: Create Analysis with Table Visual

1. **You're now in the Analysis view**

2. **Add a Table Visual**:
   - Click **"+ Add"** → **"Add visual"**
   - Choose **"Table"** from visual types

3. **Configure the Table**:
   - Drag these fields to the table:
     - `player_name`
     - `champion`
     - `start_timestamp`
     - `narrative`
     - `impact_score`

4. **Sort by Impact Score**:
   - Click on `impact_score` column header
   - Choose **"Sort descending"**

5. **Filter to Top 5**:
   - Click **"Filter"** (left panel)
   - **"+ Add filter"**
   - Choose `impact_score`
   - Filter type: **"Top and bottom"**
   - Select **"Top 5"**
   - Click **"Apply"**

6. **Format the Table**:
   - Click the visual → **"Format visual"**
   - Adjust column widths
   - Enable word wrap for narrative column

### Step 3: Publish as Dashboard

1. **Click "Share"** (top right) → **"Publish dashboard"**

2. **Dashboard settings**:
   - Name: `Clutch Moments Dashboard`
   - Dashboard ID: `clutch-moments-dashboard` (important!)
   - Click **"Publish dashboard"**

3. **Set Permissions**:
   - Add users who should have access
   - Or keep it private for now

### Step 4: Test Embed URL Generation

Now test the API endpoint:

```bash
curl -X POST https://botabomlh0.execute-api.us-east-1.amazonaws.com/prod/embed-url \
  -H "Content-Type: application/json" \
  -d '{
    "user_email": "test@example.com",
    "user_name": "Test User"
  }'
```

You should get back an embed URL!

### Step 5: Use in React Frontend

```tsx
import ClutchPlaysDashboard from './components/ClutchPlaysDashboard';

function App() {
  return (
    <ClutchPlaysDashboard
      userEmail="player@example.com"
      userName="PlayerName"
      apiEndpoint="https://botabomlh0.execute-api.us-east-1.amazonaws.com/prod/embed-url"
      height="800px"
    />
  );
}
```

## Alternative: Simpler Approach Without Athena

If you're having issues with Athena/DynamoDB integration, use this simpler approach:

### Option: Manual Data Entry in QuickSight

1. **Create dataset from manual data**:
   - QuickSight → Datasets → New dataset
   - Choose **"Upload a file"**
   - Create a CSV with your data

2. **Sample CSV** (`clutch_moments.csv`):
   ```csv
   player_name,champion,timestamp,narrative,impact_score
   Faker,Yasuo,1234567890,Incredible pentakill secured the game!,0.95
   Showmaker,Zed,1234567900,Clutch assassination turned the fight!,0.92
   Chovy,Azir,1234567910,Perfect Shurima Shuffle!,0.89
   Caps,Sylas,1234567920,Stolen ultimate won the fight!,0.87
   Perkz,LeBlanc,1234567930,Outplay secured the pick!,0.85
   ```

3. **Upload and create visualization** as described above

## Troubleshooting

### Dashboard Not Showing Data

1. **Check DynamoDB has data**:
   ```bash
   aws dynamodb scan --table-name clutch-moments --max-items 5
   ```

2. **Verify QuickSight permissions**:
   - Manage QuickSight → Security & permissions
   - Ensure DynamoDB/Athena access is enabled

3. **Check Athena query results**:
   - Go to Athena console
   - Run: `SELECT * FROM clutch_moments_view LIMIT 5`
   - If this fails, the table setup needs fixing

### Embed URL Not Working

1. **Check Lambda logs**:
   ```bash
   aws logs tail /aws/lambda/clutch-play --since 10m
   ```

2. **Verify QuickSight user exists**:
   ```bash
   aws quicksight list-users --aws-account-id 643236078550 --namespace default
   ```

3. **Test API directly**:
   ```bash
   aws lambda invoke \
     --function-name clutch-play-generate-embed-url \
     --payload '{"user_email":"test@example.com","user_name":"Test"}' \
     response.json
   ```

## What You Have Now

✅ **Complete Infrastructure**:
- All AWS resources deployed
- DynamoDB with sample data
- API Gateway for embed URLs
- Lambda functions ready

✅ **Ready for Dashboard**:
- QuickSight configured
- Permissions set up
- Sample data available

✅ **Frontend Integration Ready**:
- React component created
- API endpoint available
- Documentation complete

## Next Actions

1. ✅ Create QuickSight dataset (follow Step 1 above)
2. ✅ Create analysis with table visual (Step 2)
3. ✅ Publish as dashboard (Step 3)
4. ✅ Test embed URL (Step 4)
5. ✅ Integrate in frontend (Step 5)

You're almost there! Just need to create the visual in QuickSight console. 🚀
