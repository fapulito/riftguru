#!/usr/bin/env python3
"""
Validation script to check if the CDK project is properly configured.
Run this before attempting deployment.
"""
import os
import sys
from pathlib import Path


def check_file_exists(filepath: str, description: str) -> bool:
    """Check if a required file exists."""
    if Path(filepath).exists():
        print(f"✓ {description}: {filepath}")
        return True
    else:
        print(f"✗ {description} missing: {filepath}")
        return False


def check_directory_exists(dirpath: str, description: str) -> bool:
    """Check if a required directory exists."""
    if Path(dirpath).is_dir():
        print(f"✓ {description}: {dirpath}")
        return True
    else:
        print(f"✗ {description} missing: {dirpath}")
        return False


def validate_cdk_project():
    """Validate CDK project structure."""
    print("RiftGuru Clutch Play - CDK Project Validation")
    print("=" * 50)
    print()
    
    checks = []
    
    # Check core CDK files
    print("Checking core CDK files...")
    checks.append(check_file_exists("app.py", "CDK app entry point"))
    checks.append(check_file_exists("clutch_play_stack.py", "Stack definition"))
    checks.append(check_file_exists("cdk.json", "CDK configuration"))
    checks.append(check_file_exists("requirements.txt", "Python dependencies"))
    print()
    
    # Check configuration files
    print("Checking configuration files...")
    checks.append(check_file_exists("config.py", "Environment configuration"))
    checks.append(check_file_exists(".gitignore", "Git ignore file"))
    print()
    
    # Check directories
    print("Checking directory structure...")
    checks.append(check_directory_exists("lambda", "Lambda functions directory"))
    checks.append(check_directory_exists("scripts", "Scripts directory"))
    print()
    
    # Check documentation
    print("Checking documentation...")
    checks.append(check_file_exists("README.md", "Project README"))
    checks.append(check_file_exists("INFRASTRUCTURE.md", "Infrastructure documentation"))
    print()
    
    # Check deployment scripts
    print("Checking deployment scripts...")
    checks.append(check_file_exists("deploy.sh", "Unix deployment script"))
    checks.append(check_file_exists("deploy.bat", "Windows deployment script"))
    print()
    
    # Summary
    print("=" * 50)
    passed = sum(checks)
    total = len(checks)
    
    if passed == total:
        print(f"✓ All checks passed ({passed}/{total})")
        print()
        print("Next steps:")
        print("1. Install dependencies: pip install -r requirements.txt")
        print("2. Bootstrap CDK: cdk bootstrap")
        print("3. Deploy stack: cdk deploy")
        return 0
    else:
        print(f"✗ Some checks failed ({passed}/{total})")
        print()
        print("Please fix the missing files/directories before deployment.")
        return 1


if __name__ == "__main__":
    sys.exit(validate_cdk_project())
