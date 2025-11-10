# Implementation Plan

- [x] 1. Set up project infrastructure and AWS CDK stack






  - Create CDK Python project structure with `cdk init app --language python`
  - Define S3 buckets for matches and models with lifecycle policies
  - Create DynamoDB table with partition key (match_id) and sort key (start_timestamp)
  - Add Global Secondary Index (GSI) for player_id queries
  - Configure CloudWatch log groups with 7-day retention
  - Add resource tagging: `rift-rewind-hackathon: 2025`
  - _Requirements: 2.4, 2.5, 4.1_

- [x] 2. Implement Extract Windows Lambda function





  - [x] 2.1 Create Lambda handler and S3 integration


    - Write `lambda/extract_windows/handler.py` with event parsing
    - Implement S3 download logic for match JSON files
    - Add error handling for missing S3 objects
    - Parse Riot API timeline structure (frames array)
    - _Requirements: 1.1, 6.1_
  
  - [x] 2.2 Implement sliding window extraction logic


    - Create 30-second sliding windows from timeline frames
    - Extract events array from each frame
    - Aggregate participantFrames data for position calculations
    - Handle edge cases (short matches, missing frames)
    - _Requirements: 1.3_
  
  - [x] 2.3 Build feature engineering module


    - Calculate kill_count from CHAMPION_KILL events
    - Calculate death_count from CHAMPION_DEATH events
    - Aggregate damage_taken and damage_received from events
    - Set objective_flag for ELITE_MONSTER_KILL and TOWER_BUILDING_DESTROYED
    - Compute crowd_control_time from CC events
    - Calculate position_score (distance to enemy tower)
    - Encode role_score (TOP=1, JUNGLE=2, MID=3, ADC=4, SUPPORT=5)
    - Determine team_tactic (teammates within 1000 units)
    - _Requirements: 1.3_
  
  - [x] 2.4 Implement rule-based filter


    - Filter windows where kill_count ≥ 3
    - Filter windows where objective_flag = 1
    - Filter windows where crowd_control_time ≥ 5
    - Return filtered windows array
    - _Requirements: 1.4_
  
  - [x] 2.5 Add Lambda configuration and dependencies


    - Create `requirements.txt` with boto3, pandas
    - Configure Lambda memory to 512 MB
    - Set timeout to 30 seconds
    - Add environment variables (MATCHES_BUCKET)
    - _Requirements: 1.1, 6.2_

- [x] 3. Implement ML model training pipeline





  - [x] 3.1 Create training data preparation script


    - Write `scripts/prepare_training_data.py`
    - Load match windows from S3
    - Parse features into pandas DataFrame
    - Add label column (1 for clutch, 0 for non-clutch)
    - Save to CSV format
    - _Requirements: 2.1_
  
  - [x] 3.2 Implement LightGBM training script


    - Write `scripts/train_model.py`
    - Load training data CSV
    - Split data 80/20 with stratification
    - Create LightGBM datasets
    - Configure hyperparameters (learning_rate=0.05, num_leaves=31)
    - Train with early stopping (30 rounds)
    - _Requirements: 2.1, 2.2_
  
  - [x] 3.3 Add model evaluation and metrics


    - Calculate validation AUC score
    - Compute precision-recall curve
    - Find optimal threshold for F1 score
    - Generate feature importance report
    - Log metrics to CloudWatch
    - _Requirements: 2.3_
  
  - [x] 3.4 Serialize and upload model to S3


    - Save model as `clutch_lgbm.pkl`
    - Upload to S3 models bucket
    - Tag with version and training date
    - Create CDK Asset for model file
    - _Requirements: 2.4, 2.5_

- [x] 4. Implement Predict Clutch Lambda function





  - [x] 4.1 Create Lambda handler with model loading


    - Write `lambda/predict_clutch/handler.py`
    - Implement cold start model download from S3
    - Load model from `/opt/clutch_lgbm.pkl`
    - Cache model in memory for warm starts
    - _Requirements: 2.6, 2.7_
  
  - [x] 4.2 Implement prediction logic

    - Convert window features dict to pandas DataFrame
    - Call `model.predict()` for each window
    - Filter windows with impact_score ≥ 0.75
    - Return clutch_windows array with scores
    - _Requirements: 1.5_
  
  - [x] 4.3 Add CloudWatch metrics and logging

    - Emit ClutchPredictionLatency metric
    - Log match_id, timestamp, impact_score for each prediction
    - Add error logging for failed predictions
    - _Requirements: 7.1, 7.2_
  
  - [x] 4.4 Configure Lambda dependencies


    - Create `requirements.txt` with lightgbm, pandas, boto3
    - Set memory to 1024 MB
    - Set timeout to 30 seconds
    - Add environment variables (MODEL_S3_BUCKET, MODEL_S3_KEY, CLUTCH_THRESHOLD)
    - _Requirements: 2.6_
