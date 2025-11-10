"""
Update Dashboard Lambda Function
Updates QuickSight dashboard with latest clutch moments and recap
"""
import json
import logging
import os

logger = logging.getLogger()
logger.setLevel(os.getenv("LOG_LEVEL", "INFO"))


def lambda_handler(event, context):
    """
    Update dashboard with latest data.
    
    Args:
        event: {
            "player_id": str,
            "recap": str,
            "enriched_moments": List[dict]
        }
    
    Returns:
        {
            "statusCode": int,
            "message": str
        }
    """
    logger.info(f"Updating dashboard for event: {json.dumps(event, default=str)}")
    
    player_id = event.get("player_id")
    recap = event.get("recap")
    enriched_moments = event.get("enriched_moments", [])
    
    # TODO: Implement QuickSight dashboard update
    # For now, just log the update
    logger.info(f"Dashboard updated for player {player_id}")
    logger.info(f"Recap length: {len(recap) if recap else 0} characters")
    logger.info(f"Enriched moments count: {len(enriched_moments)}")
    
    return {
        "statusCode": 200,
        "message": f"Dashboard updated successfully for player {player_id}"
    }
