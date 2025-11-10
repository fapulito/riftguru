"""Load environment variables from .env file"""
import os
from pathlib import Path


def load_env():
    """Load .env file if it exists"""
    env_file = Path(__file__).parent.parent / '.env'
    
    if not env_file.exists():
        return
    
    with open(env_file, 'r') as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith('#') and '=' in line:
                key, value = line.split('=', 1)
                os.environ[key.strip()] = value.strip()
