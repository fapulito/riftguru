# A/B Testing Framework for Narrative Generation

## Overview

The RiftGuru Clutch Play module includes a comprehensive A/B testing framework to compare different Bedrock models for narrative generation. This enables data-driven decisions on cost vs quality tradeoffs.

## Key Features

- **Deterministic Assignment**: Matches are consistently assigned to the same variant based on match_id hash
- **Comprehensive Metrics**: Track cost, latency, token usage, and narrative quality
- **Manual Evaluation**: Sample narratives for human quality assessment
- **Real-time Dashboards**: QuickSight visualizations for experiment monitoring
- **Easy Management**: CLI tool for experiment lifecycle management

## Quick Start

### 1. Create an Experiment

Compare Claude-3 Haiku (cost-optimized) vs Claude-3 Sonnet (quality-optimized):

```bash
python scripts/experiment_manager.py create \
  --name "Haiku vs Sonnet Q1 2025" \
  --description "Compare cost and quality for narrative generation" \
  --variant-a-model "anthropic.claude-3-haiku-20240307-v1:0" \
  --variant-a-name "Claude-3 Haiku" \
  --variant-b-model "anthropic.claude-3-sonnet-20240229-v1:0" \
  --variant-b-name "Claude-3 Sonnet" \
  --traffic-split 0.5 \
  --enable-evaluation \
  --sample-rate 0.05 \
  --deactivate-existing
```

This creates an experiment with:
- 50/50 traffic split between variants
- Manual evaluation enabled (5% sample rate)
- Automatic deactivation of existing experiments

### 2. Monitor the Experiment

List active experiments:

```bash
python scripts/experiment_manager.py list --status active
```

Get experiment details:

```bash
python scripts/experiment_manager.py get --experiment-id haiku-vs-sonnet-2025-01
```

View metrics:

```bash
python scripts/experiment_manager.py metrics --experiment-id haiku-vs-sonnet-2025-01
```

### 3. Complete the Experiment

When you have sufficient data, mark the experiment as completed:

```bash
python scripts/experiment_manager.py status \
  --experiment-id haiku-vs-sonnet-2025-01 \
  --status completed
```

## Architecture

### Variant Assignment

Matches are deterministically assigned to variants using MD5 hash:

```python
hash_value = int(hashlib.md5(match_id.encode()).hexdigest(), 16)
assignment_value = (hash_value % 100) / 100.0

if assignment_value < traffic_split:
    return variant_a
else:
    return variant_b
```

**Properties:**
- Same match_id always maps to same variant (idempotent)
- Approximately 50/50 split (configurable)
- No correlation with time, player, or other factors

### Data Flow

```
Match Processing
    ↓
Get Active Experiment
    ↓
Assign Variant (A or B)
    ↓
Generate Narrative with Assigned Model
    ↓
Track Metrics (cost, latency, tokens)
    ↓
Store in DynamoDB with Experiment Metadata
    ↓
[Optional] Sample for Manual Evaluation
```

### DynamoDB Schema

**experiments table:**
```
Partition Key: experiment_id
Attributes:
  - name, description, status
  - start_date, end_date
  - variant_a, variant_b (model configs)
  - traffic_split, enable_manual_evaluation, sample_rate

GSI: status-index (status, start_date)
```

**clutch-moments table (extended):**
```
Partition Key: match_id
Sort Key: start_timestamp
New Attributes:
  - experiment_id, variant_id, model_id
  - input_tokens, output_tokens
  - latency_ms, cost_usd

GSI: experiment-variant-index (experiment_id, variant_id)
```

**experiment-metrics table:**
```
Partition Key: experiment_id
Sort Key: timestamp
Attributes:
  - variant_a_metrics, variant_b_metrics
  - Metrics: sample_size, avg_cost, avg_latency, p50/p95, token usage
```

## Metrics Tracked

### Cost Metrics
- **avg_cost_usd**: Average cost per narrative
- **total_cost_usd**: Total cost for variant
- **cost_per_1k_tokens**: Breakdown by input/output

### Latency Metrics
- **avg_latency_ms**: Mean latency
- **p50_latency_ms**: Median latency
- **p95_latency_ms**: 95th percentile latency

### Token Usage
- **avg_input_tokens**: Average input tokens per request
- **avg_output_tokens**: Average output tokens per response
- **avg_narrative_length**: Average word count

### Quality Metrics (Manual Evaluation)
- **accuracy**: Does it correctly describe the moment? (1-5)
- **engagement**: Is it compelling? (1-5)
- **relevance**: Does it focus on key aspects? (1-5)

## Cost Comparison

### Claude-3 Haiku
- **Input**: $0.25 per 1M tokens
- **Output**: $1.25 per 1M tokens
- **Typical cost per narrative**: ~$0.00004 (150 input + 100 output tokens)
- **Daily cost (10K narratives)**: ~$0.40

### Claude-3 Sonnet
- **Input**: $3.00 per 1M tokens
- **Output**: $15.00 per 1M tokens
- **Typical cost per narrative**: ~$0.0020 (150 input + 100 output tokens)
- **Daily cost (10K narratives)**: ~$20.00

**Potential Savings**: 98% cost reduction with Haiku (if quality is acceptable)

## Manual Evaluation Workflow

### 1. Enable Evaluation

Set `enable_manual_evaluation: true` and `sample_rate: 0.05` in experiment config.

### 2. Samples Stored in S3

Samples are automatically stored in:
```
s3://riftguru-evaluation/evaluation-samples/{experiment_id}/{variant_id}/{match_id}_{timestamp}.json
```

### 3. Review Samples

Download samples for review:

