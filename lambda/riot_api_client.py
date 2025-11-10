"""
Riot API Client
Utility module for interacting with Riot Games API
"""
import os
import logging
import requests
from typing import List, Dict, Optional
from time import sleep

logger = logging.getLogger()


class RiotAPIClient:
    """Client for Riot Games API v5"""
    
    # Regional routing values
    REGIONS = {
        'na1': 'americas',
        'br1': 'americas',
        'la1': 'americas',
        'la2': 'americas',
        'euw1': 'europe',
        'eun1': 'europe',
        'tr1': 'europe',
        'ru': 'europe',
        'kr': 'asia',
        'jp1': 'asia',
        'oc1': 'sea',
        'ph2': 'sea',
        'sg2': 'sea',
        'th2': 'sea',
        'tw2': 'sea',
        'vn2': 'sea'
    }
    
    def __init__(self, api_key: Optional[str] = None):
        """
        Initialize Riot API client.
        
        Args:
            api_key: Riot API key (defaults to RIOT_API_KEY env var)
        """
        self.api_key = api_key or os.getenv('RIOT_API_KEY')
        if not self.api_key:
            raise ValueError("RIOT_API_KEY must be provided or set in environment")
        
        self.headers = {
            'X-Riot-Token': self.api_key
        }
        self.session = requests.Session()
        self.session.headers.update(self.headers)
    
    def _get_regional_endpoint(self, platform: str) -> str:
        """Get regional routing value for platform."""
        return self.REGIONS.get(platform.lower(), 'americas')
    
    def _make_request(self, url: str, max_retries: int = 3) -> Dict:
        """
        Make HTTP request with retry logic.
        
        Args:
            url: Full URL to request
            max_retries: Maximum number of retries
            
        Returns:
            JSON response as dictionary
        """
        for attempt in range(max_retries):
            try:
                response = self.session.get(url, timeout=10)
                
                if response.status_code == 200:
                    return response.json()
                elif response.status_code == 429:
                    # Rate limited
                    retry_after = int(response.headers.get('Retry-After', 1))
                    logger.warning(f"Rate limited, retrying after {retry_after}s")
                    sleep(retry_after)
                    continue
                elif response.status_code == 404:
                    logger.warning(f"Resource not found: {url}")
                    return None
                else:
                    logger.error(f"API error {response.status_code}: {response.text}")
                    response.raise_for_status()
                    
            except requests.exceptions.RequestException as e:
                logger.error(f"Request failed (attempt {attempt + 1}/{max_retries}): {str(e)}")
                if attempt == max_retries - 1:
                    raise
                sleep(2 ** attempt)  # Exponential backoff
        
        return None
    
    def get_account_by_riot_id(self, game_name: str, tag_line: str, region: str = 'americas') -> Optional[Dict]:
        """
        Get account by Riot ID (new Account-V1 API).
        
        Args:
            game_name: Game name (e.g., "Doublelift")
            tag_line: Tag line (e.g., "NA1")
            region: Regional routing (americas, europe, asia, sea)
            
        Returns:
            Account data including puuid, gameName, tagLine
        """
        url = f"https://{region}.api.riotgames.com/riot/account/v1/accounts/by-riot-id/{game_name}/{tag_line}"
        return self._make_request(url)
    
    def get_summoner_by_name(self, summoner_name: str, platform: str = 'na1') -> Optional[Dict]:
        """
        Get summoner by name - DEPRECATED, use get_account_by_riot_id() instead.
        
        This method now redirects to Account-V1 API since Summoner-V4 is restricted.
        
        Args:
            summoner_name: Summoner name (format: "GameName#TagLine" or just "GameName")
            platform: Platform (na1, euw1, etc.)
            
        Returns:
            Account data with puuid, gameName, tagLine
        """
        logger.warning("get_summoner_by_name is deprecated. Use get_account_by_riot_id() instead.")
        
        # Parse summoner name into game_name and tag_line
        if '#' in summoner_name:
            game_name, tag_line = summoner_name.split('#', 1)
        else:
            game_name = summoner_name
            tag_line = platform.upper()
        
        region = self._get_regional_endpoint(platform)
        return self.get_account_by_riot_id(game_name, tag_line, region)
    
    def get_summoner_by_puuid(self, puuid: str, platform: str = 'na1') -> Optional[Dict]:
        """
        Get summoner by PUUID - DEPRECATED endpoint, returns None.
        
        Summoner-V4 API is restricted for development keys.
        Use Account-V1 API methods instead.
        
        Args:
            puuid: Player UUID
            platform: Platform (na1, euw1, etc.)
            
        Returns:
            None (endpoint is restricted)
        """
        logger.warning("get_summoner_by_puuid uses restricted Summoner-V4 API. Returning None.")
        logger.info("Player name lookup from PUUID is not available with development keys.")
        return None
    
    def get_match_ids_by_puuid(
        self,
        puuid: str,
        platform: str = 'na1',
        start: int = 0,
        count: int = 20,
        queue: Optional[int] = None,
        start_time: Optional[int] = None,
        end_time: Optional[int] = None
    ) -> List[str]:
        """
        Get match IDs for a player.
        
        Args:
            puuid: Player UUID
            platform: Platform (na1, euw1, etc.)
            start: Start index
            count: Number of matches (max 100)
            queue: Queue ID filter (420 = ranked solo, 440 = ranked flex)
            start_time: Epoch timestamp in seconds
            end_time: Epoch timestamp in seconds
            
        Returns:
            List of match IDs
        """
        region = self._get_regional_endpoint(platform)
        url = f"https://{region}.api.riotgames.com/lol/match/v5/matches/by-puuid/{puuid}/ids"
        
        params = {
            'start': start,
            'count': min(count, 100)
        }
        
        if queue:
            params['queue'] = queue
        if start_time:
            params['startTime'] = start_time
        if end_time:
            params['endTime'] = end_time
        
        # Add params to URL
        param_str = '&'.join(f"{k}={v}" for k, v in params.items())
        full_url = f"{url}?{param_str}"
        
        result = self._make_request(full_url)
        return result if result else []
    
    def get_match(self, match_id: str, platform: str = 'na1') -> Optional[Dict]:
        """
        Get match data by match ID.
        
        Args:
            match_id: Match ID (e.g., NA1_4567890123)
            platform: Platform (na1, euw1, etc.)
            
        Returns:
            Full match data including metadata, info, participants, timeline
        """
        region = self._get_regional_endpoint(platform)
        url = f"https://{region}.api.riotgames.com/lol/match/v5/matches/{match_id}"
        return self._make_request(url)
    
    def get_match_timeline(self, match_id: str, platform: str = 'na1') -> Optional[Dict]:
        """
        Get match timeline data.
        
        Args:
            match_id: Match ID
            platform: Platform (na1, euw1, etc.)
            
        Returns:
            Timeline data with frames and events
        """
        region = self._get_regional_endpoint(platform)
        url = f"https://{region}.api.riotgames.com/lol/match/v5/matches/{match_id}/timeline"
        return self._make_request(url)
    
    def calculate_win_rate(
        self,
        puuid: str,
        platform: str = 'na1',
        match_count: int = 20
    ) -> Dict:
        """
        Calculate player win rate from recent matches.
        
        Args:
            puuid: Player UUID
            platform: Platform
            match_count: Number of recent matches to analyze
            
        Returns:
            {
                "win_rate": float (0-100),
                "wins": int,
                "losses": int,
                "total_matches": int
            }
        """
        match_ids = self.get_match_ids_by_puuid(puuid, platform, count=match_count)
        
        if not match_ids:
            logger.warning(f"No matches found for puuid {puuid}")
            return {
                "win_rate": 0.0,
                "wins": 0,
                "losses": 0,
                "total_matches": 0
            }
        
        wins = 0
        total = 0
        
        for match_id in match_ids:
            match_data = self.get_match(match_id, platform)
            
            if not match_data:
                continue
            
            # Find player in participants
            participants = match_data.get('info', {}).get('participants', [])
            for participant in participants:
                if participant.get('puuid') == puuid:
                    total += 1
                    if participant.get('win'):
                        wins += 1
                    break
        
        win_rate = (wins / total * 100) if total > 0 else 0.0
        
        logger.info(f"Calculated win rate for {puuid}: {win_rate:.1f}% ({wins}/{total})")
        
        return {
            "win_rate": win_rate,
            "wins": wins,
            "losses": total - wins,
            "total_matches": total
        }
    
    def get_player_stats(
        self,
        puuid: str,
        platform: str = 'na1',
        match_count: int = 20
    ) -> Dict:
        """
        Get comprehensive player statistics.
        
        Args:
            puuid: Player UUID
            platform: Platform
            match_count: Number of recent matches to analyze
            
        Returns:
            Dictionary with win_rate, kda, most_played_champions, etc.
        """
        match_ids = self.get_match_ids_by_puuid(puuid, platform, count=match_count)
        
        if not match_ids:
            return {
                "win_rate": 0.0,
                "wins": 0,
                "losses": 0,
                "total_matches": 0,
                "kda": 0.0,
                "avg_kills": 0.0,
                "avg_deaths": 0.0,
                "avg_assists": 0.0,
                "champions": {}
            }
        
        wins = 0
        total = 0
        total_kills = 0
        total_deaths = 0
        total_assists = 0
        champions = {}
        
        for match_id in match_ids:
            match_data = self.get_match(match_id, platform)
            
            if not match_data:
                continue
            
            participants = match_data.get('info', {}).get('participants', [])
            for participant in participants:
                if participant.get('puuid') == puuid:
                    total += 1
                    
                    if participant.get('win'):
                        wins += 1
                    
                    total_kills += participant.get('kills', 0)
                    total_deaths += participant.get('deaths', 0)
                    total_assists += participant.get('assists', 0)
                    
                    champion = participant.get('championName', 'Unknown')
                    champions[champion] = champions.get(champion, 0) + 1
                    
                    break
        
        avg_kills = total_kills / total if total > 0 else 0
        avg_deaths = total_deaths / total if total > 0 else 0
        avg_assists = total_assists / total if total > 0 else 0
        kda = (avg_kills + avg_assists) / avg_deaths if avg_deaths > 0 else avg_kills + avg_assists
        
        return {
            "win_rate": (wins / total * 100) if total > 0 else 0.0,
            "wins": wins,
            "losses": total - wins,
            "total_matches": total,
            "kda": round(kda, 2),
            "avg_kills": round(avg_kills, 1),
            "avg_deaths": round(avg_deaths, 1),
            "avg_assists": round(avg_assists, 1),
            "champions": champions
        }
