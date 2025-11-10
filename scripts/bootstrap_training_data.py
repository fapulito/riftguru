#!/usr/bin/env python3
"""
Bootstrap Training Data Script

Complete end-to-end script to:
1. Collect matches from Riot API
2. Extract windows
3. Auto-label with heuristics
4. Upload to S3
5. Train model

Run this script to go from zero to trained model!
"""

import subprocess
import sys
import os
import argparse
import logging
from pathlib import Path

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def run_command(cmd, description):
    """Run a shell command and handle errors."""
    logger.info(f"\n{'='*70}")
    logger.info(f"{description}")
    logger.info(f"{'='*70}")
    logger.info(f"Running: {' '.join(cmd)}")
    
    try:
        result = subprocess.run(cmd, check=True, capture_output=True, text=True)
        if result.stdout:
            logger.info(result.stdout)
        return True
    except subprocess.CalledProcessError as e:
        logger.error(f"Command failed with exit code {e.returncode}")
        if e.stdout:
            logger.error(f"STDOUT: {e.stdout}")
        if e.stderr:
            logger.error(f"STDERR: {e.stderr}")
        return False


def check_prerequisites():
    """Check that required tools and credentials are available."""
    logger.info("Checking prerequisites...")
    
    # Check Python packages
    required_packages = ['boto3', 'pandas', 'lightgbm', 'scikit-learn']
    missing_packages = []
    
    for package in required_packages:
        try:
            __import__(package)
        except ImportError:
            missing_packages.append(package)
    
    if missing_packages:
        logger.error(f"Missing required packages: {', '.join(missing_packages)}")
        logger.error("Install with: pip install -r requirements-dev.txt")
        return False
    
    # Check Riot API key
    if not os.environ.get('RIOT_API_KEY'):
        logger.error("RIOT_API_KEY environment variable not set")
        logger.error("Get your key from: https://developer.riotgames.com/")
        logger.error("Set with: export RIOT_API_KEY='RGAPI-your-key-here'")
        return False
    
    # Check AWS credentials
    try:
        import boto3
        sts = boto3.client('sts')
        sts.get_caller_identity()
    except Exception as e:
        logger.error(f"AWS credentials not configured: {e}")
        logger.error("Configure with: aws configure")
        return False
    
    logger.info("✓ All prerequisites met")
    return True


