#!/usr/bin/env python3
"""
Setup monitoring for Clutch Play pipeline.

This script:
1. Creates CloudWatch dashboard
2. Creates CloudWatch alarms
3. Subscribes email to SNS topic for notifications
"""

import argparse
import json
import logging
import sys
import boto3
from botocore.exceptions import ClientError

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Initialize AWS clients
lambda_client = boto3.client('lambda')
sns_client = boto3.client('sns')


def invoke_lambda(function_name: str) -> dict:
    """
    Invoke Lambda function to create monitoring resources.
    
    Args:
        function_name: Name of the Lambda function
        
    Returns:
        Response from Lambda invocation
    """
    try:
        logger.info(f"Invoking Lambda function: {function_name}")
        
        response = lambda_client.invoke(
            FunctionName=function_name,
            InvocationType='RequestResponse',
            Payload=json.dumps({})
        )
        
        # Parse response
        payload = json.loads(response['Payload'].read())
        
        if response['StatusCode'] == 200:
            logger.info(f"✓ Successfully invoked {function_name}")
            return payload
        else:
            logger.error(f"✗ Lambda invocation failed: {payload}")
            return None
            
    except ClientError as e:
        logger.error(f"✗ Error invoking Lambda: {e}")
        return None


def subscribe_email_to_sns(email: str, topic_arn: str):
    """
    Subscribe email address to SNS topic for alarm notifications.
    
    Args:
        email: Email address to subscribe
        topic_arn: SNS topic ARN
    """
    try:
        logger.info(f"Subscribing {email} to SNS topic")
        
        response = sns_client.subscribe(
            TopicArn=topic_arn,
            Protocol='email',
            Endpoint=email
        )
        
        logger.info(f"✓ Subscription created: {response['SubscriptionArn']}")
        logger.info(f"  Check {email} for confirmation email")
        
    except ClientError as e:
        logger.error(f"✗ Error subscribing to SNS: {e}")


def main():
    """Main function to set up monitoring."""
    parser = argparse.ArgumentParser(
        description='Setup monitoring for Clutch Play pipeline'
    )
    parser.add_argument(
        '--email',
        type=str,
        help='Email address for alarm notifications'
    )
    parser.add_argument(
        '--skip-dashboard',
        action='store_true',
        help='Skip CloudWatch dashboard creation'
    )
    parser.add_argument(
        '--skip-alarms',
        action='store_true',
        help='Skip CloudWatch alarms creation'
    )
    
    args = parser.parse_args()
    
    logger.info("=" * 60)
    logger.info("Clutch Play Monitoring Setup")
    logger.info("=" * 60)
    
    # Step 1: Create CloudWatch Dashboard
    if not args.skip_dashboard:
        logger.info("\n[1/3] Creating CloudWatch Dashboard...")
        dashboard_response = invoke_lambda('clutch-play-create-dashboard')
        
        if dashboard_response:
            body = json.loads(dashboard_response.get('body', '{}'))
            dashboard_name = body.get('dashboardName')
            region = body.get('region')
            
            if dashboard_name:
                dashboard_url = (
                    f"https://console.aws.amazon.com/cloudwatch/home?"
                    f"region={region}#dashboards:name={dashboard_name}"
                )
                logger.info(f"  Dashboard URL: {dashboard_url}")
    else:
        logger.info("\n[1/3] Skipping CloudWatch Dashboard creation")
    
    # Step 2: Create CloudWatch Alarms
    if not args.skip_alarms:
        logger.info("\n[2/3] Creating CloudWatch Alarms...")
        alarms_response = invoke_lambda('clutch-play-create-alarms')
        
        topic_arn = None
        if alarms_response:
            body = json.loads(alarms_response.get('body', '{}'))
            topic_arn = body.get('snsTopicArn')
            alarms_created = body.get('alarmsCreated', [])
            
            logger.info(f"  Created {len(alarms_created)} alarms:")
            for alarm in alarms_created:
                logger.info(f"    - {alarm}")
    else:
        logger.info("\n[2/3] Skipping CloudWatch Alarms creation")
        topic_arn = None
    
    # Step 3: Subscribe email to SNS topic
    if args.email and topic_arn:
        logger.info("\n[3/3] Subscribing email to SNS topic...")
        subscribe_email_to_sns(args.email, topic_arn)
    elif args.email and not topic_arn:
        logger.warning("\n[3/3] Cannot subscribe email: SNS topic ARN not available")
        logger.info("  Run without --skip-alarms to create SNS topic")
    else:
        logger.info("\n[3/3] Skipping email subscription (use --email to subscribe)")
    
    # Summary
    logger.info("\n" + "=" * 60)
    logger.info("Setup Complete!")
    logger.info("=" * 60)
    
    if not args.skip_dashboard:
        logger.info("\n📊 CloudWatch Dashboard:")
        logger.info("   View metrics and visualizations in the AWS Console")
    
    if not args.skip_alarms:
        logger.info("\n🔔 CloudWatch Alarms:")
        logger.info("   Alarms will trigger when thresholds are breached")
        
        if args.email:
            logger.info(f"\n📧 Email Notifications:")
            logger.info(f"   Check {args.email} for SNS confirmation email")
            logger.info("   Click the confirmation link to receive alerts")
    
    logger.info("\n💡 Next Steps:")
    logger.info("   1. Confirm SNS subscription via email")
    logger.info("   2. View dashboard in CloudWatch console")
    logger.info("   3. Test alarms by triggering conditions")
    logger.info("   4. Review evaluation samples in S3 bucket")
    
    return 0


if __name__ == '__main__':
    sys.exit(main())
