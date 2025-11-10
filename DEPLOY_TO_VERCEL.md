# Deploy Dashboard to Vercel

## Quick Deploy (5 minutes)

### Option 1: Deploy HTML Dashboard (Fastest)

1. **Create a Vercel account** (if you don't have one)
   - Go to https://vercel.com
   - Sign up with GitHub

2. **Install Vercel CLI**
   ```bash
   npm install -g vercel
   ```

3. **Deploy the dashboard**
   ```bash
   # From your project root
   vercel simple_dashboard.html
   ```

4. **Follow the prompts**
   - Set up and deploy? Yes
   - Which scope? Your account
   - Link to existing project? No
   - Project name? riftguru-dashboard
   - Directory? ./
   - Override settings? No

5. **Done!** You'll get a URL like: `https://riftguru-dashboard.vercel.app`

### Option 2: Deploy with API Integration

If you want to fetch real data from DynamoDB, create an API endpoint first:

**Step 1: Create API Lambda (if not exists)**

Create `lambda/get_clutch_moments/handler.py`:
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

def lambda_handler(event, context):
    # Enable CORS
    headers = {
        'Access-Control-Allow-Origin': '*',
        'Access-Control-Allow-Headers': 'Content-Type',
        'Access-Control-Allow-Methods': 'GET, OPTIONS'
    }
    
    # Handle OPTIONS for CORS preflight
    if event.get('httpMethod') == 'OPTIONS':
        return {
            'statusCode': 200,
            'headers': headers,
            'body': ''
        }
    
    try:
        # Scan DynamoDB for clutch moments
        response = table.scan(Limit=20)
        items = response.get('Items', [])
        
        # Sort by impact_score
        items.sort(key=lambda x: float(x.get('impact_score', 0)), reverse=True)
        
        return {
            'statusCode': 200,
            'headers': headers,
            'body': json.dumps(items, default=decimal_default)
        }
    except Exception as e:
        return {
            'statusCode': 500,
            'headers': headers,
            'body': json.dumps({'error': str(e)})
        }
```

**Step 2: Add API Gateway endpoint to CDK stack**

Add to `clutch_play_stack.py`:
```python
# API Gateway for frontend
api = apigw.RestApi(
    self, "ClutchPlayApi",
    rest_api_name="Clutch Play API",
    description="API for clutch moments dashboard",
    default_cors_preflight_options=apigw.CorsOptions(
        allow_origins=apigw.Cors.ALL_ORIGINS,
        allow_methods=apigw.Cors.ALL_METHODS
    )
)

# GET /clutch-moments endpoint
clutch_moments_resource = api.root.add_resource("clutch-moments")
clutch_moments_resource.add_method(
    "GET",
    apigw.LambdaIntegration(get_clutch_moments_fn)
)
```

**Step 3: Update dashboard to use API**

In `simple_dashboard.html`, replace the sample data section:
```javascript
// Replace YOUR_API_URL with your actual API Gateway URL
const API_URL = 'https://YOUR_API_ID.execute-api.us-east-1.amazonaws.com/prod/clutch-moments';

fetch(API_URL)
    .then(response => response.json())
    .then(data => renderMoments(data))
    .catch(error => {
        console.error('Error loading data:', error);
        // Fallback to sample data
        renderMoments(sampleData);
    });
```

**Step 4: Deploy to Vercel**
```bash
vercel --prod
```

---

## Vercel Configuration

Create `vercel.json` in your project root:
```json
{
  "version": 2,
  "name": "riftguru-dashboard",
  "builds": [
    {
      "src": "simple_dashboard.html",
      "use": "@vercel/static"
    }
  ],
  "routes": [
    {
      "src": "/",
      "dest": "/simple_dashboard.html"
    }
  ]
}
```

---

## Environment Variables (if using API)

In Vercel dashboard:
1. Go to your project settings
2. Click "Environment Variables"
3. Add:
   - `NEXT_PUBLIC_API_URL` = Your API Gateway URL

---

## Custom Domain (Optional)

1. Go to Vercel project settings
2. Click "Domains"
3. Add your custom domain
4. Follow DNS configuration instructions

---

## Continuous Deployment

Once deployed, any push to your GitHub repo will automatically redeploy!

1. Push `simple_dashboard.html` to GitHub
2. Import project in Vercel from GitHub
3. Vercel will auto-deploy on every push

---

## Quick Commands

```bash
# Deploy
vercel

# Deploy to production
vercel --prod

# Check deployment status
vercel ls

# View logs
vercel logs
```

---

## Result

Your dashboard will be live at:
- Development: `https://riftguru-dashboard-xxx.vercel.app`
- Production: `https://riftguru-dashboard.vercel.app`

Perfect for hackathon demos! 🚀
