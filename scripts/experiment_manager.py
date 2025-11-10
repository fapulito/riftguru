#!/usr/bin/env python3
"""
Experiment Manager CLI for A/B Testing

Manages experiment lifecycle: create, list, pause, resume, complete.
"""
import argparse
import boto3
import json
import sys
from datetime import datetime
from typing import Dict, Optional
from decimal import Decimal


dynamodb = boto3.resource('dynamodb')
experiments_table = dynamodb.Table('experiments')


class DecimalEncoder(json.JSONEncoder):
    """JSON encoder for Decimal types."""
    def default(self, obj):
        if isinstance(obj, Decimal):
            return float(obj)
        return super(DecimalEncoder, self).default(obj)


def create_experiment(args) -> str:
    """Create a new experiment."""
    experiment_id = args.experiment_id or f"experiment-{datetime.utcnow().strftime('%Y%m%d-%H%M%S')}"
    
    # Get pricing from config
    from config import Config
    pricing = Config.BEDROCK_PRICING
    
    variant_a_pricing = pricing.get(args.variant_a_model, {"input": 0, "output": 0})
    variant_b_pricing = pricing.get(args.variant_b_model, {"input": 0, "output": 0})
    
    experiment = {
        "experiment_id": experiment_id,
        "name": args.name,
        "description": args.description or "",
        "status": "active",
        "start_date": datetime.utcnow().isoformat(),
        "end_date": None,
        "variant_a": {
            "variant_id": "variant_a",
            "name": args.variant_a_name or "Variant A",
            "model_id": args.variant_a_model,
            "max_tokens": args.max_tokens,
            "temperature": args.temperature,
            "cost_per_1k_input_tokens": Decimal(str(variant_a_pricing["input"])),
            "cost_per_1k_output_tokens": Decimal(str(variant_a_pricing["output"]))
        },
        "variant_b": {
            "variant_id": "variant_b",
            "name": args.variant_b_name or "Variant B",
            "model_id": args.variant_b_model,
            "max_tokens": args.max_tokens,
            "temperature": args.temperature,
            "cost_per_1k_input_tokens": Decimal(str(variant_b_pricing["input"])),
            "cost_per_1k_output_tokens": Decimal(str(variant_b_pricing["output"]))
        },
        "traffic_split": Decimal(str(args.traffic_split)),
        "enable_manual_evaluation": args.enable_evaluation,
        "sample_rate": Decimal(str(args.sample_rate)),
        "created_at": datetime.utcnow().isoformat(),
        "updated_at": datetime.utcnow().isoformat()
    }
    
    # Deactivate existing active experiments if requested
    if args.deactivate_existing:
        response = experiments_table.query(
            IndexName='status-index',
            KeyConditionExpression='#status = :status',
            ExpressionAttributeNames={'#status': 'status'},
            ExpressionAttributeValues={':status': 'active'}
        )
        
        for item in response['Items']:
            experiments_table.update_item(
                Key={'experiment_id': item['experiment_id']},
                UpdateExpression='SET #status = :paused, updated_at = :updated_at',
                ExpressionAttributeNames={'#status': 'status'},
                ExpressionAttributeValues={
                    ':paused': 'paused',
                    ':updated_at': datetime.utcnow().isoformat()
                }
            )
            print(f"Paused existing experiment: {item['experiment_id']}")
    
    # Create experiment
    experiments_table.put_item(Item=experiment)
    
    print(f"Created experiment: {experiment_id}")
    print(json.dumps(experiment, indent=2, cls=DecimalEncoder))
    
    return experiment_id


def list_experiments(args):
    """List experiments by status."""
    if args.status:
        response = experiments_table.query(
            IndexName='status-index',
            KeyConditionExpression='#status = :status',
            ExpressionAttributeNames={'#status': 'status'},
            ExpressionAttributeValues={':status': args.status},
            ScanIndexForward=False
        )
    else:
        response = experiments_table.scan()
    
    experiments = response['Items']
    
    if not experiments:
        print(f"No experiments found{' with status: ' + args.status if args.status else ''}")
        return
    
    print(f"Found {len(experiments)} experiment(s):\n")
    
    for exp in experiments:
        print(f"ID: {exp['experiment_id']}")
        print(f"Name: {exp['name']}")
        print(f"Status: {exp['status']}")
        print(f"Start Date: {exp['start_date']}")
        print(f"Variant A: {exp['variant_a']['name']} ({exp['variant_a']['model_id']})")
        print(f"Variant B: {exp['variant_b']['name']} ({exp['variant_b']['model_id']})")
        print("-" * 80)


def get_experiment(args):
    """Get experiment details."""
    response = experiments_table.get_item(
        Key={'experiment_id': args.experiment_id}
    )
    
    if 'Item' not in response:
        print(f"Experiment not found: {args.experiment_id}")
        sys.exit(1)
    
    experiment = response['Item']
    print(json.dumps(experiment, indent=2, cls=DecimalEncoder))


