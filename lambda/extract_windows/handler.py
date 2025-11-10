"""
Extract Windows Lambda Function

Parses Riot API match timeline JSON into 30-second sliding windows with extracted features.
Implements rule-based filtering to identify potential clutch moments.
"""

import json
import os
import logging
import sys
from typing import Dict, List, Optional
from decimal import Decimal

import boto3
from botocore.exceptions import ClientError

# Add lambda directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))

from error_handler import (
    ErrorCode,
    create_error_response,
    log_structured_error,
    handle_exception
)

# Configure logging
logger = logging.getLogger()
logger.setLevel(logging.INFO)

# Initialize AWS clients
s3_client = boto3.client('s3')

# Environment variables
MATCHES_BUCKET = os.environ.get('MATCHES_BUCKET', 'riftguru-matches-prod')


def lambda_handler(event: Dict, context) -> Dict:
    """
    Lambda handler for extracting clutch windows from match timelines.
    
    Supports both single match and batch processing modes:
    
    Single match mode:
        Input: {
            "match_id": "NA1_4567890123",
            "s3_path": "s3://riftguru-matches-prod/raw/NA1_4567890123.json"
        }
        Output: {
            "match_id": "NA1_4567890123",
            "windows": [...]
        }
    
    Batch mode:
        Input: {
            "matches": [
                {"match_id": "NA1_123", "s3_path": "s3://..."},
                {"match_id": "NA1_456", "s3_path": "s3://..."}
            ]
        }
        Output: {
            "results": [
                {"match_id": "NA1_123", "windows": [...]},
                {"match_id": "NA1_456", "windows": [...]}
            ],
            "errors": [
                {"match_id": "NA1_789", "error_code": "...", "error_message": "..."}
            ]
        }
    """
    # Check if this is batch processing mode
    if 'matches' in event:
        return process_batch(event.get('matches', []))
    else:
        # Single match mode
        return process_single_match(event)


def process_single_match(event: Dict) -> Dict:
    """
    Process a single match and extract clutch windows.
    
    Args:
        event: Single match event with match_id and s3_path
    
    Returns:
        Result dict with match_id and windows, or error response
    """
    try:
        # Parse input event
        match_id = event.get('match_id')
        s3_path = event.get('s3_path')
        
        if not match_id or not s3_path:
            raise ValueError("Missing required fields: match_id and s3_path")
        
        logger.info(f"Processing match {match_id} from {s3_path}")
        
        # Download match JSON from S3
        match_data = download_match_from_s3(s3_path)
        
        if not match_data:
            # Graceful degradation: Log warning and return empty windows
            logger.warning(
                f"No match data found for {match_id} at {s3_path}. "
                f"Returning empty windows array to continue pipeline execution."
            )
            return {
                "match_id": match_id,
                "windows": []
            }
        
        # Extract timeline
        timeline = extract_timeline(match_data, match_id)
        
        if not timeline:
            # Graceful degradation: Log warning and return empty windows
            logger.warning(
                f"Timeline data is missing for match {match_id}. "
                f"This match will be skipped. Returning empty windows array to continue pipeline execution."
            )
            return {
                "match_id": match_id,
                "windows": []
            }
        
        # Extract windows with features
        windows = extract_windows(timeline, match_id)
        
        # Apply rule-based filter
        filtered_windows = apply_rule_based_filter(windows)
        
        logger.info(f"Extracted {len(filtered_windows)} clutch candidate windows from match {match_id}")
        
        return {
            "match_id": match_id,
            "windows": filtered_windows
        }
        
    except Exception as e:
        # Use structured error handling
        return handle_exception(
            exception=e,
            match_id=event.get('match_id', 'unknown'),
            default_error_code=ErrorCode.EXTRACTION_FAILED,
            additional_context={
                "s3_path": event.get('s3_path'),
                "lambda_function": "extract_windows"
            }
        )


