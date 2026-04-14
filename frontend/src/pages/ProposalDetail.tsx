import React, { useEffect, useState } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { blockchainAPI, OptimizedProposal } from '../api/blockchain';
import { format } from 'date-fns';

const ProposalDetail: React.FC = () => {
  const { proposalId } = useParams<{ proposalId: string }>();
  const navigate = useNavigate();
  const [proposal, setProposal] = useState<OptimizedProposal | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (proposalId) {
      fetchProposal();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [proposalId]);

  const fetchProposal = async () => {
    try {
      setLoading(true);
      const data = await blockchainAPI.getProposal(proposalId!);
      setProposal(data);
      setError(null);
    } catch (err: any) {
      setError(err.response?.data?.message || 'Failed to fetch proposal');
    } finally {
      setLoading(false);
    }
  };

  const getScoreColor = (score: number) => {
    if (score >= 90) return '#48bb78';
    if (score >= 75) return '#4299e1';
    if (score >= 60) return '#ed8936';
    return '#f56565';
  };

  if (loading) {
    return (
      <div className="loading">
        <div className="spinner"></div>
        <p>Loading proposal details...</p>
      </div>
    );
  }

  if (error || !proposal) {
    return (
      <div>
        <div className="alert alert-error">
          {error || 'Proposal not found'}
        </div>
        <button className="btn btn-secondary" onClick={() => navigate('/proposals')}>
          ← Back to Proposals
        </button>
      </div>
    );
  }

  return (
    <div>
      <div style={{ marginBottom: '1rem' }}>
        <button className="btn btn-secondary" onClick={() => navigate('/proposals')}>
          ← Back to Proposals
        </button>
      </div>

      <div className="page-header">
        <h2>{proposal.proposalId}</h2>
        <p>AI-optimized transportation route proposal</p>
      </div>

      <div className="card">
        <div className="card-header">
          <h3 className="card-title">Optimization Score</h3>
        </div>
        <div style={{ textAlign: 'center', padding: '2rem' }}>
          <div style={{ 
            fontSize: '4rem', 
            fontWeight: '700',
            color: getScoreColor(proposal.score) 
          }}>
            {proposal.score}%
          </div>
          <p style={{ color: '#718096', marginTop: '1rem' }}>
            This route has been optimized using genetic algorithms to minimize cost and distance
          </p>
        </div>
      </div>

      <div className="stats-grid" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))' }}>
        <div className="stat-card">
          <div className="stat-label">Total Distance</div>
          <div className="stat-value">{proposal.optimizedRoute.totalDistance} km</div>
        </div>
        <div className="stat-card">
          <div className="stat-label">Total Cost</div>
          <div className="stat-value">${proposal.optimizedRoute.totalCost.toLocaleString()}</div>
        </div>
        <div className="stat-card">
          <div className="stat-label">Vehicles Used</div>
          <div className="stat-value">{proposal.optimizedRoute.vehicles.length}</div>
        </div>
        <div className="stat-card">
          <div className="stat-label">Completion Time</div>
          <div className="stat-value" style={{ fontSize: '1.2rem' }}>
            {proposal.optimizedRoute.estimatedCompletionTime}
          </div>
        </div>
      </div>

      <div className="card">
        <div className="card-header">
          <h3 className="card-title">Vehicle Routes</h3>
        </div>
        <div style={{ display: 'grid', gap: '1rem' }}>
          {proposal.optimizedRoute.vehicles.map((vehicle, idx) => (
            <div key={vehicle.vehicleId} style={{ 
              padding: '1.5rem', 
              backgroundColor: '#f7fafc', 
              borderRadius: '10px',
              borderLeft: '4px solid #667eea'
            }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'start', marginBottom: '1rem' }}>
                <div>
                  <h4 style={{ color: '#2d3748', marginBottom: '0.5rem' }}>
                    🚛 {vehicle.vehicleId}
                  </h4>
                  <div style={{ display: 'flex', gap: '1.5rem', marginTop: '0.5rem', color: '#718096' }}>
                    <span>📏 {vehicle.distance} km</span>
                    <span>💰 ${vehicle.cost}</span>
                  </div>
                </div>
              </div>

              <div style={{ marginBottom: '1rem' }}>
                <strong style={{ display: 'block', marginBottom: '0.5rem' }}>Route:</strong>
                <div style={{ 
                  padding: '1rem', 
                  backgroundColor: 'white', 
                  borderRadius: '5px',
                  fontFamily: 'monospace'
                }}>
                  {vehicle.route.join(' → ')}
                </div>
              </div>

              <div>
                <strong style={{ display: 'block', marginBottom: '0.5rem' }}>Cargo ({vehicle.cargo.length} items):</strong>
                <ul style={{ marginLeft: '1.5rem' }}>
                  {vehicle.cargo.map((item, cargoIdx) => (
                    <li key={cargoIdx} style={{ marginBottom: '0.25rem' }}>{item}</li>
                  ))}
                </ul>
              </div>
            </div>
          ))}
        </div>
      </div>

      <div className="card">
        <div className="card-header">
          <h3 className="card-title">Metadata</h3>
        </div>
        <div style={{ display: 'grid', gridTemplateColumns: '200px 1fr', gap: '1rem' }}>
          <strong>Proposal ID:</strong>
          <span>{proposal.proposalId}</span>
          
          <strong>Report ID:</strong>
          <span>{proposal.reportId}</span>
          
          <strong>Created:</strong>
          <span>{format(new Date(proposal.timestamp), 'MMMM dd, yyyy HH:mm:ss')}</span>
          
          <strong>Algorithm:</strong>
          <span>Hybrid Genetic Algorithm (Vehicle Routing Problem)</span>
          
          <strong>Status:</strong>
          <span className="badge badge-success">Optimized</span>
        </div>
      </div>

      {/* Blockchain Explorer Link */}
      <div className="card" style={{ marginTop: '1rem' }}>
        <div className="card-header">
          <h3 className="card-title">🔗 Blockchain Audit Trail</h3>
        </div>
        <div style={{ padding: '1rem' }}>
          <p style={{ color: '#718096', marginBottom: '1rem' }}>
            View the on-chain transaction record for this proposal on Hyperledger Explorer.
          </p>
          <a
            href={`http://localhost:8080/#/transactions`}
            target="_blank"
            rel="noopener noreferrer"
            className="btn btn-primary"
            style={{ textDecoration: 'none', display: 'inline-block' }}
          >
            🔍 View on Blockchain Explorer
          </a>
        </div>
      </div>
    </div>
  );
};

export default ProposalDetail;
