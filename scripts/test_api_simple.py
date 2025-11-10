#!/usr/bin/env python3
"""
Simple Riot API Test

Tests the endpoints that work with new API keys:
- Featured games (spectator API)
- Match data (Match-V5 API)
- Match timeline (Match-V5 API)
"""

import os
import sys
import requests
import json

# Add lambda directory to path
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'lambda'))

from riot_api_client import RiotAPIClient


def test_api_key():
    """Test if API key is set and valid."""
    api_key = os.getenv('RIOT_API_KEY')
    
    if not api_key:
        print("❌ RIOT_API_KEY environment variable not set")
        print("\nSet it with:")
        print("  export RIOT_API_KEY='RGAPI-your-key-here'")
        return False
    
    print(f"✓ API key found: {api_key[:15]}...")
    return True


def test_featured_games(platform='na1'):
    """Test featured games endpoint (this should work!)."""
    print(f"\n{'='*60}")
    print("Testing Featured Games API")
    print(f"{'='*60}")
    
    try:
        client = RiotAPIClient()
        url = f"https://{platform}.api.riotgames.com/lol/spectator/v4/featured-games"
        
        print(f"Requesting: {url}")
        response = client._make_request(url)
        
        if response and 'gameList' in response:
            games = response['gameList']
            print(f"✓ Found {len(games)} featured games")
            
            if games:
                game = games[0]
                print(f"\nSample game:")
                print(f"  Game ID: {game.get('gameId')}")
                print(f"  Game Mode: {game.get('gameMode')}")
                print(f"  Participants: {len(game.get('participants', []))}")
                
                # Get a PUUID from the game
                participants = game.get('participants', [])
                if participants:
                    summoner_id = participants[0].get('summonerId')
                    print(f"\nTesting summoner lookup with ID: {summoner_id}")
                    
                    summoner_url = f"https://{platform}.api.riotgames.com/lol/summoner/v4/summoners/{summoner_id}"
                    summoner_data = client._make_request(summoner_url)
                    
                    if summoner_data:
                        puuid = summoner_data.get('puuid')
                        print(f"✓ Got PUUID: {puuid[:16]}...")
                        return puuid
            
            return True
        else:
            print("❌ No featured games found")
            return False
            
    except Exception as e:
        print(f"❌ Error: {e}")
        return False


def test_match_history(puuid, platform='na1'):
    """Test match history endpoint."""
    print(f"\n{'='*60}")
    print("Testing Match History API")
    print(f"{'='*60}")
    
    try:
        client = RiotAPIClient()
        
        print(f"Getting match history for PUUID: {puuid[:16]}...")
        match_ids = client.get_match_ids_by_puuid(
            puuid=puuid,
            platform=platform,
            count=5
        )
        
        if match_ids:
            print(f"✓ Found {len(match_ids)} recent matches")
            for i, match_id in enumerate(match_ids[:3], 1):
                print(f"  {i}. {match_id}")
            return match_ids[0] if match_ids else None
        else:
            print("❌ No matches found")
            return None
            
    except Exception as e:
        print(f"❌ Error: {e}")
        return None


def test_match_data(match_id, platform='na1'):
    """Test match data endpoint."""
    print(f"\n{'='*60}")
    print("Testing Match Data API")
    print(f"{'='*60}")
    
    try:
        client = RiotAPIClient()
        
        print(f"Getting match data for: {match_id}")
        match_data = client.get_match(match_id, platform)
        
        if match_data:
            info = match_data.get('info', {})
            print(f"✓ Match data retrieved")
            print(f"  Game Mode: {info.get('gameMode')}")
            print(f"  Game Duration: {info.get('gameDuration')}s")
            print(f"  Participants: {len(info.get('participants', []))}")
            
            # Check for timeline
            if 'timeline' in info:
                timeline = info['timeline']
                frames = timeline.get('frames', [])
                print(f"  Timeline Frames: {len(frames)}")
                print(f"✓ Timeline data available!")
                return True
            else:
                print(f"⚠ No timeline data in match")
                return False
        else:
            print("❌ Match data not found")
            return False
            
    except Exception as e:
        print(f"❌ Error: {e}")
        return False


def main():
    """Run all tests."""
    print("\n" + "="*60)
    print("RIOT API TEST")
    print("="*60)
    
    # Test 1: API key
    if not test_api_key():
        return False
    
    # Test 2: Featured games (this should work!)
    puuid = test_featured_games()
    if not puuid:
        print("\n❌ Featured games test failed")
        print("\nThis might mean:")
        print("  1. API key is invalid or expired")
        print("  2. Rate limit exceeded (wait 2 minutes)")
        print("  3. Network/firewall issue")
        return False
    
    # Test 3: Match history
    match_id = test_match_history(puuid)
    if not match_id:
        print("\n❌ Match history test failed")
        return False
    
    # Test 4: Match data with timeline
    has_timeline = test_match_data(match_id)
    
    # Summary
    print("\n" + "="*60)
    print("TEST SUMMARY")
    print("="*60)
    
    if has_timeline:
        print("✓ All tests passed!")
        print("\nYour API key works! You can now:")
        print("  1. Collect matches:")
        print("     python scripts/collect_public_matches.py --count 150")
        print("  2. Extract windows:")
        print("     python scripts/extract_all_windows.py")
        print("  3. Auto-label:")
        print("     python scripts/auto_label_windows.py")
        print("  4. Train model:")
        print("     python scripts/train_model.py")
        return True
    else:
        print("⚠ Tests passed but timeline data missing")
        print("\nYou can still collect matches, but they may not have timeline data.")
        return False


if __name__ == '__main__':
    import argparse
    
    parser = argparse.ArgumentParser(description='Test Riot API connection')
    parser.add_argument('--platform', type=str, default='na1', help='Platform (default: na1)')
    
    args = parser.parse_args()
    
    success = main()
    sys.exit(0 if success else 1)
