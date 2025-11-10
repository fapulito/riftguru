# Running the Clutch Play Detection Pipeline

## Quick Start

Your infrastructure is deployed and your model is uploaded. Here's how to run the pipeline:

### Step 1: Find Your State Machine ARN

```bash
aws stepfunctions list-state-machines --query "stateMachines[?name=='clutch-play-pipeline'].stateMachineArn" --output text
```

### Step 2: Start an Execution

```bash
aws stepfunctions start-execution \
  --state-machine-arn arn:aws:states:us-east-1:643236078550:stateMachine:clutch-play-pipeline \
  --input '{
    "player_id": "test-player-123",
    "summoner_name": "YourSummonerName",
    "platform": "na1"
  }'
```

**Replace**:
- `YourSummonerName` with an actual League of Legends summoner name
- `platform` with the region: `na1`, `euw1`, `kr`, etc.

### Step 3: Monitor Execution

```bash
# Get the execution ARN from the previous command output
# Then check status:
aws stepfunctions describe-execution \
  --execution-arn "arn:aws:states:us-east-1:643236078550:execution:clutch-play-pipeline:YOUR-EXECUTION-ID"
```

### Step 4: View Results

#### Option A: Query DynamoDB Directly

```bash
# Get clutch moments for a match
aws dynamodb query \
  --table-name clutch-moments \
  --key-condition-expression "match_id = :match_id" \
  --expression-attribute-values '{":match_id":{"S":"NA1_4567890123"}}'
```

#### Option B: View in QuickSight Dashboard

Your QuickSight dashboard automatically displays the top clutch plays from DynamoDB.

1. Open QuickSight console
2. Navigate to your "Top Clutch Plays" dashboard
3. See the clutch moments detected by your model

## What the Pipeline Does

```
1. FetchMatches
   ↓ Gets match IDs from Riot API
   
2. ProcessMatches
   ↓ Downloads match data from Riot API
   
3. ExtractWindows
   ↓ Creates 30-second sliding windows with features
   
4. PredictClutch ⭐ YOUR MODEL RUNS HERE
   ↓ Scores windows using your trained LightGBM model
   ↓ Filters windows with impact_score ≥ 0.75
   
5. EnrichNarratives
   ↓ Generates AI descriptions using Bedrock
   
6. GenerateRecap
   ↓ Creates personalized year-end recap
   
7. UpdateDashboard
   ↓ Stores results in DynamoDB
   
QuickSight Dashboard
   ↓ Reads from DynamoDB (DIRECT_QUERY)
   ↓ Displays top clutch plays
```

## Model Integration

Your trained model (`clutch_lgbm.pkl`) is stored at:
```
s3://riftguru-models-643236078550/models/clutch_lgbm.pkl
```

The **PredictClutch Lambda** function:
1. Downloads the model from S3 (cold start)
2. Caches it in memory (warm starts)
3. Scores each 30-second window
4. Filters windows with `impact_score ≥ 0.75`
5. Returns clutch moments

## QuickSight Data Flow

```
Your Model (S3)
    ↓
PredictClutch Lambda
    ↓
DynamoDB (clutch-moments table)
    ↓
QuickSight Dataset (DIRECT_QUERY)
    ↓
QuickSight Dashboard
    ↓
Frontend (embedded iframe)
```

**Key Point**: QuickSight shows the clutch moments that YOUR model identified!

## Monitoring

### View Lambda Logs

```bash
# PredictClutch Lambda (where your model runs)
aws logs tail /aws/lambda/clutch-play --follow --filter-pattern "predict_clutch"

# All pipeline logs
aws logs tail /aws/states/clutch-play-pipeline --follow
```

### Check CloudWatch Metrics

```bash
# Model prediction latency
aws cloudwatch get-metric-statistics \
  --namespace RiftGuru/ClutchPlay \
  --metric-name ClutchPredictionLatency \
  --start-time 2025-11-10T00:00:00Z \
  --end-time 2025-11-10T23:59:59Z \
  --period 3600 \
  --statistics Average
```

## Testing with Sample Data

If you want to test without Riot API:

### 1. Add Sample Data to DynamoDB

```bash
python scripts/add_sample_data.ps1
```

### 2. View in QuickSight

Open your QuickSight dashboard to see the sample clutch moments.

## Troubleshooting

### Pipeline Fails at FetchMatches

**Issue**: Can't fetch matches from Riot API

**Solution**:
```bash
# Verify Riot API key is set
echo $env:RIOT_API_KEY

# Test API connection
python scripts/test_riot_api.py "YourSummonerName" na1
```

### Pipeline Fails at PredictClutch

**Issue**: Model not found or can't load

**Solution**:
```bash
# Verify model exists in S3
aws s3 ls s3://riftguru-models-643236078550/models/clutch_lgbm.pkl

# Check Lambda logs
aws logs tail /aws/lambda/clutch-play --follow --filter-pattern "MODEL"
```

### No Data in QuickSight

**Issue**: Dashboard is empty

**Solution**:
```bash
# Check if DynamoDB has data
aws dynamodb scan --table-name clutch-moments --limit 5

# If empty, run the pipeline first
aws stepfunctions start-execution \
  --state-machine-arn <your-arn> \
  --input '{"summoner_name":"TestPlayer","platform":"na1"}'
```

## Cost Estimate

Running the pipeline for one player (20 matches):

- **Lambda**: ~$0.01
- **Step Functions**: ~$0.001
- **Bedrock**: ~$0.05 (for narratives)
- **DynamoDB**: ~$0.001
- **Total**: ~$0.06 per player

## Next Steps

1. **Run the pipeline** for a real player
2. **View results** in QuickSight dashboard
3. **Monitor metrics** in CloudWatch
4. **Iterate**: Retrain model with new data if needed

## Full Documentation

- [END_TO_END_GUIDE.md](END_TO_END_GUIDE.md) - Complete pipeline setup
- [STATE_MACHINE_README.md](STATE_MACHINE_README.md) - State machine details
- [QUICKSIGHT_DASHBOARD.md](QUICKSIGHT_DASHBOARD.md) - Dashboard integration
- [DEPLOYMENT_GUIDE.md](DEPLOYMENT_GUIDE.md) - Infrastructure deployment

---

**You're ready to go!** Your model is deployed and the pipeline is ready to detect clutch plays. 🎮🚀
