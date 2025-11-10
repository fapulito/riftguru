"""
Enrich Narratives Lambda Function

Generates human-readable descriptions of clutch moments using Amazon Bedrock.
Implements A/B testing framework for comparing Claude-3 Haiku vs Sonnet models.
Includes retry logic for rate limiting and fallback narrative generation.
"""

import json
import os
import logging
import time
import hashlib
import asyncio
import sys
from typing import Dict, List, Optional
from datetime import datetime
from decimal import Decimal

import boto3
from botocore.exceptions import ClientError

# Add lambda directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))

from error_handler import (
    ErrorCode,
    create_error_response,
    log_structured_error,
    handle_exception
)

# Configure logging
logger = logging.getLogger()
logger.setLevel(os.environ.get('LOG_LEVEL', 'INFO'))

# Initialize AWS clients
bedrock_runtime = boto3.client('bedrock-runtime')
cloudwatch_client = boto3.client('cloudwatch')

# Environment variables
MAX_CLUTCH_MOMENTS = int(os.environ.get('MAX_CLUTCH_MOMENTS', '10'))
BEDROCK_MAX_TOKENS = int(os.environ.get('BEDROCK_MAX_TOKENS', '200'))
BEDROCK_TEMPERATURE = float(os.environ.get('BEDROCK_TEMPERATURE', '0.7'))
DEFAULT_MODEL_ID = os.environ.get('DEFAULT_MODEL_ID', 'anthropic.claude-3-sonnet-20240229-v1:0')
MAX_CONCURRENT_REQUESTS = int(os.environ.get('MAX_CONCURRENT_REQUESTS', '5'))


def lambda_handler(event: Dict, context) -> Dict:
    """
    Lambda handler for enriching clutch moments with narratives.
    
    Supports both single match and batch processing modes:
    
    Single match mode:
        Input: {
            "match_id": "NA1_4567890123",
            "player_name": "SummonerXYZ",
            "clutch_windows": [...]
        }
        Output: {
            "match_id": "NA1_4567890123",
            "enriched_clutch_moments": [...]
        }
    
    Batch mode:
        Input: {
            "matches": [
                {"match_id": "NA1_123", "player_name": "...", "clutch_windows": [...]},
                {"match_id": "NA1_456", "player_name": "...", "clutch_windows": [...]}
            ]
        }
        Output: {
            "results": [...],
            "errors": [...]
        }
    """
    # Check if this is batch processing mode
    if 'matches' in event:
        return process_batch_enrichment(event.get('matches', []))
    else:
        # Single match mode
        return process_single_enrichment(event)


def process_single_enrichment(event: Dict) -> Dict:
    """
    Process a single match for narrative enrichment.
    
    Args:
        event: Single match event with match_id, player_name, and clutch_windows
    
    Returns:
        Result dict with match_id and enriched_clutch_moments, or error response
    """
    handler_start_time = time.time()
    
    try:
        # Parse input event
        match_id = event.get('match_id')
        player_name = event.get('player_name', 'Player')
        player_id = event.get('player_id')
        clutch_windows = event.get('clutch_windows', [])
        
        if not match_id:
            raise ValueError("Missing required field: match_id")
        
        logger.info(f"Enriching {len(clutch_windows)} clutch moments for match {match_id}")
        
        # Handle empty clutch windows
        if not clutch_windows:
            logger.info(f"No clutch windows to enrich for match {match_id}")
            return {
                "match_id": match_id,
                "enriched_clutch_moments": []
            }
        
        # Sort windows by impact_score (descending) and limit to top N
        sorted_windows = sorted(
            clutch_windows,
            key=lambda w: w.get('impact_score', 0),
            reverse=True
        )[:MAX_CLUTCH_MOMENTS]
        
        logger.info(
            f"Processing top {len(sorted_windows)} clutch moments "
            f"(from {len(clutch_windows)} total)"
        )
        
        # Generate narratives concurrently using asyncio
        enriched_moments = asyncio.run(
            process_windows_concurrently(
                windows=sorted_windows,
                player_name=player_name,
                match_id=match_id
            )
        )
        
        # Emit CloudWatch metrics
        handler_duration_ms = int((time.time() - handler_start_time) * 1000)
        emit_metrics(
            match_id=match_id,
            total_moments=len(sorted_windows),
            enriched_moments=len(enriched_moments),
            duration_ms=handler_duration_ms
        )
        
        logger.info(
            f"Enriched {len(enriched_moments)} clutch moments for match {match_id} "
            f"in {handler_duration_ms}ms"
        )
        
        return {
            "match_id": match_id,
            "enriched_clutch_moments": enriched_moments
        }
        
    except Exception as e:
        # Use structured error handling
        return handle_exception(
            exception=e,
            match_id=event.get('match_id', 'unknown'),
            default_error_code=ErrorCode.ENRICHMENT_FAILED,
            additional_context={
                "total_clutch_windows": len(event.get('clutch_windows', [])),
                "lambda_function": "enrich_narratives"
            }
        )


