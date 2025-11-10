#!/usr/bin/env python3
"""
Test Account V1 API - the CORRECT way to look up players
"""
import os
import sys
import requests

def test_account_v1():
    """Test Account V1 API with a known player."""
    api_key = os.getenv('RIOT_API_KEY')
    
    if not api_key:
        print("❌ RIOT_API_KEY not set")
        return False
    
    print(f"✓ API key: {api_key[:15]}...")
    
    # Test with an active NA player
    game_name = "Jojopyun"
    tag_line = "NA1"
    region = "americas"
    
    url = f"https://{region}.api.riotgames.com/riot/account/v1/accounts/by-riot-id/{game_name}/{tag_line}"
    
    print(f"\nTesting Account V1 API:")
    print(f"  URL: {url}")
    print(f"  Player: {game_name}#{tag_line}")
    
    headers = {'X-Riot-Token': api_key}
    
    try:
        response = requests.get(url, headers=headers, timeout=10)
        
        print(f"\nResponse Status: {response.status_code}")
        
        if response.status_code == 200:
            data = response.json()
            print(f"✓ SUCCESS!")
            print(f"  PUUID: {data.get('puuid')}")
            print(f"  Game Name: {data.get('gameName')}")
            print(f"  Tag Line: {data.get('tagLine')}")
            
            # Now test match history with this PUUID
            puuid = data.get('puuid')
            match_url = f"https://{region}.api.riotgames.com/lol/match/v5/matches/by-puuid/{puuid}/ids?count=5"
            
            print(f"\nTesting Match V5 API:")
            print(f"  URL: {match_url}")
            
            match_response = requests.get(match_url, headers=headers, timeout=10)
            print(f"  Status: {match_response.status_code}")
            
            if match_response.status_code == 200:
                matches = match_response.json()
                print(f"✓ Found {len(matches)} matches!")
                for i, match_id in enumerate(matches[:3], 1):
                    print(f"    {i}. {match_id}")
                return True
            else:
                print(f"❌ Match API failed: {match_response.text}")
                return False
                
        elif response.status_code == 403:
            print(f"❌ FORBIDDEN - API key invalid or expired")
            print(f"   Get new key: https://developer.riotgames.com/")
            return False
        elif response.status_code == 404:
            print(f"❌ Player not found")
            return False
        else:
            print(f"❌ Error: {response.text}")
            return False
            
    except Exception as e:
        print(f"❌ Exception: {e}")
        return False

if __name__ == '__main__':
    success = test_account_v1()
    sys.exit(0 if success else 1)
