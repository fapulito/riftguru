#!/usr/bin/env python3
"""
Model Upload to S3 Script

Serializes trained model, uploads to S3 with versioning and tagging,
and prepares for CDK Asset integration.

Requirements: 2.4, 2.5
"""

import boto3
import argparse
import logging
import json
import pickle
import lightgbm as lgb
from pathlib import Path
from datetime import datetime
from typing import Dict, Optional

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class ModelUploader:
    """Handles model serialization and S3 upload."""
    
    def __init__(self, bucket_name: str, region: str = 'us-east-1'):
        """
        Initialize the model uploader.
        
        Args:
            bucket_name: S3 bucket name for model storage
            region: AWS region
        """
        self.bucket_name = bucket_name
        self.region = region
        self.s3_client = boto3.client('s3', region_name=region)
        
    def serialize_model_as_pickle(
        self,
        model_path: str,
        output_path: str = "models/clutch_lgbm.pkl"
    ) -> str:
        """
        Serialize LightGBM model as pickle file.
        
        Args:
            model_path: Path to LightGBM model file (.txt)
            output_path: Path to save pickle file
            
        Returns:
            Path to serialized pickle file
        """
        logger.info(f"Loading model from {model_path}")
        
        # Load LightGBM model
        model = lgb.Booster(model_file=model_path)
        
        # Create output directory
        output_file = Path(output_path)
        output_file.parent.mkdir(parents=True, exist_ok=True)
        
        # Serialize to pickle
        logger.info(f"Serializing model to {output_path}")
        with open(output_path, 'wb') as f:
            pickle.dump(model, f)
        
        logger.info(f"Model serialized successfully to {output_path}")
        
        # Verify pickle file
        file_size = output_file.stat().st_size
        logger.info(f"Pickle file size: {file_size / (1024*1024):.2f} MB")
        
        return output_path
    
    def create_model_metadata(
        self,
        model_path: str,
        version: str,
        metadata_file: Optional[str] = None
    ) -> Dict:
        """
        Create metadata for the model.
        
        Args:
            model_path: Path to model file
            version: Model version string
            metadata_file: Optional path to existing metadata JSON
            
        Returns:
            Metadata dictionary
        """
        logger.info("Creating model metadata")
        
        # Load existing metadata if provided
        existing_metadata = {}
        if metadata_file and Path(metadata_file).exists():
            with open(metadata_file, 'r') as f:
                existing_metadata = json.load(f)
        
        # Create metadata
        metadata = {
            "model_version": version,
            "upload_date": datetime.utcnow().isoformat(),
            "model_file": Path(model_path).name,
            "model_type": "LightGBM",
            "framework_version": lgb.__version__,
            "s3_bucket": self.bucket_name,
            **existing_metadata  # Include training metadata if available
        }
        
        logger.info(f"Model metadata: {json.dumps(metadata, indent=2)}")
        
        return metadata
    
    def upload_to_s3(
        self,
        local_path: str,
        s3_key: str,
        metadata: Dict,
        tags: Optional[Dict[str, str]] = None
    ) -> str:
        """
        Upload model file to S3 with metadata and tags.
        
        Args:
            local_path: Local path to model file
            s3_key: S3 key (path) for the uploaded file
            metadata: Model metadata dictionary
            tags: Optional tags for S3 object
            
        Returns:
            S3 URI of uploaded file
        """
        logger.info(f"Uploading {local_path} to s3://{self.bucket_name}/{s3_key}")
        
        # Prepare metadata for S3
        s3_metadata = {
            "model-version": metadata.get("model_version", "unknown"),
            "upload-date": metadata.get("upload_date", ""),
            "model-type": metadata.get("model_type", "LightGBM")
        }
        
        # Upload file
        extra_args = {
            'Metadata': s3_metadata
        }
        
        # Add tags if provided
        if tags:
            tag_string = '&'.join([f"{k}={v}" for k, v in tags.items()])
            extra_args['Tagging'] = tag_string
        
        self.s3_client.upload_file(
            Filename=local_path,
            Bucket=self.bucket_name,
            Key=s3_key,
            ExtraArgs=extra_args
        )
        
        s3_uri = f"s3://{self.bucket_name}/{s3_key}"
        logger.info(f"Model uploaded successfully to {s3_uri}")
        
        return s3_uri
    
    def upload_metadata_json(
        self,
        metadata: Dict,
        s3_key: str
    ):
        """
        Upload metadata JSON to S3.
        
        Args:
            metadata: Metadata dictionary
            s3_key: S3 key for metadata file
        """
        logger.info(f"Uploading metadata to s3://{self.bucket_name}/{s3_key}")
        
        # Convert to JSON
        metadata_json = json.dumps(metadata, indent=2)
        
        # Upload to S3
        self.s3_client.put_object(
            Bucket=self.bucket_name,
            Key=s3_key,
            Body=metadata_json.encode('utf-8'),
            ContentType='application/json'
        )
        
        logger.info("Metadata uploaded successfully")
    
    def create_cdk_asset_reference(
        self,
        s3_uri: str,
        output_path: str = "cdk_model_asset.json"
    ):
        """
        Create CDK Asset reference file for infrastructure deployment.
        
        Args:
            s3_uri: S3 URI of the uploaded model
            output_path: Path to save CDK asset reference
        """
        logger.info("Creating CDK Asset reference")
        
        # Parse S3 URI
        bucket = s3_uri.split('/')[2]
        key = '/'.join(s3_uri.split('/')[3:])
        
        # Create asset reference
        asset_reference = {
            "asset_type": "s3",
            "bucket": bucket,
            "key": key,
            "description": "Trained LightGBM model for clutch moment detection",
            "created_at": datetime.utcnow().isoformat()
        }
        
        # Save to file
        output_file = Path(output_path)
        output_file.parent.mkdir(parents=True, exist_ok=True)
        
        with open(output_path, 'w') as f:
            json.dump(asset_reference, f, indent=2)
        
        logger.info(f"CDK Asset reference saved to {output_path}")
        logger.info(f"Use this in CDK stack to reference the model")
    
    def upload_model_pipeline(
        self,
        model_path: str,
        version: str,
        metadata_file: Optional[str] = None,
        tags: Optional[Dict[str, str]] = None
    ) -> Dict:
        """
        Complete pipeline: serialize, upload model and metadata to S3.
        
        Args:
            model_path: Path to trained model file
            version: Model version string
            metadata_file: Optional path to training metadata JSON
            tags: Optional tags for S3 objects
            
        Returns:
            Dictionary with upload results
        """
        # Serialize model as pickle
        pickle_path = self.serialize_model_as_pickle(
            model_path=model_path,
            output_path="models/clutch_lgbm.pkl"
        )
        
        # Create metadata
        metadata = self.create_model_metadata(
            model_path=pickle_path,
            version=version,
            metadata_file=metadata_file
        )
        
        # Prepare S3 keys
        model_s3_key = f"models/clutch_lgbm_{version}.pkl"
        metadata_s3_key = f"models/clutch_lgbm_{version}_metadata.json"
        
        # Default tags
        default_tags = {
            "project": "riftguru",
            "component": "clutch-detection",
            "version": version,
            "training-date": metadata.get("training_date", datetime.utcnow().isoformat())
        }
        
        if tags:
            default_tags.update(tags)
        
        # Upload model to S3
        model_s3_uri = self.upload_to_s3(
            local_path=pickle_path,
            s3_key=model_s3_key,
            metadata=metadata,
            tags=default_tags
        )
        
        # Upload metadata to S3
        self.upload_metadata_json(
            metadata=metadata,
            s3_key=metadata_s3_key
        )
        
        # Create CDK asset reference
        self.create_cdk_asset_reference(
            s3_uri=model_s3_uri,
            output_path="cdk_model_asset.json"
        )
        
        # Also upload as "latest" for easy reference
        latest_model_key = "models/clutch_lgbm_latest.pkl"
        latest_metadata_key = "models/clutch_lgbm_latest_metadata.json"
        
        self.upload_to_s3(
            local_path=pickle_path,
            s3_key=latest_model_key,
            metadata=metadata,
            tags=default_tags
        )
        
        self.upload_metadata_json(
            metadata=metadata,
            s3_key=latest_metadata_key
        )
        
        logger.info("Model upload pipeline completed successfully")
        
        return {
            "model_s3_uri": model_s3_uri,
            "model_s3_key": model_s3_key,
            "metadata_s3_key": metadata_s3_key,
            "latest_model_key": latest_model_key,
            "version": version,
            "bucket": self.bucket_name,
            "tags": default_tags
        }


