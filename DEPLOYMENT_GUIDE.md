# Deployment Guide for QuickSight Dashboard

## Current Status

The CDK stack has been successfully synthesized and is ready for deployment. However, the IAM user `strands-dev` needs additional permissions to deploy the stack.

## Prerequisites

### 1. IAM Permissions Required

The IAM user or role deploying the CDK stack needs the following permissions:

#### CloudFormation Permissions
```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "cloudformation:*"
      ],
      "Resource": "*"
    }
  ]
}
```

#### SSM Parameter Store Permissions
```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "ssm:GetParameter",
        "ssm:PutParameter"
      ],
      "Resource": "arn:aws:ssm:*:*:parameter/cdk-bootstrap/*"
    }
  ]
}
```

#### S3 Permissions (for CDK assets)
```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "s3:*"
      ],
      "Resource": [
        "arn:aws:s3:::cdk-*",
        "arn:aws:s3:::cdk-*/*"
      ]
    }
  ]
}
```

#### IAM Permissions (for creating roles)
```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "iam:*"
      ],
      "Resource": "*"
    }
  ]
}
```

### Recommended: Use AdministratorAccess Policy

For simplicity during development, attach the `AdministratorAccess` managed policy to the `strands-dev` user:

```bash
aws iam attach-user-policy \
  --user-name strands-dev \
  --policy-arn arn:aws:iam::aws:policy/AdministratorAccess
```

## Deployment Steps

### Step 1: Bootstrap CDK (One-time setup)

```bash
npx cdk bootstrap aws://643236078550/us-east-1
```

This creates the CDK toolkit stack with:
- S3 bucket for storing Lambda code and assets
- IAM roles for deployment
- SSM parameters for version tracking

### Step 2: Deploy the Stack

```bash
npx cdk deploy --require-approval never
```

This will create:
- 3 S3 buckets (matches, models, evaluation)
- 3 DynamoDB tables (clutch-moments, experiments, experiment-metrics)
- 10 Lambda functions (including QuickSight setup functions)
- 1 Step Functions state machine
- 1 API Gateway REST API
- IAM roles and policies
- CloudWatch log groups

Expected deployment time: 5-10 minutes

### Step 3: Set Up QuickSight

After the stack is deployed, run the setup script:

```bash
python scripts/setup_quicksight.py
```

This will:
1. Create QuickSight data source
2. Create QuickSight dataset
3. Create QuickSight dashboard
4. Output the dashboard URL and API endpoint

### Step 4: Verify Deployment

Check the CloudFormation stack:

```bash
aws cloudformation describe-stacks --stack-name RiftGuruClutchPlayStack
```

Get the API endpoint:

```bash
aws cloudformation describe-stacks \
  --stack-name RiftGuruClutchPlayStack \
  --query 'Stacks[0].Outputs[?OutputKey==`ApiEndpoint`].OutputValue' \
  --output text
```

## What Gets Created

### AWS Resources

| Resource Type | Count | Purpose |
|--------------|-------|---------|
| S3 Buckets | 3 | Match data, ML models, evaluation samples |
| DynamoDB Tables | 3 | Clutch moments, experiments, metrics |
| Lambda Functions | 10 | Pipeline processing and QuickSight integration |
| Step Functions | 1 | Orchestration pipeline |
| API Gateway | 1 | Embed URL generation endpoint |
| CloudWatch Log Groups | 3 | Application, Lambda, and State Machine logs |
| IAM Roles | 2 | Lambda execution and State Machine execution |

### QuickSight Resources (Created by setup script)

| Resource Type | ID | Purpose |
|--------------|-----|---------|
| Data Source | clutch-moments-dynamodb-source | DynamoDB connection |
| Dataset | clutch-moments-dataset | Schema definition |
| Analysis | clutch-moments-analysis | Visual template |
| Dashboard | clutch-moments-dashboard | Published dashboard |

