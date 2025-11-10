# Frontend Components for QuickSight Dashboard Embedding

This directory contains React components for embedding the QuickSight Clutch Plays dashboard in the RiftGuru frontend.

## Components

### ClutchPlaysDashboard.tsx

Main component for embedding the QuickSight dashboard.

**Features:**
- Automatic embed URL generation
- Session management and auto-refresh
- Loading and error states
- Responsive iframe embedding
- CORS-compliant API calls

**Props:**

| Prop | Type | Required | Default | Description |
|------|------|----------|---------|-------------|
| `userEmail` | string | Yes | - | User's email address for QuickSight authentication |
| `userName` | string | Yes | - | User's display name |
| `playerId` | string | No | - | Optional player ID for filtering dashboard data |
| `apiEndpoint` | string | Yes | - | API Gateway endpoint for embed URL generation |
| `height` | string | No | `'800px'` | Dashboard height (CSS value) |
| `width` | string | No | `'100%'` | Dashboard width (CSS value) |

**Usage:**

```tsx
import ClutchPlaysDashboard from './ClutchPlaysDashboard';

function MyComponent() {
  return (
    <ClutchPlaysDashboard
      userEmail="player@example.com"
      userName="PlayerName"
      apiEndpoint="https://api.riftguru.com/embed-url"
      height="600px"
    />
  );
}
```

### ClutchPlaysDashboard.example.tsx

Example implementations showing various use cases:

1. **BasicExample**: Simple dashboard embedding
2. **PlayerSpecificExample**: Player-filtered dashboard with custom styling
3. **DashboardLayoutExample**: Dashboard embedded in a grid layout
4. **WithAuthExample**: Integration with authentication system

## Setup

### 1. Install Dependencies

```bash
npm install react
# or
yarn add react
```

### 2. Configure API Endpoint

Set up your API Gateway endpoint that points to the `generate_embed_url` Lambda function:

```typescript
// config.ts
export const API_CONFIG = {
  embedUrlEndpoint: process.env.REACT_APP_EMBED_URL_ENDPOINT || 'https://api.riftguru.com/embed-url'
};
```

### 3. Add to Your Application

```tsx
import ClutchPlaysDashboard from './components/ClutchPlaysDashboard';

function App() {
  const { user } = useAuth(); // Your auth system

  return (
    <div>
      <h1>My Dashboard</h1>
      <ClutchPlaysDashboard
        userEmail={user.email}
        userName={user.name}
        apiEndpoint={API_CONFIG.embedUrlEndpoint}
      />
    </div>
  );
}
```

## Authentication Flow

1. **User Authentication**: User logs into your application
2. **Request Embed URL**: Component calls API Gateway with user credentials
3. **Lambda Execution**: `generate_embed_url` Lambda creates/retrieves QuickSight user
4. **URL Generation**: Lambda generates signed embed URL
5. **Dashboard Display**: Component embeds dashboard in iframe

```
User Login → API Gateway → Lambda → QuickSight → Embed URL → Frontend
```

## Security Considerations

### 1. API Authentication

Implement proper authentication before calling the embed URL endpoint:

```tsx
const fetchEmbedUrl = async () => {
  const response = await fetch(apiEndpoint, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'Authorization': `Bearer ${authToken}` // Add your auth token
    },
    body: JSON.stringify({
      user_email: userEmail,
      user_name: userName
    })
  });
};
```

### 2. CORS Configuration

Configure CORS in your API Gateway:

```yaml
# API Gateway CORS settings
Access-Control-Allow-Origin: https://yourdomain.com
Access-Control-Allow-Methods: POST, OPTIONS
Access-Control-Allow-Headers: Content-Type, Authorization
```

### 3. Content Security Policy

Add CSP headers to allow QuickSight iframe:

```html
<meta http-equiv="Content-Security-Policy" 
      content="frame-src https://*.quicksight.aws.amazon.com;">
```

## Styling

### Custom Styling

The component accepts standard CSS dimensions:

```tsx
<ClutchPlaysDashboard
  height="calc(100vh - 200px)"
  width="100%"
  // ... other props
/>
```

### Responsive Design

```tsx
// Mobile-friendly example
const isMobile = window.innerWidth < 768;

<ClutchPlaysDashboard
  height={isMobile ? "400px" : "800px"}
  width="100%"
  // ... other props
/>
```

## Error Handling

The component handles common errors:

- **Network errors**: Displays retry button
- **Authentication errors**: Shows error message
- **Dashboard not found**: Provides helpful error details

### Custom Error Handling

```tsx
// Wrap component with error boundary
import { ErrorBoundary } from 'react-error-boundary';

<ErrorBoundary fallback={<div>Something went wrong</div>}>
  <ClutchPlaysDashboard {...props} />
</ErrorBoundary>
```

## Performance Optimization

### 1. Lazy Loading

```tsx
import { lazy, Suspense } from 'react';

const ClutchPlaysDashboard = lazy(() => import('./ClutchPlaysDashboard'));

function App() {
  return (
    <Suspense fallback={<div>Loading...</div>}>
      <ClutchPlaysDashboard {...props} />
    </Suspense>
  );
}
```

### 2. Memoization

```tsx
import { memo } from 'react';

const MemoizedDashboard = memo(ClutchPlaysDashboard);
```

## Testing

### Unit Tests

```tsx
import { render, screen, waitFor } from '@testing-library/react';
import ClutchPlaysDashboard from './ClutchPlaysDashboard';

test('renders loading state initially', () => {
  render(
    <ClutchPlaysDashboard
      userEmail="test@example.com"
      userName="Test User"
      apiEndpoint="https://api.test.com/embed-url"
    />
  );
  
  expect(screen.getByText('Loading dashboard...')).toBeInTheDocument();
});

test('renders dashboard after successful load', async () => {
  // Mock fetch
  global.fetch = jest.fn(() =>
    Promise.resolve({
      ok: true,
      json: () => Promise.resolve({
        embed_url: 'https://quicksight.aws.amazon.com/embed/...',
        expires_in_minutes: 600
      })
    })
  );

  render(
    <ClutchPlaysDashboard
      userEmail="test@example.com"
      userName="Test User"
      apiEndpoint="https://api.test.com/embed-url"
    />
  );

  await waitFor(() => {
    expect(screen.getByTitle('Clutch Plays Dashboard')).toBeInTheDocument();
  });
});
```

## Troubleshooting

### Dashboard Not Loading

1. Check API Gateway endpoint is correct
2. Verify CORS configuration
3. Check browser console for errors
4. Verify QuickSight dashboard exists
5. Check Lambda function logs

### Authentication Errors

1. Verify user email format
2. Check QuickSight user permissions
3. Verify Lambda IAM permissions
4. Check QuickSight namespace configuration

### Iframe Not Displaying

1. Check CSP headers
2. Verify embed URL is valid
3. Check browser iframe restrictions
4. Verify QuickSight Enterprise Edition is enabled

## Additional Resources

- [QuickSight Embedding Documentation](https://docs.aws.amazon.com/quicksight/latest/user/embedding-dashboards.html)
- [QuickSight API Reference](https://docs.aws.amazon.com/quicksight/latest/APIReference/)
- [React Documentation](https://react.dev/)
