"""
Generate Shareable Image Lambda Function
Creates shareable hero cards with clutch moment highlights using Bedrock Stable Diffusion
"""
import json
import logging
import os
import sys
import boto3
import base64
from decimal import Decimal
from typing import Dict, Optional

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from riot_api_client import RiotAPIClient

logger = logging.getLogger()
logger.setLevel(os.getenv("LOG_LEVEL", "INFO"))

bedrock_runtime = boto3.client('bedrock-runtime')
dynamodb = boto3.resource('dynamodb')
s3 = boto3.client('s3')


def get_highest_impact_clutch_moment(player_id: str) -> Optional[Dict]:
    """
    Query the highest impact_score clutch moment for a player.
    
    Args:
        player_id: Player identifier
        
    Returns:
        Clutch moment dictionary with highest impact_score, or None if not found
    """
    clutch_table = dynamodb.Table(os.getenv("CLUTCH_TABLE", "clutch-moments"))
    
    try:
        response = clutch_table.query(
            IndexName="player-clutch-index",
            KeyConditionExpression="player_id = :pid",
            ExpressionAttributeValues={":pid": player_id},
            ScanIndexForward=False,
            Limit=1
        )
        
        moments = response.get("Items", [])
        if moments:
            logger.info(f"Retrieved highest impact clutch moment for player {player_id}: impact_score={moments[0].get('impact_score')}")
            return moments[0]
        else:
            logger.warning(f"No clutch moments found for player {player_id}")
            return None
            
    except Exception as e:
        logger.error(f"Error querying clutch moments: {str(e)}")
        return None


def format_timestamp(timestamp_ms: int) -> str:
    """
    Format timestamp from milliseconds to MM:SS format.
    
    Args:
        timestamp_ms: Timestamp in milliseconds
        
    Returns:
        Formatted string like "12:30"
    """
    total_seconds = timestamp_ms // 1000
    minutes = total_seconds // 60
    seconds = total_seconds % 60
    return f"{minutes}:{seconds:02d}"


def build_image_prompt(
    player_name: str,
    champion: str,
    clutch_moment: Dict,
    win_rate: Optional[float] = None
) -> str:
    """
    Build the Bedrock Stable Diffusion prompt for hero card generation.
    
    Args:
        player_name: Player display name
        champion: Champion name
        clutch_moment: Clutch moment dictionary
        win_rate: Player win rate percentage (optional)
        
    Returns:
        Formatted prompt string for image generation
    """
    impact_score = float(clutch_moment.get("impact_score", 0))
    timestamp = clutch_moment.get("start_timestamp", 0)
    narrative = clutch_moment.get("narrative", "")
    
    # Extract key features
    features = clutch_moment.get("features", {})
    kill_count = features.get("kill_count", 0)
    objective_flag = features.get("objective_flag", 0)
    
    # Build descriptive text for the image
    time_str = format_timestamp(timestamp)
    win_rate_str = f"{win_rate:.1f}%" if win_rate else "N/A"
    
    # Create a concise description for the image
    moment_desc = f"{kill_count}-kill play" if kill_count > 0 else "clutch play"
    if objective_flag:
        moment_desc += " with objective"
    
    prompt = f"""A professional esports hero card featuring League of Legends champion {champion}. 
Epic gaming aesthetic with dramatic lighting and dynamic composition.

Text overlay elements:
- Player name: "{player_name}"
- Champion: "{champion}"
- Win Rate: "{win_rate_str}"
- Top Clutch Moment: "{moment_desc} at {time_str}"
- Impact Score: "{impact_score:.2f}"

Style: Modern esports design, vibrant colors, professional gaming card layout, 
cinematic lighting, high quality digital art, 800x600 resolution.
Background: Abstract gaming elements, energy effects, champion-themed colors."""

    return prompt


def generate_image_with_bedrock(prompt: str, negative_prompt: str = "") -> bytes:
    """
    Call Bedrock Stable Diffusion to generate the hero card image.
    
    Args:
        prompt: The formatted prompt string
        negative_prompt: Negative prompt to avoid unwanted elements
        
    Returns:
        Image bytes (PNG format)
    """
    model_id = os.getenv("BEDROCK_IMAGE_MODEL_ID", "stability.stable-diffusion-xl-v1")
    
    # Default negative prompt to avoid common issues
    if not negative_prompt:
        negative_prompt = "blurry, low quality, distorted, ugly, bad anatomy, watermark, signature, text artifacts"
    
    request_body = {
        "text_prompts": [
            {
                "text": prompt,
                "weight": 1.0
            },
            {
                "text": negative_prompt,
                "weight": -1.0
            }
        ],
        "cfg_scale": 7.0,
        "steps": 50,
        "seed": 0,
        "width": 800,
        "height": 600
    }
    
    response = bedrock_runtime.invoke_model(
        modelId=model_id,
        body=json.dumps(request_body)
    )
    
    response_body = json.loads(response['body'].read())
    
    # Extract base64 encoded image
    image_base64 = response_body['artifacts'][0]['base64']
    image_bytes = base64.b64decode(image_base64)
    
    return image_bytes


