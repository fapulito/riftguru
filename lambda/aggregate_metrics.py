"""
Experiment Metrics Aggregation Lambda

Aggregates metrics for A/B test experiments by querying clutch moments
and computing statistics by variant.
"""
import boto3
import json
import os
from datetime import datetime
from decimal import Decimal
from typing import Dict, List


dynamodb = boto3.resource('dynamodb')
clutch_table = dynamodb.Table(os.environ.get('CLUTCH_TABLE', 'clutch-moments'))
metrics_table = dynamodb.Table(os.environ.get('EXPERIMENT_METRICS_TABLE', 'experiment-metrics'))


def calculate_variant_metrics(items: List[Dict]) -> Dict:
    """Calculate aggregate metrics for a variant."""
    if not items:
        return {
            "sample_size": 0,
            "avg_cost_usd": Decimal("0"),
            "total_cost_usd": Decimal("0"),
            "avg_latency_ms": Decimal("0"),
            "p50_latency_ms": 0,
            "p95_latency_ms": 0,
            "avg_input_tokens": Decimal("0"),
            "avg_output_tokens": Decimal("0"),
            "avg_narrative_length": Decimal("0")
        }
    
    costs = [Decimal(str(i.get('cost_usd', 0))) for i in items]
    latencies = [int(i.get('latency_ms', 0)) for i in items]
    input_tokens = [int(i.get('input_tokens', 0)) for i in items]
    output_tokens = [int(i.get('output_tokens', 0)) for i in items]
    narrative_lengths = [len(i.get('narrative', '').split()) for i in items]
    
    # Sort for percentiles
    latencies_sorted = sorted(latencies)
    
    # Calculate percentiles
    p50_idx = len(latencies_sorted) // 2
    p95_idx = int(len(latencies_sorted) * 0.95)
    
    return {
        "sample_size": len(items),
        "avg_cost_usd": sum(costs) / len(costs) if costs else Decimal("0"),
        "total_cost_usd": sum(costs),
        "avg_latency_ms": Decimal(str(sum(latencies) / len(latencies))) if latencies else Decimal("0"),
        "p50_latency_ms": latencies_sorted[p50_idx] if latencies_sorted else 0,
        "p95_latency_ms": latencies_sorted[p95_idx] if latencies_sorted else 0,
        "avg_input_tokens": Decimal(str(sum(input_tokens) / len(input_tokens))) if input_tokens else Decimal("0"),
        "avg_output_tokens": Decimal(str(sum(output_tokens) / len(output_tokens))) if output_tokens else Decimal("0"),
        "avg_narrative_length": Decimal(str(sum(narrative_lengths) / len(narrative_lengths))) if narrative_lengths else Decimal("0")
    }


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
    print(f"Aggregating metrics for experiment: {experiment_id}")
    
    # Query all clutch moments for this experiment
    items = []
    last_evaluated_key = None
    
    while True:
        query_params = {
            'IndexName': 'experiment-variant-index',
            'KeyConditionExpression': 'experiment_id = :exp_id',
            'ExpressionAttributeValues': {':exp_id': experiment_id}
        }
        
        if last_evaluated_key:
            query_params['ExclusiveStartKey'] = last_evaluated_key
        
        response = clutch_table.query(**query_params)
        items.extend(response['Items'])
        
        last_evaluated_key = response.get('LastEvaluatedKey')
        if not last_evaluated_key:
            break
    
    print(f"Found {len(items)} clutch moments for experiment {experiment_id}")
    
    # Aggregate by variant
    variant_a_items = [i for i in items if i.get('variant_id') == 'variant_a']
    variant_b_items = [i for i in items if i.get('variant_id') == 'variant_b']
    
    print(f"Variant A: {len(variant_a_items)} items")
    print(f"Variant B: {len(variant_b_items)} items")
    
    variant_a_metrics = calculate_variant_metrics(variant_a_items)
    variant_b_metrics = calculate_variant_metrics(variant_b_items)
    
    # Store aggregated metrics
    timestamp = datetime.utcnow().isoformat()
    
    metrics_table.put_item(
        Item={
            "experiment_id": experiment_id,
            "timestamp": timestamp,
            "variant_a_metrics": variant_a_metrics,
            "variant_b_metrics": variant_b_metrics
        }
    )
    
    print(f"Stored metrics for experiment {experiment_id}")
    
    return {
        "experiment_id": experiment_id,
        "timestamp": timestamp,
        "variant_a_metrics": variant_a_metrics,
        "variant_b_metrics": variant_b_metrics
    }


def handler(event, context):
    """
    Lambda handler for experiment metrics aggregation.
    
    Input:
        {
            "experiment_id": str  # Optional - if not provided, aggregates all active experiments
        }
    
    Output:
        {
            "aggregated_experiments": [...]
        }
    """
    experiment_id = event.get('experiment_id')
    
    if experiment_id:
        # Aggregate specific experiment
        result = aggregate_experiment_metrics(experiment_id)
        return {
            "aggregated_experiments": [result]
        }
    else:
        # Aggregate all active experiments
        experiments_table = dynamodb.Table(os.environ.get('EXPERIMENTS_TABLE', 'experiments'))
        
        response = experiments_table.query(
            IndexName='status-index',
            KeyConditionExpression='#status = :status',
            ExpressionAttributeNames={'#status': 'status'},
            ExpressionAttributeValues={':status': 'active'}
        )
        
        results = []
        for exp in response['Items']:
            result = aggregate_experiment_metrics(exp['experiment_id'])
            results.append(result)
        
        return {
            "aggregated_experiments": results
        }