def process_batch(matches: List[Dict]) -> Dict:
    """
    Process multiple matches with resilience.
    
    Implements batch processing resilience:
    - Catches exceptions for individual matches
    - Continues processing remaining matches
    - Aggregates errors in final response
    
    Args:
        matches: List of match dicts with match_id and s3_path
    
    Returns:
        Dict with results array (successful) and errors array (failed)
    """
    logger.info(f"Processing batch of {len(matches)} matches")
    
    results = []
    errors = []
    
    for match in matches:
        match_id = match.get('match_id', 'unknown')
        
        try:
            # Process single match
            result = process_single_match(match)
            
            # Check if result is an error response
            if 'error_code' in result:
                # This match failed, add to errors
                errors.append(result)
                logger.warning(
                    f"Match {match_id} failed with error: {result.get('error_code')} - "
                    f"{result.get('error_message')}"
                )
            else:
                # Success, add to results
                results.append(result)
                logger.info(
                    f"Successfully processed match {match_id}: "
                    f"{len(result.get('windows', []))} windows extracted"
                )
        
        except Exception as e:
            # Catch any unexpected exceptions and continue processing
            error_response = handle_exception(
                exception=e,
                match_id=match_id,
                default_error_code=ErrorCode.EXTRACTION_FAILED,
                additional_context={
                    "s3_path": match.get('s3_path'),
                    "lambda_function": "extract_windows",
                    "batch_processing": True
                }
            )
            errors.append(error_response)
            
            logger.error(
                f"Unexpected error processing match {match_id}: {str(e)}. "
                f"Continuing with remaining matches.",
                exc_info=True
            )
    
    # Log batch processing summary
    logger.info(
        f"Batch processing complete: {len(results)} successful, "
        f"{len(errors)} failed out of {len(matches)} total matches"
    )
    
    return {
        "results": results,
        "errors": errors,
        "summary": {
            "total_matches": len(matches),
            "successful": len(results),
            "failed": len(errors)
        }
    }


def download_match_from_s3(s3_path: str) -> Optional[Dict]:
    """
    Download match JSON from S3.
    
    Args:
        s3_path: S3 URI (e.g., s3://bucket/key)
    
    Returns:
        Parsed JSON dict or None if not found
    """
    try:
        # Parse S3 path
        if not s3_path.startswith('s3://'):
            raise ValueError(f"Invalid S3 path format: {s3_path}")
        
        path_parts = s3_path[5:].split('/', 1)
        bucket = path_parts[0]
        key = path_parts[1] if len(path_parts) > 1 else ''
        
        logger.info(f"Downloading from S3: bucket={bucket}, key={key}")
        
        # Download from S3
        response = s3_client.get_object(Bucket=bucket, Key=key)
        content = response['Body'].read().decode('utf-8')
        
        # Parse JSON
        match_data = json.loads(content)
        
        return match_data
        
    except ClientError as e:
        error_code = e.response['Error']['Code']
        if error_code == 'NoSuchKey':
            log_structured_error(
                error_code=ErrorCode.S3_DOWNLOAD_FAILED,
                error_message=f"S3 object not found: {s3_path}",
                additional_context={"s3_path": s3_path, "aws_error_code": error_code}
            )
            return None
        else:
            log_structured_error(
                error_code=ErrorCode.S3_DOWNLOAD_FAILED,
                error_message=f"S3 download error: {error_code}",
                additional_context={"s3_path": s3_path, "aws_error_code": error_code},
                exc_info=True
            )
            raise
    except json.JSONDecodeError as e:
        log_structured_error(
            error_code=ErrorCode.JSON_PARSE_FAILED,
            error_message=f"JSON parse error for {s3_path}: {str(e)}",
            additional_context={"s3_path": s3_path},
            exc_info=True
        )
        return None


def extract_timeline(match_data: Dict, match_id: str) -> Optional[Dict]:
    """
    Extract timeline data from match JSON.
    
    Implements graceful degradation for missing timeline data:
    - Logs warning when timeline data is missing
    - Returns None to allow pipeline to continue
    - Handles malformed JSON structures
    
    Args:
        match_data: Full match JSON from Riot API
        match_id: Match identifier for logging
    
    Returns:
        Timeline dict with frames array or None if missing
    """
    try:
        # Navigate to frames - check both info.frames and info.timeline.frames
        info = match_data.get('info', {})
        
        if not info:
            logger.warning(
                f"Match {match_id} has no 'info' field. "
                f"Timeline data is missing. Match will be skipped."
            )
            return None
        
        # Try info.frames first (new format), then info.timeline.frames (old format)
        frames = info.get('frames', [])
        
        if not frames:
            timeline = info.get('timeline', {})
            if timeline:
                frames = timeline.get('frames', [])
        
        if not frames:
            logger.warning(
                f"Match {match_id} has no timeline frames. "
                f"Timeline data is missing or empty. Match will be skipped."
            )
            return None
        
        logger.info(f"Found {len(frames)} timeline frames for match {match_id}")
        
        return {
            'frames': frames,
            'participants': info.get('participants', [])
        }
        
    except Exception as e:
        logger.warning(
            f"Error extracting timeline for match {match_id}: {str(e)}. "
            f"Timeline data is malformed or missing. Match will be skipped."
        )
        return None