def main():
    """Main entry point for the script."""
    parser = argparse.ArgumentParser(
        description='Upload trained model to S3 with versioning and tagging'
    )
    parser.add_argument(
        '--model',
        type=str,
        default='models/clutch_lgbm.txt',
        help='Path to trained model file (default: models/clutch_lgbm.txt)'
    )
    parser.add_argument(
        '--bucket',
        type=str,
        required=True,
        help='S3 bucket name for model storage'
    )
    parser.add_argument(
        '--version',
        type=str,
        default=None,
        help='Model version (default: auto-generated from timestamp)'
    )
    parser.add_argument(
        '--metadata',
        type=str,
        default=None,
        help='Path to training metadata JSON file'
    )
    parser.add_argument(
        '--region',
        type=str,
        default='us-east-1',
        help='AWS region (default: us-east-1)'
    )
    parser.add_argument(
        '--tag',
        action='append',
        nargs=2,
        metavar=('KEY', 'VALUE'),
        help='Additional tags for S3 objects (can be specified multiple times)'
    )
    
    args = parser.parse_args()
    
    # Generate version if not provided
    version = args.version
    if version is None:
        version = f"v{datetime.utcnow().strftime('%Y%m%d-%H%M%S')}"
        logger.info(f"Auto-generated version: {version}")
    
    # Parse tags
    tags = {}
    if args.tag:
        tags = {key: value for key, value in args.tag}
    
    try:
        # Initialize uploader
        uploader = ModelUploader(
            bucket_name=args.bucket,
            region=args.region
        )
        
        # Run upload pipeline
        result = uploader.upload_model_pipeline(
            model_path=args.model,
            version=version,
            metadata_file=args.metadata,
            tags=tags
        )
        
        logger.info("Model upload completed successfully")
        logger.info(f"Model S3 URI: {result['model_s3_uri']}")
        logger.info(f"Version: {result['version']}")
        logger.info(f"Bucket: {result['bucket']}")
        
    except Exception as e:
        logger.error(f"Model upload failed: {e}")
        raise


if __name__ == '__main__':
    main()
