#!/usr/bin/env python3
"""
Cost Calculator for Bedrock Models

Estimates daily and monthly costs for different Bedrock models
based on expected narrative generation volume.
"""
import argparse
from typing import Dict


# Bedrock pricing per 1K tokens (as of 2025)
BEDROCK_PRICING = {
    "anthropic.claude-3-haiku-20240307-v1:0": {
        "name": "Claude-3 Haiku",
        "input": 0.00025,
        "output": 0.00125
    },
    "anthropic.claude-3-sonnet-20240229-v1:0": {
        "name": "Claude-3 Sonnet",
        "input": 0.003,
        "output": 0.015
    },
    "anthropic.claude-3-opus-20240229-v1:0": {
        "name": "Claude-3 Opus",
        "input": 0.015,
        "output": 0.075
    }
}


def calculate_cost_per_narrative(
    model_id: str,
    input_tokens: int,
    output_tokens: int
) -> float:
    """Calculate cost for a single narrative generation."""
    pricing = BEDROCK_PRICING.get(model_id)
    
    if not pricing:
        raise ValueError(f"Unknown model: {model_id}")
    
    input_cost = (input_tokens / 1000.0) * pricing["input"]
    output_cost = (output_tokens / 1000.0) * pricing["output"]
    
    return input_cost + output_cost


def calculate_daily_cost(
    model_id: str,
    narratives_per_day: int,
    input_tokens: int,
    output_tokens: int
) -> Dict:
    """Calculate daily cost breakdown."""
    cost_per_narrative = calculate_cost_per_narrative(model_id, input_tokens, output_tokens)
    daily_cost = cost_per_narrative * narratives_per_day
    monthly_cost = daily_cost * 30
    
    pricing = BEDROCK_PRICING[model_id]
    
    return {
        "model_id": model_id,
        "model_name": pricing["name"],
        "narratives_per_day": narratives_per_day,
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "cost_per_narrative": cost_per_narrative,
        "daily_cost": daily_cost,
        "monthly_cost": monthly_cost
    }


def compare_models(
    narratives_per_day: int,
    input_tokens: int,
    output_tokens: int
):
    """Compare costs across all available models."""
    print("=" * 80)
    print("BEDROCK MODEL COST COMPARISON")
    print("=" * 80)
    print(f"\nAssumptions:")
    print(f"  - Narratives per day: {narratives_per_day:,}")
    print(f"  - Input tokens per narrative: {input_tokens}")
    print(f"  - Output tokens per narrative: {output_tokens}")
    print(f"  - Total tokens per narrative: {input_tokens + output_tokens}")
    print()
    
    results = []
    
    for model_id in BEDROCK_PRICING.keys():
        result = calculate_daily_cost(model_id, narratives_per_day, input_tokens, output_tokens)
        results.append(result)
    
    # Sort by daily cost
    results.sort(key=lambda x: x['daily_cost'])
    
    print(f"{'Model':<25} {'Cost/Narrative':<15} {'Daily Cost':<15} {'Monthly Cost':<15}")
    print("-" * 80)
    
    for result in results:
        print(f"{result['model_name']:<25} ${result['cost_per_narrative']:<14.6f} ${result['daily_cost']:<14.2f} ${result['monthly_cost']:<14.2f}")
    
    # Calculate savings
    print()
    print("=" * 80)
    print("COST SAVINGS ANALYSIS")
    print("=" * 80)
    
    cheapest = results[0]
    
    for result in results[1:]:
        savings_per_day = result['daily_cost'] - cheapest['daily_cost']
        savings_per_month = result['monthly_cost'] - cheapest['monthly_cost']
        savings_pct = ((result['daily_cost'] - cheapest['daily_cost']) / result['daily_cost']) * 100
        
        print(f"\n{cheapest['model_name']} vs {result['model_name']}:")
        print(f"  Daily savings: ${savings_per_day:.2f} ({savings_pct:.1f}%)")
        print(f"  Monthly savings: ${savings_per_month:.2f}")
        print(f"  Annual savings: ${savings_per_month * 12:.2f}")


def main():
    parser = argparse.ArgumentParser(description='Calculate Bedrock model costs')
    parser.add_argument('--narratives-per-day', type=int, default=10000,
                        help='Number of narratives generated per day (default: 10000)')
    parser.add_argument('--input-tokens', type=int, default=150,
                        help='Average input tokens per narrative (default: 150)')
    parser.add_argument('--output-tokens', type=int, default=100,
                        help='Average output tokens per narrative (default: 100)')
    parser.add_argument('--model', choices=list(BEDROCK_PRICING.keys()),
                        help='Calculate cost for specific model only')
    
    args = parser.parse_args()
    
    if args.model:
        result = calculate_daily_cost(
            args.model,
            args.narratives_per_day,
            args.input_tokens,
            args.output_tokens
        )
        
        print(f"\nModel: {result['model_name']}")
        print(f"Cost per narrative: ${result['cost_per_narrative']:.6f}")
        print(f"Daily cost: ${result['daily_cost']:.2f}")
        print(f"Monthly cost: ${result['monthly_cost']:.2f}")
        print(f"Annual cost: ${result['monthly_cost'] * 12:.2f}")
    else:
        compare_models(
            args.narratives_per_day,
            args.input_tokens,
            args.output_tokens
        )


if __name__ == '__main__':
    main()
