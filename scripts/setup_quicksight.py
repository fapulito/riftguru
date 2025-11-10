#!/usr/bin/env python3
"""
Script to set up QuickSight infrastructure for Clutch Play dashboard.

This script:
1. Invokes setup_quicksight Lambda to create data source and dataset
2. Invokes create_quicksight_dashboard Lambda to create dashboard
3. Outputs the dashboard URL and API endpoint

Usage:
    python scripts/setup_quicksight.py
"""

import boto3
import json
import sys
import time
from typing import Dict, Any

# AWS clients
lambda_client = boto3.client('lambda')
cloudformation = boto3.client('cloudformation')

# Lambda function names
SETUP_QUICKSIGHT_FUNCTION = 'clutch-play-setup-quicksight'
CREATE_DASHBOARD_FUNCTION = 'clutch-play-create-dashboard'

# Stack name
STACK_NAME = 'ClutchPlayStack'


def get_stack_outputs() -> Dict[str, str]:
    """Get CloudFormation stack outputs."""
    try:
        response = cloudformation.describe_stacks(StackName=STACK_NAME)
        outputs = {}
        
        if response['Stacks']:
            stack_outputs = response['Stacks'][0].get('Outputs', [])
            for output in stack_outputs:
                outputs[output['OutputKey']] = output['OutputValue']
        
        return outputs
    except Exception as e:
        print(f"Error getting stack outputs: {str(e)}")
        return {}


def invoke_lambda(function_name: str, payload: Dict[str, Any] = None) -> Dict[str, Any]:
    """
    Invoke a Lambda function and return the response.
    
    Args:
        function_name: Name of the Lambda function
        payload: Optional payload to send to the function
        
    Returns:
        Lambda response payload
    """
    try:
        print(f"\nInvoking {function_name}...")
        
        response = lambda_client.invoke(
            FunctionName=function_name,
            InvocationType='RequestResponse',
            Payload=json.dumps(payload or {})
        )
        
        response_payload = json.loads(response['Payload'].read())
        
        if response['StatusCode'] == 200:
            print(f"✓ {function_name} completed successfully")
            return response_payload
        else:
            print(f"✗ {function_name} failed with status {response['StatusCode']}")
            print(f"Response: {json.dumps(response_payload, indent=2)}")
            return response_payload
            
    except Exception as e:
        print(f"✗ Error invoking {function_name}: {str(e)}")
        raise


def setup_data_source_and_dataset() -> Dict[str, Any]:
    """Set up QuickSight data source and dataset."""
    print("\n" + "="*60)
    print("Step 1: Setting up QuickSight data source and dataset")
    print("="*60)
    
    result = invoke_lambda(SETUP_QUICKSIGHT_FUNCTION)
    
    if result.get('statusCode') == 200:
        body = result.get('body', {})
        print(f"\nData Source: {body.get('data_source', {}).get('status')}")
        print(f"Dataset: {body.get('dataset', {}).get('status')}")
        print(f"Refresh Schedule: {body.get('refresh_schedule', {}).get('status')}")
        return body
    else:
        print(f"\n✗ Setup failed: {result.get('body', {}).get('message')}")
        sys.exit(1)


def create_dashboard(dataset_arn: str = None) -> Dict[str, Any]:
    """Create QuickSight dashboard."""
    print("\n" + "="*60)
    print("Step 2: Creating QuickSight dashboard")
    print("="*60)
    
    payload = {}
    if dataset_arn:
        payload['dataset_arn'] = dataset_arn
    
    result = invoke_lambda(CREATE_DASHBOARD_FUNCTION, payload)
    
    if result.get('statusCode') == 200:
        body = result.get('body', {})
        print(f"\nAnalysis: {body.get('analysis', {}).get('status')}")
        print(f"Dashboard: {body.get('dashboard', {}).get('status')}")
        return body
    else:
        print(f"\n✗ Dashboard creation failed: {result.get('body', {}).get('message')}")
        sys.exit(1)


def print_summary(api_endpoint: str = None):
    """Print setup summary."""
    print("\n" + "="*60)
    print("QuickSight Setup Complete!")
    print("="*60)
    
    # Get AWS account ID
    sts = boto3.client('sts')
    account_id = sts.get_caller_identity()['Account']
    region = boto3.session.Session().region_name or 'us-east-1'
    
    dashboard_url = f"https://{region}.quicksight.aws.amazon.com/sn/dashboards/clutch-moments-dashboard"
    
    print(f"\n📊 Dashboard URL:")
    print(f"   {dashboard_url}")
    
    if api_endpoint:
        print(f"\n🔗 API Endpoint:")
        print(f"   {api_endpoint}")
    else:
        # Try to get from stack outputs
        outputs = get_stack_outputs()
        if 'ApiEndpoint' in outputs:
            print(f"\n🔗 API Endpoint:")
            print(f"   {outputs['ApiEndpoint']}/embed-url")
    
    print(f"\n📝 Next Steps:")
    print(f"   1. Open the dashboard URL in your browser")
    print(f"   2. Configure the frontend with the API endpoint")
    print(f"   3. Test the embed URL generation")
    
    print(f"\n💡 Frontend Integration:")
    print(f"   <ClutchPlaysDashboard")
    print(f"     userEmail=\"player@example.com\"")
    print(f"     userName=\"PlayerName\"")
    print(f"     apiEndpoint=\"{api_endpoint or 'YOUR_API_ENDPOINT'}/embed-url\"")
    print(f"   />")
    
    print("\n" + "="*60)


def main():
    """Main setup function."""
    print("="*60)
    print("QuickSight Dashboard Setup")
    print("="*60)
    
    try:
        # Step 1: Set up data source and dataset
        setup_result = setup_data_source_and_dataset()
        
        # Wait a moment for resources to be ready
        print("\nWaiting for resources to be ready...")
        time.sleep(5)
        
        # Step 2: Create dashboard
        dataset_arn = setup_result.get('dataset', {}).get('arn')
        dashboard_result = create_dashboard(dataset_arn)
        
        # Step 3: Print summary
        outputs = get_stack_outputs()
        api_endpoint = outputs.get('ApiEndpoint')
        print_summary(api_endpoint)
        
        print("\n✓ Setup completed successfully!")
        
    except KeyboardInterrupt:
        print("\n\n✗ Setup interrupted by user")
        sys.exit(1)
    except Exception as e:
        print(f"\n✗ Setup failed: {str(e)}")
        sys.exit(1)


if __name__ == "__main__":
    main()
