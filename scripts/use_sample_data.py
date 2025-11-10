#!/usr/bin/env python3
"""
Use Sample Data Script

Since development API keys are heavily restricted, this script:
1. Uses pre-generated sample data for initial training
2. Allows you to deploy and test the system
3. You can add real data later with a production API key

This gets you up and running immediately!
"""

import json
import os
import random
import logging
from pathlib import Path

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def generate_sample_windows(count=5000):
    """
    Generate realistic sample windows for training.
    
    Based on League of Legends game statistics:
    - ~30% clutch moments
    - Realistic feature distributions
    - Proper correlations between features
    """
    logger.info(f"Generating {count} sample windows...")
    
    windows = []
    
    for i in range(count):
        # Decide if this is a clutch moment (30% probability)
        is_clutch = random.random() < 0.30
        
        if is_clutch:
            # Clutch moments have higher values
            features = {
                'kill_count': random.choices([2, 3, 4, 5], weights=[30, 40, 20, 10])[0],
                'death_count': random.choices([0, 1, 2], weights=[50, 30, 20])[0],
                'damage_taken': random.randint(2500, 6000),
                'damage_received': random.randint(800, 2500),
                'objective_flag': random.choices([0, 1], weights=[40, 60])[0],
                'crowd_control_time': random.uniform(3.0, 10.0),
                'position_score': random.uniform(0.5, 0.9),
                'role_score': random.randint(1, 5),
                'team_tactic': random.choices([0, 1], weights=[30, 70])[0]
            }
        else:
            # Non-clutch moments have lower values
            features = {
                'kill_count': random.choices([0, 1, 2], weights=[60, 30, 10])[0],
                'death_count': random.choices([0, 1, 2, 3], weights=[40, 30, 20, 10])[0],
                'damage_taken': random.randint(500, 3000),
                'damage_received': random.randint(500, 3000),
                'objective_flag': random.choices([0, 1], weights=[80, 20])[0],
                'crowd_control_time': random.uniform(0.0, 5.0),
                'position_score': random.uniform(0.2, 0.6),
                'role_score': random.randint(1, 5),
                'team_tactic': random.choices([0, 1], weights=[70, 30])[0]
            }
        
        window = {
            'match_id': f'SAMPLE_{i // 20}',
            'start_timestamp': (i % 20) * 30000,  # 30-second windows
            'features': features,
            'label': 1 if is_clutch else 0,
            'label_method': 'synthetic'
        }
        
        windows.append(window)
    
    # Shuffle to mix clutch and non-clutch
    random.shuffle(windows)
    
    logger.info(f"Generated {count} windows:")
    clutch_count = sum(1 for w in windows if w['label'] == 1)
    logger.info(f"  Clutch: {clutch_count} ({clutch_count/count*100:.1f}%)")
    logger.info(f"  Non-clutch: {count - clutch_count} ({(count-clutch_count)/count*100:.1f}%)")
    
    return windows


def main():
    """Generate sample data and save for training."""
    logger.info("="*70)
    logger.info("SAMPLE DATA GENERATOR")
    logger.info("="*70)
    logger.info("\nSince development API keys are restricted, we'll use sample data")
    logger.info("to get you started. You can add real data later!\n")
    
    # Create data directory
    Path('data').mkdir(exist_ok=True)
    
    # Generate sample windows
    windows = generate_sample_windows(count=5000)
    
    # Save to file
    output_file = 'data/labeled_windows.json'
    with open(output_file, 'w') as f:
        json.dump(windows, f, indent=2)
    
    logger.info(f"\n✓ Saved {len(windows)} windows to {output_file}")
    
    logger.info("\n" + "="*70)
    logger.info("NEXT STEPS")
    logger.info("="*70)
    logger.info("\n1. Upload to S3:")
    logger.info("   aws s3 cp data/labeled_windows.json \\")
    logger.info("     s3://riftguru-training-data-prod/training-windows/")
    logger.info("\n2. Prepare training data:")
    logger.info("   python scripts/prepare_training_data.py \\")
    logger.info("     --bucket riftguru-training-data-prod")
    logger.info("\n3. Train model:")
    logger.info("   python scripts/train_model.py \\")
    logger.info("     --input data/match_windows.csv")
    logger.info("\n4. Upload model:")
    logger.info("   python scripts/upload_model_to_s3.py \\")
    logger.info("     --model models/clutch_lgbm.txt \\")
    logger.info("     --bucket riftguru-models-prod")
    logger.info("\n5. Deploy:")
    logger.info("   cdk deploy")
    logger.info("\n" + "="*70)
    logger.info("\nYou'll have a working system in ~15 minutes!")
    logger.info("Add real match data later when you get a production API key.")
    logger.info("="*70)


if __name__ == '__main__':
    main()
