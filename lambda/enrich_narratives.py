"""
Narrative Enrichment Lambda with A/B Testing Support

Generates narrative descriptions of clutch moments using Amazon Bedrock.
Supports A/B testing to compare different models (e.g., Haiku vs Sonnet).
"""
import boto3
import json
import hashlib
import os
import random
from datetime import datetime
from decimal import Decimal
from typing import Dict, List, Optional


# AWS clients
bedrock_runtime = boto3.client('bedrock-runtime')
dynamodb = boto3.resource('dynamodb')
s3 = boto3.client('s3')

# Tables
experiments_table = dynamodb.Table(os.environ.get('EXPERIMENTS_TABLE', 'experiments'))
clutch_table = dynamodb.Table(os.environ.get('CLUTCH_TABLE', 'clutch-moments'))

# Configuration
EVALUATION_BUCKET = os.environ.get('EVALUATION_BUCKET', 'riftguru-evaluation')


def get_active_experiment() -> Optional[Dict]:
    """Fetch the currently active experiment configuration."""
    try:
        response = experiments_table.query(
            IndexName='status-index',
            KeyConditionExpression='#status = :status',
            ExpressionAttributeNames={'#status': 'status'},
            ExpressionAttributeValues={':status': 'active'},
            ScanIndexForward=False,
            Limit=1
        )
        
        if response['Items']:
            return response['Items'][0]
        
        return None
    except Exception as e:
        print(f"Error fetching active experiment: {e}")
        return None


def assign_variant(match_id: str, experiment: Dict) -> Dict:
    """
    Deterministically assign match to variant A or B.
    
    Uses MD5 hash of match_id to ensure:
    - Same match always gets same variant (idempotent)
    - Approximately 50/50 split across population
    - No temporal bias
    """
    hash_value = int(hashlib.md5(match_id.encode()).hexdigest(), 16)
    assignment_value = (hash_value % 100) / 100.0
    
    traffic_split = float(experiment.get('traffic_split', 0.5))
    
    if assignment_value < traffic_split:
        return experiment['variant_a']
    else:
        return experiment['variant_b']


