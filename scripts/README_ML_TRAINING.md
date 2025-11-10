# ML Model Training Pipeline

This directory contains scripts for training, evaluating, and deploying the LightGBM clutch moment detection model.

## Overview

The ML training pipeline consists of four main scripts:

1. **prepare_training_data.py** - Load match windows from S3 and prepare training CSV
2. **train_model.py** - Train LightGBM binary classifier with cross-validation
3. **evaluate_model.py** - Evaluate model performance and generate metrics
4. **upload_model_to_s3.py** - Serialize and upload trained model to S3

## Prerequisites

Install required dependencies:

```bash
pip install -r requirements-dev.txt
```

Required packages:
- lightgbm==4.1.0
- pandas==2.1.4
- numpy==1.26.2
- scikit-learn==1.3.2
- matplotlib==3.8.2
- boto3==1.34.10

## Usage

### Step 1: Prepare Training Data

Load labeled match windows from S3 and convert to CSV format:

```bash
python scripts/prepare_training_data.py \
  --bucket riftguru-training-data-prod \
  --prefix training-windows/ \
  --output data/match_windows.csv
```

**Arguments:**
- `--bucket`: S3 bucket containing match window JSON files
- `--prefix`: S3 prefix for training data (default: `training-windows/`)
- `--output`: Output CSV file path (default: `data/match_windows.csv`)

**Expected Input Format (S3 JSON):**

```json
[
  {
    "match_id": "NA1_4567890123",
    "start_timestamp": 720000,
    "features": {
      "kill_count": 3,
      "death_count": 0,
      "damage_taken": 4500.0,
      "damage_received": 1200.0,
      "objective_flag": 1,
      "crowd_control_time": 8.5,
      "position_score": 0.75,
      "role_score": 3,
      "team_tactic": 1
    },
    "label": 1
  }
]
```

**Output:** CSV file with columns:
- `match_id`, `start_timestamp`
- Feature columns: `kill_count`, `death_count`, `damage_taken`, `damage_received`, `objective_flag`, `crowd_control_time`, `position_score`, `role_score`, `team_tactic`
- `label` (0 = non-clutch, 1 = clutch)

### Step 2: Train Model

Train LightGBM classifier with 80/20 train/validation split:

```bash
python scripts/train_model.py \
  --input data/match_windows.csv \
  --output models/clutch_lgbm.txt \
  --learning-rate 0.05 \
  --num-leaves 31
```

**Arguments:**
- `--input`: Input CSV file with training data (default: `data/match_windows.csv`)
- `--output`: Output model file path (default: `models/clutch_lgbm.txt`)
- `--test-size`: Validation set fraction (default: `0.2`)
- `--learning-rate`: Learning rate (default: `0.05`)
- `--num-leaves`: Number of leaves per tree (default: `31`)
- `--random-state`: Random seed (default: `42`)

**Output:**
- `models/clutch_lgbm.txt` - Trained LightGBM model
- `models/clutch_lgbm.json` - Training metadata (AUC, F1, hyperparameters)

**Training Metrics:**
- Validation AUC ≥ 0.80 (requirement)
- Optimal F1 score
- Best iteration with early stopping

### Step 3: Evaluate Model

Generate comprehensive evaluation metrics and visualizations:

```bash
python scripts/evaluate_model.py \
  --model models/clutch_lgbm.txt \
  --validation-data data/match_windows.csv \
  --output-dir evaluation \
  --threshold 0.75 \
  --enable-cloudwatch
```

**Arguments:**
- `--model`: Path to trained model (default: `models/clutch_lgbm.txt`)
- `--validation-data`: Path to validation CSV (default: `data/match_windows.csv`)
- `--output-dir`: Output directory for results (default: `evaluation`)
- `--threshold`: Classification threshold (default: `0.75`)
- `--enable-cloudwatch`: Enable CloudWatch logging

**Output Files:**
- `evaluation/evaluation_metrics.json` - All metrics in JSON format
- `evaluation/precision_recall_curve.png` - Precision-recall curve plot
- `evaluation/feature_importance.png` - Feature importance bar chart
- `evaluation/feature_importance.json` - Feature importance values

**Metrics Calculated:**
- Validation AUC score
- Precision-recall curve
- Optimal F1 threshold
- Feature importance (by gain)
- Classification report
- Confusion matrix

**CloudWatch Logging:**
When `--enable-cloudwatch` is enabled, metrics are logged to:
- Log Group: `/riftguru/model-training`
- Log Stream: `evaluation-{timestamp}`

### Step 4: Upload Model to S3

Serialize model as pickle and upload to S3 with versioning:

```bash
python scripts/upload_model_to_s3.py \
  --model models/clutch_lgbm.txt \
  --bucket riftguru-models-prod \
  --version v1.0.0 \
  --metadata models/clutch_lgbm.json \
  --tag environment prod \
  --tag model-type clutch-detection
```

**Arguments:**
- `--model`: Path to trained model (default: `models/clutch_lgbm.txt`)
- `--bucket`: S3 bucket for model storage (required)
- `--version`: Model version string (default: auto-generated timestamp)
- `--metadata`: Path to training metadata JSON (optional)
- `--region`: AWS region (default: `us-east-1`)
- `--tag KEY VALUE`: Additional S3 tags (can be specified multiple times)