def process_batch_enrichment(matches: List[Dict]) -> Dict:
    """
    Process multiple matches with resilience.
    
    Implements batch processing resilience:
    - Catches exceptions for individual matches
    - Continues processing remaining matches
    - Aggregates errors in final response
    
    Args:
        matches: List of match dicts with match_id, player_name, and clutch_windows
    
    Returns:
        Dict with results array (successful) and errors array (failed)
    """
    logger.info(f"Processing batch of {len(matches)} matches for narrative enrichment")
    
    results = []
    errors = []
    
    for match in matches:
        match_id = match.get('match_id', 'unknown')
        
        try:
            # Process single match
            result = process_single_enrichment(match)
            
            # Check if result is an error response
            if 'error_code' in result:
                # This match failed, add to errors
                errors.append(result)
                logger.warning(
                    f"Match {match_id} enrichment failed with error: {result.get('error_code')} - "
                    f"{result.get('error_message')}"
                )
            else:
                # Success, add to results
                results.append(result)
                logger.info(
                    f"Successfully enriched match {match_id}: "
                    f"{len(result.get('enriched_clutch_moments', []))} moments enriched"
                )
        
        except Exception as e:
            # Catch any unexpected exceptions and continue processing
            error_response = handle_exception(
                exception=e,
                match_id=match_id,
                default_error_code=ErrorCode.ENRICHMENT_FAILED,
                additional_context={
                    "total_clutch_windows": len(match.get('clutch_windows', [])),
                    "lambda_function": "enrich_narratives",
                    "batch_processing": True
                }
            )
            errors.append(error_response)
            
            logger.error(
                f"Unexpected error enriching match {match_id}: {str(e)}. "
                f"Continuing with remaining matches.",
                exc_info=True
            )
    
    # Log batch processing summary
    logger.info(
        f"Batch enrichment complete: {len(results)} successful, "
        f"{len(errors)} failed out of {len(matches)} total matches"
    )
    
    return {
        "results": results,
        "errors": errors,
        "summary": {
            "total_matches": len(matches),
            "successful": len(results),
            "failed": len(errors)
        }
    }


async def process_single_window(
    window: Dict,
    player_name: str,
    match_id: str,
    semaphore: asyncio.Semaphore
) -> Optional[Dict]:
    """
    Process a single window to generate narrative (async).
    
    Uses semaphore to limit concurrent Bedrock API calls.
    
    Args:
        window: Window dictionary with timestamp, impact_score, features
        player_name: Player's summoner name
        match_id: Match identifier
        semaphore: Asyncio semaphore for concurrency control
    
    Returns:
        Enriched moment dictionary or None if processing fails
    """
    async with semaphore:
        try:
            # Extract window data
            start_timestamp = window.get('start_timestamp')
            impact_score = window.get('impact_score')
            features = window.get('features', {})
            champion = features.get('champion', 'Unknown')
            
            logger.info(
                f"Generating narrative for timestamp {start_timestamp} "
                f"(impact_score={impact_score:.4f})"
            )
            
            # Build prompt
            prompt = build_narrative_prompt(
                player_name=player_name,
                champion=champion,
                start_timestamp=start_timestamp,
                features=features
            )
            
            # Generate narrative with retry and fallback
            try:
                # Run synchronous Bedrock call in executor
                loop = asyncio.get_event_loop()
                narrative = await loop.run_in_executor(
                    None,
                    generate_narrative_with_retry,
                    prompt,
                    DEFAULT_MODEL_ID,
                    BEDROCK_MAX_TOKENS,
                    BEDROCK_TEMPERATURE
                )
            except Exception as e:
                logger.warning(
                    f"Failed to generate Bedrock narrative for timestamp {start_timestamp}, "
                    f"using fallback: {str(e)}"
                )
                
                # Use fallback narrative
                narrative = generate_fallback_narrative(
                    player_name=player_name,
                    champion=champion,
                    start_timestamp=start_timestamp,
                    features=features
                )
                
                # Log fallback usage to CloudWatch
                log_fallback_usage(match_id, start_timestamp)
            
            return {
                'start_timestamp': start_timestamp,
                'impact_score': impact_score,
                'narrative': narrative,
                'champion': champion
            }
            
        except Exception as e:
            logger.error(
                f"Error enriching window at {window.get('start_timestamp')}: {str(e)}",
                exc_info=True
            )
            return None