def build_narrative_prompt(
    clutch_window: Dict,
    player_name: str,
    champion: str
) -> str:
    """Build the prompt for Bedrock narrative generation."""
    features = clutch_window['features']
    timestamp_sec = clutch_window['start_timestamp'] / 1000
    minutes = int(timestamp_sec // 60)
    seconds = int(timestamp_sec % 60)
    
    kill_count = features.get('kill_count', 0)
    objective_flag = features.get('objective_flag', 0)
    team_tactic = features.get('team_tactic', 0)
    
    objective_text = "securing a major objective" if objective_flag else "in combat"
    team_text = "with coordinated team play" if team_tactic else "through individual skill"
    
    prompt = f"""You are an elite League of Legends coach. Describe this clutch moment in 50-150 words:

Player: {player_name}
Champion: {champion}
Time: {minutes}:{seconds:02d}
Kills: {kill_count}
Context: {objective_text}
Execution: {team_text}

Focus on the impact and skill demonstrated. Be engaging and specific."""
    
    return prompt


def generate_narrative_with_bedrock(
    prompt: str,
    model_id: str,
    max_tokens: int,
    temperature: float
) -> Dict:
    """
    Call Bedrock to generate narrative.
    
    Returns:
        {
            "narrative": str,
            "input_tokens": int,
            "output_tokens": int,
            "latency_ms": int
        }
    """
    start_time = datetime.now()
    
    try:
        response = bedrock_runtime.invoke_model(
            modelId=model_id,
            body=json.dumps({
                "anthropic_version": "bedrock-2023-05-31",
                "max_tokens": max_tokens,
                "temperature": temperature,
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
        
        return {
            "narrative": narrative,
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
            "latency_ms": latency_ms
        }
    
    except Exception as e:
        print(f"Error calling Bedrock: {e}")
        # Fallback narrative
        return {
            "narrative": f"Clutch play by {player_name} at {prompt.split('Time: ')[1].split()[0]}",
            "input_tokens": 0,
            "output_tokens": 0,
            "latency_ms": 0
        }


def calculate_cost(
    input_tokens: int,
    output_tokens: int,
    variant: Dict
) -> float:
    """Calculate cost in USD for the narrative generation."""
    input_cost = (input_tokens / 1000.0) * float(variant['cost_per_1k_input_tokens'])
    output_cost = (output_tokens / 1000.0) * float(variant['cost_per_1k_output_tokens'])
    return input_cost + output_cost


def should_sample_for_evaluation(experiment: Dict) -> bool:
    """Determine if this narrative should be sampled for manual evaluation."""
    if not experiment:
        return False
    
    if not experiment.get('enable_manual_evaluation', False):
        return False
    
    sample_rate = float(experiment.get('sample_rate', 0.05))
    return random.random() < sample_rate


def store_evaluation_sample(
    match_id: str,
    clutch_window: Dict,
    narrative: str,
    experiment_id: str,
    variant_id: str
):
    """Store narrative sample in S3 for manual evaluation."""
    try:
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
            Bucket=EVALUATION_BUCKET,
            Key=key,
            Body=json.dumps(sample_data, indent=2),
            ContentType='application/json'
        )
        
        print(f"Stored evaluation sample: {key}")
    
    except Exception as e:
        print(f"Error storing evaluation sample: {e}")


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
            "cost_per_1k_input_tokens": Decimal("0.003"),
            "cost_per_1k_output_tokens": Decimal("0.015")
        }
        experiment_id = None
    else:
        # Assign to variant
        variant = assign_variant(match_id, experiment)
        experiment_id = experiment['experiment_id']
        print(f"Assigned match {match_id} to {variant['name']} (experiment: {experiment_id})")
    
    # Build prompt
    prompt = build_narrative_prompt(clutch_window, player_name, champion)
    
    # Generate narrative
    result = generate_narrative_with_bedrock(
        prompt=prompt,
        model_id=variant['model_id'],
        max_tokens=int(variant['max_tokens']),
        temperature=float(variant['temperature'])
    )
    
    # Calculate cost
    cost_usd = calculate_cost(
        result['input_tokens'],
        result['output_tokens'],
        variant
    )
    
    # Sample for evaluation if enabled
    if experiment and should_sample_for_evaluation(experiment):
        store_evaluation_sample(
            match_id=match_id,
            clutch_window=clutch_window,
            narrative=result['narrative'],
            experiment_id=experiment_id,
            variant_id=variant['variant_id']
        )
    
    return {
        "narrative": result['narrative'],
        "experiment_id": experiment_id,
        "variant_id": variant['variant_id'],
        "model_id": variant['model_id'],
        "input_tokens": result['input_tokens'],
        "output_tokens": result['output_tokens'],
        "latency_ms": result['latency_ms'],
        "cost_usd": cost_usd
    }


def handler(event, context):
    """
    Lambda handler for narrative enrichment with A/B testing.
    
    Input:
        {
            "match_id": str,
            "player_id": str,
            "player_name": str,
            "clutch_windows": [...]
        }
    
    Output:
        {
            "match_id": str,
            "enriched_clutch_moments": [...]
        }
    """
    match_id = event['match_id']
    player_id = event['player_id']
    player_name = event['player_name']
    clutch_windows = event['clutch_windows']
    
    print(f"Enriching narratives for match {match_id} ({len(clutch_windows)} clutch moments)")
    
    enriched_moments = []
    
    # Process top 10 clutch moments
    for window in clutch_windows[:10]:
        champion = window['features'].get('champion', 'Unknown')
        
        # Generate narrative with experiment tracking
        result = generate_narrative_with_experiment(
            match_id=match_id,
            clutch_window=window,
            player_name=player_name,
            champion=champion
        )
        
        # Store in DynamoDB with experiment metadata
        try:
            clutch_table.put_item(
                Item={
                    "match_id": match_id,
                    "start_timestamp": window['start_timestamp'],
                    "player_id": player_id,
                    "player_name": player_name,
                    "champion": champion,
                    "impact_score": Decimal(str(window['impact_score'])),
                    "narrative": result['narrative'],
                    "features": window['features'],
                    "experiment_id": result['experiment_id'],
                    "variant_id": result['variant_id'],
                    "model_id": result['model_id'],
                    "input_tokens": result['input_tokens'],
                    "output_tokens": result['output_tokens'],
                    "latency_ms": result['latency_ms'],
                    "cost_usd": Decimal(str(result['cost_usd'])),
                    "created_at": datetime.utcnow().isoformat()
                }
            )
        except Exception as e:
            print(f"Error storing clutch moment: {e}")
        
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
    
    print(f"Enriched {len(enriched_moments)} clutch moments for match {match_id}")
    
    return {
        "match_id": match_id,
        "enriched_clutch_moments": enriched_moments
    }
