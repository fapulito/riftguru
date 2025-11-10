"""
Basic tests for Enrich Narratives Lambda handler.

These tests verify core functionality without requiring AWS credentials.
"""

import json
from handler import (
    format_timestamp,
    get_objective_type,
    build_narrative_prompt,
    generate_fallback_narrative
)


def test_format_timestamp():
    """Test timestamp formatting to MM:SS."""
    # Test 12:00
    assert format_timestamp(720000) == "12:00"
    
    # Test 00:30
    assert format_timestamp(30000) == "00:30"
    
    # Test 25:45
    assert format_timestamp(1545000) == "25:45"
    
    print("✓ test_format_timestamp passed")


def test_get_objective_type():
    """Test objective type extraction."""
    # No objective
    features = {"objective_flag": 0}
    assert get_objective_type(features) == "None"
    
    # With objective
    features = {"objective_flag": 1, "objective_type": "BARON_NASHOR"}
    assert get_objective_type(features) == "Baron Nashor"
    
    # Dragon
    features = {"objective_flag": 1, "objective_type": "DRAGON"}
    assert get_objective_type(features) == "Dragon"
    
    print("✓ test_get_objective_type passed")


def test_build_narrative_prompt():
    """Test prompt template generation."""
    features = {
        "kill_count": 3,
        "death_count": 0,
        "objective_flag": 1,
        "objective_type": "BARON_NASHOR",
        "team_tactic": 1,
        "crowd_control_time": 8.5
    }
    
    prompt = build_narrative_prompt(
        player_name="TestPlayer",
        champion="Yasuo",
        start_timestamp=720000,
        features=features
    )
    
    # Verify key elements are in prompt
    assert "TestPlayer" in prompt
    assert "Yasuo" in prompt
    assert "12:00" in prompt
    assert "3 kills" in prompt
    assert "Baron Nashor" in prompt
    assert "coordinated team play" in prompt
    assert "8.5 seconds of crowd control" in prompt
    assert "50-150 words" in prompt
    
    print("✓ test_build_narrative_prompt passed")


def test_generate_fallback_narrative():
    """Test fallback narrative generation."""
    # With objective
    features = {
        "kill_count": 3,
        "objective_flag": 1,
        "objective_type": "BARON_NASHOR"
    }
    
    narrative = generate_fallback_narrative(
        player_name="TestPlayer",
        champion="Yasuo",
        start_timestamp=720000,
        features=features
    )
    
    assert "TestPlayer" in narrative
    assert "3-kill" in narrative
    assert "12:00" in narrative
    assert "Baron Nashor" in narrative
    assert "Yasuo" in narrative
    
    # Without objective
    features = {
        "kill_count": 2,
        "objective_flag": 0
    }
    
    narrative = generate_fallback_narrative(
        player_name="TestPlayer",
        champion="Zed",
        start_timestamp=480000,
        features=features
    )
    
    assert "TestPlayer" in narrative
    assert "2-kill" in narrative
    assert "08:00" in narrative
    assert "Zed" in narrative
    assert "Baron Nashor" not in narrative
    
    print("✓ test_generate_fallback_narrative passed")


def test_prompt_without_objective():
    """Test prompt generation without objective."""
    features = {
        "kill_count": 2,
        "death_count": 1,
        "objective_flag": 0,
        "team_tactic": 0,
        "crowd_control_time": 2.0
    }
    
    prompt = build_narrative_prompt(
        player_name="SoloPlayer",
        champion="Zed",
        start_timestamp=480000,
        features=features
    )
    
    assert "SoloPlayer" in prompt
    assert "Zed" in prompt
    assert "08:00" in prompt
    assert "2 kills" in prompt
    assert "solo effort" in prompt
    
    print("✓ test_prompt_without_objective passed")


if __name__ == "__main__":
    print("Running Enrich Narratives Lambda tests...\n")
    
    test_format_timestamp()
    test_get_objective_type()
    test_build_narrative_prompt()
    test_generate_fallback_narrative()
    test_prompt_without_objective()
    
    print("\n✅ All tests passed!")
