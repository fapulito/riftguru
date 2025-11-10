# Automated ML Training Guide

## Overview

Automate the entire ML training pipeline from data collection to model deployment using AWS services. This eliminates manual steps and enables continuous model improvement.

---

## Option 1: SageMaker Training Jobs (Recommended)

Use SageMaker to run training jobs on-demand or on a schedule.

### Architecture

```
S3 Training Data → SageMaker Training Job → S3 Model Artifacts → Lambda (Auto-deploy)
```

### Step 1: Create SageMaker Training Script

```python
# scripts/sagemaker_train.py
"""
SageMaker-compatible training script.
Reads from S3, trains model, saves to S3.
"""

import argparse
import os
import json
import pickle
import pandas as pd
import lightgbm as lgb
from sklearn.model_selection import train_test_split
from sklearn.metrics import roc_auc_score
import boto3

def train():
    """Main training function for SageMaker."""
    parser = argparse.ArgumentParser()
    
    # SageMaker-specific parameters
    parser.add_argument('--model-dir', type=str, default=os.environ.get('SM_MODEL_DIR'))
    parser.add_argument('--train', type=str, default=os.environ.get('SM_CHANNEL_TRAIN'))
    parser.add_argument('--output-data-dir', type=str, default=os.environ.get('SM_OUTPUT_DATA_DIR'))
    
    # Hyperparameters
    parser.add_argument('--learning-rate', type=float, default=0.05)
    parser.add_argument('--num-leaves', type=int, default=31)
    parser.add_argument('--min-data-in-leaf', type=int, default=20)
    parser.add_argument('--feature-fraction', type=float, default=0.8)
    parser.add_argument('--bagging-fraction', type=float, default=0.8)
    parser.add_argument('--bagging-freq', type=int, default=5)
    parser.add_argument('--max-depth', type=int, default=-1)
    parser.add_argument('--num-iterations', type=int, default=1000)
    
    args = parser.parse_args()
    
    print("Loading training data...")
    # Load data from S3 (SageMaker downloads to local path)
    train_file = os.path.join(args.train, 'match_windows.csv')
    df = pd.read_csv(train_file)
    
    print(f"Loaded {len(df)} samples")
    
    # Prepare features and labels
    feature_columns = [
        'kill_count', 'death_count', 'damage_taken', 'damage_received',
        'objective_flag', 'crowd_control_time', 'position_score',
        'role_score', 'team_tactic'
    ]
    
    X = df[feature_columns]
    y = df['label']
    
    # Train/validation split
    X_train, X_val, y_train, y_val = train_test_split(
        X, y, test_size=0.2, random_state=42, stratify=y
    )
    
    print(f"Training set: {len(X_train)} samples")
    print(f"Validation set: {len(X_val)} samples")
    
    # Create LightGBM datasets
    train_data = lgb.Dataset(X_train, label=y_train)
    val_data = lgb.Dataset(X_val, label=y_val, reference=train_data)
    
    # Training parameters
    params = {
        'objective': 'binary',
        'metric': 'auc',
        'boosting_type': 'gbdt',
        'learning_rate': args.learning_rate,
        'num_leaves': args.num_leaves,
        'min_data_in_leaf': args.min_data_in_leaf,
        'feature_fraction': args.feature_fraction,
        'bagging_fraction': args.bagging_fraction,
        'bagging_freq': args.bagging_freq,
        'max_depth': args.max_depth,
        'verbose': 1
    }
    
    print("Training model...")
    model = lgb.train(
        params,
        train_data,
        num_boost_round=args.num_iterations,
        valid_sets=[train_data, val_data],
        valid_names=['train', 'validation'],
        callbacks=[
            lgb.early_stopping(stopping_rounds=30),
            lgb.log_evaluation(period=10)
        ]
    )
    
    # Evaluate
    y_pred = model.predict(X_val)
    auc_score = roc_auc_score(y_val, y_pred)
    
    print(f"\nValidation AUC: {auc_score:.4f}")
    
    # Check requirement
    if auc_score < 0.80:
        raise ValueError(f"Model AUC {auc_score:.4f} is below required threshold of 0.80")
    
    # Save model
    model_path = os.path.join(args.model_dir, 'clutch_lgbm.pkl')
    with open(model_path, 'wb') as f:
        pickle.dump(model, f)
    
    print(f"Model saved to {model_path}")
    
    # Save metadata
    metadata = {
        'auc_score': float(auc_score),
        'best_iteration': model.best_iteration,
        'hyperparameters': params,
        'feature_columns': feature_columns,
        'training_samples': len(X_train),
        'validation_samples': len(X_val)
    }
    
    metadata_path = os.path.join(args.output_data_dir, 'metadata.json')
    with open(metadata_path, 'w') as f:
        json.dump(metadata, f, indent=2)
    
    print(f"Metadata saved to {metadata_path}")
    print("Training complete!")

if __name__ == '__main__':
    train()


### Step 2: Create SageMaker Training Job Script

```python
# scripts/run_sagemaker_training.py
"""
Launch SageMaker training job.
"""

