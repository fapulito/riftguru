#!/usr/bin/env python3
"""
Collect Public Matches Script

Workaround for deprecated Summoner-V4 by-name endpoint.
Uses known PUUIDs or fetches from public match history.
"""

import boto3
import json
import sys
import os
import time
import argparse
import logging
from typing import List, Set

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'lambda'))

from riot_api_client import RiotAPIClient

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


# Known pro player PUUIDs (these are public and don't change)
KNOWN_PUUIDS = {
    'na1': [
        # These are example PUUIDs - you can get real ones from op.gg or similar sites
        # Format: 'player_name': 'puuid'
    ],
    'euw1': [],
    'kr': []
}


def get_matches_from_featured_games(platform: str = 'na1', count: int = 100) -> Set[str]:
    """
    Get match IDs from Riot's featured games endpoint.
    This doesn't require knowing specific players!
    
    Args:
        platform: Riot platform
        count: Target number of matches
    
    Returns:
        Set of match IDs
    """
    riot_client = RiotAPIClient()
    match_ids = set()
    
    logger.info("Fetching featured games (high-level matches)...")
    
    # Get spectator featured games
    url = f"https://{platform}.api.riotgames.com/lol/spectator/v4/featured-games"
    
    try:
        response = riot_client._make_request(url)
        
        if response and 'gameList' in response:
            games = response['gameList']
            logger.info(f"Found {len(games)} featured games")
            
            # Get PUUIDs from featured games
            puuids = []
            for game in games:
                for participant in game.get('participants', []):
                    summoner_id = participant.get('summonerId')
                    if summoner_id:
                        # Get PUUID from summoner ID
                        summoner_url = f"https://{platform}.api.riotgames.com/lol/summoner/v4/summoners/{summoner_id}"
                        summoner_data = riot_client._make_request(summoner_url)
                        if summoner_data and 'puuid' in summoner_data:
                            puuids.append(summoner_data['puuid'])
                            if len(puuids) >= 10:  # Get 10 high-level players
                                break
                if len(puuids) >= 10:
                    break
            
            logger.info(f"Extracted {len(puuids)} PUUIDs from featured games")
            
            # Get match history for each PUUID
            for puuid in puuids:
                player_matches = riot_client.get_match_ids_by_puuid(
                    puuid=puuid,
                    platform=platform,
                    count=min(count // len(puuids), 20),
                    queue=420  # Ranked solo
                )
                match_ids.update(player_matches)
                logger.info(f"  Got {len(player_matches)} matches from PUUID {puuid[:8]}...")
                
                if len(match_ids) >= count:
                    break
                
                time.sleep(1)  # Rate limiting
        
    except Exception as e:
        logger.error(f"Error fetching featured games: {e}")
    
    return match_ids


def collect_public_matches(
    platform: str = 'na1',
    count: int = 100,
    bucket: str = 'riftguru-matches-prod'
) -> Set[str]:
    """
    Collect matches from public sources.
    
    Args:
        platform: Riot platform
        count: Target number of matches
        bucket: S3 bucket
    
    Returns:
        Set of collected match IDs
    """
    riot_client = RiotAPIClient()
    s3_client = boto3.client('s3')
    
    logger.info(f"Collecting {count} public matches from {platform}")
    
    # Get match IDs from featured games
    match_ids = get_matches_from_featured_games(platform, count)
    
    logger.info(f"Found {len(match_ids)} unique match IDs")
    
    # Download and store matches
    successful = 0
    failed = 0
    
    for i, match_id in enumerate(match_ids, 1):
        logger.info(f"[{i}/{len(match_ids)}] Downloading {match_id}...")
        
        try:
            # Check if already exists
            key = f"raw/{match_id}.json"
            try:
                s3_client.head_object(Bucket=bucket, Key=key)
                logger.info(f"  ⊙ Already exists, skipping")
                successful += 1
                continue
            except:
                pass
            
            # Get match data
            match_data = riot_client.get_match(match_id, platform)
            
            if not match_data:
                logger.warning(f"  ⚠ Match not found")
                failed += 1
                continue
            
            # Verify timeline
            if 'info' not in match_data or 'timeline' not in match_data.get('info', {}):
                logger.warning(f"  ⚠ Missing timeline data")
                failed += 1
                continue
            
            # Store to S3
            s3_client.put_object(
                Bucket=bucket,
                Key=key,
                Body=json.dumps(match_data, indent=2),
                ContentType='application/json'
            )
            
            logger.info(f"  ✓ Stored to s3://{bucket}/{key}")
            successful += 1
            
            time.sleep(0.5)  # Rate limiting
            
        except Exception as e:
            logger.error(f"  ✗ Error: {e}")
            failed += 1
    
    logger.info(f"\nCollection Summary:")
    logger.info(f"  Successful: {successful}")
    logger.info(f"  Failed: {failed}")
    logger.info(f"  Total: {len(match_ids)}")
    
    return match_ids


def main():
    parser = argparse.ArgumentParser(
        description='Collect public matches (workaround for deprecated by-name endpoint)'
    )
    parser.add_argument(
        '--platform',
        type=str,
        default='na1',
        help='Riot platform (default: na1)'
    )
    parser.add_argument(
        '--count',
        type=int,
        default=100,
        help='Target number of matches (default: 100)'
    )
    parser.add_argument(
        '--bucket',
        type=str,
        default='riftguru-matches-prod',
        help='S3 bucket (default: riftguru-matches-prod)'
    )
    
    args = parser.parse_args()
    
    try:
        match_ids = collect_public_matches(
            platform=args.platform,
            count=args.count,
            bucket=args.bucket
        )
        
        logger.info(f"\n✓ Collected {len(match_ids)} matches successfully!")
        logger.info(f"\nNext steps:")
        logger.info(f"  1. Extract windows: python scripts/extract_all_windows.py")
        logger.info(f"  2. Auto-label: python scripts/auto_label_windows.py")
        logger.info(f"  3. Train model: python scripts/train_model.py")
        
    except Exception as e:
        logger.error(f"Collection failed: {e}", exc_info=True)
        sys.exit(1)


if __name__ == '__main__':
    main()
