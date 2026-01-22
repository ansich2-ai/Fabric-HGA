import React, { useEffect, useState } from 'react';
import { blockchainAPI, TransportRequest } from '../api/blockchain';
import { format } from 'date-fns';

const RequestsList: React.FC = () => {
  const [requests, setRequests] = useState<TransportRequest[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    fetchRequests();
  }, []);

  const fetchRequests = async () => {
    try {
      setLoading(true);
      const data = await blockchainAPI.getAllRequests();
      setRequests(data);
      setError(null);
    } catch (err: any) {
      setError(err.response?.data?.message || 'Failed to fetch requests');
    } finally {
      setLoading(false);
    }
  };

  const getPriorityBadge = (priority: string) => {
    const badges: { [key: string]: string } = {
      'Urgent': 'badge-danger',
      'High': 'badge-warning',
      'Medium': 'badge-info',
      'Low': 'badge-success',
    };
    return badges[priority] || 'badge-info';
  };

  if (loading) {
    return (
      <div className="loading">
        <div className="spinner"></div>
        <p>Loading requests...</p>
      </div>
    );
  }

  return (
    <div>
      <div className="page-header">
        <h2>Transportation Requests</h2>
        <p>All submitted transportation requests in the blockchain network</p>
      </div>

      {error && (
        <div className="alert alert-error">
          {error}
        </div>
      )}

      <div className="card">
        <div className="card-header">
          <h3 className="card-title">All Requests ({requests.length})</h3>
          <button className="btn btn-primary" onClick={() => window.location.href = '/submit'}>
            ➕ New Request
          </button>
        </div>

        {requests.length === 0 ? (
          <div style={{ textAlign: 'center', padding: '3rem', color: '#718096' }}>
            <p style={{ fontSize: '3rem' }}>📦</p>
            <p style={{ fontSize: '1.2rem', marginTop: '1rem' }}>No requests found</p>
            <p style={{ marginTop: '0.5rem' }}>Submit your first transportation request to get started</p>
            <button 
              className="btn btn-primary" 
              style={{ marginTop: '1rem' }}
              onClick={() => window.location.href = '/submit'}
            >
              Submit Request
            </button>
          </div>
        ) : (
          <div className="table-container">
            <table>
              <thead>
                <tr>
                  <th>Request ID</th>
                  <th>Organization</th>
                  <th>Route</th>
                  <th>Cargo</th>
                  <th>Priority</th>
                  <th>Deadline</th>
                  <th>Submitted</th>
                </tr>
              </thead>
              <tbody>
                {requests.map((request) => (
                  <tr key={request.requestId}>
                    <td><strong>{request.requestId}</strong></td>
                    <td>{request.orgId}</td>
                    <td>
                      <div>{request.origin}</div>
                      <div style={{ color: '#718096', fontSize: '0.9rem' }}>↓</div>
                      <div>{request.destination}</div>
                    </td>
                    <td>{request.cargo}</td>
                    <td>
                      <span className={`badge ${getPriorityBadge(request.priority)}`}>
                        {request.priority}
                      </span>
                    </td>
                    <td>{request.deadline}</td>
                    <td>
                      {request.timestamp 
                        ? format(new Date(request.timestamp), 'MMM dd, yyyy HH:mm')
                        : 'N/A'}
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

export default RequestsList;