import boto3
import sagemaker
from sagemaker.estimator import Estimator
import time

def launch_training_job(
    training_data_s3_uri: str = "s3://riftguru-training-data-prod/training-windows/",
    output_s3_uri: str = "s3://riftguru-models-prod/sagemaker-output/",
    role_arn: str = None,
    instance_type: str = "ml.m5.xlarge",
    hyperparameters: dict = None
):
    """
    Launch SageMaker training job.
    
    Args:
        training_data_s3_uri: S3 URI with training data
        output_s3_uri: S3 URI for model output
        role_arn: IAM role ARN for SageMaker
        instance_type: EC2 instance type for training
        hyperparameters: Model hyperparameters
    """
    
    # Get SageMaker session
    sagemaker_session = sagemaker.Session()
    
    # Get or create execution role
    if not role_arn:
        role_arn = sagemaker.get_execution_role()
    
    print(f"Using role: {role_arn}")
    print(f"Training data: {training_data_s3_uri}")
    print(f"Output location: {output_s3_uri}")
    
    # Default hyperparameters
    if not hyperparameters:
        hyperparameters = {
            'learning-rate': 0.05,
            'num-leaves': 31,
            'min-data-in-leaf': 20,
            'feature-fraction': 0.8,
            'bagging-fraction': 0.8,
            'bagging-freq': 5,
            'num-iterations': 1000
        }
    
    # Create estimator
    estimator = Estimator(
        image_uri=f"763104351884.dkr.ecr.us-east-1.amazonaws.com/pytorch-training:2.0.0-cpu-py310",
        role=role_arn,
        instance_count=1,
        instance_type=instance_type,
        output_path=output_s3_uri,
        sagemaker_session=sagemaker_session,
        hyperparameters=hyperparameters,
        base_job_name='clutch-play-training'
    )
    
    # Start training
    print("Starting training job...")
    estimator.fit({'train': training_data_s3_uri}, wait=False)
    
    print(f"Training job started: {estimator.latest_training_job.name}")
    print(f"Monitor at: https://console.aws.amazon.com/sagemaker/home?region=us-east-1#/jobs/{estimator.latest_training_job.name}")
    
    return estimator

if __name__ == '__main__':
    import argparse
    
    parser = argparse.ArgumentParser()
    parser.add_argument('--training-data', type=str, required=True)
    parser.add_argument('--output-path', type=str, required=True)
    parser.add_argument('--role-arn', type=str, default=None)
    parser.add_argument('--instance-type', type=str, default='ml.m5.xlarge')
    
    args = parser.parse_args()
    
    estimator = launch_training_job(
        training_data_s3_uri=args.training_data,
        output_s3_uri=args.output_path,
        role_arn=args.role_arn,
        instance_type=args.instance_type
    )
    
    print("\nTraining job launched successfully!")
```

### Step 3: Add to CDK Stack

```python
# In clutch_play_stack.py

from aws_cdk import (
    aws_sagemaker as sagemaker,
    aws_iam as iam,
    aws_events as events,
    aws_events_targets as targets,
    aws_lambda as lambda_,
)