## Stack Outputs

After deployment, the stack provides these outputs:

- **ApiEndpoint**: API Gateway URL for embed URL generation
  - Example: `https://abc123.execute-api.us-east-1.amazonaws.com/prod/`
  
- **DashboardId**: QuickSight dashboard ID
  - Value: `clutch-moments-dashboard`

## Troubleshooting

### Issue: AccessDenied errors during deployment

**Solution**: Ensure the IAM user has sufficient permissions (see Prerequisites section)

### Issue: CDK bootstrap fails

**Solution**: 
1. Check IAM permissions
2. Ensure AWS credentials are configured correctly
3. Try running: `aws sts get-caller-identity` to verify credentials

### Issue: Lambda deployment fails

**Solution**:
1. Check that all Lambda directories have `handler.py` files
2. Verify `requirements.txt` files exist
3. Check CloudWatch logs for specific errors

### Issue: QuickSight setup fails

**Solution**:
1. Ensure QuickSight is enabled in your AWS account
2. Verify QuickSight Enterprise Edition is active
3. Check Lambda execution role has QuickSight permissions
4. Review CloudWatch logs: `/aws/lambda/clutch-play-setup-quicksight`

## Cost Estimate

### Monthly Costs (Approximate)

| Service | Usage | Cost |
|---------|-------|------|
| S3 | 10 GB storage | $0.23 |
| DynamoDB | On-demand, 1M reads/writes | $1.25 |
| Lambda | 1M invocations, 512MB | $0.83 |
| Step Functions | 1000 executions | $0.03 |
| API Gateway | 1M requests | $3.50 |
| CloudWatch Logs | 5 GB ingestion | $2.50 |
| QuickSight Enterprise | 1 author + readers | $18.00 + $0.30/session |
| **Total** | | **~$26.34/month** |

Note: QuickSight reader sessions are $0.30 per 30-minute session.

## Next Steps After Deployment

1. **Add Sample Data**: Upload test match data to DynamoDB
2. **Test Pipeline**: Execute the Step Functions state machine
3. **Configure Frontend**: Update React app with API endpoint
4. **Set Up Authentication**: Add API Gateway authorizer
5. **Configure CORS**: Update CORS settings for your domain
6. **Monitor**: Set up CloudWatch alarms for errors

## Cleanup

To delete all resources:

```bash
# Delete QuickSight resources first
aws quicksight delete-dashboard --aws-account-id 643236078550 --dashboard-id clutch-moments-dashboard
aws quicksight delete-analysis --aws-account-id 643236078550 --analysis-id clutch-moments-analysis
aws quicksight delete-data-set --aws-account-id 643236078550 --data-set-id clutch-moments-dataset
aws quicksight delete-data-source --aws-account-id 643236078550 --data-source-id clutch-moments-dynamodb-source

# Delete CDK stack
npx cdk destroy
```

## Support

For issues or questions:
1. Check CloudWatch logs for errors
2. Review this deployment guide
3. Check AWS service quotas
4. Verify IAM permissions
5. Review CDK documentation: https://docs.aws.amazon.com/cdk/

## References

- [AWS CDK Documentation](https://docs.aws.amazon.com/cdk/)
- [QuickSight Embedding Guide](https://docs.aws.amazon.com/quicksight/latest/user/embedding-dashboards.html)
- [Step Functions Documentation](https://docs.aws.amazon.com/step-functions/)
- [API Gateway Documentation](https://docs.aws.amazon.com/apigateway/)

## Athena Statement for Hive table:
CREATE EXTERNAL TABLE clutch_moments_view (
    match_id string,
    start_timestamp bigint,
    player_id string,
    player_name string,
    champion string,
    impact_score double,
    narrative string,
    created_at string
)
ROW FORMAT SERDE 'org.openx.data.jsonserde.JsonSerDe'
LOCATION 's3://riftguru-matches-643236078550/clutch-data/';