- [x] 5. Implement Enrich Narratives Lambda function




- [ ] 5. Implement Enrich Narratives Lambda function

  - [x] 5.1 Create Lambda handler and Bedrock integration


    - Write `lambda/enrich_narratives/handler.py`
    - Initialize Bedrock runtime client
    - Parse input clutch_windows array
    - Sort windows by impact_score (descending)
    - Limit to top 10 windows
    - _Requirements: 3.1, 3.4_
  
  - [x] 5.2 Build Bedrock prompt template


    - Create prompt template with player_name, champion, timestamp, features
    - Format timestamp as MM:SS
    - Include kill_count, objective type, team_tactic context
    - Request 50-150 word narrative
    - _Requirements: 3.2_
  
  - [x] 5.3 Implement Bedrock API calls with retry logic


    - Call `invoke_model()` with Claude-3 Sonnet
    - Set max_tokens to 200
    - Implement exponential backoff for 429 errors
    - Retry up to 3 times with 5s, 10s, 20s delays
    - _Requirements: 3.1, 6.3_
  
  - [x] 5.4 Add fallback narrative generation


    - Create template: "{player_name} secured a {kill_count}-kill at {timestamp} with {objective_type}"
    - Use fallback when Bedrock fails
    - Log fallback usage to CloudWatch
    - _Requirements: 3.3, 6.4_
  
  - [x] 5.5 Implement concurrent request processing


    - Use asyncio for parallel Bedrock calls
    - Limit to 5 concurrent requests
    - Aggregate results into enriched_clutch_moments array
    - _Requirements: 3.4_



- [x] 6. Implement DynamoDB storage module




  - [x] 6.1 Create storage Lambda function





    - Write `lambda/store_clutch_moments/handler.py`
    - Initialize DynamoDB client

    - Parse enriched_clutch_moments from input
    - _Requirements: 3.5_
  
  - [x] 6.2 Implement DynamoDB write operations





    - Convert impact_score to Decimal type
    - Add created_at timestamp (ISO 8601)

    - Call `put_item()` for each clutch moment
    - Handle DynamoDB throttling with retries
    - _Requirements: 3.5_
  
  - [x] 6.3 Add query helper functions




    - Implement `get_clutch_moments_by_match(match_id)`
    - Implement `get_top_clutch_moments_by_player(player_id, limit=10)`
    - Use GSI for player queries
    - _Requirements: 5.1_
- [x] 7. Implement Step Functions state machine




- [ ] 7. Implement Step Functions state machine

  - [x] 7.1 Define state machine JSON definition


    - Create states: FetchMatches, ProcessMatches, ExtractWindows, PredictClutch, EnrichWithNarratives, GenerateRecap, UpdateDashboard
    - Configure state transitions
    - Add input/output paths for data flow
    - _Requirements: 4.1, 4.2, 4.3, 4.4, 4.6, 4.7_
  
  - [x] 7.2 Add retry and error handling configuration


    - Configure retry for States.TaskFailed (3 attempts, exponential backoff)
    - Configure retry for Bedrock.ThrottlingException (3 attempts, 5s initial delay)
    - Set backoff rate to 2.0
    - _Requirements: 4.5_
  
  - [x] 7.3 Integrate state machine in CDK stack


    - Create StateMachine construct
    - Link Lambda functions as tasks
    - Enable CloudWatch Logs (ALL level)
    - Grant execution role permissions
    - _Requirements: 4.1_

- [x] 8. Implement QuickSight dashboard integration




  - [x] 8.1 Create QuickSight dataset from DynamoDB
    - Configure DynamoDB as data source
    - Define dataset schema (match_id, player_id, impact_score, narrative)
    - Set refresh schedule (every 60 seconds)
    - _Requirements: 5.1_
  
  - [x] 8.2 Build "Top Clutch Plays" visualization
    - Create table visual with top 5 moments by impact_score
    - Add columns: player_name, champion, timestamp, narrative
    - Sort by impact_score descending
    - _Requirements: 5.2_
  
  - [x] 8.3 Embed dashboard in frontend
    - Generate QuickSight embed URL
    - Add iframe to React component
    - Implement authentication flow
    - _Requirements: 5.2_

