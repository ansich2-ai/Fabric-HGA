import React, { useEffect, useState } from 'react';
import { blockchainAPI } from '../api/blockchain';

interface DashboardStats {
  totalRequests: number;
  activeCollations: number;
  completedReports: number;
  optimizedProposals: number;
  avgOptimizationScore: number;
  totalDistanceSaved: number;
}

const Dashboard: React.FC = () => {
  const [stats, setStats] = useState<DashboardStats | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    fetchDashboardStats();
  }, []);

  const fetchDashboardStats = async () => {
    try {
      setLoading(true);
      const data = await blockchainAPI.getDashboardStats();
      setStats(data);
      setError(null);
    } catch (err: any) {
      setError(err.response?.data?.message || 'Failed to fetch dashboard statistics');
      // Set default stats for demo
      setStats({
        totalRequests: 0,
        activeCollations: 0,
        completedReports: 0,
        optimizedProposals: 0,
        avgOptimizationScore: 0,
        totalDistanceSaved: 0,
      });
    } finally {
      setLoading(false);
    }
  };

  if (loading) {
    return (
      <div className="loading">
        <div className="spinner"></div>
        <p>Loading dashboard...</p>
      </div>
    );
  }

  return (
    <div>
      <div className="page-header">
        <h2>Dashboard</h2>
        <p>Overview of your transportation optimization system</p>
      </div>

      {error && (
        <div className="alert alert-error">
          <strong>Note:</strong> {error}. Showing demo data. Make sure the backend API is running.
        </div>
      )}

      <div className="stats-grid">
        <div className="stat-card">
          <div className="stat-label">Total Requests</div>
          <div className="stat-value">{stats?.totalRequests || 0}</div>
          <div className="stat-change positive">📝 All submitted requests</div>
        </div>

        <div className="stat-card">
          <div className="stat-label">Active Collations</div>
          <div className="stat-value">{stats?.activeCollations || 0}</div>
          <div className="stat-change">🔄 Being processed</div>
        </div>

        <div className="stat-card">
          <div className="stat-label">Completed Reports</div>
          <div className="stat-value">{stats?.completedReports || 0}</div>
          <div className="stat-change positive">✅ Route options compiled</div>
        </div>

        <div className="stat-card">
          <div className="stat-label">Optimized Proposals</div>
          <div className="stat-value">{stats?.optimizedProposals || 0}</div>
          <div className="stat-change positive">🎯 AI-optimized routes</div>
        </div>
      </div>

      <div className="card">
        <div className="card-header">
          <h3 className="card-title">System Performance</h3>
        </div>
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '2rem' }}>
          <div>
            <p style={{ color: '#718096', marginBottom: '0.5rem' }}>Average Optimization Score</p>
            <p style={{ fontSize: '2rem', fontWeight: '700', color: '#667eea' }}>
              {stats?.avgOptimizationScore?.toFixed(1) || '0.0'}%
            </p>
          </div>
          <div>
            <p style={{ color: '#718096', marginBottom: '0.5rem' }}>Total Distance Saved</p>
            <p style={{ fontSize: '2rem', fontWeight: '700', color: '#48bb78' }}>
              {stats?.totalDistanceSaved?.toLocaleString() || '0'} km
            </p>
          </div>
        </div>
      </div>

      <div className="card">
        <div className="card-header">
          <h3 className="card-title">Quick Actions</h3>
        </div>
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))', gap: '1rem' }}>
          <button className="btn btn-primary" onClick={() => window.location.href = '/submit'}>
            ➕ Submit New Request
          </button>
          <button className="btn btn-secondary" onClick={() => window.location.href = '/requests'}>
            📋 View All Requests
          </button>
          <button className="btn btn-secondary" onClick={() => window.location.href = '/proposals'}>
            🎯 View Proposals
          </button>
          <button className="btn btn-secondary" onClick={fetchDashboardStats}>
            🔄 Refresh Data
          </button>
        </div>
      </div>

      <div className="card">
        <div className="card-header">
          <h3 className="card-title">About This System</h3>
        </div>
        <div style={{ lineHeight: '1.8', color: '#4a5568' }}>
          <p><strong>Technology Stack:</strong></p>
          <ul style={{ marginLeft: '2rem', marginTop: '0.5rem' }}>
            <li>🔗 <strong>Hyperledger Fabric</strong> - Blockchain infrastructure</li>
            <li>⚡ <strong>4 Smart Contracts</strong> - Submit, Collate, Compile, Optimize</li>
            <li>🧬 <strong>Genetic Algorithm</strong> - AI-powered route optimization</li>
            <li>💻 <strong>Node.js Integration</strong> - Blockchain connector</li>
            <li>⚛️ <strong>React + TypeScript</strong> - Modern web interface</li>
          </ul>
          <p style={{ marginTop: '1rem' }}>
            This system optimizes transportation routes across multiple organizations using blockchain technology 
            for transparency and AI algorithms for efficiency.
          </p>
        </div>
      </div>
    </div>
  );
};

export default Dashboard;