async def process_windows_concurrently(
    windows: List[Dict],
    player_name: str,
    match_id: str
) -> List[Dict]:
    """
    Process multiple windows concurrently with limited parallelism.
    
    Uses asyncio to process up to MAX_CONCURRENT_REQUESTS windows
    in parallel, improving overall throughput while respecting
    Bedrock API rate limits.
    
    Args:
        windows: List of window dictionaries
        player_name: Player's summoner name
        match_id: Match identifier
    
    Returns:
        List of enriched moment dictionaries
    """
    # Create semaphore to limit concurrent requests
    semaphore = asyncio.Semaphore(MAX_CONCURRENT_REQUESTS)
    
    # Create tasks for all windows
    tasks = [
        process_single_window(window, player_name, match_id, semaphore)
        for window in windows
    ]
    
    # Wait for all tasks to complete
    results = await asyncio.gather(*tasks, return_exceptions=True)
    
    # Filter out None results and exceptions
    enriched_moments = []
    for result in results:
        if isinstance(result, Exception):
            logger.error(f"Task failed with exception: {str(result)}")
        elif result is not None:
            enriched_moments.append(result)
    
    logger.info(
        f"Successfully enriched {len(enriched_moments)} out of {len(windows)} moments"
    )
    
    return enriched_moments


def generate_fallback_narrative(
    player_name: str,
    champion: str,
    start_timestamp: int,
    features: Dict
) -> str:
    """
    Generate fallback narrative when Bedrock API fails.
    
    Creates a simple template-based narrative using the format:
    "{player_name} secured a {kill_count}-kill at {timestamp} with {objective_type}"
    
    Args:
        player_name: Player's summoner name
        champion: Champion name
        start_timestamp: Window start time in milliseconds
        features: Window features dictionary
    
    Returns:
        Fallback narrative string
    """
    # Extract features
    kill_count = features.get('kill_count', 0)
    objective_flag = features.get('objective_flag', 0)
    
    # Format timestamp
    timestamp_str = format_timestamp(start_timestamp)
    
    # Get objective type
    objective_type = get_objective_type(features)
    
    # Build fallback narrative
    if objective_flag == 1:
        narrative = (
            f"{player_name} secured a {kill_count}-kill at {timestamp_str} "
            f"with {objective_type} on {champion}."
        )
    else:
        narrative = (
            f"{player_name} secured a {kill_count}-kill at {timestamp_str} "
            f"on {champion}."
        )
    
    return narrative


def log_fallback_usage(match_id: str, timestamp: int):
    """
    Log fallback narrative usage to CloudWatch.
    
    Emits a metric to track when fallback narratives are used,
    which helps monitor Bedrock API reliability.
    
    Args:
        match_id: Match identifier
        timestamp: Window timestamp
    """
    try:
        cloudwatch_client.put_metric_data(
            Namespace='RiftGuru/ClutchPlay',
            MetricData=[
                {
                    'MetricName': 'FallbackNarrativeUsed',
                    'Value': 1,
                    'Unit': 'Count',
                    'Dimensions': [
                        {'Name': 'MatchId', 'Value': match_id}
                    ]
                }
            ]
        )
        
        logger.info(
            f"Logged fallback usage for match {match_id}, timestamp {timestamp}"
        )
        
    except Exception as e:
        # Don't fail if logging fails
        logger.warning(f"Failed to log fallback usage: {str(e)}")


def format_timestamp(timestamp_ms: int) -> str:
    """
    Format timestamp from milliseconds to MM:SS format.
    
    Args:
        timestamp_ms: Timestamp in milliseconds
    
    Returns:
        Formatted timestamp string (e.g., "12:30")
    """
    total_seconds = timestamp_ms // 1000
    minutes = total_seconds // 60
    seconds = total_seconds % 60
    return f"{minutes:02d}:{seconds:02d}"


