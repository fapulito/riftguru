"""
Generate Recap Lambda Function
Generates year-end recap using Bedrock with clutch moments context
"""
import json
import logging
import os
import boto3
from decimal import Decimal
from typing import List, Dict, Optional

logger = logging.getLogger()
logger.setLevel(os.getenv("LOG_LEVEL", "INFO"))

bedrock_runtime = boto3.client('bedrock-runtime')
dynamodb = boto3.resource('dynamodb')


def get_top_clutch_moments(player_id: str, limit: int = 5) -> List[Dict]:
    """
    Query top clutch moments from DynamoDB for a player.
    
    Args:
        player_id: Player identifier
        limit: Maximum number of moments to retrieve
        
    Returns:
        List of clutch moment dictionaries sorted by impact_score descending
    """
    clutch_table = dynamodb.Table(os.getenv("CLUTCH_TABLE", "clutch-moments"))
    
    try:
        response = clutch_table.query(
            IndexName="player-clutch-index",
            KeyConditionExpression="player_id = :pid",
            ExpressionAttributeValues={":pid": player_id},
            ScanIndexForward=False,
            Limit=limit
        )
        
        moments = response.get("Items", [])
        logger.info(f"Retrieved {len(moments)} top clutch moments for player {player_id}")
        return moments
        
    except Exception as e:
        logger.error(f"Error querying clutch moments: {str(e)}")
        return []


def extract_clutch_narratives(moments: List[Dict], count: int = 2) -> List[str]:
    """
    Extract narrative text from clutch moments.
    
    Args:
        moments: List of clutch moment dictionaries
        count: Number of narratives to extract
        
    Returns:
        List of narrative strings
    """
    narratives = []
    for moment in moments[:count]:
        narrative = moment.get("narrative", "")
        if narrative:
            narratives.append(narrative)
    
    return narratives


def build_recap_prompt(player_id: str, player_name: Optional[str], clutch_narratives: List[str]) -> str:
    """
    Build the Bedrock prompt for year-end recap generation.
    
    Args:
        player_id: Player identifier
        player_name: Player display name (optional)
        clutch_narratives: List of clutch moment narratives
        
    Returns:
        Formatted prompt string
    """
    player_display = player_name if player_name else f"Player {player_id}"
    
    # Build the "Your Top Clutch Moments" section
    clutch_section = ""
    if clutch_narratives:
        clutch_section = "\n\nYour Top Clutch Moments:\n"
        for i, narrative in enumerate(clutch_narratives, 1):
            clutch_section += f"{i}. {narrative}\n"
    
    prompt = f"""You are an elite League of Legends coach creating a personalized year-end recap for {player_display}.

{clutch_section}

Create a compelling 200-300 word year-end recap that:
1. Highlights the player's most impactful clutch plays (reference at least 2 of the clutch moments above)
2. Provides encouraging feedback on their performance
3. Celebrates their game-changing contributions to their team
4. Suggests areas for continued growth
5. Maintains an enthusiastic and supportive tone

Focus on making the player feel proud of their achievements while motivating them for the next season. Make specific references to the clutch moments described above to personalize the recap."""

    return prompt


def generate_recap_with_bedrock(prompt: str) -> str:
    """
    Call Bedrock to generate the year-end recap.
    
    Args:
        prompt: The formatted prompt string
        
    Returns:
        Generated recap text
    """
    model_id = os.getenv("BEDROCK_MODEL_ID", "anthropic.claude-3-sonnet-20240229-v1:0")
    max_tokens = int(os.getenv("BEDROCK_MAX_TOKENS", "500"))
    
    response = bedrock_runtime.invoke_model(
        modelId=model_id,
        body=json.dumps({
            "anthropic_version": "bedrock-2023-05-31",
            "max_tokens": max_tokens,
            "messages": [
                {
                    "role": "user",
                    "content": prompt
                }
            ]
        })
    )
    
    response_body = json.loads(response['body'].read())
    recap = response_body['content'][0]['text']
    
    return recap


def lambda_handler(event, context):
    """
    Generate personalized year-end recap using Bedrock with clutch moments context.
    
    Args:
        event: {
            "player_id": str (required),
            "player_name": str (optional),
            "enriched_moments": List[dict] (optional, for backward compatibility)
        }
    
    Returns:
        {
            "statusCode": int,
            "recap": str,
            "clutch_moments_count": int
        }
    """
    logger.info(f"Generating recap for event: {json.dumps(event, default=str)}")
    
    player_id = event.get("player_id")
    player_name = event.get("player_name")
    
    if not player_id:
        logger.error("Missing required parameter: player_id")
        return {
            "statusCode": 400,
            "error": "Missing required parameter: player_id"
        }
    
    try:
        # Query top 5 clutch moments for the player
        top_moments = get_top_clutch_moments(player_id, limit=5)
        
        # Extract narratives from top moments (at least 2 for the recap)
        clutch_narratives = extract_clutch_narratives(top_moments, count=2)
        
        if not clutch_narratives:
            logger.warning(f"No clutch moments found for player {player_id}, generating generic recap")
        
        # Build Bedrock prompt with clutch context
        prompt = build_recap_prompt(player_id, player_name, clutch_narratives)
        
        # Generate recap using Bedrock
        recap = generate_recap_with_bedrock(prompt)
        
        logger.info(f"Successfully generated recap for player {player_id} with {len(clutch_narratives)} clutch moments")
        
        return {
            "statusCode": 200,
            "recap": recap,
            "clutch_moments_count": len(top_moments)
        }
        
    except Exception as e:
        logger.error(f"Error generating recap: {str(e)}", exc_info=True)
        
        # Fallback recap when Bedrock or DynamoDB fails
        fallback_recap = f"Thank you for an amazing season! You've shown great skill and determination in your matches. Keep up the excellent work and continue making those game-changing plays!"
        
        return {
            "statusCode": 200,
            "recap": fallback_recap,
            "clutch_moments_count": 0,
            "fallback": True
        }