def extract_windows(timeline: Dict, match_id: str) -> List[Dict]:
    """
    Extract 30-second sliding windows from timeline frames.
    
    Creates sliding windows of 30 seconds (30000ms) with 30-second steps.
    Each window aggregates events and participant data for feature extraction.
    
    Args:
        timeline: Timeline dict with frames and participants
        match_id: Match identifier for logging
    
    Returns:
        List of window dicts with start_timestamp and features
    """
    frames = timeline.get('frames', [])
    participants = timeline.get('participants', [])
    
    if not frames:
        logger.warning(f"No frames to process for match {match_id}")
        return []
    
    windows = []
    window_duration_ms = 30000  # 30 seconds
    step_size_ms = 30000  # 30 second steps (non-overlapping windows)
    
    # Build a flat list of all events with timestamps
    all_events = []
    participant_frames_by_timestamp = {}
    
    for frame in frames:
        frame_timestamp = frame.get('timestamp', 0)
        
        # Collect events from this frame
        events = frame.get('events', [])
        for event in events:
            event['frame_timestamp'] = frame_timestamp
            all_events.append(event)
        
        # Store participant frames for position calculations
        participant_frames = frame.get('participantFrames', {})
        if participant_frames:
            participant_frames_by_timestamp[frame_timestamp] = participant_frames
    
    # Sort events by timestamp
    all_events.sort(key=lambda e: e.get('timestamp', e.get('frame_timestamp', 0)))
    
    if not all_events:
        logger.info(f"No events found in match {match_id}")
        return []
    
    # Determine match duration
    first_timestamp = frames[0].get('timestamp', 0)
    last_timestamp = frames[-1].get('timestamp', 0)
    match_duration_ms = last_timestamp - first_timestamp
    
    logger.info(f"Match {match_id} duration: {match_duration_ms}ms, processing windows")
    
    # Create sliding windows
    current_start = first_timestamp
    
    while current_start + window_duration_ms <= last_timestamp:
        window_end = current_start + window_duration_ms
        
        # Extract events within this window
        window_events = [
            e for e in all_events
            if current_start <= e.get('timestamp', e.get('frame_timestamp', 0)) < window_end
        ]
        
        # Extract participant frames within this window
        window_participant_frames = {
            ts: pf for ts, pf in participant_frames_by_timestamp.items()
            if current_start <= ts < window_end
        }
        
        # Build features for this window (will be implemented in subtask 2.3)
        features = build_window_features(
            window_events,
            window_participant_frames,
            participants,
            match_id
        )
        
        windows.append({
            'start_timestamp': current_start,
            'end_timestamp': window_end,
            'features': features
        })
        
        # Move to next window
        current_start += step_size_ms
    
    # Handle edge case: if match is very short (< 30s), create at least one window
    if not windows and match_duration_ms > 0:
        logger.info(f"Match {match_id} is shorter than 30s, creating single window")
        
        features = build_window_features(
            all_events,
            participant_frames_by_timestamp,
            participants,
            match_id
        )
        
        windows.append({
            'start_timestamp': first_timestamp,
            'end_timestamp': last_timestamp,
            'features': features
        })
    
    logger.info(f"Extracted {len(windows)} windows from match {match_id}")
    
    return windows


