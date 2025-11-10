# Deploy Dashboard to AWS Amplify

## Quick Deploy (10 minutes)

### Option 1: Deploy via Amplify Console (Easiest)

**Step 1: Prepare your files**

Create a simple structure:
```
riftguru-dashboard/
├── index.html (copy of simple_dashboard.html)
└── README.md
```

```bash
# Copy dashboard
cp simple_dashboard.html index.html

# Create README
echo "# RiftGuru Dashboard" > README.md
```

**Step 2: Push to GitHub**

```bash
# Initialize git (if not already)
git init
git add index.html README.md
git commit -m "Add dashboard"

# Push to GitHub
git remote add origin https://github.com/YOUR_USERNAME/riftguru-dashboard.git
git push -u origin main
```

**Step 3: Deploy via Amplify Console**

1. Go to AWS Amplify Console: https://console.aws.amazon.com/amplify/
2. Click "New app" → "Host web app"
3. Choose "GitHub" and authorize
4. Select your repository: `riftguru-dashboard`
5. Branch: `main`
6. App name: `riftguru-dashboard`
7. Click "Save and deploy"

**Done!** Your app will be live at: `https://main.xxxxx.amplifyapp.com`

---

### Option 2: Deploy via Amplify CLI

**Step 1: Install Amplify CLI**

```bash
npm install -g @aws-amplify/cli

# Configure Amplify
amplify configure
```

**Step 2: Initialize Amplify**

```bash
# In your project directory
amplify init

# Follow prompts:
# - Project name: riftguru-dashboard
# - Environment: prod
# - Default editor: Visual Studio Code
# - App type: javascript
# - Framework: none
# - Source directory: .
# - Distribution directory: .
# - Build command: (leave empty)
# - Start command: (leave empty)
```

**Step 3: Add Hosting**

```bash
amplify add hosting

# Choose:
# - Hosting with Amplify Console (Managed hosting)
# - Manual deployment
```

**Step 4: Publish**

```bash
amplify publish
```

Your dashboard will be deployed and you'll get a URL!

---

### Option 3: Deploy with API Integration

**Step 1: Add API to Amplify**

```bash
amplify add api

# Choose:
# - REST
# - API name: clutchapi
# - Path: /clutch-moments
# - Lambda source: Create new Lambda function
# - Function name: getClutchMoments
# - Runtime: Python
```

**Step 2: Update Lambda function**

Edit `amplify/backend/function/getClutchMoments/src/index.py`:

```python
import json
import boto3
from decimal import Decimal

dynamodb = boto3.resource('dynamodb')
table = dynamodb.Table('clutch-moments')

def decimal_default(obj):
    if isinstance(obj, Decimal):
        return float(obj)
    raise TypeError

def handler(event, context):
    try:
        response = table.scan(Limit=20)
        items = response.get('Items', [])
        items.sort(key=lambda x: float(x.get('impact_score', 0)), reverse=True)
        
        return {
            'statusCode': 200,
            'headers': {
                'Access-Control-Allow-Origin': '*',
                'Access-Control-Allow-Headers': '*'
            },
            'body': json.dumps(items, default=decimal_default)
        }
    except Exception as e:
        return {
            'statusCode': 500,
            'body': json.dumps({'error': str(e)})
        }
```

**Step 3: Deploy API**

```bash
amplify push
```

**Step 4: Update dashboard**

Get your API endpoint:
```bash
amplify status
```

Update `index.html` with the API URL:
```javascript
const API_URL = 'https://YOUR_API_ID.execute-api.us-east-1.amazonaws.com/prod/clutch-moments';

fetch(API_URL)
    .then(response => response.json())
    .then(data => renderMoments(data))
    .catch(error => console.error('Error:', error));
```

**Step 5: Publish**

```bash
amplify publish
```

---

## Amplify Configuration

Create `amplify.yml` for build settings:

```yaml
version: 1
frontend:
  phases:
    build:
      commands:
        - echo "Building static site"
  artifacts:
    baseDirectory: /
    files:
      - '**/*'
  cache:
    paths: []
```

---

## Custom Domain

1. Go to Amplify Console
2. Select your app
3. Click "Domain management"
4. Click "Add domain"
5. Enter your domain
6. Follow DNS configuration

---

## Environment Variables

In Amplify Console:
1. Go to your app
2. Click "Environment variables"
3. Add variables:
   - `API_URL` = Your API Gateway URL
   - `REGION` = us-east-1

---

## Continuous Deployment

Amplify automatically deploys on git push!

```bash
# Make changes
git add .
git commit -m "Update dashboard"
git push

# Amplify will auto-deploy
```

---

## Monitoring

View in Amplify Console:
- Build logs
- Access logs
- Performance metrics
- Error tracking

---

## Quick Commands

```bash
# Check status
amplify status

# View app
amplify console

# Update and deploy
amplify push

# Publish changes
amplify publish

# Delete app
amplify delete
```

---

## Cost

Amplify Hosting:
- **Free tier**: 1000 build minutes/month, 15 GB served/month
- **After free tier**: $0.01 per build minute, $0.15 per GB served

Perfect for hackathon demos! 🚀

---

## Result

Your dashboard will be live at:
- Amplify URL: `https://main.xxxxx.amplifyapp.com`
- Custom domain: `https://riftguru.yourdomain.com` (if configured)

Fully integrated with AWS services!