- [x] 9. Integrate clutch moments with Bedrock year-end recap




  - [x] 9.1 Modify recap generation Lambda


    - Query top 5 clutch moments from DynamoDB
    - Extract narratives from clutch moments
    - Add clutch context to Bedrock prompt
    - _Requirements: 5.3, 5.4_
  
  - [x] 9.2 Update Bedrock recap prompt template


    - Add section: "Your Top Clutch Moments"
    - Include at least 2 clutch narratives in prompt
    - Request recap to reference clutch plays
    - _Requirements: 5.4_
  
  - [x] 9.3 Implement shareable image generation


    - Query highest impact_score clutch moment
    - Add clutch moment details to Bedrock image prompt
    - Generate 800x600 hero card with Stable Diffusion
    - Include player name, champion, win rate, and top clutch moment
    - _Requirements: 5.5_

- [x] 10. Implement monitoring and observability





  - [x] 10.1 Create CloudWatch dashboard


    - Add widget for ClutchPredictionLatency metric
    - Add widget for impact_score distribution
    - Add widget for Lambda error rates
    - Add widget for Bedrock API call counts
    - _Requirements: 7.1, 7.3_
  
  - [x] 10.2 Configure CloudWatch alarms


    - Create alarm for error rate > 5% over 5 minutes
    - Create alarm for avg impact_score deviation > 0.15
    - Create alarm for p99 latency > 10 seconds
    - Create alarm for Bedrock 429 errors > 10 in 1 minute
    - Configure SNS notifications
    - _Requirements: 7.4_
  
  - [x] 10.3 Implement evaluation sampling


    - Sample 1% of predictions randomly
    - Store sampled predictions to S3
    - Include match_id, features, impact_score, timestamp
    - Create S3 lifecycle policy for 90-day retention
    - _Requirements: 7.5_

- [x] 11. Add error handling and resilience



  - [x] 11.1 Implement graceful degradation for missing data


    - Log warning when timeline data is missing
    - Return empty windows array
    - Continue pipeline execution
    - _Requirements: 6.1, 6.2_
  


  - [x] 11.2 Add structured error responses
    - Define error response schema (error_code, error_message, match_id, timestamp, recoverable)
    - Implement error codes: TIMELINE_MISSING, MODEL_NOT_FOUND, BEDROCK_THROTTLED
    - Log errors to CloudWatch with structured format
    - _Requirements: 6.4_

  

  - [x] 11.3 Implement batch processing resilience

    - Catch exceptions for individual matches
    - Continue processing remaining matches
    - Aggregate errors in final response
    - _Requirements: 6.5_

- [ ] 12. Create deployment and CI/CD pipeline
  - [ ] 12.1 Set up GitHub Actions workflow
    - Create `.github/workflows/deploy.yml`
    - Add test job with pytest and coverage
    - Add deploy job with CDK deploy
    - Configure AWS credentials with OIDC
    - _Requirements: 2.4, 2.5_
  
  - [ ] 12.2 Configure environment-specific deployments
    - Create `config.py` with environment variables
    - Support dev, staging, prod environments
    - Use environment-specific S3 buckets and DynamoDB tables
    - _Requirements: 2.5_
  
  - [ ] 12.3 Add CDK deployment script
    - Write `app.py` with stack initialization
    - Configure stack tags
    - Add CDK context for environment
    - Implement `cdk synth` and `cdk deploy` commands
    - _Requirements: 2.5_

- [ ]* 13. Write tests and documentation
  - [ ]* 13.1 Create unit tests for Lambda functions
    - Test extract_windows with various timeline formats
    - Test predict_clutch with high/low score scenarios
    - Test enrich_narratives with Bedrock mocking
    - Test error handling paths
    - _Requirements: 1.1, 1.5, 3.1_
  
  - [ ]* 13.2 Create integration tests
    - Test end-to-end pipeline with test match data
    - Verify DynamoDB writes
    - Verify Step Functions execution
    - Test with DynamoDB Local and moto for S3
    - _Requirements: 4.1, 4.2, 4.3_
  
  - [ ]* 13.3 Create performance tests
    - Test extract_windows latency (< 2 seconds)
    - Test model prediction latency (< 100ms per window)
    - Test Bedrock narrative generation (< 5 seconds for 10 moments)
    - _Requirements: 1.1, 3.4_
  
  - [ ]* 13.4 Write methodology documentation
    - Document data acquisition approach
    - Explain hybrid rule-based + ML detection
    - Describe Bedrock prompt design
    - Document evaluation methodology
    - List challenges and insights
    - _Requirements: 2.1, 2.2, 2.3_
  
  - [ ]* 13.5 Create README and setup guide
    - Document project structure
    - Add installation instructions
    - Explain AWS service usage
    - Include deployment steps
    - Add troubleshooting guide
    - _Requirements: 2.4, 2.5_
