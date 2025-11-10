# RiftGuru - Clutch Play Integration

AI-powered clutch moment detection and narrative generation for League of Legends match analysis.

## Overview

RiftGuru analyzes League of Legends match data to identify clutch moments using machine learning and generates engaging narratives using AWS Bedrock (Claude). The system provides personalized post-match summaries highlighting the most impactful plays.

## Architecture

- **Data Pipeline**: Ingests match data from Riot Games API v5
- **ML Model**: LightGBM binary classifier for clutch moment detection
- **Narrative Generation**: AWS Bedrock with Claude for natural language generation
- **Image Generation**: AWS Bedrock Stable Diffusion for shareable hero cards
- **Infrastructure**: AWS CDK (Lambda, S3, DynamoDB, Step Functions)
- **A/B Testing**: Built-in experimentation framework for model optimization
- **Real-time Data**: Direct integration with Riot API for player stats and match history

## Project Structure

```
riftguru/
├── lambda/                    # Lambda function handlers
│   └── extract_windows/       # Match window extraction
├── scripts/                   # ML training pipeline
│   ├── prepare_training_data.py
│   ├── train_model.py
│   ├── evaluate_model.py
│   ├── upload_model_to_s3.py
│   └── README_ML_TRAINING.md
├── .kiro/specs/              # Feature specifications
│   └── clutch-play-integration/
│       ├── requirements.md
│       ├── design.md
│       └── tasks.md
├── requirements.txt          # CDK dependencies
├── requirements-dev.txt      # Development and ML dependencies
└── app.py                    # CDK app entry point
```

## Quick Start

### Prerequisites

- Python 3.12+
- AWS Account with credentials configured
- Node.js 18+ (for CDK)
- **Riot Games API Key** ([Get one here](https://developer.riotgames.com/))
- Git

### Installation

1. Clone the repository:
```bash
git clone https://github.com/YOUR_USERNAME/riftguru.git
cd riftguru
```

2. Create virtual environment:
```bash
python -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate
```

3. Install dependencies:
```bash
pip install -r requirements-dev.txt
npm install -g aws-cdk
```

4. Set up Riot API key:
```bash
export RIOT_API_KEY="RGAPI-your-api-key-here"
```

5. Bootstrap CDK (first time only):
```bash
cdk bootstrap
```

### Deployment

Deploy the infrastructure:
```bash
cdk deploy
```

## Riot API Integration

RiftGuru now integrates directly with Riot Games API v5 for real player data.

### Setup

1. Get your API key from [Riot Developer Portal](https://developer.riotgames.com/)
2. Set the environment variable:
```bash
export RIOT_API_KEY="RGAPI-your-key-here"
```

3. Test the integration:
```bash
python scripts/test_riot_api.py "YourSummonerName" na1
```

### Features

- **Real Match Data**: Fetch actual match IDs and game data
- **Win Rate Calculation**: Accurate win rates from match history
- **Player Stats**: KDA, champion pool, and performance metrics
- **Regional Support**: All Riot platforms (NA, EUW, KR, etc.)
- **Rate Limiting**: Automatic retry logic and backoff

See [RIOT_API_IMPLEMENTATION.md](RIOT_API_IMPLEMENTATION.md) for complete documentation.

## ML Training Pipeline

Train the clutch moment detection model:

```bash
# 1. Prepare training data from S3
python scripts/prepare_training_data.py \
  --bucket riftguru-training-data-prod \
  --output data/match_windows.csv

# 2. Train LightGBM model
python scripts/train_model.py \
  --input data/match_windows.csv \
  --output models/clutch_lgbm.txt

# 3. Evaluate model
python scripts/evaluate_model.py \
  --model models/clutch_lgbm.txt \
  --validation-data data/match_windows.csv \
  --enable-cloudwatch

# 4. Upload to S3
python scripts/upload_model_to_s3.py \
  --model models/clutch_lgbm.txt \
  --bucket riftguru-models-prod \
  --version v1.0.0
```

See [scripts/README_ML_TRAINING.md](scripts/README_ML_TRAINING.md) for detailed documentation.

## Features

### Clutch Moment Detection
- ML-powered detection using 9 engineered features
- 30-second sliding window analysis
- Validation AUC ≥ 0.80

### Narrative Generation
- AWS Bedrock integration with Claude models
- Personalized, engaging narratives
- A/B testing framework for model optimization

### A/B Testing
- Compare different Claude models (Haiku vs Sonnet)
- Track cost, latency, and quality metrics
- QuickSight dashboards for experiment analysis

## Development

### Running Tests
```bash
pytest
```

### Code Quality
```bash
black .
flake8 .
mypy .
```

### CDK Commands
```bash
cdk synth      # Synthesize CloudFormation template
cdk diff       # Compare deployed stack with current state
cdk deploy     # Deploy stack to AWS
cdk destroy    # Remove stack from AWS
```

## Documentation

- [Requirements](.kiro/specs/clutch-play-integration/requirements.md)
- [Design Document](.kiro/specs/clutch-play-integration/design.md)
- [Implementation Tasks](.kiro/specs/clutch-play-integration/tasks.md)
- [ML Training Guide](scripts/README_ML_TRAINING.md)

## AWS Services Used

- **Lambda**: Serverless compute for data processing
- **S3**: Storage for match data, models, and training data
- **DynamoDB**: NoSQL database for clutch moments and experiments
- **Step Functions**: Orchestration of data pipeline
- **Bedrock**: Claude models for narrative generation
- **CloudWatch**: Logging and monitoring
- **QuickSight**: Analytics dashboards

## Requirements

- Minimum 5000 labeled match windows for training
- AWS account with Bedrock access
- Riot Games API key (for match data ingestion)

## License

MIT

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Submit a pull request

## Support

For issues and questions, please open a GitHub issue.

## Acknowledgments

- Riot Games API for match data
- AWS Bedrock for Claude models
- LightGBM for gradient boosting framework
