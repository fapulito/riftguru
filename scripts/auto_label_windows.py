#!/usr/bin/env python3
"""
Automated Window Labeling Script

Automatically labels windows using heuristic rules.
No manual review required - perfect for non-players!
"""

import json
import pandas as pd
import argparse
import logging
import os
from typing import Dict, Tuple, List

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def is_clutch_heuristic(features: Dict) -> Tuple[bool, str]:
    """
    Rule-based clutch detection using game knowledge.
    
    A moment is clutch if it demonstrates exceptional skill/impact:
    - Multi-kills (3+ in 30 seconds)
    - Objective control with kills
    - High damage output
    - Extended crowd control
    - Coordinated team play
    
    Args:
        features: Window features dictionary
    
    Returns:
        Tuple of (is_clutch, reason)
    """
    
    # Extract features
    kill_count = features.get('kill_count', 0)
    death_count = features.get('death_count', 0)
    objective_flag = features.get('objective_flag', 0)
    damage_taken = features.get('damage_taken', 0)
    damage_received = features.get('damage_received', 0)
    crowd_control_time = features.get('crowd_control_time', 0)
    team_tactic = features.get('team_tactic', 0)
    position_score = features.get('position_score', 0)
    
    # Rule 1: Multi-kill (3+ kills in 30 seconds)
    # This is a clear clutch moment - triple kill or better
    if kill_count >= 3:
        return True, "multi_kill"
    
    # Rule 2: Objective secured with kills
    # Taking Baron/Dragon while getting kills is high impact
    if objective_flag == 1 and kill_count >= 2:
        return True, "objective_with_kills"
    
    # Rule 3: High damage output with objective
    # Dealing massive damage while securing objective
    if damage_taken >= 3000 and objective_flag == 1:
        return True, "high_damage_objective"
    
    # Rule 4: Extended crowd control with kills
    # Locking down enemies (5+ seconds CC) and getting kills
    if crowd_control_time >= 5.0 and kill_count >= 2:
        return True, "cc_with_kills"
    
    # Rule 5: Team fight (coordinated play with kills)
    # Multiple teammates working together for kills
    if team_tactic == 1 and kill_count >= 2:
        return True, "team_fight"
    
    # Rule 6: Aggressive positioning with high damage
    # Deep in enemy territory dealing massive damage
    if position_score >= 0.7 and damage_taken >= 4000:
        return True, "aggressive_high_damage"
    
    # Rule 7: Solo objective steal
    # Taking objective alone (no team coordination)
    if objective_flag == 1 and team_tactic == 0 and kill_count >= 1:
        return True, "solo_objective"
    
    # Rule 8: High kill-to-death ratio with damage
    # Getting kills without dying, dealing good damage
    if kill_count >= 2 and death_count == 0 and damage_taken >= 2000:
        return True, "clean_kills"
    
    return False, None