def build_window_features(
    events: List[Dict],
    participant_frames: Dict,
    participants: List[Dict],
    match_id: str
) -> Dict:
    """
    Build feature vector for a window.
    
    Calculates all clutch detection features from events and participant data:
    - kill_count: Number of CHAMPION_KILL events
    - death_count: Number of CHAMPION_DEATH events (for player's team)
    - damage_taken: Total damage dealt to enemies
    - damage_received: Total damage received
    - objective_flag: 1 if major objective secured (Baron, Dragon, Tower)
    - crowd_control_time: Total CC duration in seconds
    - position_score: Average distance to enemy structures (0-1)
    - role_score: Encoded role (TOP=1, JUNGLE=2, MID=3, ADC=4, SUPPORT=5)
    - team_tactic: 1 if teammates coordinated (≥3 within 1000 units)
    
    Args:
        events: List of events in this window
        participant_frames: Dict of timestamp -> participant frames
        participants: List of participant info
        match_id: Match identifier for logging
    
    Returns:
        Feature dict with all calculated features
    """
    # Initialize feature counters
    kill_count = 0
    death_count = 0
    damage_taken = 0.0
    damage_received = 0.0
    objective_flag = 0
    crowd_control_time = 0.0
    
    # Process events
    for event in events:
        event_type = event.get('type', '')
        
        # Count kills
        if event_type == 'CHAMPION_KILL':
            kill_count += 1
            
            # Aggregate damage from kill event
            damage = event.get('damage', 0)
            if damage > 0:
                damage_taken += damage
        
        # Count deaths
        elif event_type == 'CHAMPION_DEATH':
            death_count += 1
        
        # Check for major objectives
        elif event_type == 'ELITE_MONSTER_KILL':
            monster_type = event.get('monsterType', '')
            if monster_type in ['BARON_NASHOR', 'DRAGON', 'RIFTHERALD']:
                objective_flag = 1
        
        elif event_type == 'BUILDING_KILL':
            building_type = event.get('buildingType', '')
            if building_type in ['TOWER_BUILDING', 'INHIBITOR_BUILDING']:
                objective_flag = 1
        
        # Aggregate crowd control time
        elif event_type == 'CHAMPION_SPECIAL_KILL':
            # CC events may be encoded differently in Riot API
            # This is a simplified approach
            cc_duration = event.get('ccDuration', 0)
            if cc_duration > 0:
                crowd_control_time += cc_duration / 1000.0  # Convert ms to seconds
        
        # Aggregate damage from damage events
        if 'damage' in event:
            damage_value = event.get('damage', 0)
            if event.get('victimId'):
                damage_taken += damage_value
        
        if 'damageReceived' in event:
            damage_received += event.get('damageReceived', 0)
    
    # Calculate position score (average distance to enemy structures)
    position_score = calculate_position_score(participant_frames, participants)
    
    # Encode role score
    role_score = calculate_role_score(participants)
    
    # Determine team tactic (coordination)
    team_tactic = calculate_team_tactic(participant_frames, participants)
    
    return {
        'kill_count': kill_count,
        'death_count': death_count,
        'damage_taken': float(damage_taken),
        'damage_received': float(damage_received),
        'objective_flag': objective_flag,
        'crowd_control_time': float(crowd_control_time),
        'position_score': float(position_score),
        'role_score': role_score,
        'team_tactic': team_tactic
    }


def calculate_position_score(participant_frames: Dict, participants: List[Dict]) -> float:
    """
    Calculate position score based on distance to enemy structures.
    
    Higher score = closer to enemy territory (more aggressive positioning).
    Score ranges from 0.0 (defensive) to 1.0 (deep in enemy territory).
    
    Args:
        participant_frames: Dict of timestamp -> participant frames
        participants: List of participant info
    
    Returns:
        Position score (0.0-1.0)
    """
    if not participant_frames or not participants:
        return 0.5  # Neutral default
    
    # Simplified calculation: average distance from base
    # In a real implementation, we'd calculate distance to enemy nexus/towers
    # Map dimensions: approximately 14000x14000 units
    # Blue side base: ~400, 400
    # Red side base: ~14000, 14000
    
    total_score = 0.0
    count = 0
    
    for timestamp, frames in participant_frames.items():
        for participant_id, frame_data in frames.items():
            position = frame_data.get('position', {})
            x = position.get('x', 7000)  # Default to center
            y = position.get('y', 7000)
            
            # Calculate distance from center (normalized)
            # Closer to enemy base = higher score
            distance_from_center = ((x - 7000) ** 2 + (y - 7000) ** 2) ** 0.5
            max_distance = 7000 * (2 ** 0.5)  # Diagonal distance
            
            # Normalize to 0-1
            normalized_score = min(1.0, distance_from_center / max_distance)
            total_score += normalized_score
            count += 1
    
    if count == 0:
        return 0.5
    
    return total_score / count


