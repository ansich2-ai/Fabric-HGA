import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { blockchainAPI, OptimizedProposal } from '../api/blockchain';
import { format } from 'date-fns';

const ProposalsList: React.FC = () => {
  const [proposals, setProposals] = useState<OptimizedProposal[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    fetchProposals();
  }, []);

  const fetchProposals = async () => {
    try {
      setLoading(true);
      const data = await blockchainAPI.getAllProposals();
      setProposals(data);
      setError(null);
    } catch (err: any) {
      setError(err.response?.data?.message || 'Failed to fetch proposals');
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
        <p>Loading proposals...</p>
      </div>
    );
  }

  return (
    <div>
      <div className="page-header">
        <h2>Optimized Proposals</h2>
        <p>AI-optimized transportation routes using genetic algorithms</p>
      </div>

      {error && (
        <div className="alert alert-error">
          {error}
        </div>
      )}

      <div className="card">
        <div className="card-header">
          <h3 className="card-title">All Proposals ({proposals.length})</h3>
          <button className="btn btn-secondary" onClick={fetchProposals}>
            🔄 Refresh
          </button>
        </div>

        {proposals.length === 0 ? (
          <div style={{ textAlign: 'center', padding: '3rem', color: '#718096' }}>
            <p style={{ fontSize: '3rem' }}>🎯</p>
            <p style={{ fontSize: '1.2rem', marginTop: '1rem' }}>No proposals found</p>
            <p style={{ marginTop: '0.5rem' }}>Proposals are generated after reports are compiled</p>
          </div>
        ) : (
          <div className="table-container">
            <table>
              <thead>
                <tr>
                  <th>Proposal ID</th>
                  <th>Report ID</th>
                  <th>Optimization Score</th>
                  <th>Total Distance</th>
                  <th>Total Cost</th>
                  <th>Vehicles</th>
                  <th>Completion Time</th>
                  <th>Created</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {proposals.map((proposal) => (
                  <tr key={proposal.proposalId}>
                    <td><strong>{proposal.proposalId}</strong></td>
                    <td>{proposal.reportId}</td>
                    <td>
                      <div style={{ 
                        fontWeight: '700', 
                        fontSize: '1.2rem',
                        color: getScoreColor(proposal.score) 
                      }}>
                        {proposal.score}%
                      </div>
                    </td>
                    <td>{proposal.optimizedRoute.totalDistance} km</td>
                    <td>${proposal.optimizedRoute.totalCost.toLocaleString()}</td>
                    <td>{proposal.optimizedRoute.vehicles.length}</td>
                    <td>{proposal.optimizedRoute.estimatedCompletionTime}</td>
                    <td>
                      {format(new Date(proposal.timestamp), 'MMM dd, yyyy HH:mm')}
                    </td>
                    <td>
                      <Link 
                        to={`/proposals/${proposal.proposalId}`}
                        className="btn btn-primary"
                        style={{ padding: '0.5rem 1rem', fontSize: '0.9rem' }}
                      >
                        View Details
                      </Link>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
};

export default ProposalsList;
