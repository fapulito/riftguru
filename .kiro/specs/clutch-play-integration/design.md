# Design Document

## Overview

The clutch-play module is a hybrid rule-based and ML-augmented detection system that identifies impactful gameplay moments from League of Legends match timelines. The module integrates into the RiftGuru data pipeline as a series of AWS Lambda functions orchestrated by Step Functions, processing raw Riot API JSON to produce enriched clutch moment narratives that feed into the Amazon Bedrock AI coach for personalized year-end recaps.

The design follows a multi-stage pipeline architecture:
1. **Extract Windows** - Parse match timelines into 30-second sliding windows
2. **Rule-Based Filter** - Fast deterministic detection of obvious clutch events
3. **ML Prediction** - LightGBM classifier scores subtle impactful moments
4. **Narrative Enrichment** - Bedrock Chat generates contextual descriptions
5. **Storage & Visualization** - Persist to DynamoDB and surface in QuickSight

This design prioritizes low latency (< 5s per match), cost efficiency (serverless Lambda), and extensibility (modular pipeline stages).

**A/B Testing Extension**: The system includes an experiment framework to compare Claude-3 Haiku vs Claude-3 Sonnet for narrative generation. Matches are deterministically assigned to variants based on match_id hash, with comprehensive metrics tracking (cost, latency, token usage) to enable data-driven model selection.

## Architecture

### High-Level Data Flow

```
Riot API Match Data (S3)
    ↓
[Lambda: Extract Windows]
    ↓
30-second window features (in-memory)
    ↓
[Lambda: Rule-Based Filter] → Quick reject low-impact windows
    ↓
Candidate windows (filtered)
    ↓
[Lambda: ML Prediction] → LightGBM model scores each window
    ↓
High-impact windows (score ≥ 0.75)
    ↓
[Lambda: Narrative Enrichment] → Bedrock Chat API
    ↓
Clutch moments with narratives
    ↓
DynamoDB (storage) + QuickSight (visualization)
    ↓
Bedrock Coach (year-end recap generation)
```

### Step Functions State Machine

```json
{
  "Comment": "RiftGuru Clutch Play Detection Pipeline",
  "StartAt": "FetchMatches",
  "States": {
    "FetchMatches": {
      "Type": "Task",
      "Resource": "arn:aws:lambda:REGION:ACCOUNT:function:fetch-matches",
      "Next": "ProcessMatches"
    },
    "ProcessMatches": {
      "Type": "Task",
      "Resource": "arn:aws:lambda:REGION:ACCOUNT:function:process-matches",
      "Next": "ExtractWindows"
    },
    "ExtractWindows": {
      "Type": "Task",
      "Resource": "arn:aws:lambda:REGION:ACCOUNT:function:extract-windows",
      "Retry": [
        {
          "ErrorEquals": ["States.TaskFailed"],
          "IntervalSeconds": 2,
          "MaxAttempts": 3,
          "BackoffRate": 2.0
        }
      ],
      "Next": "PredictClutch"
    },
    "PredictClutch": {
      "Type": "Task",
      "Resource": "arn:aws:lambda:REGION:ACCOUNT:function:predict-clutch",
      "Retry": [
        {
          "ErrorEquals": ["States.TaskFailed"],
          "IntervalSeconds": 2,
          "MaxAttempts": 3,
          "BackoffRate": 2.0
        }
      ],
      "Next": "EnrichWithNarratives"
    },
    "EnrichWithNarratives": {
      "Type": "Task",
      "Resource": "arn:aws:lambda:REGION:ACCOUNT:function:enrich-narratives",
      "Retry": [
        {
          "ErrorEquals": ["Bedrock.ThrottlingException"],
          "IntervalSeconds": 5,
          "MaxAttempts": 3,
          "BackoffRate": 2.0
        }
      ],
      "Next": "GenerateRecap"
    },
    "GenerateRecap": {
      "Type": "Task",
      "Resource": "arn:aws:lambda:REGION:ACCOUNT:function:generate-recap",
      "Next": "UpdateDashboard"
    },
    "UpdateDashboard": {
      "Type": "Task",
      "Resource": "arn:aws:lambda:REGION:ACCOUNT:function:update-dashboard",
      "End": true
    }
  }
}
```

### AWS Service Integration

| Service | Purpose | Configuration |
|---------|---------|---------------|
| **S3** | Store raw match JSON, trained ML model | Bucket: `riftguru-matches-{env}`, Lifecycle: 90 days |
| **Lambda** | Execute clutch detection logic | Runtime: Python 3.12, Memory: 1024 MB, Timeout: 30s |
| **Step Functions** | Orchestrate pipeline stages | Standard workflow, CloudWatch Logs enabled |
| **DynamoDB** | Store clutch moments metadata | Table: `clutch-moments`, Key: `match_id` (HASH) + `timestamp` (RANGE) |
| **Bedrock** | Generate narratives | Model: Claude-3 Sonnet, Max tokens: 200 |
| **CloudWatch** | Monitoring and logging | Metrics: ClutchPredictionLatency, Logs: 7-day retention |
| **CDK** | Infrastructure as code | Language: Python, Stack: `RiftGuruClutchPlayStack` |

## Components and Interfaces

### Component 1: Extract Windows Lambda

**Purpose:** Parse Riot API match timeline JSON into 30-second sliding windows with extracted features.

**Input:**
```json
{
  "match_id": "NA1_4567890123",
  "s3_path": "s3://riftguru-matches-prod/raw/NA1_4567890123.json"
}
```