def upload_image_to_s3(image_bytes: bytes, player_id: str, match_id: str) -> str:
    """
    Upload generated image to S3.
    
    Args:
        image_bytes: Image data
        player_id: Player identifier
        match_id: Match identifier
        
    Returns:
        S3 URL of uploaded image
    """
    bucket = os.getenv("SHAREABLE_IMAGES_BUCKET", "riftguru-shareable-images")
    key = f"hero-cards/{player_id}/{match_id}_hero_card.png"
    
    s3.put_object(
        Bucket=bucket,
        Key=key,
        Body=image_bytes,
        ContentType="image/png",
        CacheControl="max-age=31536000"  # 1 year cache
    )
    
    # Generate public URL (assumes bucket has public read policy or CloudFront)
    url = f"https://{bucket}.s3.amazonaws.com/{key}"
    
    logger.info(f"Uploaded hero card to {url}")
    return url


def calculate_win_rate_from_riot_api(puuid: str, platform: str = 'na1') -> Optional[float]:
    """
    Calculate player win rate from Riot API.
    
    Args:
        puuid: Player UUID
        platform: Platform (na1, euw1, etc.)
        
    Returns:
        Win rate as percentage (0-100), or None if no data
    """
    try:
        riot_client = RiotAPIClient()
        win_rate_data = riot_client.calculate_win_rate(puuid, platform, match_count=20)
        
        win_rate = win_rate_data.get('win_rate', 0.0)
        logger.info(f"Calculated win rate from Riot API for {puuid}: {win_rate:.1f}%")
        
        return win_rate if win_rate > 0 else None
        
    except Exception as e:
        logger.error(f"Error calculating win rate from Riot API: {str(e)}")
        return None


def lambda_handler(event, context):
    """
    Generate shareable hero card image with clutch moment highlights.
    
    Args:
        event: {
            "player_id": str (optional, legacy),
            "puuid": str (required for Riot API),
            "player_name": str (required),
            "platform": str (optional, default: na1),
            "win_rate": float (optional, will be calculated from Riot API if not provided),
            "match_id": str (optional, for S3 key)
        }
    
    Returns:
        {
            "statusCode": int,
            "image_url": str,
            "clutch_moment": dict,
            "win_rate": float
        }
    """
    logger.info(f"Generating shareable image for event: {json.dumps(event, default=str)}")
    
    # Support both player_id (legacy) and puuid
    player_id = event.get("player_id") or event.get("puuid")
    puuid = event.get("puuid")
    player_name = event.get("player_name")
    platform = event.get("platform", "na1")
    win_rate = event.get("win_rate")
    match_id = event.get("match_id", "latest")
    
    # Calculate win rate from Riot API if not provided and puuid is available
    if win_rate is None and puuid:
        win_rate = calculate_win_rate_from_riot_api(puuid, platform)
    
    if not player_id:
        logger.error("Missing required parameter: player_id")
        return {
            "statusCode": 400,
            "error": "Missing required parameter: player_id"
        }
    
    if not player_name:
        logger.error("Missing required parameter: player_name")
        return {
            "statusCode": 400,
            "error": "Missing required parameter: player_name"
        }
    
    try:
        # Query highest impact_score clutch moment
        clutch_moment = get_highest_impact_clutch_moment(player_id)
        
        if not clutch_moment:
            logger.error(f"No clutch moments found for player {player_id}")
            return {
                "statusCode": 404,
                "error": "No clutch moments found for player"
            }
        
        # Extract champion from clutch moment
        champion = clutch_moment.get("champion", "Unknown Champion")
        
        # Build image generation prompt
        prompt = build_image_prompt(player_name, champion, clutch_moment, win_rate)
        
        logger.info(f"Generating image with prompt: {prompt[:200]}...")
        
        # Generate image using Bedrock Stable Diffusion
        image_bytes = generate_image_with_bedrock(prompt)
        
        # Upload to S3
        image_url = upload_image_to_s3(image_bytes, player_id, match_id)
        
        logger.info(f"Successfully generated shareable image for player {player_id}")
        
        return {
            "statusCode": 200,
            "image_url": image_url,
            "win_rate": win_rate,
            "clutch_moment": {
                "champion": champion,
                "impact_score": float(clutch_moment.get("impact_score", 0)),
                "timestamp": clutch_moment.get("start_timestamp", 0),
                "narrative": clutch_moment.get("narrative", "")
            }
        }
        
    except Exception as e:
        logger.error(f"Error generating shareable image: {str(e)}", exc_info=True)
        
        return {
            "statusCode": 500,
            "error": f"Failed to generate shareable image: {str(e)}"
        }
