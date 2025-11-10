#!/usr/bin/env python3
"""
Match Data Collection Script

Fetches match data from Riot API for multiple players and stores to S3.
Includes timeline data required for clutch moment detection.
"""

import boto3
import json
import sys
import os
import time
import argparse
import logging
from typing import List, Set

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'lambda'))

from riot_api_client import RiotAPIClient

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def collect_matches_for_players(
    summoner_names: List[str],
    platform: str = "na1",
    count: int = 100,
    bucket: str = "riftguru-matches-prod",
    queue: int = 420,
    use_puuids: bool = False
) -> Set[str]:
    """
    Collect match data for multiple players.
    
    Args:
        summoner_names: List of summoner names OR PUUIDs (if use_puuids=True)
        platform: Riot platform (na1, euw1, kr, etc.)
        count: Number of matches per player
        bucket: S3 bucket to store matches
        queue: Queue ID (420=ranked solo, 440=ranked flex)
        use_puuids: If True, treat summoner_names as PUUIDs
    
    Returns:
        Set of unique match IDs collected
    """
    riot_client = RiotAPIClient()
    s3_client = boto3.client('s3')
    
    all_match_ids = set()
    
    logger.info(f"Collecting matches for {len(summoner_names)} players")
    logger.info(f"Platform: {platform}, Queue: {queue}, Count per player: {count}")
    
    for i, identifier in enumerate(summoner_names, 1):
        logger.info(f"[{i}/{len(summoner_names)}] Fetching matches for {identifier}...")
        
        try:
            if use_puuids:
                # Identifier is already a PUUID
                puuid = identifier
                logger.info(f"  Using PUUID: {puuid}")
            else:
                # Try to get summoner info (may fail with new API keys)
                summoner = riot_client.get_summoner_by_name(identifier, platform)
                
                if not summoner:
                    logger.warning(f"  ⚠ Summoner not found: {identifier}")
                    logger.warning(f"  ⚠ Summoner-V4 by-name endpoint is deprecated.")
                    logger.warning(f"  ⚠ Use --puuids flag and provide PUUIDs directly")
                    continue
                
                puuid = summoner['puuid']
                logger.info(f"  Found PUUID: {puuid}")
            
            # Get match IDs
            match_ids = riot_client.get_match_ids_by_puuid(
                puuid=puuid,
                platform=platform,
                count=count,
                queue=queue
            )
            
            logger.info(f"  Found {len(match_ids)} matches")
            all_match_ids.update(match_ids)
            
            # Rate limiting: wait between players
            time.sleep(1)
            
        except Exception as e:
            logger.error(f"  ✗ Error fetching matches for {summoner_name}: {e}")
            continue
    
    logger.info(f"\nTotal unique matches collected: {len(all_match_ids)}")
    
    # Download and store each match
    successful = 0
    failed = 0
    
    for i, match_id in enumerate(all_match_ids, 1):
        logger.info(f"[{i}/{len(all_match_ids)}] Downloading {match_id}...")
        
        try:
            # Check if match already exists in S3
            key = f"raw/{match_id}.json"
            try:
                s3_client.head_object(Bucket=bucket, Key=key)
                logger.info(f"  ⊙ Already exists in S3, skipping")
                successful += 1
                continue
            except:
                pass  # Object doesn't exist, proceed with download
            
            # Get match details
            match_data = riot_client.get_match(match_id, platform)
            
            if not match_data:
                logger.warning(f"  ⚠ Match not found")
                failed += 1
                continue
            
            # Get timeline data separately
            timeline_data = riot_client.get_match_timeline(match_id, platform)
            
            if not timeline_data:
                logger.warning(f"  ⚠ Timeline not found")
                failed += 1
                continue
            
            # Merge timeline frames directly into match info
            if 'info' not in match_data:
                match_data['info'] = {}
            
            # Extract frames from timeline response and add to match info
            if 'info' in timeline_data and 'frames' in timeline_data['info']:
                match_data['info']['frames'] = timeline_data['info']['frames']
            else:
                logger.warning(f"  ⚠ Timeline has unexpected structure")
                failed += 1
                continue
            
            # Store to S3
            s3_client.put_object(
                Bucket=bucket,
                Key=key,
                Body=json.dumps(match_data, indent=2),
                ContentType='application/json',
                Metadata={
                    'match_id': match_id,
                    'platform': platform,
                    'collected_at': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())
                }
            )
            
            logger.info(f"  ✓ Stored to s3://{bucket}/{key}")
            successful += 1
            
            # Rate limiting: wait between matches
            time.sleep(0.5)
            
        except Exception as e:
            logger.error(f"  ✗ Error: {e}")
            failed += 1
            continue
    
    logger.info(f"\n{'='*60}")
    logger.info(f"Collection Summary:")
    logger.info(f"  Total matches: {len(all_match_ids)}")
    logger.info(f"  Successful: {successful}")
    logger.info(f"  Failed: {failed}")
    logger.info(f"  Success rate: {successful/len(all_match_ids)*100:.1f}%")
    logger.info(f"{'='*60}")
    
    return all_match_ids


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description='Collect match data from Riot API and store to S3'
    )
    parser.add_argument(
        '--players',
        type=str,
        nargs='+',
        required=True,
        help='List of summoner names to collect matches for'
    )
    parser.add_argument(
        '--platform',
        type=str,
        default='na1',
        help='Riot platform (na1, euw1, kr, etc.)'
    )
    parser.add_argument(
        '--count',
        type=int,
        default=100,
        help='Number of matches per player (default: 100)'
    )
    parser.add_argument(
        '--bucket',
        type=str,
        default='riftguru-matches-prod',
        help='S3 bucket to store matches (default: riftguru-matches-prod)'
    )
    parser.add_argument(
        '--queue',
        type=int,
        default=420,
        help='Queue ID (420=ranked solo, 440=ranked flex, default: 420)'
    )
    parser.add_argument(
        '--puuids',
        action='store_true',
        help='Treat --players as PUUIDs instead of summoner names'
    )
    
    args = parser.parse_args()
    
    try:
        # Collect matches
        match_ids = collect_matches_for_players(
            summoner_names=args.players,
            platform=args.platform,
            count=args.count,
            bucket=args.bucket,
            queue=args.queue,
            use_puuids=args.puuids
        )
        
        logger.info("Match collection completed successfully")
        
    except Exception as e:
        logger.error(f"Match collection failed: {e}")
        raise


if __name__ == '__main__':
    main()