class ClutchPlayStack(Stack):
    def __init__(self, scope: Construct, construct_id: str, **kwargs):
        super().__init__(scope, construct_id, **kwargs)
        
        # ... existing resources ...
        
        # SageMaker execution role
        sagemaker_role = iam.Role(
            self, "SageMakerExecutionRole",
            assumed_by=iam.ServicePrincipal("sagemaker.amazonaws.com"),
            managed_policies=[
                iam.ManagedPolicy.from_aws_managed_policy_name("AmazonSageMakerFullAccess")
            ]
        )
        
        # Grant S3 access
        training_bucket.grant_read(sagemaker_role)
        models_bucket.grant_read_write(sagemaker_role)
        
        # Lambda to trigger training
        trigger_training_lambda = lambda_.Function(
            self, "TriggerTrainingFunction",
            runtime=lambda_.Runtime.PYTHON_3_12,
            handler="trigger_training.handler",
            code=lambda_.Code.from_asset("./lambda/trigger_training"),
            timeout=Duration.seconds(60),
            environment={
                "SAGEMAKER_ROLE_ARN": sagemaker_role.role_arn,
                "TRAINING_DATA_BUCKET": training_bucket.bucket_name,
                "OUTPUT_BUCKET": models_bucket.bucket_name
            }
        )
        
        # Grant permissions to start SageMaker jobs
        trigger_training_lambda.add_to_role_policy(
            iam.PolicyStatement(
                actions=[
                    "sagemaker:CreateTrainingJob",
                    "sagemaker:DescribeTrainingJob"
                ],
                resources=["*"]
            )
        )
        
        # Schedule training weekly (every Sunday at 2 AM)
        training_schedule = events.Rule(
            self, "WeeklyTrainingSchedule",
            schedule=events.Schedule.cron(
                minute="0",
                hour="2",
                week_day="SUN"
            )
        )
        
        training_schedule.add_target(
            targets.LambdaFunction(trigger_training_lambda)
        )
```

### Step 4: Create Training Trigger Lambda

```python
# lambda/trigger_training/handler.py
"""
Lambda to trigger SageMaker training jobs.
"""

import boto3
import os
import json
from datetime import datetime

sagemaker_client = boto3.client('sagemaker')

def handler(event, context):
    """Trigger SageMaker training job."""
    
    role_arn = os.environ['SAGEMAKER_ROLE_ARN']
    training_bucket = os.environ['TRAINING_DATA_BUCKET']
    output_bucket = os.environ['OUTPUT_BUCKET']
    
    # Training job name (must be unique)
    timestamp = datetime.utcnow().strftime('%Y%m%d-%H%M%S')
    job_name = f"clutch-play-training-{timestamp}"
    
    # Training configuration
    training_config = {
        'TrainingJobName': job_name,
        'RoleArn': role_arn,
        'AlgorithmSpecification': {
            'TrainingImage': '763104351884.dkr.ecr.us-east-1.amazonaws.com/pytorch-training:2.0.0-cpu-py310',
            'TrainingInputMode': 'File'
        },
        'InputDataConfig': [
            {
                'ChannelName': 'train',
                'DataSource': {
                    'S3DataSource': {
                        'S3DataType': 'S3Prefix',
                        'S3Uri': f's3://{training_bucket}/training-windows/',
                        'S3DataDistributionType': 'FullyReplicated'
                    }
                },
                'ContentType': 'text/csv',
                'CompressionType': 'None'
            }
        ],
        'OutputDataConfig': {
            'S3OutputPath': f's3://{output_bucket}/sagemaker-output/'
        },
        'ResourceConfig': {
            'InstanceType': 'ml.m5.xlarge',
            'InstanceCount': 1,
            'VolumeSizeInGB': 10
        },
        'StoppingCondition': {
            'MaxRuntimeInSeconds': 3600  # 1 hour max
        },
        'HyperParameters': {
            'learning-rate': '0.05',
            'num-leaves': '31',
            'num-iterations': '1000'
        }
    }
    
    # Start training job
    response = sagemaker_client.create_training_job(**training_config)
    
    print(f"Started training job: {job_name}")
    print(f"Training job ARN: {response['TrainingJobArn']}")
    
    return {
        'statusCode': 200,
        'job_name': job_name,
        'job_arn': response['TrainingJobArn']
    }
