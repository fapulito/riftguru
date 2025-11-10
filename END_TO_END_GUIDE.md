# End-to-End Implementation Guide
## From Riot API to Production ML Pipeline

This guide walks you through the complete process of building and deploying the RiftGuru clutch play detection system, from data collection to production deployment.

---

## Overview

The complete pipeline consists of 5 major phases:

1. **Data Collection** - Fetch match data from Riot API
2. **Data Labeling** - Create training dataset with labeled clutch moments
3. **ML Training** - Train and evaluate the LightGBM model
4. **Infrastructure Deployment** - Deploy AWS resources with CDK
5. **Production Pipeline** - Run the end-to-end detection pipeline

---

## Phase 1: Data Collection (Riot API Integration)

### Prerequisites
- Riot Games API key from [developer.riotgames.com](https://developer.riotgames.com/)
- Python 3.12+ environment

### Step 1.1: Set Up Riot API Key

```bash
# Set environment variable (Linux/Mac)
export RIOT_API_KEY="RGAPI-your-api-key-here"

# Or on Windows PowerShell
$env:RIOT_API_KEY="RGAPI-your-api-key-here"
```

### Step 1.2: Test Riot API Connection

```bash
# Test with your summoner name
python scripts/test_riot_api.py "YourSummonerName" na1
```

Expected output:
```
✓ Summoner found: YourSummonerName
✓ Found 20 recent matches
✓ Successfully fetched match details
✓ Match has timeline data
```

### Step 1.3: Collect Match Data

Create a script to fetch and store match data:

```python
# scripts/collect_match_data.py
import boto3
import json
from riot_api_client import RiotAPIClient

def collect_matches_for_players(summoner_names, platform="na1", count=100):
    """Collect match data for multiple players."""
    riot_client = RiotAPIClient()
    s3_client = boto3.client('s3')
    bucket = "riftguru-matches-prod"  # Your S3 bucket
    
    all_match_ids = set()
    
    for summoner_name in summoner_names:
        print(f"Fetching matches for {summoner_name}...")
        
        # Get summoner info
        summoner = riot_client.get_summoner_by_name(summoner_name, platform)
        puuid = summoner['puuid']
        
        # Get match IDs
        match_ids = riot_client.get_match_ids_by_puuid(
            puuid=puuid,
            platform=platform,
            count=count,
            queue=420  # Ranked Solo/Duo
        )
        
        all_match_ids.update(match_ids)
        print(f"  Found {len(match_ids)} matches")
    
    print(f"\nTotal unique matches: {len(all_match_ids)}")
    
    # Download and store each match
    for i, match_id in enumerate(all_match_ids, 1):
        print(f"[{i}/{len(all_match_ids)}] Downloading {match_id}...")
        
        try:
            # Get match details with timeline
            match_data = riot_client.get_match_by_id(match_id, platform)
            
            if not match_data:
                print(f"  ⚠ Match not found")
                continue
            
            # Store to S3
            key = f"raw/{match_id}.json"
            s3_client.put_object(
                Bucket=bucket,
                Key=key,
                Body=json.dumps(match_data, indent=2),
                ContentType='application/json'
            )
            
            print(f"  ✓ Stored to s3://{bucket}/{key}")
            
        except Exception as e:
            print(f"  ✗ Error: {e}")
            continue

# Usage
if __name__ == "__main__":
    # Add high-level player summoner names
    players = [
        "Doublelift",
        "Bjergsen",
        "Sneaky",
        # Add more players...
    ]
    
    collect_matches_for_players(players, platform="na1", count=100)
```

Run the collection script:
```bash
python scripts/collect_match_data.py
```

**Expected Result:** 
- Match data stored in `s3://riftguru-matches-prod/raw/`
- Each file: `NA1_4567890123.json` with full match + timeline data

---

## Phase 2: Data Labeling

### Step 2.1: Extract Windows from Matches

Use the extract_windows Lambda locally to process matches:

```python
# scripts/extract_all_windows.py
import boto3
import json
import sys
sys.path.insert(0, 'lambda/extract_windows')
from handler import process_single_match

def extract_windows_from_all_matches():
    """Extract windows from all matches in S3."""
    s3_client = boto3.client('s3')
    bucket = "riftguru-matches-prod"
    
    # List all match files
    response = s3_client.list_objects_v2(Bucket=bucket, Prefix="raw/")
    match_files = [obj['Key'] for obj in response.get('Contents', [])]
    
    print(f"Found {len(match_files)} match files")
    
    all_windows = []
    
    for i, key in enumerate(match_files, 1):
        match_id = key.split('/')[-1].replace('.json', '')
        print(f"[{i}/{len(match_files)}] Processing {match_id}...")
        
        # Process match
        result = process_single_match({
            'match_id': match_id,
            's3_path': f's3://{bucket}/{key}'
        })
        
        windows = result.get('windows', [])
        
        # Add match_id to each window
        for window in windows:
            window['match_id'] = match_id
            all_windows.append(window)
        
        print(f"  Extracted {len(windows)} windows")
    
    print(f"\nTotal windows extracted: {len(all_windows)}")
    
    # Save to file for labeling
    with open('data/unlabeled_windows.json', 'w') as f:
        json.dump(all_windows, f, indent=2)
    
    print("Saved to data/unlabeled_windows.json")

if __name__ == "__main__":
    extract_windows_from_all_matches()
```

Run extraction:
```bash
python scripts/extract_all_windows.py
```

### Step 2.2: Label Windows (Manual Process)

Create a labeling interface or manually review windows:

```python
# scripts/label_windows.py
import json

def label_windows_interactive():
    """Interactive labeling tool."""
    with open('data/unlabeled_windows.json', 'r') as f:
        windows = json.load(f)
    
    labeled_windows = []
    
    for i, window in enumerate(windows, 1):
        print(f"\n[{i}/{len(windows)}] Window from match {window['match_id']}")
        print(f"Timestamp: {window['start_timestamp']}ms")
        print(f"Features: {json.dumps(window['features'], indent=2)}")
        
        # Get label from user
        while True:
            label = input("Is this clutch? (y/n/s=skip): ").lower()
            if label in ['y', 'n', 's']:
                break
        
        if label == 's':
            continue
        
        window['label'] = 1 if label == 'y' else 0
        labeled_windows.append(window)
        
        # Save progress every 100 windows
        if len(labeled_windows) % 100 == 0:
            with open('data/labeled_windows.json', 'w') as f:
                json.dump(labeled_windows, f, indent=2)
            print(f"Progress saved: {len(labeled_windows)} windows labeled")
    
    # Final save
    with open('data/labeled_windows.json', 'w') as f:
        json.dump(labeled_windows, f, indent=2)
    
    print(f"\nLabeling complete: {len(labeled_windows)} windows labeled")

if __name__ == "__main__":
    label_windows_interactive()
```

**Goal:** Label at least 5000 windows (requirement 2.1)

### Step 2.3: Upload Labeled Data to S3

```bash
# Upload labeled windows to S3 for training
aws s3 cp data/labeled_windows.json \
  s3://riftguru-training-data-prod/training-windows/labeled_windows.json
```

---

## Phase 3: ML Training

### Step 3.1: Prepare Training Data

```bash
python scripts/prepare_training_data.py \
  --bucket riftguru-training-data-prod \
  --prefix training-windows/ \
  --output data/match_windows.csv
```

**Output:** `data/match_windows.csv` with features and labels

### Step 3.2: Train Model

```bash
python scripts/train_model.py \
  --input data/match_windows.csv \
  --output models/clutch_lgbm.txt \
  --learning-rate 0.05 \
  --num-leaves 31
```

**Output:** 
- `models/clutch_lgbm.txt` - Trained model
- `models/clutch_lgbm.json` - Training metadata

**Requirement Check:** Validation AUC must be ≥ 0.80

### Step 3.3: Evaluate Model

```bash
python scripts/evaluate_model.py \
  --model models/clutch_lgbm.txt \
  --validation-data data/match_windows.csv \
  --output-dir evaluation \
  --enable-cloudwatch
```

**Output:**
- `evaluation/evaluation_metrics.json`
- `evaluation/precision_recall_curve.png`
- `evaluation/feature_importance.png`

### Step 3.4: Upload Model to S3

```bash
python scripts/upload_model_to_s3.py \
  --model models/clutch_lgbm.txt \
  --bucket riftguru-models-prod \
  --version v1.0.0 \
  --metadata models/clutch_lgbm.json
```

**Output:** Model uploaded to `s3://riftguru-models-prod/models/clutch_lgbm_v1.0.0.pkl`

---

## Phase 4: Infrastructure Deployment

### Step 4.1: Install CDK Dependencies

```bash
# Install Python dependencies
pip install -r requirements.txt

# Install CDK CLI
npm install -g aws-cdk
```

### Step 4.2: Configure AWS Credentials

```bash
# Configure AWS CLI
aws configure

# Verify credentials
aws sts get-caller-identity
```

### Step 4.3: Bootstrap CDK (First Time Only)

```bash
cdk bootstrap aws://YOUR_ACCOUNT_ID/us-east-1
```

### Step 4.4: Deploy Stack

```bash
# Synthesize CloudFormation template
cdk synth

# Deploy to AWS
cdk deploy --require-approval never
```

**Resources Created:**
- 3 S3 buckets (matches, models, evaluation)
- 3 DynamoDB tables (clutch-moments, experiments, metrics)
- 10 Lambda functions
- 1 Step Functions state machine
- 1 API Gateway
- CloudWatch log groups and alarms

**Deployment Time:** ~5-10 minutes

### Step 4.5: Verify Deployment

```bash
# Get stack outputs
aws cloudformation describe-stacks \
  --stack-name RiftGuruClutchPlayStack \
  --query 'Stacks[0].Outputs'

# Test Lambda function
aws lambda invoke \
  --function-name clutch-play-extract-windows \
  --payload '{"match_id":"NA1_test","s3_path":"s3://..."}' \
  response.json
```

---

## Phase 5: Production Pipeline

### Step 5.1: Trigger Pipeline via Step Functions

```bash
# Start execution
aws stepfunctions start-execution \
  --state-machine-arn arn:aws:states:us-east-1:ACCOUNT:stateMachine:ClutchPlayPipeline \
  --input '{
    "player_id": "abc123",
    "summoner_name": "YourSummonerName",
    "platform": "na1",
    "start_date": "2025-01-01",
    "end_date": "2025-01-15"
  }'
```

### Step 5.2: Monitor Execution

```bash
# Get execution status
aws stepfunctions describe-execution \
  --execution-arn arn:aws:states:us-east-1:ACCOUNT:execution:ClutchPlayPipeline:exec-id

# View CloudWatch logs
aws logs tail /aws/lambda/clutch-play-extract-windows --follow
```

### Step 5.3: Query Results from DynamoDB

```python
# scripts/query_clutch_moments.py
import boto3
from boto3.dynamodb.conditions import Key

dynamodb = boto3.resource('dynamodb')
table = dynamodb.Table('clutch-moments-prod')

# Query by player
response = table.query(
    IndexName='player-index',
    KeyConditionExpression=Key('player_id').eq('abc123')
)

for item in response['Items']:
    print(f"Match: {item['match_id']}")
    print(f"Timestamp: {item['start_timestamp']}")
    print(f"Impact Score: {item['impact_score']}")
    print(f"Narrative: {item['narrative']}")
    print("---")
```

---

## Complete Workflow Summary

```
┌─────────────────────────────────────────────────────────────┐
│                    PHASE 1: DATA COLLECTION                  │
├─────────────────────────────────────────────────────────────┤
│ 1. Get Riot API key                                         │
│ 2. Test connection: test_riot_api.py                        │
│ 3. Collect matches: collect_match_data.py                   │
│    → Output: s3://riftguru-matches-prod/raw/*.json          │
└─────────────────────────────────────────────────────────────┘
                            ↓
┌─────────────────────────────────────────────────────────────┐
│                    PHASE 2: DATA LABELING                    │
├─────────────────────────────────────────────────────────────┤
│ 1. Extract windows: extract_all_windows.py                  │
│ 2. Label windows: label_windows.py (manual)                 │
│    → Goal: 5000+ labeled windows                            │
│ 3. Upload: aws s3 cp labeled_windows.json s3://...          │
└─────────────────────────────────────────────────────────────┘
                            ↓
┌─────────────────────────────────────────────────────────────┐
│                     PHASE 3: ML TRAINING                     │
├─────────────────────────────────────────────────────────────┤
│ 1. Prepare data: prepare_training_data.py                   │
│ 2. Train model: train_model.py                              │
│    → Requirement: AUC ≥ 0.80                                │
│ 3. Evaluate: evaluate_model.py                              │
│ 4. Upload: upload_model_to_s3.py                            │
│    → Output: s3://riftguru-models-prod/models/*.pkl         │
└─────────────────────────────────────────────────────────────┘
                            ↓
┌─────────────────────────────────────────────────────────────┐
│                PHASE 4: INFRASTRUCTURE DEPLOY                │
├─────────────────────────────────────────────────────────────┤
│ 1. Install: pip install -r requirements.txt                 │
│ 2. Bootstrap: cdk bootstrap                                 │
│ 3. Deploy: cdk deploy                                       │
│    → Creates: Lambdas, S3, DynamoDB, Step Functions         │
└─────────────────────────────────────────────────────────────┘
                            ↓
┌─────────────────────────────────────────────────────────────┐
│                 PHASE 5: PRODUCTION PIPELINE                 │
├─────────────────────────────────────────────────────────────┤
│ 1. Trigger: aws stepfunctions start-execution               │
│ 2. Monitor: CloudWatch logs and metrics                     │
│ 3. Query: DynamoDB table for results                        │
│    → Output: Clutch moments with narratives                 │
└─────────────────────────────────────────────────────────────┘
```

---

## Quick Start (Minimal Viable Pipeline)

If you want to test the pipeline quickly without full data collection:

### 1. Use Sample Data

```bash
# Add sample labeled data
python scripts/add_sample_data.ps1
```

### 2. Train with Sample Data

```bash
# Train on sample data (will have lower AUC)
python scripts/train_model.py \
  --input data/sample_windows.csv \
  --output models/clutch_lgbm.txt
```

### 3. Deploy Infrastructure

```bash
cdk deploy
```

### 4. Test Single Match

```bash
# Test with a single match
aws lambda invoke \
  --function-name clutch-play-extract-windows \
  --payload file://test_event.json \
  response.json
```

---

## Troubleshooting

### Issue: "Riot API rate limit exceeded"

**Solution:** 
- Development key: 20 requests/second, 100 requests/2 minutes
- Add delays between requests
- Apply for production key for higher limits

### Issue: "Not enough training data (< 5000 samples)"

**Solution:**
- Collect more matches from high-level players
- Use multiple regions (NA, EUW, KR)
- Consider semi-automated labeling with heuristics

### Issue: "Model AUC < 0.80"

**Solution:**
- Increase training data size
- Review label quality
- Tune hyperparameters
- Add more features

### Issue: "CDK deployment fails"

**Solution:**
- Check IAM permissions (need AdministratorAccess or equivalent)
- Verify AWS credentials: `aws sts get-caller-identity`
- Check CloudWatch logs for specific errors

---

## Cost Estimates

### Data Collection Phase
- **Riot API**: Free (development key)
- **S3 Storage**: ~$0.023/GB/month
- **Estimated**: $5-10/month for 1000 matches

### Training Phase
- **Local compute**: Free (run on your machine)
- **S3 Storage**: ~$0.023/GB/month
- **Estimated**: $1-2/month

### Production Phase
- **Lambda**: $0.20 per 1M requests
- **DynamoDB**: $1.25 per 1M read/write units
- **S3**: $0.023/GB/month
- **Step Functions**: $0.025 per 1000 transitions
- **Bedrock**: ~$0.003 per 1000 input tokens
- **Estimated**: $20-50/month for moderate usage

---

## Next Steps

1. **Collect Real Data**: Use Riot API to fetch 1000+ matches
2. **Label Data**: Create training dataset with 5000+ labeled windows
3. **Train Model**: Achieve AUC ≥ 0.80
4. **Deploy**: Use CDK to deploy infrastructure
5. **Test**: Run end-to-end pipeline
6. **Monitor**: Set up CloudWatch alarms
7. **Iterate**: Retrain model with new data

---

## Additional Resources

- [Riot API Documentation](https://developer.riotgames.com/apis)
- [AWS CDK Documentation](https://docs.aws.amazon.com/cdk/)
- [LightGBM Documentation](https://lightgbm.readthedocs.io/)
- [Project Requirements](.kiro/specs/clutch-play-integration/requirements.md)
- [Design Document](.kiro/specs/clutch-play-integration/design.md)
- [ML Training Guide](scripts/README_ML_TRAINING.md)
- [Deployment Guide](DEPLOYMENT_GUIDE.md)

---

## Support

For questions or issues:
1. Check CloudWatch logs
2. Review error messages in Step Functions
3. Verify IAM permissions
4. Check Riot API rate limits
5. Review this guide

Good luck building your clutch play detection system! 🎮🚀
