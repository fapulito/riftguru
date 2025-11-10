#!/bin/bash

# RiftGuru Clutch Play CDK Deployment Script

set -e

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

echo -e "${GREEN}RiftGuru Clutch Play - CDK Deployment${NC}"
echo "========================================"

# Check if virtual environment exists
if [ ! -d ".venv" ]; then
    echo -e "${YELLOW}Creating virtual environment...${NC}"
    python3 -m venv .venv
fi

# Activate virtual environment
echo -e "${YELLOW}Activating virtual environment...${NC}"
source .venv/bin/activate

# Install dependencies
echo -e "${YELLOW}Installing dependencies...${NC}"
pip install -r requirements.txt

# Set environment (default to dev)
ENV=${1:-dev}
export ENV=$ENV

echo -e "${GREEN}Deploying to environment: ${ENV}${NC}"

# Bootstrap CDK if needed
if [ "$2" == "--bootstrap" ]; then
    echo -e "${YELLOW}Bootstrapping CDK...${NC}"
    cdk bootstrap
fi

# Synthesize CloudFormation template
echo -e "${YELLOW}Synthesizing CloudFormation template...${NC}"
cdk synth

# Deploy stack
echo -e "${YELLOW}Deploying stack...${NC}"
cdk deploy --require-approval never

echo -e "${GREEN}Deployment complete!${NC}"
