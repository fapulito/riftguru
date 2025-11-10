# RiftGuru Architecture Flow

## Complete Data Flow Diagram

```
┌─────────────────────────────────────────────────────────────────────┐
│                         RIOT GAMES API                               │
│                    (Match Data + Timelines)                          │
└────────────────────────────┬────────────────────────────────────────┘
                             │
                             │ 1. Fetch Matches
                             │    (scripts/collect_match_data.py)
                             ↓
┌─────────────────────────────────────────────────────────────────────┐
│                      S3: riftguru-matches-prod                       │
│                         /raw/*.json                                  │
│                   (Match data with timelines)                        │
└────────────────────────────┬────────────────────────────────────────┘
                             │
                             │ 2. Extract Windows
                             │    (scripts/extract_all_windows.py)
                             ↓
┌─────────────────────────────────────────────────────────────────────┐
│                  Local: data/unlabeled_windows.json                  │
│              (30-second windows with features)                       │
└────────────────────────────┬────────────────────────────────────────┘
                             │
                             │ 3. Manual Labeling
                             │    (scripts/label_windows.py)
                             │    Goal: 5000+ labeled windows
                             ↓
┌─────────────────────────────────────────────────────────────────────┐
│                   Local: data/labeled_windows.json                   │
│                  (Windows with clutch labels)                        │
└────────────────────────────┬────────────────────────────────────────┘
                             │
                             │ 4. Upload Training Data
                             │    (aws s3 cp)
                             ↓
┌─────────────────────────────────────────────────────────────────────┐
│                S3: riftguru-training-data-prod                       │
│                  /training-windows/*.json                            │
└────────────────────────────┬────────────────────────────────────────┘
                             │
                             │ 5. Prepare Training Data
                             │    (scripts/prepare_training_data.py)
                             ↓
┌─────────────────────────────────────────────────────────────────────┐
│                   Local: data/match_windows.csv                      │
│                    (CSV with features + labels)                      │
└────────────────────────────┬────────────────────────────────────────┘
                             │
                             │ 6. Train Model
                             │    (scripts/train_model.py)
                             │    Requirement: AUC ≥ 0.80
                             ↓
┌─────────────────────────────────────────────────────────────────────┐
│                   Local: models/clutch_lgbm.txt                      │
│                      (Trained LightGBM model)                        │
└────────────────────────────┬────────────────────────────────────────┘
                             │
                             │ 7. Upload Model
                             │    (scripts/upload_model_to_s3.py)
                             ↓
┌─────────────────────────────────────────────────────────────────────┐
│                   S3: riftguru-models-prod                           │
│                  /models/clutch_lgbm_v1.0.0.pkl                      │
└────────────────────────────┬────────────────────────────────────────┘
                             │
                             │ 8. Deploy Infrastructure
                             │    (cdk deploy)
                             ↓
┌─────────────────────────────────────────────────────────────────────┐
│                        AWS INFRASTRUCTURE                            │
│  ┌────────────────────────────────────────────────────────────┐    │
│  │  Lambda Functions:                                          │    │
│  │  - fetch_matches                                            │    │
│  │  - extract_windows                                          │    │
│  │  - predict_clutch                                           │    │
│  │  - enrich_narratives                                        │    │
│  │  - store_clutch_moments                                     │    │
│  └────────────────────────────────────────────────────────────┘    │
│  ┌────────────────────────────────────────────────────────────┐    │
│  │  Step Functions State Machine                               │    │
│  │  (Orchestrates the pipeline)                                │    │
│  └────────────────────────────────────────────────────────────┘    │
│  ┌────────────────────────────────────────────────────────────┐    │
│  │  DynamoDB Tables:                                           │    │
│  │  - clutch-moments-prod                                      │    │
│  │  - experiments-prod                                         │    │
│  │  - experiment-metrics-prod                                  │    │
│  └────────────────────────────────────────────────────────────┘    │
└─────────────────────────────────────────────────────────────────────┘
                             │
                             │ 9. Run Production Pipeline
                             │    (aws stepfunctions start-execution)
                             ↓
┌─────────────────────────────────────────────────────────────────────┐
│                    PRODUCTION PIPELINE FLOW                          │
│                                                                      │
│  User Request                                                        │
│       ↓                                                              │
│  [Fetch Matches] → Get match IDs from Riot API                      │
│       ↓                                                              │
│  [Extract Windows] → Parse timelines, extract features              │
│       ↓                                                              │
│  [Predict Clutch] → Score windows with ML model                     │
│       ↓                                                              │
│  [Enrich Narratives] → Generate text with Bedrock                   │
│       ↓                                                              │
│  [Store Results] → Save to DynamoDB                                 │
│       ↓                                                              │
│  Results Available                                                   │
└─────────────────────────────────────────────────────────────────────┘
```

## Detailed Pipeline Steps

### Step 1: Fetch Matches
```
Input:  summoner_name, platform, date_range
Process: Call Riot API → Get match IDs → Get match details
Output: Match JSONs in S3 (with timeline data)
```

### Step 2: Extract Windows
```
Input:  Match JSON from S3
Process: Parse timeline → Create 30s windows → Extract 9 features
Output: Windows with features (kill_count, damage, objectives, etc.)
```

### Step 3: Predict Clutch
```
Input:  Windows with features
Process: Load LightGBM model → Score each window → Filter by threshold
Output: Clutch windows with impact_score ≥ 0.75
```