**Output:**
- S3: `s3://{bucket}/models/clutch_lgbm_{version}.pkl` - Versioned model
- S3: `s3://{bucket}/models/clutch_lgbm_{version}_metadata.json` - Metadata
- S3: `s3://{bucket}/models/clutch_lgbm_latest.pkl` - Latest model alias
- Local: `cdk_model_asset.json` - CDK Asset reference for infrastructure

**S3 Tags Applied:**
- `project: riftguru`
- `component: clutch-detection`
- `version: {version}`
- `training-date: {timestamp}`
- Custom tags from `--tag` arguments

## Complete Pipeline Example

Run the entire training pipeline:

```bash
# Step 1: Prepare data
python scripts/prepare_training_data.py \
  --bucket riftguru-training-data-prod \
  --output data/match_windows.csv

# Step 2: Train model
python scripts/train_model.py \
  --input data/match_windows.csv \
  --output models/clutch_lgbm.txt

# Step 3: Evaluate model
python scripts/evaluate_model.py \
  --model models/clutch_lgbm.txt \
  --validation-data data/match_windows.csv \
  --enable-cloudwatch

# Step 4: Upload to S3
python scripts/upload_model_to_s3.py \
  --model models/clutch_lgbm.txt \
  --bucket riftguru-models-prod \
  --version v1.0.0 \
  --metadata models/clutch_lgbm.json
```

## Model Requirements

Per Requirements 2.1, 2.2, 2.3:

- **Training Data**: Minimum 5000 hand-labeled match windows
- **Validation AUC**: ≥ 0.80
- **Train/Val Split**: 80/20 with stratification
- **Early Stopping**: 30 rounds without improvement
- **Hyperparameters**:
  - `learning_rate: 0.05`
  - `num_leaves: 31`
  - `min_data_in_leaf: 20`
  - `feature_fraction: 0.8`
  - `bagging_fraction: 0.8`

## Feature Engineering

The model uses 9 features extracted from 30-second match windows:

1. **kill_count** - Number of champion kills
2. **death_count** - Number of deaths
3. **damage_taken** - Total damage dealt to enemies
4. **damage_received** - Total damage received
5. **objective_flag** - Binary flag for objective capture (Baron, Dragon, Tower)
6. **crowd_control_time** - Total CC duration in seconds
7. **position_score** - Distance to enemy tower (0-1 normalized)
8. **role_score** - Encoded role (TOP=1, JUNGLE=2, MID=3, ADC=4, SUPPORT=5)
9. **team_tactic** - Binary flag for team coordination (≥3 teammates nearby)

## CDK Integration

After uploading the model to S3, use the generated `cdk_model_asset.json` in your CDK stack:

```python
import json
from aws_cdk import aws_lambda as lambda_
from aws_cdk import aws_s3 as s3

# Load asset reference
with open('cdk_model_asset.json') as f:
    asset_ref = json.load(f)

# Reference model in Lambda
predict_lambda = lambda_.Function(
    self, "PredictClutchFunction",
    runtime=lambda_.Runtime.PYTHON_3_12,
    handler="predict_clutch.handler",
    code=lambda_.Code.from_asset("./lambda/predict_clutch"),
    environment={
        "MODEL_S3_BUCKET": asset_ref["bucket"],
        "MODEL_S3_KEY": asset_ref["key"]
    }
)

# Grant read access
model_bucket = s3.Bucket.from_bucket_name(
    self, "ModelBucket", asset_ref["bucket"]
)
model_bucket.grant_read(predict_lambda)
```

## Troubleshooting

### Issue: "No windows loaded from S3"

**Solution:** Verify S3 bucket and prefix are correct:
```bash
aws s3 ls s3://riftguru-training-data-prod/training-windows/
```

### Issue: "Missing required columns"

**Solution:** Ensure S3 JSON files contain all required features and label field.

### Issue: "Validation AUC < 0.80"

**Solution:** 
- Increase training data size (need ≥5000 samples)
- Check label quality (manual review)
- Tune hyperparameters (increase `num_leaves`, adjust `learning_rate`)

### Issue: "CloudWatch logging failed"

**Solution:** Ensure AWS credentials have permissions:
```json
{
  "Effect": "Allow",
  "Action": [
    "logs:CreateLogGroup",
    "logs:CreateLogStream",
    "logs:PutLogEvents"
  ],
  "Resource": "arn:aws:logs:*:*:log-group:/riftguru/model-training:*"
}
```

## Monitoring

Track model performance in production:

1. **CloudWatch Metrics**: Monitor `ClutchPredictionLatency` and `impact_score` distribution
2. **Evaluation Sampling**: 1% of predictions sampled to S3 for periodic review
3. **Drift Detection**: Alert if average `impact_score` deviates >0.15 from baseline

## Retraining Schedule

Recommended retraining frequency:
- **Weekly**: If new labeled data available
- **Monthly**: Routine retraining with accumulated data
- **On-Demand**: When drift detected or AUC degrades

## References

- Requirements: `.kiro/specs/clutch-play-integration/requirements.md`
- Design: `.kiro/specs/clutch-play-integration/design.md`
- LightGBM Documentation: https://lightgbm.readthedocs.io/
