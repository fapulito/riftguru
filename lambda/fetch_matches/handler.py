"""
Fetch Matches Lambda Function
Fetches match IDs from Riot API for a player
"""
import json
import logging
import os
import sys
from datetime import datetime
from typing import Optional

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from riot_api_client import RiotAPIClient

logger = logging.getLogger()
logger.setLevel(os.getenv("LOG_LEVEL", "INFO"))


def parse_date_to_epoch(date_str: Optional[str]) -> Optional[int]:
    """
    Parse ISO date string to epoch timestamp in seconds.
    
    Args:
        date_str: ISO format date string (YYYY-MM-DD)
        
    Returns:
        Epoch timestamp in seconds, or None
    """
    if not date_str:
        return None
    
    try:
        dt = datetime.fromisoformat(date_str)
        return int(dt.timestamp())
    except Exception as e:
        logger.warning(f"Failed to parse date {date_str}: {str(e)}")
        return None


def lambda_handler(event, context):
    """
    Fetch match IDs for a player from Riot API.
    
    Args:
        event: {
            "puuid": str (optional, if not provided use summoner_name),
            "summoner_name": str (optional, format: "GameName#TagLine"),
            "player_name": str (optional, display name if puuid provided),
            "platform": str (optional, default: na1),
            "start_date": str (optional, ISO format YYYY-MM-DD),
            "end_date": str (optional, ISO format YYYY-MM-DD),
            "count": int (optional, default: 20, max: 100),
            "queue": int (optional, 420=ranked solo, 440=ranked flex)
        }
    
    Returns:
        {
            "statusCode": int,
            "match_ids": List[str],
            "puuid": str,
            "player_name": str,
            "platform": str
        }
    """
    logger.info(f"Fetching matches for event: {json.dumps(event)}")
    
    puuid = event.get("puuid")
    summoner_name = event.get("summoner_name")
    platform = event.get("platform", "na1")
    start_date = event.get("start_date")
    end_date = event.get("end_date")
    count = event.get("count", 20)
    queue = event.get("queue")
    
    try:
        riot_client = RiotAPIClient()
        
        # If puuid not provided, look up by summoner name using Account-V1 API
        if not puuid and summoner_name:
            logger.info(f"Looking up summoner: {summoner_name}")
            
            # Parse summoner_name into GameName#TagLine format
            if '#' in summoner_name:
                game_name, tag_line = summoner_name.split('#', 1)
            else:
                game_name = summoner_name
                tag_line = platform.upper()  # Default to platform as tag
            
            region = riot_client._get_regional_endpoint(platform)
            account_data = riot_client.get_account_by_riot_id(game_name, tag_line, region)
            
            if not account_data:
                logger.error(f"Account not found: {game_name}#{tag_line}")
                return {
                    "statusCode": 404,
                    "error": f"Account not found: {game_name}#{tag_line}. Use format 'GameName#TagLine'"
                }
            
            puuid = account_data.get('puuid')
            player_name = f"{account_data.get('gameName')}#{account_data.get('tagLine')}"
            logger.info(f"Found account {player_name} with puuid {puuid}")
            
        elif not puuid:
            logger.error("Either puuid or summoner_name must be provided")
            return {
                "statusCode": 400,
                "error": "Either puuid or summoner_name must be provided (format: GameName#TagLine)"
            }
        else:
            # PUUID provided directly - we can't look up the name with dev keys
            player_name = event.get("player_name", "Unknown Player")
            logger.info(f"Using provided puuid {puuid}, player_name: {player_name}")
        
        # Convert dates to epoch timestamps
        start_time = parse_date_to_epoch(start_date)
        end_time = parse_date_to_epoch(end_date)
        
        # Fetch match IDs from Riot API
        logger.info(f"Fetching up to {count} matches for puuid {puuid}")
        match_ids = riot_client.get_match_ids_by_puuid(
            puuid=puuid,
            platform=platform,
            count=count,
            queue=queue,
            start_time=start_time,
            end_time=end_time
        )
        
        logger.info(f"Found {len(match_ids)} matches for puuid {puuid}")
        
        return {
            "statusCode": 200,
            "match_ids": match_ids,
            "puuid": puuid,
            "player_name": player_name,
            "platform": platform
        }
        
    except ValueError as e:
        logger.error(f"Configuration error: {str(e)}")
        return {
            "statusCode": 500,
            "error": f"Configuration error: {str(e)}"
        }
    except Exception as e:
        logger.error(f"Error fetching matches: {str(e)}", exc_info=True)
        return {
            "statusCode": 500,
            "error": f"Failed to fetch matches: {str(e)}"
        }
