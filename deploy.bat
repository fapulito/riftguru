@echo off
REM RiftGuru Clutch Play CDK Deployment Script for Windows

echo RiftGuru Clutch Play - CDK Deployment
echo ========================================

REM Check if virtual environment exists
if not exist ".venv" (
    echo Creating virtual environment...
    python -m venv .venv
)

REM Activate virtual environment
echo Activating virtual environment...
call .venv\Scripts\activate.bat

REM Install dependencies
echo Installing dependencies...
pip install -r requirements.txt

REM Set environment (default to dev)
if "%1"=="" (
    set ENV=dev
) else (
    set ENV=%1
)

echo Deploying to environment: %ENV%

REM Bootstrap CDK if requested
if "%2"=="--bootstrap" (
    echo Bootstrapping CDK...
    cdk bootstrap
)

REM Synthesize CloudFormation template
echo Synthesizing CloudFormation template...
cdk synth

REM Deploy stack
echo Deploying stack...
cdk deploy --require-approval never

echo Deployment complete!
