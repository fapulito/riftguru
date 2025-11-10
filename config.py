"""
Configuration module for RiftGuru Clutch Play Detection.
Supports environment-specific settings for dev, staging, and prod.
"""
import os


class Config:
    """Base configuration with environment-specific overrides."""
    
    # Environment
    ENV = os.getenv("ENV", "dev")
    AWS_REGION = os.getenv("AWS_REGION", "us-east-1")
    AWS_ACCOUNT = os.getenv("CDK_DEFAULT_ACCOUNT", "")
    
    # S3 Buckets
    MATCHES_BUCKET = f"riftguru-matches-{AWS_ACCOUNT}"
    MODELS_BUCKET = f"riftguru-models-{AWS_ACCOUNT}"
    
    # DynamoDB
    CLUTCH_TABLE = "clutch-moments"
    PLAYER_GSI = "player-clutch-index"
    EXPERIMENT_GSI = "experiment-variant-index"
    EXPERIMENTS_TABLE = "experiments"
    EXPERIMENT_METRICS_TABLE = "experiment-metrics"
    EVALUATION_BUCKET = f"riftguru-evaluation-{AWS_ACCOUNT}"
    
    # Bedrock
    BEDROCK_MODEL_ID = "anthropic.claude-3-sonnet-20240229-v1:0"
    BEDROCK_MAX_TOKENS = 200
    BEDROCK_CONCURRENT_REQUESTS = 5
    
    # Bedrock Model Pricing (per 1K tokens)
    BEDROCK_PRICING = {
        "anthropic.claude-3-haiku-20240307-v1:0": {
            "input": 0.00025,
            "output": 0.00125
        },
        "anthropic.claude-3-sonnet-20240229-v1:0": {
            "input": 0.003,
            "output": 0.015
        }
    }
    
    # ML Model
    MODEL_VERSION = os.getenv("MODEL_VERSION", "v1.0.0")
    MODEL_S3_KEY = f"clutch_lgbm_{MODEL_VERSION}.pkl"
    CLUTCH_THRESHOLD = float(os.getenv("CLUTCH_THRESHOLD", "0.75"))
    
    # Performance
    MAX_CLUTCH_MOMENTS_PER_MATCH = 10
    WINDOW_SIZE_SECONDS = 30
    
    # CloudWatch
    LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
    METRICS_NAMESPACE = "RiftGuru/ClutchPlay"
    
    # Tagging
    HACKATHON_TAG = "rift-rewind-hackathon"
    HACKATHON_YEAR = "2025"
    
    @classmethod
    def get_env_config(cls, env: str = None):
        """Get environment-specific configuration."""
        env = env or cls.ENV
        
        if env == "prod":
            return ProductionConfig()
        elif env == "staging":
            return StagingConfig()
        else:
            return DevelopmentConfig()


class DevelopmentConfig(Config):
    """Development environment configuration."""
    ENV = "dev"
    LOG_LEVEL = "DEBUG"


class StagingConfig(Config):
    """Staging environment configuration."""
    ENV = "staging"
    LOG_LEVEL = "INFO"


class ProductionConfig(Config):
    """Production environment configuration."""
    ENV = "prod"
    LOG_LEVEL = "WARNING"
    # Production-specific overrides can be added here