def calculate_role_score(participants: List[Dict]) -> int:
    """
    Encode role as numeric score.
    
    Role encoding:
    - TOP = 1
    - JUNGLE = 2
    - MID = 3
    - ADC/BOTTOM = 4
    - SUPPORT = 5
    - UNKNOWN = 3 (default to MID)
    
    Args:
        participants: List of participant info
    
    Returns:
        Role score (1-5)
    """
    if not participants:
        return 3  # Default to MID
    
    # Use first participant's role (in real implementation, we'd track specific player)
    participant = participants[0]
    role = participant.get('role', '').upper()
    lane = participant.get('lane', '').upper()
    individual_position = participant.get('individualPosition', '').upper()
    
    # Map role to score
    role_mapping = {
        'TOP': 1,
        'JUNGLE': 2,
        'MID': 3,
        'MIDDLE': 3,
        'ADC': 4,
        'BOTTOM': 4,
        'BOT': 4,
        'SUPPORT': 5,
        'UTILITY': 5
    }
    
    # Try different role fields
    for role_field in [individual_position, role, lane]:
        if role_field in role_mapping:
            return role_mapping[role_field]
    
    return 3  # Default to MID


def calculate_team_tactic(participant_frames: Dict, participants: List[Dict]) -> int:
    """
    Determine if team showed coordination (teammates within 1000 units).
    
    Returns 1 if ≥3 teammates were within 1000 units during the window,
    indicating coordinated team play.
    
    Args:
        participant_frames: Dict of timestamp -> participant frames
        participants: List of participant info
    
    Returns:
        1 if coordinated, 0 otherwise
    """
    if not participant_frames or not participants:
        return 0
    
    proximity_threshold = 1000  # units
    required_teammates = 3
    
    # Check each timestamp
    for timestamp, frames in participant_frames.items():
        positions = []
        
        # Collect all participant positions
        for participant_id, frame_data in frames.items():
            position = frame_data.get('position', {})
            x = position.get('x')
            y = position.get('y')
            
            if x is not None and y is not None:
                positions.append((x, y))
        
        # Check if any group of 3+ players are within proximity threshold
        if len(positions) >= required_teammates:
            for i, pos1 in enumerate(positions):
                nearby_count = 1  # Count self
                
                for j, pos2 in enumerate(positions):
                    if i != j:
                        distance = ((pos1[0] - pos2[0]) ** 2 + (pos1[1] - pos2[1]) ** 2) ** 0.5
                        if distance <= proximity_threshold:
                            nearby_count += 1
                
                if nearby_count >= required_teammates:
                    return 1  # Found coordinated team play
    
    return 0


def apply_rule_based_filter(windows: List[Dict]) -> List[Dict]:
    """
    Apply rule-based filter to identify clutch candidate windows.
    
    Filters windows based on clutch detection criteria:
    - kill_count ≥ 3 (multi-kill)
    - objective_flag = 1 (major objective secured)
    - crowd_control_time ≥ 5 seconds (significant CC)
    
    A window passes if it meets ANY of these criteria.
    
    Args:
        windows: List of windows with features
    
    Returns:
        Filtered list of windows meeting clutch criteria
    """
    filtered_windows = []
    
    for window in windows:
        features = window.get('features', {})
        
        # Extract feature values
        kill_count = features.get('kill_count', 0)
        objective_flag = features.get('objective_flag', 0)
        crowd_control_time = features.get('crowd_control_time', 0.0)
        
        # Apply filter rules (OR logic - any condition passes)
        is_clutch_candidate = (
            kill_count >= 3 or
            objective_flag == 1 or
            crowd_control_time >= 5.0
        )
        
        if is_clutch_candidate:
            filtered_windows.append(window)
    
    logger.info(f"Filtered {len(windows)} windows to {len(filtered_windows)} clutch candidates")
    
    return filtered_windows
