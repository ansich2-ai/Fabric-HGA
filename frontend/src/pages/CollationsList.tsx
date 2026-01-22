import React, { useEffect, useState } from 'react';
import { blockchainAPI, CollatedRequest } from '../api/blockchain';
import { format } from 'date-fns';

const CollationsList: React.FC = () => {
  const [collations, setCollations] = useState<CollatedRequest[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    fetchCollations();
  }, []);

  const fetchCollations = async () => {
    try {
      setLoading(true);
      const data = await blockchainAPI.getAllCollations();
      setCollations(data);
      setError(null);
    } catch (err: any) {
      setError(err.response?.data?.message || 'Failed to fetch collations');
    } finally {
      setLoading(false);
    }
  };

  if (loading) {
    return (
      <div className="loading">
        <div className="spinner"></div>
        <p>Loading collations...</p>
      </div>
    );
  }

  return (
    <div>
      <div className="page-header">
        <h2>Collated Requests</h2>
        <p>Grouped transportation requests ready for route compilation</p>
      </div>

      {error && (
        <div className="alert alert-error">
          {error}
        </div>
      )}

      <div className="card">
        <div className="card-header">
          <h3 className="card-title">All Collations ({collations.length})</h3>
          <button className="btn btn-secondary" onClick={fetchCollations}>
            🔄 Refresh
          </button>
        </div>

        {collations.length === 0 ? (
          <div style={{ textAlign: 'center', padding: '3rem', color: '#718096' }}>
            <p style={{ fontSize: '3rem' }}>📊</p>
            <p style={{ fontSize: '1.2rem', marginTop: '1rem' }}>No collations found</p>
            <p style={{ marginTop: '0.5rem' }}>Requests are automatically collated when submitted</p>
          </div>
        ) : (
          <div style={{ display: 'grid', gap: '1rem' }}>
            {collations.map((collation) => (
              <div key={collation.collationId} className="card" style={{ marginBottom: 0 }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'start', marginBottom: '1rem' }}>
                  <div>
                    <h4 style={{ color: '#2d3748', marginBottom: '0.5rem' }}>{collation.collationId}</h4>
                    <p style={{ color: '#718096', fontSize: '0.9rem' }}>
                      {format(new Date(collation.timestamp), 'MMM dd, yyyy HH:mm')}
                    </p>
                  </div>
                  <span className="badge badge-info">{collation.status}</span>
                </div>

                <div style={{ marginBottom: '1rem' }}>
                  <strong>Organizations:</strong> {collation.orgIds.join(', ')}
                </div>

                <div>
                  <strong>Requests ({collation.requests.length}):</strong>
                  <ul style={{ marginTop: '0.5rem', marginLeft: '1.5rem' }}>
                    {collation.requests.map((req, idx) => (
                      <li key={idx} style={{ marginBottom: '0.5rem' }}>
                        <strong>{req.requestId}:</strong> {req.origin} → {req.destination}
                        <span style={{ marginLeft: '1rem', color: '#718096' }}>({req.cargo})</span>
                      </li>
                    ))}
                  </ul>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
};

export default CollationsList;