```

### Usage

```bash
# Manual trigger
python scripts/run_sagemaker_training.py \
  --training-data s3://riftguru-training-data-prod/training-windows/ \
  --output-path s3://riftguru-models-prod/sagemaker-output/

# Or trigger via Lambda (scheduled weekly)
aws lambda invoke \
  --function-name clutch-play-trigger-training \
  response.json
```

---

## Option 2: SageMaker Pipelines (Advanced)

Full MLOps pipeline with data validation, training, evaluation, and deployment.

### Architecture

```
S3 Data → Data Validation → Training → Evaluation → Model Registry → Auto-Deploy
```

### Create Pipeline

```python
# scripts/create_sagemaker_pipeline.py
"""
Create SageMaker Pipeline for automated ML workflow.
"""

import boto3
import sagemaker
from sagemaker.workflow.pipeline import Pipeline
from sagemaker.workflow.steps import TrainingStep, ProcessingStep
from sagemaker.workflow.parameters import ParameterString
from sagemaker.workflow.conditions import ConditionGreaterThanOrEqualTo
from sagemaker.workflow.condition_step import ConditionStep
from sagemaker.workflow.functions import JsonGet
from sagemaker.sklearn.processing import SKLearnProcessor
from sagemaker.estimator import Estimator

def create_pipeline():
    """Create SageMaker Pipeline."""
    
    # Parameters
    training_data_uri = ParameterString(
        name="TrainingDataUri",
        default_value="s3://riftguru-training-data-prod/training-windows/"
    )
    
    model_output_uri = ParameterString(
        name="ModelOutputUri",
        default_value="s3://riftguru-models-prod/sagemaker-output/"
    )
    
    # Step 1: Data validation
    sklearn_processor = SKLearnProcessor(
        framework_version='1.0-1',
        role=sagemaker.get_execution_role(),
        instance_type='ml.m5.large',
        instance_count=1
    )
    
    validation_step = ProcessingStep(
        name="ValidateData",
        processor=sklearn_processor,
        code='scripts/validate_training_data.py',
        inputs=[
            sagemaker.processing.ProcessingInput(
                source=training_data_uri,
                destination='/opt/ml/processing/input'
            )
        ],
        outputs=[
            sagemaker.processing.ProcessingOutput(
                output_name='validation',
                source='/opt/ml/processing/output'
            )
        ]
    )
    
    # Step 2: Training
    estimator = Estimator(
        image_uri='763104351884.dkr.ecr.us-east-1.amazonaws.com/pytorch-training:2.0.0-cpu-py310',
        role=sagemaker.get_execution_role(),
        instance_count=1,
        instance_type='ml.m5.xlarge',
        output_path=model_output_uri
    )
    
    training_step = TrainingStep(
        name="TrainModel",
        estimator=estimator,
        inputs={
            'train': sagemaker.inputs.TrainingInput(
                s3_data=training_data_uri,
                content_type='text/csv'
            )
        }
    )
    
    # Step 3: Model evaluation
    evaluation_step = ProcessingStep(
        name="EvaluateModel",
        processor=sklearn_processor,
        code='scripts/evaluate_model_pipeline.py',
        inputs=[
            sagemaker.processing.ProcessingInput(
                source=training_step.properties.ModelArtifacts.S3ModelArtifacts,
                destination='/opt/ml/processing/model'
            ),
            sagemaker.processing.ProcessingInput(
                source=training_data_uri,
                destination='/opt/ml/processing/test'
            )
        ],
        outputs=[
            sagemaker.processing.ProcessingOutput(
                output_name='evaluation',
                source='/opt/ml/processing/evaluation'
            )
        ]
    )
    
    # Step 4: Conditional deployment (only if AUC >= 0.80)
    auc_condition = ConditionGreaterThanOrEqualTo(
        left=JsonGet(
            step_name=evaluation_step.name,
            property_file='evaluation',
            json_path='auc_score'
        ),
        right=0.80
    )
    
    # Create pipeline
    pipeline = Pipeline(
        name="ClutchPlayTrainingPipeline",
        parameters=[training_data_uri, model_output_uri],
        steps=[validation_step, training_step, evaluation_step],
        sagemaker_session=sagemaker.Session()
    )
    
    # Create or update pipeline
    pipeline.upsert(role_arn=sagemaker.get_execution_role())
    
    print(f"Pipeline created: {pipeline.name}")
    return pipeline

