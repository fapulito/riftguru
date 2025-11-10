/**
 * ClutchPlaysDashboard Component
 * 
 * Embeds the QuickSight dashboard showing top clutch plays.
 * Handles authentication, URL generation, and iframe embedding.
 */

import React, { useState, useEffect, useCallback } from 'react';

interface ClutchPlaysDashboardProps {
  userEmail: string;
  userName: string;
  playerId?: string;
  apiEndpoint: string;
  height?: string;
  width?: string;
}

interface EmbedUrlResponse {
  embed_url: string;
  expires_in_minutes: number;
}

interface ErrorState {
  message: string;
  details?: string;
}

const ClutchPlaysDashboard: React.FC<ClutchPlaysDashboardProps> = ({
  userEmail,
  userName,
  playerId,
  apiEndpoint,
  height = '800px',
  width = '100%'
}) => {
  const [embedUrl, setEmbedUrl] = useState<string | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<ErrorState | null>(null);

  /**
   * Fetch embed URL from the Lambda function via API Gateway
   */
  const fetchEmbedUrl = useCallback(async () => {
    try {
      setLoading(true);
      setError(null);

      const response = await fetch(apiEndpoint, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          user_email: userEmail,
          user_name: userName,
          player_id: playerId
        })
      });

      if (!response.ok) {
        const errorData = await response.json();
        throw new Error(errorData.error || `HTTP ${response.status}: ${response.statusText}`);
      }

      const data: EmbedUrlResponse = await response.json();
      setEmbedUrl(data.embed_url);
      
      // Set up refresh before expiration (refresh 5 minutes before expiry)
      const refreshTime = (data.expires_in_minutes - 5) * 60 * 1000;
      setTimeout(() => {
        fetchEmbedUrl();
      }, refreshTime);

    } catch (err) {
      const errorMessage = err instanceof Error ? err.message : 'Unknown error occurred';
      setError({
        message: 'Failed to load dashboard',
        details: errorMessage
      });
      console.error('Error fetching embed URL:', err);
    } finally {
      setLoading(false);
    }
  }, [userEmail, userName, playerId, apiEndpoint]);

  /**
   * Fetch embed URL on component mount and when dependencies change
   */
  useEffect(() => {
    fetchEmbedUrl();
  }, [fetchEmbedUrl]);

  /**
   * Render loading state
   */
  if (loading) {
    return (
      <div 
        style={{
          display: 'flex',
          justifyContent: 'center',
          alignItems: 'center',
          height,
          width,
          backgroundColor: '#f5f5f5',
          borderRadius: '8px'
        }}
      >
        <div style={{ textAlign: 'center' }}>
          <div 
            style={{
              border: '4px solid #f3f3f3',
              borderTop: '4px solid #3498db',
              borderRadius: '50%',
              width: '40px',
              height: '40px',
              animation: 'spin 1s linear infinite',
              margin: '0 auto 16px'
            }}
          />
          <p style={{ color: '#666', fontSize: '14px' }}>Loading dashboard...</p>
        </div>
        <style>{`
          @keyframes spin {
            0% { transform: rotate(0deg); }
            100% { transform: rotate(360deg); }
          }
        `}</style>
      </div>
    );
  }

  /**
   * Render error state
   */
  if (error) {
    return (
      <div 
        style={{
          display: 'flex',
          justifyContent: 'center',
          alignItems: 'center',
          height,
          width,
          backgroundColor: '#fff3f3',
          borderRadius: '8px',
          border: '1px solid #ffcccc'
        }}
      >
        <div style={{ textAlign: 'center', padding: '24px' }}>
          <div 
            style={{
              fontSize: '48px',
              marginBottom: '16px'
            }}
          >
            ⚠️
          </div>
          <h3 style={{ color: '#d32f2f', marginBottom: '8px' }}>
            {error.message}
          </h3>
          {error.details && (
            <p style={{ color: '#666', fontSize: '14px', marginBottom: '16px' }}>
              {error.details}
            </p>
          )}
          <button
            onClick={fetchEmbedUrl}
            style={{
              padding: '8px 16px',
              backgroundColor: '#3498db',
              color: 'white',
              border: 'none',
              borderRadius: '4px',
              cursor: 'pointer',
              fontSize: '14px'
            }}
          >
            Retry
          </button>
        </div>
      </div>
    );
  }

  /**
   * Render embedded dashboard
   */
  return (
    <div 
      style={{
        width,
        height,
        position: 'relative',
        borderRadius: '8px',
        overflow: 'hidden',
        boxShadow: '0 2px 8px rgba(0,0,0,0.1)'
      }}
    >
      <iframe
        src={embedUrl || ''}
        title="Clutch Plays Dashboard"
        width="100%"
        height="100%"
        style={{
          border: 'none',
          borderRadius: '8px'
        }}
        allowFullScreen
      />
    </div>
  );
};

export default ClutchPlaysDashboard;
