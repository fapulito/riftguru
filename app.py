#!/usr/bin/env python3
import os
import aws_cdk as cdk
from clutch_play_stack import ClutchPlayStack

app = cdk.App()

env = cdk.Environment(
    account=os.getenv('CDK_DEFAULT_ACCOUNT'),
    region=os.getenv('CDK_DEFAULT_REGION', 'us-east-1')
)

ClutchPlayStack(
    app,
    "RiftGuruClutchPlayStack",
    env=env,
    description="RiftGuru Clutch Play Detection Infrastructure"
)

app.synth()