if __name__ == '__main__':
    pipeline = create_pipeline()
    
    # Start execution
    execution = pipeline.start()
    print(f"Pipeline execution started: {execution.arn}")
```

---

## Option 3: EventBridge + Lambda (Lightweight)

Simple scheduled retraining without SageMaker.

### Architecture

```
EventBridge Schedule → Lambda (Train) → S3 Model → Lambda (Deploy)
```

### Create Training Lambda

```python
# lambda/automated_training/handler.py
"""
Lambda function for automated model training.
Runs on EC2 or Lambda with increased memory/timeout.
"""

import boto3
import json
import os
import tempfile
import pandas as pd
import lightgbm as lgb
import pickle
from sklearn.model_selection import train_test_split
from sklearn.metrics import roc_auc_score

s3_client = boto3.client('s3')

def handler(event, context):
    """Train model and upload to S3."""
    
    training_bucket = os.environ['TRAINING_BUCKET']
    models_bucket = os.environ['MODELS_BUCKET']
    
    print("Starting automated training...")
    
    # Download training data from S3
    with tempfile.NamedTemporaryFile(mode='w', suffix='.csv', delete=False) as f:
        temp_file = f.name
    
    print(f"Downloading training data from s3://{training_bucket}/training-windows/")
    # Assume data is already in CSV format
    s3_client.download_file(
        training_bucket,
        'training-windows/match_windows.csv',
        temp_file
    )
    
    # Load data
    df = pd.read_csv(temp_file)
    print(f"Loaded {len(df)} samples")
    
    # Prepare features
    feature_columns = [
        'kill_count', 'death_count', 'damage_taken', 'damage_received',
        'objective_flag', 'crowd_control_time', 'position_score',
        'role_score', 'team_tactic'
    ]
    
    X = df[feature_columns]
    y = df['label']
    
    # Split
    X_train, X_val, y_train, y_val = train_test_split(
        X, y, test_size=0.2, random_state=42, stratify=y
    )
    
    # Train
    train_data = lgb.Dataset(X_train, label=y_train)
    val_data = lgb.Dataset(X_val, label=y_val, reference=train_data)
    
    params = {
        'objective': 'binary',
        'metric': 'auc',
        'learning_rate': 0.05,
        'num_leaves': 31
    }
    
    print("Training model...")
    model = lgb.train(
        params,
        train_data,
        num_boost_round=1000,
        valid_sets=[val_data],
        callbacks=[lgb.early_stopping(30)]
    )
    
    # Evaluate
    y_pred = model.predict(X_val)
    auc_score = roc_auc_score(y_val, y_pred)
    
    print(f"Validation AUC: {auc_score:.4f}")
    
    if auc_score < 0.80:
        raise ValueError(f"AUC {auc_score:.4f} below threshold")
    
    # Save model
    with tempfile.NamedTemporaryFile(mode='wb', suffix='.pkl', delete=False) as f:
        model_file = f.name
        pickle.dump(model, f)
    
    # Upload to S3
    from datetime import datetime
    timestamp = datetime.utcnow().strftime('%Y%m%d-%H%M%S')
    model_key = f'models/clutch_lgbm_{timestamp}.pkl'
    
    s3_client.upload_file(
        model_file,
        models_bucket,
        model_key
    )
    
    # Update latest
    s3_client.copy_object(
        Bucket=models_bucket,
        CopySource={'Bucket': models_bucket, 'Key': model_key},
        Key='models/clutch_lgbm_latest.pkl'
    )
    
    print(f"Model uploaded: s3://{models_bucket}/{model_key}")
    
    return {
        'statusCode': 200,
        'auc_score': float(auc_score),
        'model_s3_uri': f's3://{models_bucket}/{model_key}'
    }
