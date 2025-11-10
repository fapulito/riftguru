#!/usr/bin/env python3
"""
Test script for Riot API integration
Usage: python scripts/test_riot_api.py <summoner_name> [platform]
"""
import sys
import os
import json

# Add lambda directory to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'lambda'))

from riot_api_client import RiotAPIClient


def test_summoner_lookup(summoner_name: str, platform: str = 'na1'):
    """Test summoner lookup by name using Account-V1 API."""
    print(f"\n{'='*60}")
    print(f"Testing Account Lookup: {summoner_name} on {platform}")
    print(f"{'='*60}")
    
    try:
        client = RiotAPIClient()
        
        # Parse into GameName#TagLine
        if '#' in summoner_name:
            game_name, tag_line = summoner_name.split('#', 1)
        else:
            game_name = summoner_name
            tag_line = platform.upper()
        
        region = client._get_regional_endpoint(platform)
        account = client.get_account_by_riot_id(game_name, tag_line, region)
        
        if account:
            print(f"✓ Account found!")
            print(f"  Game Name: {account.get('gameName')}")
            print(f"  Tag Line: {account.get('tagLine')}")
            print(f"  PUUID: {account.get('puuid')[:20]}...")
            return account
        else:
            print(f"✗ Account not found")
            print(f"  Try format: GameName#TagLine (e.g., Jojopyun#NA1)")
            return None
            
    except Exception as e:
        print(f"✗ Error: {str(e)}")
        return None


def test_match_history(puuid: str, platform: str = 'na1'):
    """Test fetching match history."""
    print(f"\n{'='*60}")
    print(f"Testing Match History")
    print(f"{'='*60}")
    
    try:
        client = RiotAPIClient()
        match_ids = client.get_match_ids_by_puuid(puuid, platform, count=5)
        
        print(f"✓ Found {len(match_ids)} matches")
        for i, match_id in enumerate(match_ids[:3], 1):
            print(f"  {i}. {match_id}")
        
        if len(match_ids) > 3:
            print(f"  ... and {len(match_ids) - 3} more")
        
        return match_ids
        
    except Exception as e:
        print(f"✗ Error: {str(e)}")
        return []


def test_match_data(match_id: str, platform: str = 'na1'):
    """Test fetching match data."""
    print(f"\n{'='*60}")
    print(f"Testing Match Data: {match_id}")
    print(f"{'='*60}")
    
    try:
        client = RiotAPIClient()
        match_data = client.get_match(match_id, platform)
        
        if match_data:
            info = match_data.get('info', {})
            print(f"✓ Match data retrieved")
            print(f"  Game Mode: {info.get('gameMode')}")
            print(f"  Duration: {info.get('gameDuration')}s")
            print(f"  Participants: {len(info.get('participants', []))}")
            
            # Show first participant
            if info.get('participants'):
                p = info['participants'][0]
                print(f"  Example: {p.get('summonerName')} played {p.get('championName')}")
                print(f"           K/D/A: {p.get('kills')}/{p.get('deaths')}/{p.get('assists')}")
                print(f"           Win: {p.get('win')}")
            
            return match_data
        else:
            print(f"✗ Match data not found")
            return None
            
    except Exception as e:
        print(f"✗ Error: {str(e)}")
        return None


def test_win_rate(puuid: str, platform: str = 'na1'):
    """Test win rate calculation."""
    print(f"\n{'='*60}")
    print(f"Testing Win Rate Calculation")
    print(f"{'='*60}")
    
    try:
        client = RiotAPIClient()
        win_rate_data = client.calculate_win_rate(puuid, platform, match_count=10)
        
        print(f"✓ Win rate calculated")
        print(f"  Win Rate: {win_rate_data['win_rate']:.1f}%")
        print(f"  Record: {win_rate_data['wins']}-{win_rate_data['losses']}")
        print(f"  Total Matches: {win_rate_data['total_matches']}")
        
        return win_rate_data
        
    except Exception as e:
        print(f"✗ Error: {str(e)}")
        return None


