# QuickSight Quick Setup for Hackathon Demo

## Current Status
✅ 10 clutch moments loaded in DynamoDB table: `clutch-moments`

## Option 1: Quick Manual Setup (Recommended for Demo)

### Step 1: Sign up for QuickSight (if not already)
1. Go to AWS Console → QuickSight
2. Sign up for QuickSight (Standard Edition is fine)
3. Choose your region: `us-east-1`

### Step 2: Grant QuickSight Access to DynamoDB
1. In QuickSight, go to **Manage QuickSight** (top right)
2. Click **Security & permissions**
3. Click **Manage** under QuickSight access to AWS services
4. Check **Amazon DynamoDB**
5. Click **Select tables**
6. Select `clutch-moments` table
7. Click **Finish**

### Step 3: Create Data Source
1. In QuickSight, click **Datasets** (left sidebar)
2. Click **New dataset**
3. Choose **DynamoDB**
4. Data source name: `clutch-moments-source`
5. Select table: `clutch-moments`
6. Click **Create data source**

### Step 4: Prepare Dataset
1. Choose **Directly query your data**
2. Click **Visualize**

### Step 5: Create Visualizations

**Visual 1: Top Clutch Plays (Table)**
- Visual type: Table
- Columns to add:
  - `player_name`
  - `match_id`
  - `start_timestamp` (format as time)
  - `impact_score`
  - `narrative`
- Sort by: `impact_score` (descending)
- Limit: Top 10

**Visual 2: Impact Score Distribution (Bar Chart)**
- Visual type: Vertical bar chart
- X-axis: `match_id`
- Value: `impact_score`
- Sort by: `impact_score` (descending)

**Visual 3: Clutch Moments Over Time (Line Chart)**
- Visual type: Line chart
- X-axis: `start_timestamp`
- Value: Count of records
- Aggregation: Count

### Step 6: Publish Dashboard
1. Click **Share** (top right)
2. Click **Publish dashboard**
3. Dashboard name: `Clutch Moments Dashboard`
4. Click **Publish**

### Step 7: Get Dashboard URL
Your dashboard URL will be:
```
https://us-east-1.quicksight.aws.amazon.com/sn/dashboards/clutch-moments-dashboard
```

---

## Option 2: Automated Setup (If Time Permits)

Run the setup script:
```bash
python scripts/setup_quicksight.py
```

**Note:** This requires:
- QuickSight already set up in your account
- Proper IAM permissions for Lambda to create QuickSight resources
- May take 5-10 minutes

---

## Option 3: Use CloudWatch Dashboard (Fastest Alternative)

If QuickSight is taking too long, use CloudWatch Logs Insights:

```bash
# Query DynamoDB data
aws dynamodb scan \
  --table-name clutch-moments \
  --max-items 10 \
  --query 'Items[*].[match_id.S, impact_score.N, narrative.S]' \
  --output table
```

Or create a simple web page to display the data (see `frontend/ClutchPlaysDashboard.tsx`)

---

## Current Data in DynamoDB

You have 10 clutch moments ready to visualize:
- Match IDs from real Riot API data
- Impact scores ranging from 0.85 to 0.94
- AI-generated narratives for each moment
- Timestamps showing when clutch plays occurred

## For Hackathon Demo

**Minimum Viable Demo:**
1. Show DynamoDB table with clutch moments ✅
2. Show the data via AWS Console or CLI ✅
3. Explain how QuickSight would visualize it
4. Show the React component that would embed it

**If you have time:**
- Set up QuickSight manually (15-20 minutes)
- Or use the automated script

## Next Steps After QuickSight

1. **Frontend Integration**: Update `frontend/ClutchPlaysDashboard.tsx` with your dashboard URL
2. **Demo Video**: Record showing:
   - Data collection (you have video!)
   - Model training results
   - DynamoDB data
   - Dashboard (QuickSight or alternative)
3. **Submit**: Package everything for hackathon submission