### Step 4: Enrich Narratives
```
Input:  Clutch windows
Process: Build prompt → Call Bedrock Claude → Generate narrative
Output: Clutch moments with human-readable descriptions
```

### Step 5: Store Results
```
Input:  Enriched clutch moments
Process: Convert to DynamoDB format → Write to table
Output: Queryable clutch moments in DynamoDB
```

## Feature Engineering Pipeline

```
Raw Timeline Data
       ↓
┌──────────────────────────────────────┐
│  30-Second Sliding Window            │
│  (30000ms window, 30000ms step)      │
└──────────────────────────────────────┘
       ↓
┌──────────────────────────────────────┐
│  Extract 9 Features:                 │
│  1. kill_count                       │
│  2. death_count                      │
│  3. damage_taken                     │
│  4. damage_received                  │
│  5. objective_flag                   │
│  6. crowd_control_time               │
│  7. position_score                   │
│  8. role_score                       │
│  9. team_tactic                      │
└──────────────────────────────────────┘
       ↓
┌──────────────────────────────────────┐
│  Rule-Based Filter:                  │
│  - kill_count ≥ 3 OR                 │
│  - objective_flag = 1 OR             │
│  - crowd_control_time ≥ 5s           │
└──────────────────────────────────────┘
       ↓
   Clutch Candidates
```

## ML Model Pipeline

```
Training Data (5000+ labeled windows)
       ↓
┌──────────────────────────────────────┐
│  Train/Val Split (80/20)             │
└──────────────────────────────────────┘
       ↓
┌──────────────────────────────────────┐
│  LightGBM Binary Classifier          │
│  - learning_rate: 0.05               │
│  - num_leaves: 31                    │
│  - early_stopping: 30 rounds         │
└──────────────────────────────────────┘
       ↓
┌──────────────────────────────────────┐
│  Validation                          │
│  Requirement: AUC ≥ 0.80             │
└──────────────────────────────────────┘
       ↓
┌──────────────────────────────────────┐
│  Serialize to Pickle                 │
│  Upload to S3                        │
└──────────────────────────────────────┘
       ↓
   Production Model
```

## Error Handling Flow

```
Lambda Execution
       ↓
   Try Block
       ↓
   ┌─────────────────┐
   │  Process Data   │
   └─────────────────┘
       │
       ├─ Success → Return result
       │
       └─ Exception
            ↓
   ┌─────────────────────────────┐
   │  Structured Error Handler   │
   │  - Map to error code        │
   │  - Log to CloudWatch        │
   │  - Return error response    │
   └─────────────────────────────┘
            ↓
   ┌─────────────────────────────┐
   │  Batch Processing           │
   │  - Continue with next item  │
   │  - Aggregate errors         │
   │  - Return partial results   │
   └─────────────────────────────┘
```

## Monitoring & Observability

```
┌─────────────────────────────────────────────────────────────┐
│                      CloudWatch Metrics                      │
├─────────────────────────────────────────────────────────────┤
│  - ClutchPredictionLatency                                  │
│  - ClutchWindowsDetected                                    │
│  - ClutchDetectionRate                                      │
│  - NarrativeEnrichmentLatency                               │
│  - NarrativesGenerated                                      │
│  - FallbackNarrativeUsed                                    │
└─────────────────────────────────────────────────────────────┘
                             ↓
┌─────────────────────────────────────────────────────────────┐
│                     CloudWatch Alarms                        │
├─────────────────────────────────────────────────────────────┤
│  - Error rate > 5% over 5 minutes                           │
│  - Avg impact_score deviation > 0.15                        │
│  - P99 latency > 10 seconds                                 │
│  - Bedrock 429 errors > 10 in 1 minute                      │
└─────────────────────────────────────────────────────────────┘
                             ↓
┌─────────────────────────────────────────────────────────────┐
│                      SNS Notifications                       │
│                    (Alert on threshold)                      │
└─────────────────────────────────────────────────────────────┘
```

## Data Flow Summary

1. **Collection**: Riot API → S3 (raw matches)
2. **Labeling**: S3 → Local → Manual labels → S3 (training data)
3. **Training**: S3 → Local → Train model → S3 (model)
4. **Deployment**: CDK → AWS (infrastructure)
5. **Production**: User → Step Functions → Lambdas → DynamoDB

## Key Files

| Phase | Script | Purpose |
|-------|--------|---------|
| Collection | `scripts/collect_match_data.py` | Fetch matches from Riot API |
| Labeling | `scripts/extract_all_windows.py` | Extract windows for labeling |
| Labeling | `scripts/label_windows.py` | Interactive labeling tool |
| Training | `scripts/prepare_training_data.py` | Convert JSON to CSV |
| Training | `scripts/train_model.py` | Train LightGBM model |
| Training | `scripts/evaluate_model.py` | Evaluate model performance |
| Training | `scripts/upload_model_to_s3.py` | Upload model to S3 |
| Deployment | `app.py` | CDK app entry point |
| Deployment | `clutch_play_stack.py` | CDK stack definition |
| Production | Lambda handlers | Process pipeline steps |

## Time Estimates

| Phase | Time | Effort |
|-------|------|--------|
| Setup | 30 min | Low |
| Data Collection | 2-4 hours | Medium |
| Data Labeling | 10-20 hours | High |
| ML Training | 30 min | Low |
| Deployment | 10 min | Low |
| Testing | 1 hour | Medium |
| **Total** | **15-26 hours** | **Medium-High** |

Most time is spent on data labeling (manual process).
