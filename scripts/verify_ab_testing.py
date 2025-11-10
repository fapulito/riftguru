#!/usr/bin/env python3
"""
A/B Testing Infrastructure Verification Script

Verifies that all A/B testing components are properly deployed and configured.
"""
import boto3
import sys
from botocore.exceptions import ClientError


def check_dynamodb_table(table_name: str, expected_gsi: list = None) -> bool:
    """Check if DynamoDB table exists with expected GSIs."""
    dynamodb = boto3.client('dynamodb')
    
    try:
        response = dynamodb.describe_table(TableName=table_name)
        print(f"✓ Table '{table_name}' exists")
        
        if expected_gsi:
            gsi_names = [gsi['IndexName'] for gsi in response['Table'].get('GlobalSecondaryIndexes', [])]
            for gsi in expected_gsi:
                if gsi in gsi_names:
                    print(f"  ✓ GSI '{gsi}' exists")
                else:
                    print(f"  ✗ GSI '{gsi}' missing")
                    return False
        
        return True
    
    except ClientError as e:
        if e.response['Error']['Code'] == 'ResourceNotFoundException':
            print(f"✗ Table '{table_name}' not found")
        else:
            print(f"✗ Error checking table '{table_name}': {e}")
        return False


def check_s3_bucket(bucket_name: str) -> bool:
    """Check if S3 bucket exists."""
    s3 = boto3.client('s3')
    
    try:
        s3.head_bucket(Bucket=bucket_name)
        print(f"✓ Bucket '{bucket_name}' exists")
        return True
    
    except ClientError as e:
        error_code = e.response['Error']['Code']
        if error_code == '404':
            print(f"✗ Bucket '{bucket_name}' not found")
        elif error_code == '403':
            print(f"✗ Bucket '{bucket_name}' exists but access denied")
        else:
            print(f"✗ Error checking bucket '{bucket_name}': {e}")
        return False


def check_lambda_function(function_name: str) -> bool:
    """Check if Lambda function exists."""
    lambda_client = boto3.client('lambda')
    
    try:
        lambda_client.get_function(FunctionName=function_name)
        print(f"✓ Lambda function '{function_name}' exists")
        return True
    
    except ClientError as e:
        if e.response['Error']['Code'] == 'ResourceNotFoundException':
            print(f"⚠ Lambda function '{function_name}' not found (will be deployed later)")
        else:
            print(f"✗ Error checking Lambda '{function_name}': {e}")
        return False


def verify_ab_testing_infrastructure():
    """Verify all A/B testing infrastructure components."""
    print("=" * 80)
    print("A/B TESTING INFRASTRUCTURE VERIFICATION")
    print("=" * 80)
    print()
    
    checks = []
    
    # Get AWS account ID
    sts = boto3.client('sts')
    try:
        account_id = sts.get_caller_identity()['Account']
        print(f"AWS Account: {account_id}")
        print()
    except Exception as e:
        print(f"✗ Error getting AWS account ID: {e}")
        print("Make sure AWS credentials are configured.")
        return False
    
    # Check DynamoDB tables
    print("Checking DynamoDB Tables...")
    checks.append(check_dynamodb_table(
        'clutch-moments',
        expected_gsi=['player-clutch-index', 'experiment-variant-index']
    ))
    checks.append(check_dynamodb_table(
        'experiments',
        expected_gsi=['status-index']
    ))
    checks.append(check_dynamodb_table('experiment-metrics'))
    print()
    
    # Check S3 buckets
    print("Checking S3 Buckets...")
    checks.append(check_s3_bucket(f'riftguru-matches-{account_id}'))
    checks.append(check_s3_bucket(f'riftguru-models-{account_id}'))
    checks.append(check_s3_bucket(f'riftguru-evaluation-{account_id}'))
    print()
    
    # Check Lambda functions (optional - may not be deployed yet)
    print("Checking Lambda Functions (optional)...")
    check_lambda_function('enrich-narratives')
    check_lambda_function('aggregate-metrics')
    print()
    
    # Summary
    print("=" * 80)
    passed = sum(checks)
    total = len(checks)
    
    if passed == total:
        print(f"✓ All critical checks passed ({passed}/{total})")
        print()
        print("A/B testing infrastructure is ready!")
        print()
        print("Next steps:")
        print("1. Deploy Lambda functions (if not already deployed)")
        print("2. Create your first experiment:")
        print("   python scripts/experiment_manager.py create \\")
        print("     --name 'Haiku vs Sonnet' \\")
        print("     --variant-a-model 'anthropic.claude-3-haiku-20240307-v1:0' \\")
        print("     --variant-b-model 'anthropic.claude-3-sonnet-20240229-v1:0' \\")
        print("     --enable-evaluation")
        return True
    else:
        print(f"✗ Some checks failed ({passed}/{total})")
        print()
        print("Please deploy the infrastructure:")
        print("  cdk deploy")
        return False


def main():
    try:
        success = verify_ab_testing_infrastructure()
        sys.exit(0 if success else 1)
    except Exception as e:
        print(f"✗ Verification failed with error: {e}")
        sys.exit(1)


if __name__ == '__main__':
    main()
