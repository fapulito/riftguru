#!/usr/bin/env python3
"""
Window Extraction Script

Extracts 30-second windows from all matches in S3 for labeling.
"""

import boto3
import json
import sys
import os
import argparse
import logging
from typing import List, Dict

# Add lambda directory to path
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'lambda', 'extract_windows'))

from handler import process_single_match

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def extract_windows_from_all_matches(
    bucket: str = "riftguru-matches-prod",
    prefix: str = "raw/",
    output_file: str = "data/unlabeled_windows.json"
) -> List[Dict]:
    """
    Extract windows from all matches in S3.
    
    Args:
        bucket: S3 bucket containing match files
        prefix: S3 prefix for match files
        output_file: Output JSON file path
    
    Returns:
        List of extracted windows
    """
    s3_client = boto3.client('s3')
    
    logger.info(f"Listing matches from s3://{bucket}/{prefix}")
    
    # List all match files
    paginator = s3_client.get_paginator('list_objects_v2')
    match_files = []
    
    for page in paginator.paginate(Bucket=bucket, Prefix=prefix):
        if 'Contents' not in page:
            continue
        
        for obj in page['Contents']:
            key = obj['Key']
            if key.endswith('.json'):
                match_files.append(key)
    
    logger.info(f"Found {len(match_files)} match files")
    
    all_windows = []
    successful = 0
    failed = 0
    
    for i, key in enumerate(match_files, 1):
        match_id = key.split('/')[-1].replace('.json', '')
        logger.info(f"[{i}/{len(match_files)}] Processing {match_id}...")
        
        try:
            # Process match using Lambda handler
            result = process_single_match({
                'match_id': match_id,
                's3_path': f's3://{bucket}/{key}'
            })
            
            # Check for errors
            if 'error_code' in result:
                logger.warning(f"  ⚠ Error: {result.get('error_message')}")
                failed += 1
                continue
            
            windows = result.get('windows', [])
            
            # Add match_id to each window
            for window in windows:
                window['match_id'] = match_id
                all_windows.append(window)
            
            logger.info(f"  ✓ Extracted {len(windows)} windows")
            successful += 1
            
        except Exception as e:
            logger.error(f"  ✗ Error processing {match_id}: {e}")
            failed += 1
            continue
    
    logger.info(f"\n{'='*60}")
    logger.info(f"Extraction Summary:")
    logger.info(f"  Total matches: {len(match_files)}")
    logger.info(f"  Successful: {successful}")
    logger.info(f"  Failed: {failed}")
    logger.info(f"  Total windows: {len(all_windows)}")
    logger.info(f"  Avg windows per match: {len(all_windows)/successful:.1f}")
    logger.info(f"{'='*60}")
    
    # Save to file
    os.makedirs(os.path.dirname(output_file), exist_ok=True)
    
    with open(output_file, 'w') as f:
        json.dump(all_windows, f, indent=2)
    
    logger.info(f"Saved {len(all_windows)} windows to {output_file}")
    
    return all_windows


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description='Extract windows from all matches in S3'
    )
    parser.add_argument(
        '--bucket',
        type=str,
        default='riftguru-matches-prod',
        help='S3 bucket containing match files (default: riftguru-matches-prod)'
    )
    parser.add_argument(
        '--prefix',
        type=str,
        default='raw/',
        help='S3 prefix for match files (default: raw/)'
    )
    parser.add_argument(
        '--output',
        type=str,
        default='data/unlabeled_windows.json',
        help='Output JSON file path (default: data/unlabeled_windows.json)'
    )
    
    args = parser.parse_args()
    
    try:
        # Extract windows
        windows = extract_windows_from_all_matches(
            bucket=args.bucket,
            prefix=args.prefix,
            output_file=args.output
        )
        
        logger.info("Window extraction completed successfully")
        logger.info(f"Next step: Label windows using scripts/label_windows.py")
        
    except Exception as e:
        logger.error(f"Window extraction failed: {e}")
        raise


if __name__ == '__main__':
    main()
