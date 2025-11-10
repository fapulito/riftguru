# Quick Start Guide

Get RiftGuru up and running in 30 minutes with sample data, or follow the full pipeline for production.

## Option 1: Quick Demo (30 minutes)

Test the system with minimal setup using sample data.

### Step 1: Set Up Environment (5 min)

```bash
# Clone and install
git clone <your-repo>
cd riftguru
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
```

### Step 2: Get Riot API Key (5 min)

1. Go to [developer.riotgames.com](https://developer.riotgames.com/)
2. Sign in with your Riot account
3. Copy your development API key
4. Set environment variable:

```bash
export RIOT_API_KEY="RGAPI-your-key-here"
```

### Step 3: Test Riot API (2 min)

```bash
python scripts/test_riot_api.py "YourSummonerName" na1
```

### Step 4: Add Sample Data (3 min)

```bash
# Add sample labeled windows for training
python scripts/add_sample_data.ps1
```

### Step 5: Train Model (5 min)

```bash
# Train on sample data
python scripts/train_model.py \
  --input data/sample_windows.csv \
  --output models/clutch_lgbm.txt

# Upload to S3 (create bucket first)
aws s3 mb s3://riftguru-models-prod
python scripts/upload_model_to_s3.py \
  --model models/clutch_lgbm.txt \
  --bucket riftguru-models-prod \
  --version v0.1.0
```

### Step 6: Deploy Infrastructure (10 min)

```bash
# Install CDK
npm install -g aws-cdk

# Bootstrap (first time only)
cdk bootstrap

# Deploy
cdk deploy --require-approval never
```

**Done!** Your infrastructure is deployed. Test with a single match:

```bash
# Test extract windows Lambda
aws lambda invoke \
  --function-name clutch-play-extract-windows \
  --payload '{"match_id":"test","s3_path":"s3://riftguru-matches-prod/raw/test.json"}' \
  response.json
```

---

## Option 2: Full Production Pipeline

Build a production-ready system with real data.

### Phase 1: Data Collection (2-4 hours)

```bash
# Collect matches from high-level players
python scripts/collect_match_data.py \
  --players "Doublelift" "Bjergsen" "Sneaky" \
  --platform na1 \
  --count 100 \
  --bucket riftguru-matches-prod
```

**Expected:** 300+ unique matches stored in S3

### Phase 2: Data Labeling (10-20 hours)

```bash
# Extract windows from matches
python scripts/extract_all_windows.py \
  --bucket riftguru-matches-prod \
  --output data/unlabeled_windows.json

# Label windows interactively
python scripts/label_windows.py \
  --input data/unlabeled_windows.json \
  --output data/labeled_windows.json
```

**Goal:** Label 5000+ windows (requirement for training)

**Tips:**
- Label in sessions (save progress every 10 windows)
- Focus on clear clutch moments (3+ kills, objectives, team fights)
- Aim for ~30% clutch ratio

### Phase 3: ML Training (30 minutes)

```bash
# Upload labeled data to S3
aws s3 cp data/labeled_windows.json \
  s3://riftguru-training-data-prod/training-windows/

# Prepare training data
python scripts/prepare_training_data.py \
  --bucket riftguru-training-data-prod \
  --output data/match_windows.csv

# Train model
python scripts/train_model.py \
  --input data/match_windows.csv \
  --output models/clutch_lgbm.txt

# Evaluate model (must achieve AUC ≥ 0.80)
python scripts/evaluate_model.py \
  --model models/clutch_lgbm.txt \
  --validation-data data/match_windows.csv \
  --enable-cloudwatch

# Upload to S3
python scripts/upload_model_to_s3.py \
  --model models/clutch_lgbm.txt \
  --bucket riftguru-models-prod \
  --version v1.0.0
```

### Phase 4: Deploy Infrastructure (10 minutes)

```bash
# Deploy CDK stack
cdk deploy --require-approval never

# Verify deployment
aws cloudformation describe-stacks \
  --stack-name RiftGuruClutchPlayStack \
  --query 'Stacks[0].Outputs'
```

### Phase 5: Run Production Pipeline (5 minutes)

```bash
# Get state machine ARN from stack outputs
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

# Monitor execution
aws stepfunctions describe-execution \
  --execution-arn <execution-arn-from-above>
```

---

## Common Commands

### Data Collection

```bash
# Collect matches for a single player
python scripts/collect_match_data.py \
  --players "SummonerName" \
  --platform na1 \
  --count 50

# Collect from multiple regions
python scripts/collect_match_data.py \
  --players "Player1" "Player2" \
  --platform euw1 \
  --count 100
```

### Training

```bash
# Quick train (for testing)
python scripts/train_model.py \
  --input data/match_windows.csv \
  --output models/clutch_lgbm.txt

# Train with custom hyperparameters
python scripts/train_model.py \
  --input data/match_windows.csv \
  --output models/clutch_lgbm.txt \
  --learning-rate 0.03 \
  --num-leaves 50
```

### Deployment

```bash
# Synthesize CloudFormation template
cdk synth

# Deploy with approval
cdk deploy

# Deploy without approval
cdk deploy --require-approval never

# Destroy stack
cdk destroy
```

### Testing

```bash
# Test Riot API
python scripts/test_riot_api.py "SummonerName" na1

# Test Lambda locally
python -c "
import sys
sys.path.insert(0, 'lambda/extract_windows')
from handler import lambda_handler
result = lambda_handler({'match_id': 'test', 's3_path': 's3://...'}, None)
print(result)
"

# Invoke Lambda in AWS
aws lambda invoke \
  --function-name clutch-play-extract-windows \
  --payload file://test_event.json \
  response.json
```

### Monitoring

```bash
# View Lambda logs
aws logs tail /aws/lambda/clutch-play-extract-windows --follow

# View Step Functions execution
aws stepfunctions list-executions \
  --state-machine-arn <arn> \
  --max-results 10

# Query DynamoDB
aws dynamodb scan \
  --table-name clutch-moments-prod \
  --limit 10
```

---

## Troubleshooting

### "Riot API key not found"

```bash
# Check if key is set
echo $RIOT_API_KEY

# Set key
export RIOT_API_KEY="RGAPI-your-key-here"
```

### "S3 bucket does not exist"

```bash
# Create buckets
aws s3 mb s3://riftguru-matches-prod
aws s3 mb s3://riftguru-models-prod
aws s3 mb s3://riftguru-training-data-prod
```

### "Model AUC < 0.80"

- Need more training data (5000+ samples)
- Check label quality
- Try different hyperparameters
- Add more features

### "CDK deployment fails"

```bash
# Check AWS credentials
aws sts get-caller-identity

# Check IAM permissions
# Need AdministratorAccess or equivalent

# Bootstrap CDK
cdk bootstrap
```

### "Lambda timeout"

- Increase timeout in CDK stack (default: 300s)
- Check CloudWatch logs for errors
- Verify S3 bucket permissions

---

## Next Steps

1. **Collect More Data**: Aim for 1000+ matches
2. **Label Data**: Get to 5000+ labeled windows
3. **Train Production Model**: Achieve AUC ≥ 0.80
4. **Deploy**: Use CDK to deploy infrastructure
5. **Monitor**: Set up CloudWatch alarms
6. **Iterate**: Retrain model monthly

---

## Resources

- [Full End-to-End Guide](END_TO_END_GUIDE.md)
- [Deployment Guide](DEPLOYMENT_GUIDE.md)
- [ML Training Guide](scripts/README_ML_TRAINING.md)
- [Riot API Integration](RIOT_API_IMPLEMENTATION.md)
- [Requirements](.kiro/specs/clutch-play-integration/requirements.md)
- [Design Document](.kiro/specs/clutch-play-integration/design.md)

---

## Support

Questions? Check:
1. CloudWatch logs for errors
2. This guide's troubleshooting section
3. [END_TO_END_GUIDE.md](END_TO_END_GUIDE.md) for detailed steps
4. Project documentation in `.kiro/specs/`

Good luck! 🎮🚀
