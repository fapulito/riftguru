# Quick Start: A/B Testing

## Goal
Compare Claude-3 Haiku (98% cheaper) vs Claude-3 Sonnet (higher quality) to optimize cost while maintaining acceptable narrative quality.

## 5-Minute Setup

### 1. Deploy Infrastructure
```bash
# Activate virtual environment
.venv\Scripts\activate

# Deploy CDK stack (includes A/B testing tables)
cdk deploy
```

### 2. Create Experiment
```bash
python scripts/experiment_manager.py create \
  --name "Haiku vs Sonnet Cost Test" \
  --variant-a-model "anthropic.claude-3-haiku-20240307-v1:0" \
  --variant-a-name "Claude-3 Haiku" \
  --variant-b-model "anthropic.claude-3-sonnet-20240229-v1:0" \
  --variant-b-name "Claude-3 Sonnet" \
  --traffic-split 0.5 \
  --enable-evaluation \
  --sample-rate 0.05 \
  --deactivate-existing
```

### 3. Process Matches
Your pipeline will automatically:
- Assign each match to variant A or B (deterministic)
- Generate narratives using the assigned model
- Track cost, latency, and token usage
- Sample 5% of narratives for quality review

### 4. Monitor Progress
```bash
# View experiment details
python scripts/experiment_manager.py get --experiment-id <experiment-id>

# Check metrics (after processing some matches)
python scripts/experiment_manager.py metrics --experiment-id <experiment-id>
```

### 5. Review Quality Samples (Optional)
```bash
# Download samples
aws s3 sync s3://riftguru-evaluation/evaluation-samples/<experiment-id>/ ./samples/

# Review narratives manually
# Rate on accuracy, engagement, relevance (1-5 scale)
```

### 6. Complete Experiment
```bash
# After 1,000+ narratives per variant
python scripts/experiment_manager.py status \
  --experiment-id <experiment-id> \
  --status completed
```

## Expected Results

### Cost Comparison
- **Haiku**: ~$0.00004 per narrative
- **Sonnet**: ~$0.0020 per narrative
- **Savings**: 98% cost reduction with Haiku

### Daily Cost (10,000 narratives)
- **Haiku**: ~$0.40/day ($12/month)
- **Sonnet**: ~$20/day ($600/month)
- **Annual Savings**: ~$7,056 if Haiku quality is acceptable

### Decision Criteria
- If Haiku quality scores ≥ 4.0/5.0 → Switch to Haiku
- If Haiku quality scores < 3.5/5.0 → Keep Sonnet
- If Haiku quality scores 3.5-4.0 → Consider hybrid approach

## Cost Calculator

Estimate costs for your specific usage:

```bash
python scripts/cost_calculator.py \
  --narratives-per-day 10000 \
  --input-tokens 150 \
  --output-tokens 100
```

Output:
```
BEDROCK MODEL COST COMPARISON
================================================================================

Assumptions:
  - Narratives per day: 10,000
  - Input tokens per narrative: 150
  - Output tokens per narrative: 100
  - Total tokens per narrative: 250

Model                     Cost/Narrative  Daily Cost      Monthly Cost
--------------------------------------------------------------------------------
Claude-3 Haiku            $0.000163       $1.63           $48.75
Claude-3 Sonnet           $0.001950       $19.50          $585.00
Claude-3 Opus             $0.009750       $97.50          $2,925.00

COST SAVINGS ANALYSIS
================================================================================

Claude-3 Haiku vs Claude-3 Sonnet:
  Daily savings: $17.88 (91.7%)
  Monthly savings: $536.25
  Annual savings: $6,435.00

Claude-3 Haiku vs Claude-3 Opus:
  Daily savings: $95.88 (98.3%)
  Monthly savings: $2,876.25
  Annual savings: $34,515.00
```

## Troubleshooting

### No metrics showing
```bash
# Manually trigger metrics aggregation
aws lambda invoke \
  --function-name aggregate-metrics \
  --payload '{"experiment_id": "<experiment-id>"}' \
  response.json
```

### Check variant distribution
Should be ~50/50 split:
```sql
SELECT variant_id, COUNT(*) 
FROM clutch_moments 
WHERE experiment_id = '<experiment-id>' 
GROUP BY variant_id
```

### View recent narratives
```bash
aws dynamodb query \
  --table-name clutch-moments \
  --index-name experiment-variant-index \
  --key-condition-expression "experiment_id = :exp_id" \
  --expression-attribute-values '{":exp_id":{"S":"<experiment-id>"}}' \
  --limit 10
```

## Best Practices

1. **Run for 7+ days** to account for temporal variations
2. **Collect 1,000+ samples per variant** for statistical significance
3. **Review quality samples** before making final decision
4. **Monitor p95 latency** not just average
5. **Consider hybrid approach** (Haiku for simple moments, Sonnet for complex)

## Next Steps

After completing your first experiment:
1. Update `config.py` with winning model as default
2. Run follow-up experiments with different parameters
3. Set up automated quality scoring (LLM-as-judge)
4. Configure CloudWatch alarms for cost overruns
5. Create QuickSight dashboard for real-time monitoring

## Support

- Full documentation: [AB_TESTING.md](AB_TESTING.md)
- Infrastructure details: [INFRASTRUCTURE.md](INFRASTRUCTURE.md)
- CLI reference: `python scripts/experiment_manager.py --help`