def bootstrap_training_data(
    players,
    platform='na1',
    matches_per_player=50,
    bucket='riftguru-matches-prod',
    skip_collection=False,
    skip_extraction=False,
    skip_labeling=False,
    skip_upload=False,
    skip_training=False
):
    """
    Complete bootstrap process.
    
    Args:
        players: List of summoner names
        platform: Riot platform (na1, euw1, etc.)
        matches_per_player: Number of matches to collect per player
        bucket: S3 bucket for matches
        skip_*: Skip specific steps (for resuming)
    """
    
    logger.info("\n" + "="*70)
    logger.info("BOOTSTRAP TRAINING DATA")
    logger.info("="*70)
    logger.info(f"Players: {', '.join(players)}")
    logger.info(f"Platform: {platform}")
    logger.info(f"Matches per player: {matches_per_player}")
    logger.info(f"S3 Bucket: {bucket}")
    
    # Create data directory
    Path('data').mkdir(exist_ok=True)
    
    # Step 1: Collect matches
    if not skip_collection:
        success = run_command(
            [
                'python', 'scripts/collect_match_data.py',
                '--players'] + players + [
                '--platform', platform,
                '--count', str(matches_per_player),
                '--bucket', bucket
            ],
            "STEP 1: Collecting matches from Riot API"
        )
        
        if not success:
            logger.error("Match collection failed")
            return False
    else:
        logger.info("Skipping match collection")
    
    # Step 2: Extract windows
    if not skip_extraction:
        success = run_command(
            [
                'python', 'scripts/extract_all_windows.py',
                '--bucket', bucket,
                '--output', 'data/unlabeled_windows.json'
            ],
            "STEP 2: Extracting windows from matches"
        )
        
        if not success:
            logger.error("Window extraction failed")
            return False
    else:
        logger.info("Skipping window extraction")
    
    # Step 3: Auto-label windows
    if not skip_labeling:
        success = run_command(
            [
                'python', 'scripts/auto_label_windows.py',
                '--input', 'data/unlabeled_windows.json',
                '--output', 'data/labeled_windows.json'
            ],
            "STEP 3: Auto-labeling windows with heuristics"
        )
        
        if not success:
            logger.error("Auto-labeling failed")
            return False
    else:
        logger.info("Skipping auto-labeling")
    
    # Step 4: Upload to S3
    if not skip_upload:
        training_bucket = bucket.replace('matches', 'training-data')
        success = run_command(
            [
                'aws', 's3', 'cp',
                'data/labeled_windows.json',
                f's3://{training_bucket}/training-windows/labeled_windows.json'
            ],
            "STEP 4: Uploading labeled data to S3"
        )
        
        if not success:
            logger.error("S3 upload failed")
            return False
    else:
        logger.info("Skipping S3 upload")
    
    # Step 5: Prepare training data
    if not skip_training:
        training_bucket = bucket.replace('matches', 'training-data')
        success = run_command(
            [
                'python', 'scripts/prepare_training_data.py',
                '--bucket', training_bucket,
                '--output', 'data/match_windows.csv'
            ],
            "STEP 5: Preparing training data"
        )
        
        if not success:
            logger.error("Data preparation failed")
            return False
    else:
        logger.info("Skipping training data preparation")
    
    # Step 6: Train model
    if not skip_training:
        success = run_command(
            [
                'python', 'scripts/train_model.py',
                '--input', 'data/match_windows.csv',
                '--output', 'models/clutch_lgbm.txt'
            ],
            "STEP 6: Training LightGBM model"
        )
        
        if not success:
            logger.error("Model training failed")
            return False
    else:
        logger.info("Skipping model training")
    
    # Step 7: Upload model to S3
    if not skip_training:
        models_bucket = bucket.replace('matches', 'models')
        success = run_command(
            [
                'python', 'scripts/upload_model_to_s3.py',
                '--model', 'models/clutch_lgbm.txt',
                '--bucket', models_bucket,
                '--version', 'v1.0.0'
            ],
            "STEP 7: Uploading model to S3"
        )
        
        if not success:
            logger.error("Model upload failed")
            return False
    else:
        logger.info("Skipping model upload")
    
    logger.info("\n" + "="*70)
    logger.info("✓ BOOTSTRAP COMPLETE!")
    logger.info("="*70)
    logger.info("\nYou now have:")
    logger.info("  ✓ Match data in S3")
    logger.info("  ✓ Labeled training data")
    logger.info("  ✓ Trained ML model")
    logger.info("  ✓ Model deployed to S3")
    logger.info("\nNext steps:")
    logger.info("  1. Deploy infrastructure: cdk deploy")
    logger.info("  2. Test the pipeline: aws stepfunctions start-execution ...")
    
    return True


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description='Bootstrap training data from scratch'
    )
    parser.add_argument(
        '--players',
        type=str,
        nargs='+',
        default=['Doublelift', 'Bjergsen', 'Sneaky', 'Rekkles', 'Faker'],
        help='List of summoner names to collect matches from'
    )
    parser.add_argument(
        '--platform',
        type=str,
        default='na1',
        help='Riot platform (na1, euw1, kr, etc.)'
    )
    parser.add_argument(
        '--matches-per-player',
        type=int,
        default=50,
        help='Number of matches to collect per player (default: 50)'
    )
    parser.add_argument(
        '--bucket',
        type=str,
        default='riftguru-matches-prod',
        help='S3 bucket for matches (default: riftguru-matches-prod)'
    )
    parser.add_argument(
        '--skip-collection',
        action='store_true',
        help='Skip match collection (resume from existing data)'
    )
    parser.add_argument(
        '--skip-extraction',
        action='store_true',
        help='Skip window extraction'
    )
    parser.add_argument(
        '--skip-labeling',
        action='store_true',
        help='Skip auto-labeling'
    )
    parser.add_argument(
        '--skip-upload',
        action='store_true',
        help='Skip S3 upload'
    )
    parser.add_argument(
        '--skip-training',
        action='store_true',
        help='Skip model training'
    )
    
    args = parser.parse_args()
    
    # Check prerequisites
    if not check_prerequisites():
        logger.error("Prerequisites not met. Please fix the issues above.")
        sys.exit(1)
    
    # Run bootstrap
    success = bootstrap_training_data(
        players=args.players,
        platform=args.platform,
        matches_per_player=args.matches_per_player,
        bucket=args.bucket,
        skip_collection=args.skip_collection,
        skip_extraction=args.skip_extraction,
        skip_labeling=args.skip_labeling,
        skip_upload=args.skip_upload,
        skip_training=args.skip_training
    )
    
    if success:
        logger.info("\n✓ Bootstrap completed successfully!")
        sys.exit(0)
    else:
        logger.error("\n✗ Bootstrap failed. Check logs above for details.")
        sys.exit(1)


if __name__ == '__main__':
    main()