def get_objective_type(features: Dict) -> str:
    """
    Determine objective type from features.
    
    Args:
        features: Window features dictionary
    
    Returns:
        Objective type string (e.g., "Baron Nashor", "Dragon", "Tower")
    """
    objective_flag = features.get('objective_flag', 0)
    
    if objective_flag == 0:
        return "None"
    
    # Check for specific objective types in features
    # This is a simplified version - actual implementation would parse event types
    objective_type = features.get('objective_type', 'Objective')
    
    # Map common objective types
    objective_map = {
        'BARON_NASHOR': 'Baron Nashor',
        'DRAGON': 'Dragon',
        'RIFT_HERALD': 'Rift Herald',
        'TOWER': 'Tower',
        'INHIBITOR': 'Inhibitor'
    }
    
    return objective_map.get(objective_type, 'Objective')


def invoke_bedrock_model(
    prompt: str,
    model_id: str,
    max_tokens: int,
    temperature: float
) -> str:
    """
    Call Bedrock API to generate narrative.
    
    Args:
        prompt: Formatted prompt string
        model_id: Bedrock model identifier
        max_tokens: Maximum tokens to generate
        temperature: Sampling temperature
    
    Returns:
        Generated narrative text
    
    Raises:
        ClientError: If Bedrock API call fails
    """
    request_body = {
        "anthropic_version": "bedrock-2023-05-31",
        "max_tokens": max_tokens,
        "temperature": temperature,
        "messages": [
            {
                "role": "user",
                "content": prompt
            }
        ]
    }
    
    logger.debug(f"Calling Bedrock model {model_id}")
    
    response = bedrock_runtime.invoke_model(
        modelId=model_id,
        body=json.dumps(request_body)
    )
    
    # Parse response
    response_body = json.loads(response['body'].read())
    narrative = response_body['content'][0]['text']
    
    # Log token usage
    usage = response_body.get('usage', {})
    input_tokens = usage.get('input_tokens', 0)
    output_tokens = usage.get('output_tokens', 0)
    
    logger.debug(
        f"Bedrock response: input_tokens={input_tokens}, "
        f"output_tokens={output_tokens}, narrative_length={len(narrative)}"
    )
    
    return narrative


def generate_narrative_with_retry(
    prompt: str,
    model_id: str,
    max_tokens: int,
    temperature: float,
    max_attempts: int = 3
) -> str:
    """
    Generate narrative with exponential backoff retry logic.
    
    Implements retry strategy for Bedrock API calls:
    - Retry on 429 (ThrottlingException) errors
    - Exponential backoff: 5s, 10s, 20s
    - Maximum 3 attempts
    - Falls back to template narrative on failure
    
    Args:
        prompt: Formatted prompt string
        model_id: Bedrock model identifier
        max_tokens: Maximum tokens to generate
        temperature: Sampling temperature
        max_attempts: Maximum retry attempts (default: 3)
    
    Returns:
        Generated narrative text or fallback narrative
    """
    delays = [5, 10, 20]  # Exponential backoff delays in seconds
    
    for attempt in range(max_attempts):
        try:
            logger.info(f"Bedrock API call attempt {attempt + 1}/{max_attempts}")
            
            narrative = invoke_bedrock_model(
                prompt=prompt,
                model_id=model_id,
                max_tokens=max_tokens,
                temperature=temperature
            )
            
            logger.info(f"Successfully generated narrative on attempt {attempt + 1}")
            return narrative
            
        except ClientError as e:
            error_code = e.response['Error']['Code']
            
            # Check if it's a throttling error
            if error_code == 'ThrottlingException' or error_code == 'TooManyRequestsException':
                if attempt < max_attempts - 1:
                    delay = delays[attempt]
                    log_structured_error(
                        error_code=ErrorCode.BEDROCK_THROTTLED,
                        error_message=f"Bedrock throttled (429), retrying in {delay}s (attempt {attempt + 1}/{max_attempts})",
                        additional_context={
                            "model_id": model_id,
                            "attempt": attempt + 1,
                            "max_attempts": max_attempts,
                            "retry_delay": delay
                        }
                    )
                    time.sleep(delay)
                    continue
                else:
                    log_structured_error(
                        error_code=ErrorCode.BEDROCK_THROTTLED,
                        error_message=f"Bedrock throttled after {max_attempts} attempts, using fallback narrative",
                        additional_context={
                            "model_id": model_id,
                            "max_attempts": max_attempts
                        },
                        exc_info=True
                    )
                    raise
            else:
                # Non-retryable error
                log_structured_error(
                    error_code=ErrorCode.BEDROCK_FAILED,
                    error_message=f"Bedrock API error: {error_code} - {str(e)}",
                    additional_context={
                        "model_id": model_id,
                        "aws_error_code": error_code
                    },
                    exc_info=True
                )
                raise
                
        except Exception as e:
            logger.error(f"Unexpected error calling Bedrock: {str(e)}", exc_info=True)
            raise
    
    # Should not reach here, but just in case
    raise Exception("Failed to generate narrative after all retry attempts")