```bash
aws s3 sync s3://riftguru-evaluation/evaluation-samples/haiku-vs-sonnet-2025-01/ ./samples/
```

### 4. Rate Narratives

Create a CSV with ratings:

```csv
match_id,timestamp,variant_id,accuracy,engagement,relevance,notes
NA1_123,720000,variant_a,4,5,4,"Good description, engaging"
NA1_123,750000,variant_b,5,5,5,"Excellent detail and flow"
```

### 5. Upload Ratings

```bash
python scripts/upload_ratings.py --file ratings.csv --experiment-id haiku-vs-sonnet-2025-01
```

### 6. View Quality Metrics

Quality scores are aggregated and displayed in the QuickSight dashboard.

## QuickSight Dashboard

The dashboard includes:

### Cost Comparison
- Bar chart: Average cost per narrative by variant
- Line chart: Cumulative cost over time
- KPI: Total cost savings

### Latency Comparison
- Box plot: Latency distribution
- Line chart: P50/P95 over time
- KPI: Average latency difference

### Token Usage
- Stacked bar: Input vs output tokens
- Scatter: Token usage vs narrative length

### Quality Scores (if manual evaluation enabled)
- Bar chart: Average accuracy/engagement/relevance by variant
- Heatmap: Quality score distribution

## Best Practices

### Experiment Duration
- Run for at least 1,000 narratives per variant (2,000 total)
- Minimum 3-7 days to account for temporal variations
- Monitor daily to catch issues early

### Traffic Split
- Start with 50/50 split for balanced comparison
- Can adjust to 90/10 if one variant is clearly superior (gradual rollout)

### Manual Evaluation
- Sample 5-10% of narratives for quality assessment
- Use multiple evaluators to reduce bias
- Focus on edge cases and diverse match types

### Metrics Interpretation
- **Cost**: Direct comparison, lower is better
- **Latency**: Consider p95 (worst case) not just average
- **Quality**: Requires human judgment, balance with cost

### When to Complete
- Sufficient sample size (>1,000 per variant)
- Clear winner on primary metric (cost or quality)
- Quality scores acceptable for cheaper variant
- Stakeholder alignment on tradeoffs

## Troubleshooting

### No Active Experiment

If no experiment is active, the system defaults to Claude-3 Sonnet:

```python
variant = {
    "variant_id": "default",
    "model_id": "anthropic.claude-3-sonnet-20240229-v1:0",
    ...
}
```

### Metrics Not Updating

Run the metrics aggregation Lambda manually:

```bash
aws lambda invoke \
  --function-name aggregate-metrics \
  --payload '{"experiment_id": "haiku-vs-sonnet-2025-01"}' \
  response.json
```

### Unbalanced Traffic

Check variant assignment distribution:

```sql
SELECT 
    variant_id,
    COUNT(*) as count,
    COUNT(*) * 100.0 / SUM(COUNT(*)) OVER () as percentage
FROM clutch_moments
WHERE experiment_id = 'haiku-vs-sonnet-2025-01'
GROUP BY variant_id
```

Should be approximately 50/50 for `traffic_split: 0.5`.

## CLI Reference

### Create Experiment
```bash
python scripts/experiment_manager.py create \
  --name "Experiment Name" \
  --variant-a-model "model-id-a" \
  --variant-b-model "model-id-b" \
  [--traffic-split 0.5] \
  [--enable-evaluation] \
  [--sample-rate 0.05]
```

### List Experiments
```bash
python scripts/experiment_manager.py list [--status active|paused|completed]
```

### Get Experiment
```bash
python scripts/experiment_manager.py get --experiment-id <id>
```

### Update Status
```bash
python scripts/experiment_manager.py status --experiment-id <id> --status active|paused|completed
```

### View Metrics
```bash
python scripts/experiment_manager.py metrics --experiment-id <id>
```

## Example: Complete Workflow

```bash
# 1. Create experiment
python scripts/experiment_manager.py create \
  --name "Haiku vs Sonnet Cost Test" \
  --variant-a-model "anthropic.claude-3-haiku-20240307-v1:0" \
  --variant-b-model "anthropic.claude-3-sonnet-20240229-v1:0" \
  --enable-evaluation \
  --deactivate-existing

# 2. Let it run for 7 days...

# 3. Check metrics
python scripts/experiment_manager.py metrics --experiment-id haiku-vs-sonnet-2025-01

# Output:
# Variant A (Haiku):
#   - Sample size: 5,234
#   - Avg cost: $0.000042
#   - Avg latency: 287ms
#   - Total cost: $0.22
#
# Variant B (Sonnet):
#   - Sample size: 5,198
#   - Avg cost: $0.002100
#   - Avg latency: 412ms
#   - Total cost: $10.92
#
# Cost Savings (A vs B): +98.0%
# ✓ Variant A is 98.0% cheaper

# 4. Review quality samples
aws s3 sync s3://riftguru-evaluation/evaluation-samples/haiku-vs-sonnet-2025-01/ ./samples/

# 5. If quality is acceptable, complete experiment
python scripts/experiment_manager.py status \
  --experiment-id haiku-vs-sonnet-2025-01 \
  --status completed

# 6. Switch to Haiku as default (update config.py)
BEDROCK_MODEL_ID = "anthropic.claude-3-haiku-20240307-v1:0"
```

## Future Enhancements

- **Multi-armed bandit**: Automatically adjust traffic based on performance
- **Automated quality scoring**: Use LLM-as-judge for quality assessment
- **Cost alerts**: Notify when experiment exceeds budget
- **A/A testing**: Validate assignment randomness
- **Multi-variant**: Support >2 variants simultaneously