def test_player_stats(puuid: str, platform: str = 'na1'):
    """Test comprehensive player stats."""
    print(f"\n{'='*60}")
    print(f"Testing Player Stats")
    print(f"{'='*60}")
    
    try:
        client = RiotAPIClient()
        stats = client.get_player_stats(puuid, platform, match_count=10)
        
        print(f"✓ Player stats retrieved")
        print(f"  Win Rate: {stats['win_rate']:.1f}%")
        print(f"  KDA: {stats['kda']}")
        print(f"  Avg K/D/A: {stats['avg_kills']:.1f}/{stats['avg_deaths']:.1f}/{stats['avg_assists']:.1f}")
        print(f"  Champions played:")
        
        # Sort champions by games played
        sorted_champs = sorted(stats['champions'].items(), key=lambda x: x[1], reverse=True)
        for champ, games in sorted_champs[:5]:
            print(f"    - {champ}: {games} games")
        
        return stats
        
    except Exception as e:
        print(f"✗ Error: {str(e)}")
        return None


def test_api_key():
    """Test if API key is valid by making a simple request."""
    print(f"\n{'='*60}")
    print(f"Testing API Key Validity")
    print(f"{'='*60}")
    
    try:
        client = RiotAPIClient()
        # Use a real match ID to test - this is a public match that should always exist
        test_match_id = "NA1_4893214823"  # Known public match
        test_url = f"https://americas.api.riotgames.com/lol/match/v5/matches/{test_match_id}"
        
        import requests
        response = requests.get(test_url, headers={'X-Riot-Token': client.api_key}, timeout=10)
        
        if response.status_code == 401:
            print("✗ API Key is INVALID or EXPIRED")
            print("  Get a new key from: https://developer.riotgames.com/")
            return False
        elif response.status_code == 403:
            print("✗ API Key is FORBIDDEN (may be blacklisted or wrong permissions)")
            print("  Try regenerating your key at: https://developer.riotgames.com/")
            return False
        elif response.status_code == 404:
            print("✓ API Key is VALID (match not found, but auth worked)")
            return True
        elif response.status_code == 200:
            print("✓ API Key is VALID and working!")
            match_data = response.json()
            print(f"  Successfully fetched match data")
            print(f"  Game Mode: {match_data.get('info', {}).get('gameMode', 'N/A')}")
            return True
        elif response.status_code == 400:
            print("✓ API Key is VALID (400 means auth worked, request format issue)")
            return True
        else:
            print(f"? Unexpected status code: {response.status_code}")
            print(f"  Response: {response.text[:200]}")
            return False
            
    except Exception as e:
        print(f"✗ Error testing API key: {str(e)}")
        return False


def main():
    """Run all tests."""
    if len(sys.argv) < 2:
        print("Usage: python scripts/test_riot_api.py <GameName#TagLine> [platform]")
        print("       python scripts/test_riot_api.py --test-key")
        print("\nExamples:")
        print("  python scripts/test_riot_api.py Jojopyun#NA1")
        print("  python scripts/test_riot_api.py Doublelift#NA1 na1")
        print("  python scripts/test_riot_api.py --test-key")
        sys.exit(1)
    
    # Check for API key
    if not os.getenv('RIOT_API_KEY'):
        print("✗ Error: RIOT_API_KEY environment variable not set")
        print("  Set it with: $env:RIOT_API_KEY='your-api-key'  (PowerShell)")
        print("  Or: set RIOT_API_KEY=your-api-key  (CMD)")
        sys.exit(1)
    
    # Test key only mode
    if sys.argv[1] == '--test-key':
        test_api_key()
        sys.exit(0)
    
    summoner_name = sys.argv[1]
    platform = sys.argv[2] if len(sys.argv) > 2 else 'na1'
    
    print(f"\n{'#'*60}")
    print(f"# Riot API Integration Test")
    print(f"# Summoner: {summoner_name}")
    print(f"# Platform: {platform}")
    print(f"{'#'*60}")
    
    # Test 0: Validate API key first
    if not test_api_key():
        print("\n✗ API key validation failed. Please check your key.")
        sys.exit(1)
    
    # Test 1: Account lookup
    account = test_summoner_lookup(summoner_name, platform)
    if not account:
        print("\n✗ Account lookup failed")
        print("  Make sure to use format: GameName#TagLine")
        print("  Example: python scripts/test_riot_api.py Jojopyun#NA1")
        sys.exit(1)
    
    puuid = account.get('puuid')
    
    # Test 2: Match history
    match_ids = test_match_history(puuid, platform)
    
    # Test 3: Match data (if we have matches)
    if match_ids:
        test_match_data(match_ids[0], platform)
    
    # Test 4: Win rate
    test_win_rate(puuid, platform)
    
    # Test 5: Player stats
    test_player_stats(puuid, platform)
    
    print(f"\n{'='*60}")
    print(f"✓ All tests completed!")
    print(f"{'='*60}\n")


if __name__ == '__main__':
    main()