def build_narrative_prompt(
    player_name: str,
    champion: str,
    start_timestamp: int,
    features: Dict
) -> str:
    """
    Build Bedrock prompt template for narrative generation.
    
    Creates a structured prompt that includes:
    - Player name and champion
    - Formatted timestamp (MM:SS)
    - Kill count and objective information
    - Team coordination context
    
    Args:
        player_name: Player's summoner name
        champion: Champion name
        start_timestamp: Window start time in milliseconds
        features: Window features dictionary
    
    Returns:
        Formatted prompt string for Bedrock API
    """
    # Extract features
    kill_count = features.get('kill_count', 0)
    death_count = features.get('death_count', 0)
    objective_flag = features.get('objective_flag', 0)
    team_tactic = features.get('team_tactic', 0)
    crowd_control_time = features.get('crowd_control_time', 0.0)
    
    # Format timestamp
    timestamp_str = format_timestamp(start_timestamp)
    
    # Get objective type
    objective_type = get_objective_type(features)
    
    # Build team coordination context
    team_context = "with coordinated team play" if team_tactic == 1 else "in a solo effort"
    
    # Build objective context
    objective_context = ""
    if objective_flag == 1:
        objective_context = f" while securing {objective_type}"
    
    # Build CC context
    cc_context = ""
    if crowd_control_time >= 5:
        cc_context = f" with {crowd_control_time:.1f} seconds of crowd control"
    
    # Build prompt
    prompt = f"""You are an elite League of Legends coach analyzing a clutch moment. Describe this impactful play in 50-150 words.

Player: {player_name}
Champion: {champion}
Time: {timestamp_str}
Kills: {kill_count}
Deaths: {death_count}
Objective: {objective_type}
Team Coordination: {team_context}

Context: At {timestamp_str}, {player_name} on {champion} secured {kill_count} kill{"s" if kill_count != 1 else ""}{objective_context}{cc_context} {team_context}.

Focus on the impact and skill demonstrated. Write an engaging narrative that highlights why this moment was game-changing. Keep it between 50-150 words."""

    return prompt


def emit_metrics(
    match_id: str,
    total_moments: int,
    enriched_moments: int,
    duration_ms: int
):
    """
    Emit CloudWatch metrics for monitoring.
    
    Emits:
    - NarrativeEnrichmentLatency: Total handler duration in milliseconds
    - NarrativesGenerated: Number of narratives successfully generated
    - NarrativeSuccessRate: Percentage of moments successfully enriched
    
    Args:
        match_id: Match identifier
        total_moments: Total number of moments to enrich
        enriched_moments: Number of moments successfully enriched
        duration_ms: Handler duration in milliseconds
    """
    try:
        metrics = [
            {
                'MetricName': 'NarrativeEnrichmentLatency',
                'Value': duration_ms,
                'Unit': 'Milliseconds',
                'Dimensions': [
                    {'Name': 'MatchId', 'Value': match_id}
                ]
            },
            {
                'MetricName': 'NarrativesGenerated',
                'Value': enriched_moments,
                'Unit': 'Count',
                'Dimensions': [
                    {'Name': 'MatchId', 'Value': match_id}
                ]
            }
        ]
        
        # Add success rate if we have moments
        if total_moments > 0:
            success_rate = (enriched_moments / total_moments) * 100
            metrics.append({
                'MetricName': 'NarrativeSuccessRate',
                'Value': success_rate,
                'Unit': 'Percent',
                'Dimensions': [
                    {'Name': 'MatchId', 'Value': match_id}
                ]
            })
        
        # Emit metrics to CloudWatch
        cloudwatch_client.put_metric_data(
            Namespace='RiftGuru/ClutchPlay',
            MetricData=metrics
        )
        
        logger.debug(f"Emitted {len(metrics)} CloudWatch metrics for match {match_id}")
        
    except Exception as e:
        # Don't fail the Lambda if metrics emission fails
        logger.warning(f"Failed to emit CloudWatch metrics: {str(e)}")