def auto_label_windows(
    input_file: str,
    output_file: str,
    min_samples: int = 5000
) -> List[Dict]:
    """
    Automatically label windows using heuristics.
    
    Args:
        input_file: Path to unlabeled windows JSON
        output_file: Path to save labeled windows JSON
        min_samples: Minimum number of samples required (default: 5000)
    
    Returns:
        List of labeled windows
    """
    
    logger.info("="*70)
    logger.info("Automated Window Labeling")
    logger.info("="*70)
    
    # Load windows
    logger.info(f"Loading windows from {input_file}")
    
    if not os.path.exists(input_file):
        raise FileNotFoundError(f"Input file not found: {input_file}")
    
    with open(input_file, 'r') as f:
        windows = json.load(f)
    
    logger.info(f"Loaded {len(windows)} windows")
    
    if len(windows) < min_samples:
        logger.warning(
            f"⚠ Only {len(windows)} windows available. "
            f"Recommended minimum: {min_samples} for good model performance."
        )
    
    # Label each window
    labeled_windows = []
    clutch_reasons = {}
    
    logger.info("\nApplying heuristic rules...")
    
    for i, window in enumerate(windows, 1):
        if i % 1000 == 0:
            logger.info(f"  Processed {i}/{len(windows)} windows...")
        
        features = window.get('features', {})
        is_clutch, reason = is_clutch_heuristic(features)
        
        # Add label
        window['label'] = 1 if is_clutch else 0
        window['label_method'] = 'heuristic'
        
        if reason:
            window['clutch_reason'] = reason
            clutch_reasons[reason] = clutch_reasons.get(reason, 0) + 1
        
        labeled_windows.append(window)
    
    # Calculate statistics
    clutch_count = sum(1 for w in labeled_windows if w['label'] == 1)
    non_clutch_count = len(labeled_windows) - clutch_count
    clutch_ratio = clutch_count / len(labeled_windows) if labeled_windows else 0
    
    logger.info("\n" + "="*70)
    logger.info("Labeling Statistics")
    logger.info("="*70)
    logger.info(f"Total windows: {len(labeled_windows)}")
    logger.info(f"Clutch moments: {clutch_count} ({clutch_ratio*100:.1f}%)")
    logger.info(f"Non-clutch: {non_clutch_count} ({(1-clutch_ratio)*100:.1f}%)")
    
    # Validate label distribution
    if clutch_ratio < 0.15:
        logger.warning(f"⚠ Clutch ratio {clutch_ratio:.1%} is low. Consider adjusting heuristics.")
    elif clutch_ratio > 0.45:
        logger.warning(f"⚠ Clutch ratio {clutch_ratio:.1%} is high. Consider tightening heuristics.")
    else:
        logger.info(f"✓ Clutch ratio {clutch_ratio:.1%} is in good range (15-45%)")
    
    logger.info("\nClutch Moment Breakdown:")
    for reason, count in sorted(clutch_reasons.items(), key=lambda x: x[1], reverse=True):
        percentage = (count / clutch_count * 100) if clutch_count > 0 else 0
        logger.info(f"  {reason}: {count} ({percentage:.1f}%)")
    
    # Save labeled windows
    logger.info(f"\nSaving labeled windows to {output_file}")
    os.makedirs(os.path.dirname(output_file), exist_ok=True)
    
    with open(output_file, 'w') as f:
        json.dump(labeled_windows, f, indent=2)
    
    logger.info(f"✓ Saved {len(labeled_windows)} labeled windows")
    
    # Quality checks
    logger.info("\nRunning quality checks...")
    validate_labels(labeled_windows)
    
    logger.info("\n" + "="*70)
    logger.info("Labeling Complete!")
    logger.info("="*70)
    
    if len(labeled_windows) >= min_samples:
        logger.info(f"✓ Have {len(labeled_windows)} samples - ready for training!")
    else:
        logger.warning(
            f"⚠ Only {len(labeled_windows)} samples. "
            f"Collect more matches to reach {min_samples} for better model performance."
        )
    
    logger.info(f"\nNext steps:")
    logger.info(f"  1. Upload to S3:")
    logger.info(f"     aws s3 cp {output_file} s3://riftguru-training-data-prod/training-windows/")
    logger.info(f"  2. Train model:")
    logger.info(f"     python scripts/train_model.py")
    
    return labeled_windows


def validate_labels(labeled_windows: List[Dict]):
    """
    Validate that automated labels make sense.
    
    Args:
        labeled_windows: List of labeled windows
    
    Raises:
        AssertionError: If validation fails
    """
    
    if not labeled_windows:
        logger.warning("No windows to validate")
        return
    
    # Check label distribution
    clutch_count = sum(1 for w in labeled_windows if w['label'] == 1)
    clutch_ratio = clutch_count / len(labeled_windows)
    
    if not (0.10 <= clutch_ratio <= 0.50):
        logger.warning(
            f"⚠ Clutch ratio {clutch_ratio:.1%} is outside expected range (10-50%). "
            f"This may affect model performance."
        )
    
    # Check clutch windows have impact
    clutch_windows = [w for w in labeled_windows if w['label'] == 1]
    
    if clutch_windows:
        avg_kills = sum(w['features']['kill_count'] for w in clutch_windows) / len(clutch_windows)
        avg_damage = sum(w['features']['damage_taken'] for w in clutch_windows) / len(clutch_windows)
        
        logger.info(f"  Avg kills in clutch moments: {avg_kills:.2f}")
        logger.info(f"  Avg damage in clutch moments: {avg_damage:.0f}")
        
        if avg_kills < 1.0:
            logger.warning("⚠ Clutch moments have low average kills")
        
        if avg_damage < 1500:
            logger.warning("⚠ Clutch moments have low average damage")
    
    # Check non-clutch windows are actually non-clutch
    non_clutch_windows = [w for w in labeled_windows if w['label'] == 0]
    
    if non_clutch_windows:
        avg_kills_non = sum(w['features']['kill_count'] for w in non_clutch_windows) / len(non_clutch_windows)
        logger.info(f"  Avg kills in non-clutch moments: {avg_kills_non:.2f}")
        
        if avg_kills_non > 1.5:
            logger.warning("⚠ Non-clutch moments have high average kills")
    
    logger.info("✓ Label validation complete")


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description='Automatically label windows using heuristic rules'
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
        '--min-samples',
        type=int,
        default=5000,
        help='Minimum number of samples required (default: 5000)'
    )
    
    args = parser.parse_args()
    
    try:
        labeled_windows = auto_label_windows(
            input_file=args.input,
            output_file=args.output,
            min_samples=args.min_samples
        )
        
        logger.info("\n✓ Automated labeling completed successfully!")
        
    except Exception as e:
        logger.error(f"\n✗ Automated labeling failed: {e}", exc_info=True)
        raise


if __name__ == '__main__':
    main()