```

### Add to CDK

```python
# In clutch_play_stack.py

# Training Lambda (needs more resources)
training_lambda = lambda_.Function(
    self, "AutomatedTrainingFunction",
    runtime=lambda_.Runtime.PYTHON_3_12,
    handler="handler.handler",
    code=lambda_.Code.from_asset("./lambda/automated_training"),
    timeout=Duration.minutes(15),  # Max Lambda timeout
    memory_size=10240,  # 10 GB memory
    environment={
        "TRAINING_BUCKET": training_bucket.bucket_name,
        "MODELS_BUCKET": models_bucket.bucket_name
    }
)

# Grant S3 access
training_bucket.grant_read(training_lambda)
models_bucket.grant_read_write(training_lambda)

# Schedule weekly
training_schedule = events.Rule(
    self, "WeeklyTrainingSchedule",
    schedule=events.Schedule.cron(
        minute="0",
        hour="2",
        week_day="SUN"
    )
)

training_schedule.add_target(
    targets.LambdaFunction(training_lambda)
)
```

---

## Comparison

| Feature | SageMaker Training | SageMaker Pipelines | Lambda |
|---------|-------------------|---------------------|--------|
| **Cost** | ~$0.27/hour (ml.m5.xlarge) | ~$0.27/hour + pipeline costs | Free tier eligible |
| **Scalability** | High (any instance) | High | Limited (15 min, 10GB) |
| **Complexity** | Medium | High | Low |
| **MLOps Features** | Basic | Advanced | None |
| **Best For** | Regular retraining | Production MLOps | Simple/small models |

---

## Recommended Approach

### For Hackathon/MVP:
**Use Lambda** - Simple, cheap, good enough for small datasets

### For Production:
**Use SageMaker Training Jobs** - Scalable, managed, easy to monitor

### For Enterprise:
**Use SageMaker Pipelines** - Full MLOps with versioning, approval workflows

---

## Complete Automated Workflow

```
1. Data Collection (Automated)
   ├─ EventBridge Schedule (daily)
   └─ Lambda: Fetch new matches from Riot API
   
2. Data Labeling (Semi-Automated)
   ├─ Use rule-based heuristics for initial labels
   ├─ Human review of edge cases
   └─ Store to S3
   
3. Model Training (Automated)
   ├─ EventBridge Schedule (weekly)
   ├─ SageMaker Training Job
   └─ Model saved to S3
   
4. Model Evaluation (Automated)
   ├─ Lambda triggered by S3 event
   ├─ Run evaluation metrics
   └─ Only deploy if AUC >= 0.80
   
5. Model Deployment (Automated)
   ├─ Lambda updates environment variable
   ├─ Prediction Lambda loads new model
   └─ CloudWatch monitors performance
```

---

## Cost Estimates

### SageMaker Training (Weekly)
- Instance: ml.m5.xlarge @ $0.269/hour
- Training time: ~30 minutes
- Cost per training: ~$0.13
- Monthly cost: ~$0.52

### Lambda Training (Weekly)
- Memory: 10GB
- Duration: 5 minutes
- Cost per training: ~$0.05
- Monthly cost: ~$0.20

### Data Storage
- S3: ~$0.023/GB/month
- Training data: ~1GB
- Monthly cost: ~$0.02

**Total Monthly Cost: $0.22 - $0.54**

---

## Next Steps

1. Choose your approach (Lambda for MVP, SageMaker for production)
2. Implement automated data collection
3. Set up training schedule
4. Add model evaluation checks
5. Implement auto-deployment
6. Monitor with CloudWatch

Want me to implement any of these options for you?
