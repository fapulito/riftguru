#!/usr/bin/env python3
"""
Interactive Window Labeling Tool

Allows manual labeling of extracted windows for training data.
"""

import json
import argparse
import logging
import os
from typing import List, Dict

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def format_timestamp(timestamp_ms: int) -> str:
    """Format timestamp from milliseconds to MM:SS."""
    total_seconds = timestamp_ms // 1000
    minutes = total_seconds // 60
    seconds = total_seconds % 60
    return f"{minutes:02d}:{seconds:02d}"


def display_window(window: Dict, index: int, total: int):
    """Display window information for labeling."""
    print(f"\n{'='*70}")
    print(f"Window {index}/{total}")
    print(f"{'='*70}")
    print(f"Match ID: {window.get('match_id', 'unknown')}")
    print(f"Timestamp: {format_timestamp(window.get('start_timestamp', 0))}")
    print(f"\nFeatures:")
    
    features = window.get('features', {})
    print(f"  Kills: {features.get('kill_count', 0)}")
    print(f"  Deaths: {features.get('death_count', 0)}")
    print(f"  Damage Dealt: {features.get('damage_taken', 0):.0f}")
    print(f"  Damage Received: {features.get('damage_received', 0):.0f}")
    print(f"  Objective Secured: {'Yes' if features.get('objective_flag', 0) == 1 else 'No'}")
    print(f"  CC Time: {features.get('crowd_control_time', 0):.1f}s")
    print(f"  Position Score: {features.get('position_score', 0):.2f}")
    print(f"  Role: {['Unknown', 'Top', 'Jungle', 'Mid', 'ADC', 'Support'][features.get('role_score', 0)]}")
    print(f"  Team Coordination: {'Yes' if features.get('team_tactic', 0) == 1 else 'No'}")
    print(f"{'='*70}")


def label_windows_interactive(
    input_file: str = "data/unlabeled_windows.json",
    output_file: str = "data/labeled_windows.json",
    resume: bool = True
) -> List[Dict]:
    """
    Interactive labeling tool.
    
    Args:
        input_file: Path to unlabeled windows JSON
        output_file: Path to save labeled windows
        resume: Resume from existing labeled file
    
    Returns:
        List of labeled windows
    """
    # Load unlabeled windows
    logger.info(f"Loading windows from {input_file}")
    with open(input_file, 'r') as f:
        windows = json.load(f)
    
    logger.info(f"Loaded {len(windows)} windows")
    
    # Load existing labeled windows if resuming
    labeled_windows = []
    labeled_match_timestamps = set()
    
    if resume and os.path.exists(output_file):
        logger.info(f"Resuming from {output_file}")
        with open(output_file, 'r') as f:
            labeled_windows = json.load(f)
        
        # Track which windows are already labeled
        for window in labeled_windows:
            key = (window.get('match_id'), window.get('start_timestamp'))
            labeled_match_timestamps.add(key)
        
        logger.info(f"Already labeled: {len(labeled_windows)} windows")
    
    # Filter out already labeled windows
    remaining_windows = [
        w for w in windows
        if (w.get('match_id'), w.get('start_timestamp')) not in labeled_match_timestamps
    ]
    
    logger.info(f"Remaining to label: {len(remaining_windows)} windows")
    
    if not remaining_windows:
        logger.info("All windows are already labeled!")
        return labeled_windows
    
    print(f"\n{'='*70}")
    print("Interactive Labeling Tool")
    print(f"{'='*70}")
    print("Instructions:")
    print("  y = Clutch moment (label = 1)")
    print("  n = Not clutch (label = 0)")
    print("  s = Skip this window")
    print("  q = Quit and save progress")
    print(f"{'='*70}\n")
    
    # Label windows
    for i, window in enumerate(remaining_windows, 1):
        display_window(window, i, len(remaining_windows))
        
        # Get label from user
        while True:
            label = input("\nIs this clutch? (y/n/s/q): ").lower().strip()
            if label in ['y', 'n', 's', 'q']:
                break
            print("Invalid input. Please enter y, n, s, or q.")
        
        if label == 'q':
            logger.info("Quitting and saving progress...")
            break
        
        if label == 's':
            logger.info("Skipping window")
            continue
        
        # Add label to window
        window['label'] = 1 if label == 'y' else 0
        labeled_windows.append(window)
        
        logger.info(f"Labeled as: {'CLUTCH' if label == 'y' else 'NOT CLUTCH'}")
        
        # Save progress every 10 windows
        if len(labeled_windows) % 10 == 0:
            with open(output_file, 'w') as f:
                json.dump(labeled_windows, f, indent=2)
            logger.info(f"Progress saved: {len(labeled_windows)} windows labeled")
    
    # Final save
    with open(output_file, 'w') as f:
        json.dump(labeled_windows, f, indent=2)
    
    # Calculate statistics
    clutch_count = sum(1 for w in labeled_windows if w.get('label') == 1)
    non_clutch_count = len(labeled_windows) - clutch_count
    
    logger.info(f"\n{'='*70}")
    logger.info(f"Labeling Summary:")
    logger.info(f"  Total labeled: {len(labeled_windows)}")
    logger.info(f"  Clutch: {clutch_count} ({clutch_count/len(labeled_windows)*100:.1f}%)")
    logger.info(f"  Non-clutch: {non_clutch_count} ({non_clutch_count/len(labeled_windows)*100:.1f}%)")
    logger.info(f"  Saved to: {output_file}")
    logger.info(f"{'='*70}")
    
    if len(labeled_windows) < 5000:
        logger.warning(f"⚠ Need at least 5000 labeled windows for training (currently: {len(labeled_windows)})")
    else:
        logger.info(f"✓ Have enough labeled windows for training!")
    
    return labeled_windows


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description='Interactive window labeling tool'
    )
    parser.add_argument(
        '--input',
        type=str,
        default='data/unlabeled_windows.json',
        help='Input file with unlabeled windows (default: data/unlabeled_windows.json)'
    )
    parser.add_argument(
        '--output',
        type=str,
        default='data/labeled_windows.json',
        help='Output file for labeled windows (default: data/labeled_windows.json)'
    )
    parser.add_argument(
        '--no-resume',
        action='store_true',
        help='Start fresh instead of resuming from existing labels'
    )
    
    args = parser.parse_args()
    
    try:
        # Label windows
        labeled_windows = label_windows_interactive(
            input_file=args.input,
            output_file=args.output,
            resume=not args.no_resume
        )
        
        logger.info("Labeling session completed")
        logger.info(f"Next step: Upload to S3 and train model")
        logger.info(f"  aws s3 cp {args.output} s3://riftguru-training-data-prod/training-windows/")
        
    except KeyboardInterrupt:
        logger.info("\nLabeling interrupted by user")
    except Exception as e:
        logger.error(f"Labeling failed: {e}")
        raise


if __name__ == '__main__':
    main()
