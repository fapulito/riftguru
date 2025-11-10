# 🚀 START HERE - Complete Setup Guide

## Get from Zero to Production in 3 Hours

This guide will take you from nothing to a fully deployed clutch play detection system.

---

## Prerequisites (5 minutes)

### 1. Get Riot API Key
1. Go to [developer.riotgames.com](https://developer.riotgames.com/)
2. Sign in with your Riot account
3. Copy your development API key
4. Set environment variable:

```bash
# Linux/Mac
export RIOT_API_KEY="RGAPI-your-key-here"

# Windows PowerShell
$env:RIOT_API_KEY="RGAPI-your-key-here"
```

### 2. Install Dependencies

```bash
# Create virtual environment
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate

# Install Python packages
pip install -r requirements-dev.txt

# Install AWS CDK
npm install -g aws-cdk
```

### 3. Configure AWS

```bash
# Configure AWS credentials
aws configure

# Verify
aws sts get-caller-identity
```

---

## Option 1: One-Command Bootstrap (Recommended)

Run everything with a single command:

```bash
python scripts/bootstrap_training_data.py \
  --players "Doublelift" "Bjergsen" "Sneaky" "Rekkles" "Faker" \
  --platform na1 \
  --matches-per-player 50
```

This will:
1. ✅ Collect 250 matches from Riot API (~30 min)
2. ✅ Extract windows from timelines (~5 min)
3. ✅ Auto-label with heuristics (~2 min)
4. ✅ Upload to S3 (~1 min)
5. ✅ Train ML model (~5 min)
6. ✅ Deploy model to S3 (~1 min)

**Total time: ~45 minutes**

Then deploy infrastructure:

```bash
# Bootstrap CDK (first time only)
cdk bootstrap

# Deploy
cdk deploy
```

**Done!** Your system is live.

---

## Option 2: Step-by-Step (For Learning)

### Step 1: Collect Match Data (30 min)

```bash
python scripts/collect_match_data.py \
  --players "Doublelift" "Bjergsen" "Sneaky" \
  --platform na1 \
  --count 50 \
  --bucket riftguru-matches-prod
```

**What this does:**
- Fetches 50 matches per player from Riot API
- Downloads full match data with timelines
- Stores to S3 bucket

**Output:** 150+ matches in `s3://riftguru-matches-prod/raw/`

### Step 2: Extract Windows (5 min)

```bash
python scripts/extract_all_windows.py \
  --bucket riftguru-matches-prod \
  --output data/unlabeled_windows.json
```

**What this does:**
- Parses match timelines
- Creates 30-second windows
- Extracts 9 features per window

**Output:** `data/unlabeled_windows.json` with ~3000-5000 windows

### Step 3: Auto-Label Windows (2 min)

```bash
python scripts/auto_label_windows.py \
  --input data/unlabeled_windows.json \
  --output data/labeled_windows.json
```

**What this does:**
- Applies heuristic rules (no manual labeling!)
- Labels clutch moments automatically
- Validates label quality

**Output:** `data/labeled_windows.json` with labels (0 or 1)

### Step 4: Upload Training Data (1 min)

```bash
aws s3 cp data/labeled_windows.json \
  s3://riftguru-training-data-prod/training-windows/
```

### Step 5: Prepare Training Data (2 min)

```bash
python scripts/prepare_training_data.py \
  --bucket riftguru-training-data-prod \
  --output data/match_windows.csv
```

**Output:** `data/match_windows.csv` ready for training

### Step 6: Train Model (5 min)

```bash
python scripts/train_model.py \
  --input data/match_windows.csv \
  --output models/clutch_lgbm.txt
```

**What this does:**
- Trains LightGBM binary classifier
- 80/20 train/validation split
- Early stopping after 30 rounds
- **Requirement: AUC ≥ 0.80**

**Output:** `models/clutch_lgbm.txt` (trained model)

### Step 7: Evaluate Model (2 min)

```bash
python scripts/evaluate_model.py \
  --model models/clutch_lgbm.txt \
  --validation-data data/match_windows.csv \
  --output-dir evaluation
```

**Output:** 
- `evaluation/evaluation_metrics.json`
- `evaluation/precision_recall_curve.png`
- `evaluation/feature_importance.png`

### Step 8: Upload Model (1 min)

```bash
python scripts/upload_model_to_s3.py \
  --model models/clutch_lgbm.txt \
  --bucket riftguru-models-prod \
  --version v1.0.0
```

**Output:** Model in `s3://riftguru-models-prod/models/`

### Step 9: Deploy Infrastructure (10 min)

```bash
# Bootstrap CDK (first time only)
cdk bootstrap

# Deploy stack
cdk deploy
```

**What this creates:**
- 3 S3 buckets
- 3 DynamoDB tables
- 10 Lambda functions
- 1 Step Functions state machine
- CloudWatch alarms and dashboards

### Step 10: Test the Pipeline (5 min)

```bash
# Get state machine ARN
STATE_MACHINE_ARN=$(aws cloudformation describe-stacks \
  --stack-name RiftGuruClutchPlayStack \
  --query 'Stacks[0].Outputs[?OutputKey==`StateMachineArn`].OutputValue' \
  --output text)

# Start execution
aws stepfunctions start-execution \
  --state-machine-arn $STATE_MACHINE_ARN \
  --input '{
    "summoner_name": "YourSummonerName",
    "platform": "na1",
    "start_date": "2025-01-01",
    "end_date": "2025-01-15"
  }'
```

**Done!** Your clutch play detection system is live.

---

## Key Features

### ✅ No Manual Labeling Required
- Heuristic-based auto-labeling
- No need to play League of Legends
- 8 different clutch detection rules

### ✅ Fully Automated Training
- Scheduled weekly retraining
- Automatic model validation (AUC ≥ 0.80)
- Auto-deployment to production

### ✅ Production-Ready
- Error handling with graceful degradation
- Batch processing resilience
- CloudWatch monitoring and alarms
- Structured logging

### ✅ Scalable
- Processes multiple matches in parallel
- Handles missing data gracefully
- Continues on individual failures

---

## Troubleshooting

### "RIOT_API_KEY not found"
```bash
export RIOT_API_KEY="RGAPI-your-key-here"
```

### "AWS credentials not configured"
```bash
aws configure
```

### "S3 bucket does not exist"
```bash
aws s3 mb s3://riftguru-matches-prod
aws s3 mb s3://riftguru-models-prod
aws s3 mb s3://riftguru-training-data-prod
```

### "Model AUC < 0.80"
- Collect more matches (aim for 200+)
- This gives you 5000+ windows
- More data = better model

### "Not enough windows"
- Each match generates ~20-40 windows
- Need 150+ matches for 5000 windows
- Increase `--matches-per-player` to 100

---

## What You Get

After running the bootstrap:

```
✓ Match Data
  └─ 150+ matches in S3 with full timelines

✓ Training Data
  └─ 5000+ labeled windows (auto-labeled)

✓ ML Model
  └─ LightGBM classifier with AUC ≥ 0.80

✓ Infrastructure
  ├─ Lambda functions for pipeline
  ├─ Step Functions orchestration
  ├─ DynamoDB for storage
  └─ CloudWatch monitoring

✓ Production Pipeline
  └─ End-to-end clutch detection system
```

---

## Cost Estimate

### One-Time Setup
- Data collection: Free (Riot API)
- Model training: Free (local)
- S3 storage: ~$0.50/month
- **Total: ~$0.50/month**

### Production Usage
- Lambda: $0.20 per 1M requests
- DynamoDB: $1.25 per 1M operations
- Step Functions: $0.025 per 1000 transitions
- Bedrock: ~$0.003 per 1000 tokens
- **Total: ~$20-50/month for moderate usage**

---

## Next Steps

1. **Run the bootstrap** (45 minutes)
2. **Deploy infrastructure** (10 minutes)
3. **Test the pipeline** (5 minutes)
4. **Monitor with CloudWatch**
5. **Iterate and improve**

---

## Documentation

- [END_TO_END_GUIDE.md](END_TO_END_GUIDE.md) - Complete walkthrough
- [AUTOMATED_LABELING_STRATEGIES.md](AUTOMATED_LABELING_STRATEGIES.md) - How auto-labeling works
- [AUTOMATED_TRAINING_GUIDE.md](AUTOMATED_TRAINING_GUIDE.md) - Automated retraining
- [QUICK_START.md](QUICK_START.md) - Quick reference
- [ARCHITECTURE_FLOW.md](ARCHITECTURE_FLOW.md) - System architecture

---

## Support

Questions? Check:
1. This guide's troubleshooting section
2. CloudWatch logs for errors
3. Project documentation in `.kiro/specs/`

---

## Ready to Start?

```bash
# Set your Riot API key
export RIOT_API_KEY="RGAPI-your-key-here"

# Run the bootstrap
python scripts/bootstrap_training_data.py

# Deploy infrastructure
cdk deploy

# You're live! 🎮🚀
```

Good luck building your clutch play detection system!
