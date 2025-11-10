#!/bin/bash
# Script to grant QuickSight access to AWS resources

# Set variables
AWS_ACCOUNT_ID="643236078550"
QUICKSIGHT_NAMESPACE="default"

echo "Granting QuickSight access to AWS resources..."

# Get QuickSight service role ARN
QUICKSIGHT_ROLE=$(aws quicksight describe-account-settings \
  --aws-account-id $AWS_ACCOUNT_ID \
  --query 'AccountSettings.DefaultNamespace' \
  --output text)

echo "QuickSight namespace: $QUICKSIGHT_ROLE"

# Grant DynamoDB read permissions to QuickSight role
# Note: QuickSight uses a service-linked role that's automatically created

# Create IAM policy for QuickSight to access DynamoDB
cat > /tmp/quicksight-dynamodb-policy.json <<EOF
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
        "arn:aws:dynamodb:us-east-1:${AWS_ACCOUNT_ID}:table/clutch-moments",
        "arn:aws:dynamodb:us-east-1:${AWS_ACCOUNT_ID}:table/clutch-moments/index/*"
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
        "s3:GetBucketLocation"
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
        "glue:GetPartitions"
      ],
      "Resource": "*"
    }
  ]
}
EOF

echo "Policy created at /tmp/quicksight-dynamodb-policy.json"
echo ""
echo "To attach this policy to QuickSight's service role:"
echo "1. Go to IAM Console"
echo "2. Find the role: aws-quicksight-service-role-v0"
echo "3. Attach the policy above"
echo ""
echo "Or run:"
echo "aws iam put-role-policy \\"
echo "  --role-name aws-quicksight-service-role-v0 \\"
echo "  --policy-name QuickSightDynamoDBAccess \\"
echo "  --policy-document file:///tmp/quicksight-dynamodb-policy.json"
