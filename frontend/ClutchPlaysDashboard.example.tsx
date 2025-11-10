/**
 * Example usage of ClutchPlaysDashboard component
 */

import React from 'react';
import ClutchPlaysDashboard from './ClutchPlaysDashboard';

/**
 * Example 1: Basic usage with user authentication
 */
export const BasicExample: React.FC = () => {
  // In a real app, these would come from your auth system
  const userEmail = 'player@example.com';
  const userName = 'PlayerName';
  const apiEndpoint = 'https://api.riftguru.com/embed-url';

  return (
    <div style={{ padding: '24px' }}>
      <h1>My Clutch Plays</h1>
      <ClutchPlaysDashboard
        userEmail={userEmail}
        userName={userName}
        apiEndpoint={apiEndpoint}
      />
    </div>
  );
};

/**
 * Example 2: Player-specific dashboard with custom dimensions
 */
export const PlayerSpecificExample: React.FC = () => {
  const userEmail = 'player@example.com';
  const userName = 'PlayerName';
  const playerId = 'abc123xyz';
  const apiEndpoint = 'https://api.riftguru.com/embed-url';

  return (
    <div style={{ padding: '24px', maxWidth: '1200px', margin: '0 auto' }}>
      <h1>Top Clutch Plays</h1>
      <p style={{ color: '#666', marginBottom: '24px' }}>
        Your most impactful moments ranked by our AI
      </p>
      <ClutchPlaysDashboard
        userEmail={userEmail}
        userName={userName}
        playerId={playerId}
        apiEndpoint={apiEndpoint}
        height="600px"
        width="100%"
      />
    </div>
  );
};

/**
 * Example 3: Embedded in a dashboard layout
 */
export const DashboardLayoutExample: React.FC = () => {
  const userEmail = 'player@example.com';
  const userName = 'PlayerName';
  const apiEndpoint = 'https://api.riftguru.com/embed-url';

  return (
    <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '24px', padding: '24px' }}>
      <div>
        <h2>Statistics</h2>
        <div style={{ backgroundColor: '#f5f5f5', padding: '24px', borderRadius: '8px' }}>
          {/* Other stats components */}
          <p>Win Rate: 65%</p>
          <p>Games Played: 150</p>
        </div>
      </div>
      <div>
        <h2>Clutch Plays</h2>
        <ClutchPlaysDashboard
          userEmail={userEmail}
          userName={userName}
          apiEndpoint={apiEndpoint}
          height="400px"
        />
      </div>
    </div>
  );
};

/**
 * Example 4: With authentication hook
 */
export const WithAuthExample: React.FC = () => {
  // Example custom hook for authentication
  const { user, isAuthenticated } = useAuth();
  const apiEndpoint = process.env.REACT_APP_EMBED_URL_ENDPOINT || '';

  if (!isAuthenticated) {
    return (
      <div style={{ padding: '24px', textAlign: 'center' }}>
        <p>Please log in to view your clutch plays</p>
      </div>
    );
  }

  return (
    <div style={{ padding: '24px' }}>
      <h1>Welcome back, {user.name}!</h1>
      <ClutchPlaysDashboard
        userEmail={user.email}
        userName={user.name}
        playerId={user.playerId}
        apiEndpoint={apiEndpoint}
      />
    </div>
  );
};

// Mock auth hook for example
function useAuth() {
  return {
    user: {
      email: 'player@example.com',
      name: 'PlayerName',
      playerId: 'abc123'
    },
    isAuthenticated: true
  };
}