**Processing Logic:**
1. Download match JSON from S3
2. Extract `timeline.frames` array (1-second resolution)
3. Create sliding windows: start at frame 0, step 30 frames (30s), window size 30 frames
4. For each window, aggregate features:
   - `kill_count`: Count of CHAMPION_KILL events
   - `death_count`: Count of CHAMPION_DEATH events (for player's team)
   - `damage_taken`: Sum of damage dealt to enemies
   - `damage_received`: Sum of damage received
   - `objective_flag`: 1 if ELITE_MONSTER_KILL or TOWER_BUILDING_DESTROYED in window
   - `crowd_control_time`: Sum of CC duration from events
   - `position_score`: Average distance to enemy tower (from participantFrames)
   - `role_score`: Encoded role (TOP=1, JUNGLE=2, MID=3, ADC=4, SUPPORT=5)
   - `team_tactic`: 1 if ≥3 teammates within 1000 units during window
5. Apply rule-based filter: keep windows where `kill_count ≥ 3` OR `objective_flag = 1` OR `crowd_control_time ≥ 5`

**Output:**
```json
{
  "match_id": "NA1_4567890123",
  "windows": [
    {
      "start_timestamp": 720000,
      "features": {
        "kill_count": 3,
        "death_count": 0,
        "damage_taken": 4500,
        "damage_received": 1200,
        "objective_flag": 1,
        "crowd_control_time": 8.5,
        "position_score": 0.75,
        "role_score": 3,
        "team_tactic": 1
      }
    }
  ]
}
```

**Error Handling:**
- If timeline missing: Log warning, return empty windows array
- If S3 download fails: Raise exception for Step Functions retry
- If JSON parse fails: Log error with match_id, return empty windows

**Performance:**
- Target: < 2 seconds per match
- Memory: 512 MB (sufficient for 120 KB timeline JSON)

---

### Component 2: Predict Clutch Lambda

**Purpose:** Score each window using the trained LightGBM model and filter by threshold.

**Input:**
```json
{
  "match_id": "NA1_4567890123",
  "windows": [
    {
      "start_timestamp": 720000,
      "features": { ... }
    }
  ]
}
```

**Processing Logic:**
1. Load LightGBM model from `/opt/clutch_lgbm.pkl` (downloaded at cold start)
2. For each window:
   - Convert features dict to pandas DataFrame
   - Call `model.predict(df)` to get probability score
   - If score ≥ 0.75, mark as clutch
3. Emit CloudWatch metric: `ClutchPredictionLatency` (milliseconds)
4. Log prediction: `match_id`, `timestamp`, `impact_score`

**Output:**
```json
{
  "match_id": "NA1_4567890123",
  "clutch_windows": [
    {
      "start_timestamp": 720000,
      "impact_score": 0.87,
      "features": { ... }
    }
  ]
}
```

**Model Loading:**
```python
import pickle
import os

MODEL_PATH = "/opt/clutch_lgbm.pkl"

def load_model():
    if not os.path.exists(MODEL_PATH):
        # Download from S3 on cold start
        s3.download_file(
            Bucket="riftguru-models-prod",
            Key="clutch_lgbm.pkl",
            Filename=MODEL_PATH
        )
    with open(MODEL_PATH, "rb") as f:
        return pickle.load(f)

model = load_model()
```

**Error Handling:**
- If model file missing: Raise exception (fail fast)
- If prediction fails: Log error, skip window, continue processing
- If all windows fail: Return empty clutch_windows array

**Performance:**
- Target: < 100 ms per window (10 windows = 1 second)
- Memory: 1024 MB (model size ~50 MB)

---

### Component 3: Enrich Narratives Lambda

**Purpose:** Generate human-readable descriptions of clutch moments using Amazon Bedrock.

**Input:**
```json
{
  "match_id": "NA1_4567890123",
  "player_name": "SummonerXYZ",
  "clutch_windows": [
    {
      "start_timestamp": 720000,
      "impact_score": 0.87,
      "features": {
        "kill_count": 3,
        "objective_flag": 1,
        "champion": "Yasuo"
      }
    }
  ]
}
```

**Processing Logic:**
1. For each clutch window (limit to top 10 by impact_score):
   - Build Bedrock prompt:
     ```
     You are an elite League of Legends coach. Describe this clutch moment in 50-150 words:
     
     Player: {player_name}
     Champion: {champion}
     Time: {format_timestamp(start_timestamp)}
     Kills: {kill_count}
     Objective: {objective_type if objective_flag else "None"}
     Team coordination: {team_tactic}
     
     Focus on the impact and skill demonstrated.
     ```
   - Call Bedrock Chat API:
     ```python
     response = bedrock_runtime.invoke_model(
         modelId="anthropic.claude-3-sonnet-20240229-v1:0",
         body=json.dumps({
             "anthropic_version": "bedrock-2023-05-31",
             "max_tokens": 200,
             "messages": [
                 {"role": "user", "content": prompt}
             ]
         })
     )
     ```
   - Extract narrative from response
2. Attach narrative to window object

**Output:**
```json
{
  "match_id": "NA1_4567890123",
  "enriched_clutch_moments": [
    {
      "start_timestamp": 720000,
      "impact_score": 0.87,
      "narrative": "At 12:00, SummonerXYZ on Yasuo executed a game-changing triple kill while securing Baron Nashor. This clutch play demonstrated exceptional timing and mechanical skill, turning the tide of the match. The coordinated team effort around the objective showcased strategic mastery, with Yasuo's burst damage eliminating key enemy threats before they could contest."
    }
  ]
}
```

**Rate Limiting:**
- Bedrock API: 10 requests/second per account
- Implementation: Use exponential backoff on 429 errors
- Max retry: 3 attempts with 5s, 10s, 20s delays

**Error Handling:**
- If Bedrock returns error: Log error, use fallback template narrative
- Fallback template: "{player_name} secured a {kill_count}-kill at {timestamp} with {objective_type}"
- If all Bedrock calls fail: Continue with fallback narratives

**Performance:**
- Target: < 5 seconds for 10 clutch moments
- Bedrock latency: ~300-500 ms per request
- Parallel processing: Use asyncio for concurrent requests (max 5 concurrent)

---

### Component 4: Storage Module (DynamoDB)

**Purpose:** Persist enriched clutch moments for dashboard visualization and recap generation.

**Table Schema:**
```
Table: clutch-moments
Partition Key: match_id (String)
Sort Key: start_timestamp (Number)

Attributes:
- match_id: String
- start_timestamp: Number (milliseconds)
- player_id: String
- player_name: String
- champion: String
- impact_score: Number (0.0-1.0)
- narrative: String
- features: Map (kill_count, death_count, etc.)
- created_at: String (ISO 8601)

GSI: player-clutch-index
Partition Key: player_id
Sort Key: impact_score (descending)
```

**Write Pattern:**
```python
def store_clutch_moment(moment):
    table.put_item(
        Item={
            "match_id": moment["match_id"],
            "start_timestamp": moment["start_timestamp"],
            "player_id": moment["player_id"],
            "player_name": moment["player_name"],
            "champion": moment["champion"],
            "impact_score": Decimal(str(moment["impact_score"])),
            "narrative": moment["narrative"],
            "features": moment["features"],
            "created_at": datetime.utcnow().isoformat()
        }
    )
```

**Query Patterns:**
1. Get all clutch moments for a match: `Query(KeyConditionExpression=Key('match_id').eq(match_id))`
2. Get top clutch moments for a player: `Query(IndexName='player-clutch-index', KeyConditionExpression=Key('player_id').eq(player_id), ScanIndexForward=False, Limit=10)`

**Capacity:**
- Provisioned: On-demand (auto-scaling)
- Expected load: 100 writes/second during batch processing
- Storage: ~1 KB per item, 10M items = 10 GB

---

### Component 5: ML Training Pipeline

**Purpose:** Train and evaluate the LightGBM clutch detection model.

**Training Data Format:**
```csv
match_id,start_timestamp,kill_count,death_count,damage_taken,damage_received,objective_flag,crowd_control_time,position_score,role_score,team_tactic,label
NA1_123,720000,3,0,4500,1200,1,8.5,0.75,3,1,1
NA1_123,750000,1,1,2000,3000,0,2.0,0.50,3,0,0
```

**Training Script:**
```python
import lightgbm as lgb
import pandas as pd
from sklearn.model_selection import train_test_split
from sklearn.metrics import roc_auc_score, precision_recall_curve

# Load data
df = pd.read_csv("s3://riftguru-training-data/match_windows.csv")
X = df.drop(columns=["match_id", "start_timestamp", "label"])
y = df["label"]

# Split with stratification
X_train, X_val, y_train, y_val = train_test_split(
    X, y, test_size=0.2, random_state=42, stratify=y
)

# Create LightGBM datasets
train_data = lgb.Dataset(X_train, label=y_train)
valid_data = lgb.Dataset(X_val, label=y_val, reference=train_data)

# Hyperparameters
params = {
    "objective": "binary",
    "metric": "auc",
    "learning_rate": 0.05,
    "num_leaves": 31,
    "min_data_in_leaf": 20,
    "feature_fraction": 0.8,
    "bagging_fraction": 0.8,
    "bagging_freq": 5,
    "verbose": -1
}

# Train with early stopping
model = lgb.train(
    params,
    train_data,
    valid_sets=[valid_data],
    num_boost_round=500,
    callbacks=[lgb.early_stopping(stopping_rounds=30)]
)

# Evaluate
y_pred = model.predict(X_val)
auc = roc_auc_score(y_val, y_pred)
print(f"Validation AUC: {auc:.4f}")

# Find optimal threshold
precision, recall, thresholds = precision_recall_curve(y_val, y_pred)
f1_scores = 2 * (precision * recall) / (precision + recall)
optimal_threshold = thresholds[np.argmax(f1_scores)]
print(f"Optimal threshold: {optimal_threshold:.4f}")

# Save model
model.save_model("clutch_lgbm.pkl")
```

**Feature Importance Analysis:**
```python
importance = model.feature_importance(importance_type='gain')
feature_names = X.columns
for name, imp in sorted(zip(feature_names, importance), key=lambda x: x[1], reverse=True):
    print(f"{name}: {imp}")
```

**Model Versioning:**
- Store models in S3: `s3://riftguru-models-prod/clutch_lgbm_v{version}.pkl`
- Tag with training date and AUC score
- Lambda environment variable: `MODEL_VERSION=v1.2.3`

## Data Models

### Match Timeline (Input from Riot API)

```json
{
  "metadata": {
    "matchId": "NA1_4567890123"
  },
  "info": {
    "participants": [
      {
        "puuid": "abc123",
        "summonerName": "SummonerXYZ",
        "championName": "Yasuo",
        "teamId": 100,
        "role": "MIDDLE"
      }
    ],
    "timeline": {
      "frames": [
        {
          "timestamp": 60000,
          "events": [
            {
              "type": "CHAMPION_KILL",
              "timestamp": 65000,
              "killerId": 1,
              "victimId": 6,
              "assistingParticipantIds": [2, 3]
            },
            {
              "type": "ELITE_MONSTER_KILL",
              "timestamp": 720000,
              "killerTeamId": 100,
              "monsterType": "BARON_NASHOR"
            }
          ],
          "participantFrames": {
            "1": {
              "participantId": 1,
              "position": {"x": 5000, "y": 5000},
              "currentGold": 8500,
              "totalGold": 12000,
              "level": 11,
              "xp": 9500
            }
          }
        }
      ]
    }
  }
}
```

### Window Features (Internal)

```python
@dataclass
class WindowFeatures:
    kill_count: int
    death_count: int
    damage_taken: float
    damage_received: float
    objective_flag: int  # 0 or 1
    crowd_control_time: float  # seconds
    position_score: float  # 0.0-1.0
    role_score: int  # 1-5
    team_tactic: int  # 0 or 1
```

### Clutch Moment (Output)

```python
@dataclass
class ClutchMoment:
    match_id: str
    start_timestamp: int  # milliseconds
    player_id: str
    player_name: str
    champion: str
    impact_score: float  # 0.0-1.0
    narrative: str
    features: WindowFeatures
    created_at: str  # ISO 8601
```

## Error Handling

### Error Categories

1. **Transient Errors** (Retry with exponential backoff)
   - S3 download timeout
   - DynamoDB throttling
   - Bedrock rate limiting (429)
   - Network connectivity issues

2. **Permanent Errors** (Log and skip)
   - Missing timeline data in match JSON
   - Invalid JSON format
   - Model prediction failure for specific window

3. **Critical Errors** (Fail pipeline)
   - Model file not found in S3
   - Invalid Lambda configuration
   - DynamoDB table does not exist

### Error Response Format

```json
{
  "error_code": "TIMELINE_MISSING",
  "error_message": "Match NA1_4567890123 does not contain timeline data",
  "match_id": "NA1_4567890123",
  "timestamp": "2025-01-15T10:30:00Z",
  "recoverable": false
}
```

### Retry Strategy

```python
def invoke_with_retry(func, max_attempts=3, base_delay=2):
    for attempt in range(max_attempts):
        try:
            return func()
        except RetryableError as e:
            if attempt == max_attempts - 1:
                raise
            delay = base_delay * (2 ** attempt)
            time.sleep(delay)
            logger.warning(f"Retry {attempt + 1}/{max_attempts} after {delay}s")
```

### CloudWatch Alarms

1. **High Error Rate**: Trigger if error rate > 5% over 5 minutes
2. **Model Drift**: Trigger if avg impact_score deviates > 0.15 from baseline
3. **Latency Spike**: Trigger if p99 latency > 10 seconds
4. **Bedrock Throttling**: Trigger if 429 errors > 10 in 1 minute

## Testing Strategy

### Unit Tests

**Test: Extract Windows**
```python
def test_extract_windows_basic():
    timeline = load_fixture("match_with_baron.json")
    windows = extract_windows(timeline)
    assert len(windows) > 0
    assert windows[0]["features"]["objective_flag"] == 1

def test_extract_windows_missing_timeline():
    match_json = {"info": {}}
    windows = extract_windows(match_json)
    assert windows == []
```

**Test: ML Prediction**
```python
def test_predict_clutch_high_score():
    features = {
        "kill_count": 3,
        "objective_flag": 1,
        "crowd_control_time": 8.5,
        # ... other features
    }
    score = predict_clutch(features)
    assert score >= 0.75

def test_predict_clutch_low_score():
    features = {
        "kill_count": 0,
        "objective_flag": 0,
        # ... other features
    }
    score = predict_clutch(features)
    assert score < 0.75
```

### Integration Tests

**Test: End-to-End Pipeline**
```python
def test_clutch_pipeline_integration():
    # Upload test match to S3
    s3.put_object(
        Bucket="riftguru-matches-test",
        Key="test_match.json",
        Body=json.dumps(test_match_data)
    )
    
    # Trigger Step Functions
    response = stepfunctions.start_execution(
        stateMachineArn=STATE_MACHINE_ARN,
        input=json.dumps({"match_id": "TEST_123"})
    )
    
    # Wait for completion
    execution_arn = response["executionArn"]
    wait_for_execution(execution_arn, timeout=60)
    
    # Verify DynamoDB
    result = dynamodb.query(
        TableName="clutch-moments",
        KeyConditionExpression="match_id = :mid",
        ExpressionAttributeValues={":mid": "TEST_123"}
    )
    assert len(result["Items"]) > 0
    assert result["Items"][0]["narrative"] is not None
```

### Performance Tests

**Test: Latency Under Load**
```python
def test_extract_windows_latency():
    timeline = load_fixture("large_match.json")
    start = time.time()
    windows = extract_windows(timeline)
    duration = time.time() - start
    assert duration < 2.0  # Must complete in < 2 seconds
```

**Test: Model Inference Speed**
```python
def test_model_prediction_latency():
    features = generate_random_features()
    start = time.time()
    for _ in range(100):
        predict_clutch(features)
    duration = time.time() - start
    avg_latency = duration / 100
    assert avg_latency < 0.1  # < 100ms per prediction
```

### Mocking Strategy

- **Riot API**: Use recorded fixtures for deterministic tests
- **Bedrock API**: Mock with predefined narratives
- **S3**: Use moto library for local S3 simulation
- **DynamoDB**: Use DynamoDB Local for integration tests

## Deployment

### CDK Stack Structure

```python
class RiftGuruClutchPlayStack(Stack):
    def __init__(self, scope: Construct, id: str, **kwargs):
        super().__init__(scope, id, **kwargs)
        
        # S3 bucket for matches
        matches_bucket = s3.Bucket(
            self, "MatchesBucket",
            bucket_name=f"riftguru-matches-{self.account}",
            lifecycle_rules=[
                s3.LifecycleRule(expiration=Duration.days(90))
            ]
        )
        
        # S3 bucket for models
        models_bucket = s3.Bucket(
            self, "ModelsBucket",
            bucket_name=f"riftguru-models-{self.account}"
        )
        
        # Upload model as CDK asset
        model_asset = Asset(
            self, "ClutchModel",
            path="./models/clutch_lgbm.pkl"
        )
        
        # DynamoDB table
        clutch_table = dynamodb.Table(
            self, "ClutchMomentsTable",
            table_name="clutch-moments",
            partition_key=dynamodb.Attribute(
                name="match_id",
                type=dynamodb.AttributeType.STRING
            ),
            sort_key=dynamodb.Attribute(
                name="start_timestamp",
                type=dynamodb.AttributeType.NUMBER
            ),
            billing_mode=dynamodb.BillingMode.PAY_PER_REQUEST
        )
        
        # Lambda functions
        extract_windows_fn = lambda_.Function(
            self, "ExtractWindowsFunction",
            runtime=lambda_.Runtime.PYTHON_3_12,
            handler="extract_windows.handler",
            code=lambda_.Code.from_asset("./lambda/extract_windows"),
            memory_size=512,
            timeout=Duration.seconds(30),
            environment={
                "MATCHES_BUCKET": matches_bucket.bucket_name
            }
        )
        
        predict_clutch_fn = lambda_.Function(
            self, "PredictClutchFunction",
            runtime=lambda_.Runtime.PYTHON_3_12,
            handler="predict_clutch.handler",
            code=lambda_.Code.from_asset("./lambda/predict_clutch"),
            memory_size=1024,
            timeout=Duration.seconds(30),
            environment={
                "MODEL_S3_BUCKET": model_asset.s3_bucket_name,
                "MODEL_S3_KEY": model_asset.s3_object_key
            }
        )
        
        # Grant permissions
        matches_bucket.grant_read(extract_windows_fn)
        model_asset.grant_read(predict_clutch_fn)
        clutch_table.grant_write_data(predict_clutch_fn)
        
        # Step Functions state machine
        state_machine = sfn.StateMachine(
            self, "ClutchPipelineStateMachine",
            definition=self.create_pipeline_definition(
                extract_windows_fn,
                predict_clutch_fn
            ),
            logs=sfn.LogOptions(
                destination=logs.LogGroup(self, "StateMachineLogs"),
                level=sfn.LogLevel.ALL
            )
        )
```

### CI/CD Pipeline

```yaml
# .github/workflows/deploy.yml
name: Deploy Clutch Play Module

on:
  push:
    branches: [main]

jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v3
      - uses: actions/setup-python@v4
        with:
          python-version: '3.12'
      - run: pip install -r requirements.txt
      - run: pytest tests/ --cov=lambda/
      
  deploy:
    needs: test
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v3
      - uses: aws-actions/configure-aws-credentials@v2
        with:
          role-to-assume: ${{ secrets.AWS_ROLE_ARN }}
          aws-region: us-east-1
      - run: npm install -g aws-cdk
      - run: pip install -r requirements.txt
      - run: cdk deploy --require-approval never
```

### Environment Configuration

```python
# config.py
import os

class Config:
    ENV = os.getenv("ENV", "dev")
    AWS_REGION = os.getenv("AWS_REGION", "us-east-1")
    
    # S3
    MATCHES_BUCKET = f"riftguru-matches-{ENV}"
    MODELS_BUCKET = f"riftguru-models-{ENV}"
    
    # DynamoDB
    CLUTCH_TABLE = "clutch-moments"
    
    # Bedrock
    BEDROCK_MODEL_ID = "anthropic.claude-3-sonnet-20240229-v1:0"
    BEDROCK_MAX_TOKENS = 200
    
    # ML
    MODEL_VERSION = os.getenv("MODEL_VERSION", "v1.0.0")
    CLUTCH_THRESHOLD = float(os.getenv("CLUTCH_THRESHOLD", "0.75"))
    
    # Performance
    MAX_CLUTCH_MOMENTS_PER_MATCH = 10
    BEDROCK_CONCURRENT_REQUESTS = 5
```

This design provides a scalable, maintainable architecture for the clutch-play module that integrates seamlessly with the existing RiftGuru platform while maintaining low latency and cost efficiency.


## A/B Testing Framework

### Overview

The A/B testing framework enables controlled experiments to compare different Bedrock models (Claude-3 Haiku vs Claude-3 Sonnet) for narrative generation. The system deterministically assigns matches to variants, tracks comprehensive metrics, and provides analytics to support data-driven decisions on cost vs quality tradeoffs.

### Experiment Configuration

Experiments are defined in DynamoDB with the following schema:

```python
@dataclass
class Experiment:
    experiment_id: str  # e.g., "haiku-vs-sonnet-2025-01"
    name: str
    description: str
    status: str  # "active", "paused", "completed"
    start_date: str  # ISO 8601
    end_date: str  # ISO 8601 (optional)
    variant_a: ExperimentVariant
    variant_b: ExperimentVariant
    traffic_split: float  # 0.5 = 50/50 split
    enable_manual_evaluation: bool
    sample_rate: float  # For manual evaluation (e.g., 0.05 = 5%)

@dataclass
class ExperimentVariant:
    variant_id: str  # "variant_a" or "variant_b"
    name: str  # "Claude-3 Haiku" or "Claude-3 Sonnet"
    model_id: str  # Bedrock model identifier
    max_tokens: int
    temperature: float
    cost_per_1k_input_tokens: float
    cost_per_1k_output_tokens: float
```

**Example Configuration:**

```json
{
  "experiment_id": "haiku-vs-sonnet-2025-01",
  "name": "Haiku vs Sonnet Cost Optimization",
  "description": "Compare Claude-3 Haiku and Sonnet for narrative quality and cost",
  "status": "active",
  "start_date": "2025-01-15T00:00:00Z",
  "end_date": null,
  "variant_a": {
    "variant_id": "variant_a",
    "name": "Claude-3 Haiku",
    "model_id": "anthropic.claude-3-haiku-20240307-v1:0",
    "max_tokens": 200,
    "temperature": 0.7,
    "cost_per_1k_input_tokens": 0.00025,
    "cost_per_1k_output_tokens": 0.00125
  },
  "variant_b": {
    "variant_id": "variant_b",
    "name": "Claude-3 Sonnet",
    "model_id": "anthropic.claude-3-sonnet-20240229-v1:0",
    "max_tokens": 200,
    "temperature": 0.7,
    "cost_per_1k_input_tokens": 0.003,
    "cost_per_1k_output_tokens": 0.015
  },
  "traffic_split": 0.5,
  "enable_manual_evaluation": true,
  "sample_rate": 0.05
}
```

### Variant Assignment Logic

Matches are deterministically assigned to variants using a hash-based approach:

```python
import hashlib

def assign_variant(match_id: str, experiment: Experiment) -> ExperimentVariant:
    """
    Deterministically assign a match to variant A or B.
    
    Uses MD5 hash of match_id to ensure:
    - Same match always gets same variant (idempotent)
    - Approximately 50/50 split across population
    - No temporal bias (assignment independent of processing time)
    """
    hash_value = int(hashlib.md5(match_id.encode()).hexdigest(), 16)
    assignment_value = (hash_value % 100) / 100.0
    
    if assignment_value < experiment.traffic_split:
        return experiment.variant_a
    else:
        return experiment.variant_b
```

**Properties:**
- **Deterministic**: Same match_id always maps to same variant
- **Balanced**: Approximately 50/50 split (configurable via traffic_split)
- **Independent**: No correlation with match time, player, or other factors

### Enhanced Narrative Enrichment Lambda

The Narrative Enrichment Lambda is extended to support A/B testing:

```python
import boto3
import json
import hashlib
from datetime import datetime
from typing import Dict, List

bedrock_runtime = boto3.client('bedrock-runtime')
dynamodb = boto3.resource('dynamodb')
experiments_table = dynamodb.Table('experiments')
clutch_table = dynamodb.Table('clutch-moments')

def get_active_experiment() -> Dict:
    """Fetch the currently active experiment configuration."""
    response = experiments_table.query(
        IndexName='status-index',
        KeyConditionExpression='status = :status',
        ExpressionAttributeValues={':status': 'active'},
        Limit=1
    )
    if response['Items']:
        return response['Items'][0]
    return None

def assign_variant(match_id: str, experiment: Dict) -> Dict:
    """Assign match to variant A or B."""
    hash_value = int(hashlib.md5(match_id.encode()).hexdigest(), 16)
    assignment_value = (hash_value % 100) / 100.0
    
    if assignment_value < experiment['traffic_split']:
        return experiment['variant_a']
    else:
        return experiment['variant_b']

def generate_narrative_with_experiment(
    match_id: str,
    clutch_window: Dict,
    player_name: str,
    champion: str
) -> Dict:
    """
    Generate narrative using assigned experiment variant.
    
    Returns:
        {
            "narrative": str,
            "experiment_id": str,
            "variant_id": str,
            "model_id": str,
            "input_tokens": int,
            "output_tokens": int,
            "latency_ms": int,
            "cost_usd": float
        }
    """
    # Get active experiment
    experiment = get_active_experiment()
    
    if experiment is None:
        # No active experiment - use default (Sonnet)
        variant = {
            "variant_id": "default",
            "name": "Claude-3 Sonnet (Default)",
            "model_id": "anthropic.claude-3-sonnet-20240229-v1:0",
            "max_tokens": 200,
            "temperature": 0.7,
            "cost_per_1k_input_tokens": 0.003,
            "cost_per_1k_output_tokens": 0.015
        }
        experiment_id = None
    else:
        # Assign to variant
        variant = assign_variant(match_id, experiment)
        experiment_id = experiment['experiment_id']
    
    # Build prompt
    prompt = build_narrative_prompt(clutch_window, player_name, champion)
    
    # Call Bedrock with variant configuration
    start_time = datetime.now()
    
    response = bedrock_runtime.invoke_model(
        modelId=variant['model_id'],
        body=json.dumps({
            "anthropic_version": "bedrock-2023-05-31",
            "max_tokens": variant['max_tokens'],
            "temperature": variant.get('temperature', 0.7),
            "messages": [
                {"role": "user", "content": prompt}
            ]
        })
    )
    
    end_time = datetime.now()
    latency_ms = int((end_time - start_time).total_seconds() * 1000)
    
    # Parse response
    response_body = json.loads(response['body'].read())
    narrative = response_body['content'][0]['text']
    
    # Extract token usage
    usage = response_body.get('usage', {})
    input_tokens = usage.get('input_tokens', 0)
    output_tokens = usage.get('output_tokens', 0)
    
    # Calculate cost
    cost_usd = (
        (input_tokens / 1000.0) * variant['cost_per_1k_input_tokens'] +
        (output_tokens / 1000.0) * variant['cost_per_1k_output_tokens']
    )
    
    return {
        "narrative": narrative,
        "experiment_id": experiment_id,
        "variant_id": variant['variant_id'],
        "model_id": variant['model_id'],
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "latency_ms": latency_ms,
        "cost_usd": cost_usd
    }

def handler(event, context):
    """Lambda handler for narrative enrichment with A/B testing."""
    match_id = event['match_id']
    clutch_windows = event['clutch_windows']
    player_name = event['player_name']
    
    enriched_moments = []
    
    for window in clutch_windows[:10]:  # Limit to top 10
        champion = window['features'].get('champion', 'Unknown')
        
        # Generate narrative with experiment tracking
        result = generate_narrative_with_experiment(
            match_id=match_id,
            clutch_window=window,
            player_name=player_name,
            champion=champion
        )
        
        # Store in DynamoDB with experiment metadata
        clutch_table.put_item(
            Item={
                "match_id": match_id,
                "start_timestamp": window['start_timestamp'],
                "player_id": event['player_id'],
                "player_name": player_name,
                "champion": champion,
                "impact_score": window['impact_score'],
                "narrative": result['narrative'],
                "features": window['features'],
                "experiment_id": result['experiment_id'],
                "variant_id": result['variant_id'],
                "model_id": result['model_id'],
                "input_tokens": result['input_tokens'],
                "output_tokens": result['output_tokens'],
                "latency_ms": result['latency_ms'],
                "cost_usd": result['cost_usd'],
                "created_at": datetime.utcnow().isoformat()
            }
        )
        
        enriched_moments.append({
            "start_timestamp": window['start_timestamp'],
            "impact_score": window['impact_score'],
            "narrative": result['narrative'],
            "experiment_metadata": {
                "experiment_id": result['experiment_id'],
                "variant_id": result['variant_id'],
                "model_id": result['model_id'],
                "cost_usd": result['cost_usd']
            }
        })
    
    return {
        "match_id": match_id,
        "enriched_clutch_moments": enriched_moments
    }
```

### DynamoDB Schema Updates

**Experiments Table:**

```
Table: experiments
Partition Key: experiment_id (String)

Attributes:
- experiment_id: String
- name: String
- description: String
- status: String
- start_date: String (ISO 8601)
- end_date: String (ISO 8601, nullable)
- variant_a: Map
- variant_b: Map
- traffic_split: Number
- enable_manual_evaluation: Boolean
- sample_rate: Number
- created_at: String (ISO 8601)
- updated_at: String (ISO 8601)

GSI: status-index
Partition Key: status
Sort Key: start_date (descending)
```

**Clutch-Moments Table (Extended):**

```
Table: clutch-moments
Partition Key: match_id (String)
Sort Key: start_timestamp (Number)

New Attributes:
- experiment_id: String (nullable)
- variant_id: String (nullable)
- model_id: String
- input_tokens: Number
- output_tokens: Number
- latency_ms: Number
- cost_usd: Number

GSI: experiment-variant-index
Partition Key: experiment_id
Sort Key: variant_id
```

### Experiment Metrics Aggregation

A separate Lambda function aggregates metrics by experiment and variant:

```python
import boto3
from decimal import Decimal
from typing import Dict, List

dynamodb = boto3.resource('dynamodb')
clutch_table = dynamodb.Table('clutch-moments')
metrics_table = dynamodb.Table('experiment-metrics')

def aggregate_experiment_metrics(experiment_id: str) -> Dict:
    """
    Aggregate metrics for an experiment across both variants.
    
    Returns:
        {
            "experiment_id": str,
            "variant_a_metrics": {...},
            "variant_b_metrics": {...},
            "timestamp": str
        }
    """
    # Query all clutch moments for this experiment
    response = clutch_table.query(
        IndexName='experiment-variant-index',
        KeyConditionExpression='experiment_id = :exp_id',
        ExpressionAttributeValues={':exp_id': experiment_id}
    )
    
    items = response['Items']
    
    # Aggregate by variant
    variant_a_items = [i for i in items if i['variant_id'] == 'variant_a']
    variant_b_items = [i for i in items if i['variant_id'] == 'variant_b']
    
    variant_a_metrics = calculate_variant_metrics(variant_a_items)
    variant_b_metrics = calculate_variant_metrics(variant_b_items)
    
    # Store aggregated metrics
    metrics_table.put_item(
        Item={
            "experiment_id": experiment_id,
            "timestamp": datetime.utcnow().isoformat(),
            "variant_a_metrics": variant_a_metrics,
            "variant_b_metrics": variant_b_metrics
        }
    )
    
    return {
        "experiment_id": experiment_id,
        "variant_a_metrics": variant_a_metrics,
        "variant_b_metrics": variant_b_metrics
    }

def calculate_variant_metrics(items: List[Dict]) -> Dict:
    """Calculate aggregate metrics for a variant."""
    if not items:
        return {
            "sample_size": 0,
            "avg_cost_usd": 0,
            "total_cost_usd": 0,
            "avg_latency_ms": 0,
            "p50_latency_ms": 0,
            "p95_latency_ms": 0,
            "avg_input_tokens": 0,
            "avg_output_tokens": 0,
            "avg_narrative_length": 0
        }
    
    costs = [float(i['cost_usd']) for i in items]
    latencies = [int(i['latency_ms']) for i in items]
    input_tokens = [int(i['input_tokens']) for i in items]
    output_tokens = [int(i['output_tokens']) for i in items]
    narrative_lengths = [len(i['narrative'].split()) for i in items]
    
    # Sort for percentiles
    latencies_sorted = sorted(latencies)
    
    return {
        "sample_size": len(items),
        "avg_cost_usd": sum(costs) / len(costs),
        "total_cost_usd": sum(costs),
        "avg_latency_ms": sum(latencies) / len(latencies),
        "p50_latency_ms": latencies_sorted[len(latencies_sorted) // 2],
        "p95_latency_ms": latencies_sorted[int(len(latencies_sorted) * 0.95)],
        "avg_input_tokens": sum(input_tokens) / len(input_tokens),
        "avg_output_tokens": sum(output_tokens) / len(output_tokens),
        "avg_narrative_length": sum(narrative_lengths) / len(narrative_lengths)
    }
```

### QuickSight Dashboard

The QuickSight dashboard includes experiment comparison visualizations:

**Metrics Displayed:**

1. **Cost Comparison**
   - Bar chart: Average cost per narrative by variant
   - Line chart: Cumulative cost over time by variant
   - KPI: Total cost savings (Variant A vs Variant B)

2. **Latency Comparison**
   - Box plot: Latency distribution by variant
   - Line chart: P50 and P95 latency over time
   - KPI: Average latency difference

3. **Token Usage**
   - Stacked bar chart: Input vs output tokens by variant
   - Scatter plot: Token usage vs narrative length

4. **Sample Size**
   - KPI: Total narratives generated per variant
   - Line chart: Daily narrative volume by variant

**QuickSight Dataset SQL:**

```sql
SELECT 
    experiment_id,
    variant_id,
    model_id,
    COUNT(*) as narrative_count,
    AVG(cost_usd) as avg_cost,
    SUM(cost_usd) as total_cost,
    AVG(latency_ms) as avg_latency,
    APPROX_PERCENTILE(latency_ms, 0.5) as p50_latency,
    APPROX_PERCENTILE(latency_ms, 0.95) as p95_latency,
    AVG(input_tokens) as avg_input_tokens,
    AVG(output_tokens) as avg_output_tokens,
    DATE_TRUNC('day', created_at) as date
FROM clutch_moments
WHERE experiment_id IS NOT NULL
GROUP BY experiment_id, variant_id, model_id, DATE_TRUNC('day', created_at)
ORDER BY date DESC
```

### Manual Quality Evaluation

For experiments with `enable_manual_evaluation: true`, a sample of narratives is stored for human review:

```python
import random

def should_sample_for_evaluation(experiment: Dict) -> bool:
    """Determine if this narrative should be sampled for manual evaluation."""
    if not experiment.get('enable_manual_evaluation', False):
        return False
    
    sample_rate = experiment.get('sample_rate', 0.05)
    return random.random() < sample_rate

def store_evaluation_sample(
    match_id: str,
    clutch_window: Dict,
    narrative: str,
    experiment_id: str,
    variant_id: str
):
    """Store narrative sample in S3 for manual evaluation."""
    s3 = boto3.client('s3')
    
    sample_data = {
        "match_id": match_id,
        "start_timestamp": clutch_window['start_timestamp'],
        "features": clutch_window['features'],
        "narrative": narrative,
        "experiment_id": experiment_id,
        "variant_id": variant_id,
        "sampled_at": datetime.utcnow().isoformat()
    }
    
    key = f"evaluation-samples/{experiment_id}/{variant_id}/{match_id}_{clutch_window['start_timestamp']}.json"
    
    s3.put_object(
        Bucket=os.environ['EVALUATION_BUCKET'],
        Key=key,
        Body=json.dumps(sample_data, indent=2),
        ContentType='application/json'
    )
```

**Evaluation Workflow:**

1. Samples stored in S3: `s3://riftguru-evaluation/samples/{experiment_id}/{variant_id}/`
2. Human evaluators rate narratives on:
   - Accuracy (1-5): Does it correctly describe the clutch moment?
   - Engagement (1-5): Is it compelling and well-written?
   - Relevance (1-5): Does it focus on the most important aspects?
3. Ratings stored in `evaluation-ratings` DynamoDB table
4. Aggregate quality scores computed and displayed in dashboard

### Experiment Lifecycle Management

**Starting an Experiment:**

```python
def create_experiment(config: Dict) -> str:
    """Create and activate a new experiment."""
    experiments_table = dynamodb.Table('experiments')
    
    # Deactivate any existing active experiments
    response = experiments_table.query(
        IndexName='status-index',
        KeyConditionExpression='status = :status',
        ExpressionAttributeValues={':status': 'active'}
    )
    
    for item in response['Items']:
        experiments_table.update_item(
            Key={'experiment_id': item['experiment_id']},
            UpdateExpression='SET status = :paused',
            ExpressionAttributeValues={':paused': 'paused'}
        )
    
    # Create new experiment
    config['status'] = 'active'
    config['created_at'] = datetime.utcnow().isoformat()
    config['updated_at'] = datetime.utcnow().isoformat()
    
    experiments_table.put_item(Item=config)
    
    return config['experiment_id']
```

**Completing an Experiment:**

```python
def complete_experiment(experiment_id: str) -> Dict:
    """Mark experiment as completed and generate final report."""
    experiments_table = dynamodb.Table('experiments')
    
    # Update status
    experiments_table.update_item(
        Key={'experiment_id': experiment_id},
        UpdateExpression='SET status = :completed, end_date = :end_date, updated_at = :updated_at',
        ExpressionAttributeValues={
            ':completed': 'completed',
            ':end_date': datetime.utcnow().isoformat(),
            ':updated_at': datetime.utcnow().isoformat()
        }
    )
    
    # Generate final metrics
    final_metrics = aggregate_experiment_metrics(experiment_id)
    
    # Calculate winner
    variant_a_cost = final_metrics['variant_a_metrics']['avg_cost_usd']
    variant_b_cost = final_metrics['variant_b_metrics']['avg_cost_usd']
    
    cost_savings_pct = ((variant_b_cost - variant_a_cost) / variant_b_cost) * 100
    
    return {
        "experiment_id": experiment_id,
        "status": "completed",
        "final_metrics": final_metrics,
        "cost_savings_pct": cost_savings_pct,
        "recommendation": "variant_a" if variant_a_cost < variant_b_cost else "variant_b"
    }
```

### Configuration Management

Experiments can be managed via:

1. **AWS Console**: Direct DynamoDB table edits
2. **CLI Tool**: Python script for experiment CRUD operations
3. **API**: REST API for programmatic experiment management

**CLI Example:**

```bash
# Create experiment
python manage_experiments.py create \
  --name "Haiku vs Sonnet Q1 2025" \
  --variant-a-model "anthropic.claude-3-haiku-20240307-v1:0" \
  --variant-b-model "anthropic.claude-3-sonnet-20240229-v1:0" \
  --traffic-split 0.5

# List active experiments
python manage_experiments.py list --status active

# Complete experiment
python manage_experiments.py complete --experiment-id haiku-vs-sonnet-2025-01

# View metrics
python manage_experiments.py metrics --experiment-id haiku-vs-sonnet-2025-01
```

This A/B testing framework provides comprehensive experiment management, metrics tracking, and quality evaluation to optimize the cost-quality tradeoff for narrative generation.
