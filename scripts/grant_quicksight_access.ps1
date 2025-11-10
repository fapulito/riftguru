# PowerShell script to grant QuickSight access to DynamoDB

$AWS_ACCOUNT_ID = "643236078550"
$REGION = "us-east-1"

Write-Host "Granting QuickSight access to AWS resources..." -ForegroundColor Green

# Create policy document
$policyDocument = @"
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "dynamodb:DescribeTable",
        "dynamodb:ListTables",
        "dynamodb:Scan",
        "dynamodb:Query",
        "dynamodb:GetItem",
        "dynamodb:BatchGetItem"
      ],
      "Resource": [
        "arn:aws:dynamodb:${REGION}:${AWS_ACCOUNT_ID}:table/clutch-moments",
        "arn:aws:dynamodb:${REGION}:${AWS_ACCOUNT_ID}:table/clutch-moments/index/*"
      ]
    },
    {
      "Effect": "Allow",
      "Action": [
        "athena:*"
      ],
      "Resource": "*"
    },
    {
      "Effect": "Allow",
      "Action": [
        "s3:GetObject",
        "s3:ListBucket",
        "s3:GetBucketLocation",
        "s3:PutObject"
      ],
      "Resource": [
        "arn:aws:s3:::riftguru-matches-${AWS_ACCOUNT_ID}",
        "arn:aws:s3:::riftguru-matches-${AWS_ACCOUNT_ID}/*",
        "arn:aws:s3:::aws-athena-query-results-*"
      ]
    },
    {
      "Effect": "Allow",
      "Action": [
        "glue:GetDatabase",
        "glue:GetTable",
        "glue:GetPartitions",
        "glue:CreateTable",
        "glue:UpdateTable"
      ],
      "Resource": "*"
    }
  ]
}
"@

# Save policy to temp file
$policyFile = "$env:TEMP\quicksight-dynamodb-policy.json"
$policyDocument | Out-File -FilePath $policyFile -Encoding utf8

Write-Host ""
Write-Host "Policy document created at: $policyFile" -ForegroundColor Yellow

# Try to attach policy to QuickSight service role
Write-Host ""
Write-Host "Attempting to attach policy to QuickSight service role..." -ForegroundColor Green

try {
    $env:AWS_PROFILE = "rift-admin"
    aws iam put-role-policy `
        --role-name aws-quicksight-service-role-v0 `
        --policy-name QuickSightDynamoDBAccess `
        --policy-document "file://$policyFile"
    
    Write-Host "Success! Policy attached successfully!" -ForegroundColor Green
}
catch {
    Write-Host "Could not attach policy automatically." -ForegroundColor Red
    Write-Host "Please attach manually through IAM Console:" -ForegroundColor Yellow
    Write-Host "1. Go to IAM Console" -ForegroundColor Yellow
    Write-Host "2. Find role: aws-quicksight-service-role-v0" -ForegroundColor Yellow
    Write-Host "3. Add inline policy with the content from: $policyFile" -ForegroundColor Yellow
}

Write-Host ""
Write-Host "Next Steps:" -ForegroundColor Cyan
Write-Host "1. Go to QuickSight Console: https://us-east-1.quicksight.aws.amazon.com/" -ForegroundColor White
Write-Host "2. Click profile icon > Manage QuickSight" -ForegroundColor White
Write-Host "3. Security & permissions > Manage" -ForegroundColor White
Write-Host "4. Enable: Athena, S3, and AWS IoT Analytics" -ForegroundColor White
Write-Host "5. Select S3 buckets: riftguru-matches, riftguru-models, riftguru-evaluation" -ForegroundColor White