def update_status(args):
    """Update experiment status."""
    valid_statuses = ['active', 'paused', 'completed']
    
    if args.status not in valid_statuses:
        print(f"Invalid status. Must be one of: {', '.join(valid_statuses)}")
        sys.exit(1)
    
    update_expr = 'SET #status = :status, updated_at = :updated_at'
    expr_values = {
        ':status': args.status,
        ':updated_at': datetime.utcnow().isoformat()
    }
    
    if args.status == 'completed':
        update_expr += ', end_date = :end_date'
        expr_values[':end_date'] = datetime.utcnow().isoformat()
    
    experiments_table.update_item(
        Key={'experiment_id': args.experiment_id},
        UpdateExpression=update_expr,
        ExpressionAttributeNames={'#status': 'status'},
        ExpressionAttributeValues=expr_values
    )
    
    print(f"Updated experiment {args.experiment_id} status to: {args.status}")


def get_metrics(args):
    """Get experiment metrics."""
    metrics_table = dynamodb.Table('experiment-metrics')
    
    response = metrics_table.query(
        KeyConditionExpression='experiment_id = :exp_id',
        ExpressionAttributeValues={':exp_id': args.experiment_id},
        ScanIndexForward=False,
        Limit=1
    )
    
    if not response['Items']:
        print(f"No metrics found for experiment: {args.experiment_id}")
        print("Metrics may not be available yet. Try running the metrics aggregation Lambda.")
        return
    
    metrics = response['Items'][0]
    
    print(f"Experiment Metrics: {args.experiment_id}")
    print(f"Timestamp: {metrics['timestamp']}\n")
    
    print("Variant A:")
    print(json.dumps(metrics['variant_a_metrics'], indent=2, cls=DecimalEncoder))
    
    print("\nVariant B:")
    print(json.dumps(metrics['variant_b_metrics'], indent=2, cls=DecimalEncoder))
    
    # Calculate comparison
    if metrics['variant_a_metrics']['sample_size'] > 0 and metrics['variant_b_metrics']['sample_size'] > 0:
        cost_a = float(metrics['variant_a_metrics']['avg_cost_usd'])
        cost_b = float(metrics['variant_b_metrics']['avg_cost_usd'])
        cost_diff_pct = ((cost_b - cost_a) / cost_b) * 100
        
        latency_a = float(metrics['variant_a_metrics']['avg_latency_ms'])
        latency_b = float(metrics['variant_b_metrics']['avg_latency_ms'])
        latency_diff_pct = ((latency_b - latency_a) / latency_b) * 100
        
        print("\n" + "=" * 80)
        print("COMPARISON:")
        print(f"Cost Savings (A vs B): {cost_diff_pct:+.2f}%")
        print(f"Latency Difference (A vs B): {latency_diff_pct:+.2f}%")
        
        if cost_a < cost_b:
            print(f"\n✓ Variant A is {abs(cost_diff_pct):.2f}% cheaper")
        else:
            print(f"\n✓ Variant B is {abs(cost_diff_pct):.2f}% cheaper")


def main():
    parser = argparse.ArgumentParser(description='Manage A/B test experiments')
    subparsers = parser.add_subparsers(dest='command', help='Command to execute')
    
    # Create experiment
    create_parser = subparsers.add_parser('create', help='Create a new experiment')
    create_parser.add_argument('--experiment-id', help='Experiment ID (auto-generated if not provided)')
    create_parser.add_argument('--name', required=True, help='Experiment name')
    create_parser.add_argument('--description', help='Experiment description')
    create_parser.add_argument('--variant-a-model', required=True, help='Variant A model ID')
    create_parser.add_argument('--variant-a-name', help='Variant A name')
    create_parser.add_argument('--variant-b-model', required=True, help='Variant B model ID')
    create_parser.add_argument('--variant-b-name', help='Variant B name')
    create_parser.add_argument('--traffic-split', type=float, default=0.5, help='Traffic split (0.0-1.0)')
    create_parser.add_argument('--max-tokens', type=int, default=200, help='Max tokens for generation')
    create_parser.add_argument('--temperature', type=float, default=0.7, help='Temperature for generation')
    create_parser.add_argument('--enable-evaluation', action='store_true', help='Enable manual evaluation')
    create_parser.add_argument('--sample-rate', type=float, default=0.05, help='Sample rate for evaluation')
    create_parser.add_argument('--deactivate-existing', action='store_true', help='Deactivate existing active experiments')
    
    # List experiments
    list_parser = subparsers.add_parser('list', help='List experiments')
    list_parser.add_argument('--status', choices=['active', 'paused', 'completed'], help='Filter by status')
    
    # Get experiment
    get_parser = subparsers.add_parser('get', help='Get experiment details')
    get_parser.add_argument('--experiment-id', required=True, help='Experiment ID')
    
    # Update status
    status_parser = subparsers.add_parser('status', help='Update experiment status')
    status_parser.add_argument('--experiment-id', required=True, help='Experiment ID')
    status_parser.add_argument('--status', required=True, choices=['active', 'paused', 'completed'], help='New status')
    
    # Get metrics
    metrics_parser = subparsers.add_parser('metrics', help='Get experiment metrics')
    metrics_parser.add_argument('--experiment-id', required=True, help='Experiment ID')
    
    args = parser.parse_args()
    
    if not args.command:
        parser.print_help()
        sys.exit(1)
    
    if args.command == 'create':
        create_experiment(args)
    elif args.command == 'list':
        list_experiments(args)
    elif args.command == 'get':
        get_experiment(args)
    elif args.command == 'status':
        update_status(args)
    elif args.command == 'metrics':
        get_metrics(args)


if __name__ == '__main__':
    main()
