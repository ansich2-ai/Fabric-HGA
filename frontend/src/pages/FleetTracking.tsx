import React, { useEffect, useState } from 'react';
import { blockchainAPI, FleetItem } from '../api/blockchain';

const FleetTracking: React.FC = () => {
  const [fleetItems, setFleetItems] = useState<FleetItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [filter, setFilter] = useState<'all' | 'in-transit'>('all');

  useEffect(() => {
    fetchFleetData();
  }, [filter]);

  const fetchFleetData = async () => {
    try {
      setLoading(true);
      const data = filter === 'in-transit'
        ? await blockchainAPI.getInTransitItems()
        : await blockchainAPI.getFleetOperations();
      setFleetItems(data || []);
      setError(null);
    } catch (err: any) {
      setError(err.response?.data?.message || 'Failed to fetch fleet data');
      setFleetItems([]);
    } finally {
      setLoading(false);
    }
  };

  const getPriorityColor = (priority: string) => {
    switch (priority?.toUpperCase()) {
      case 'HIGH': return '#f56565';
      case 'MEDIUM': return '#ed8936';
      case 'LOW': return '#48bb78';
      default: return '#718096';
    }
  };

  if (loading) {
    return (
      <div className="loading">
        <div className="spinner"></div>
        <p>Loading fleet data...</p>
      </div>
    );
  }

  return (
    <div>
      <div className="page-header">
        <h2>Fleet Tracking</h2>
        <p>Real-time fleet operations and shipment tracking</p>
      </div>

      {error && (
        <div className="alert alert-error">{error}</div>
      )}

      <div style={{ marginBottom: '1rem', display: 'flex', gap: '0.5rem' }}>
        <button
          className={`btn ${filter === 'all' ? 'btn-primary' : 'btn-secondary'}`}
          onClick={() => setFilter('all')}
        >
          All Shipments
        </button>
        <button
          className={`btn ${filter === 'in-transit' ? 'btn-primary' : 'btn-secondary'}`}
          onClick={() => setFilter('in-transit')}
        >
          In Transit Only
        </button>
      </div>

      <div className="stats-grid" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(180px, 1fr))', marginBottom: '1.5rem' }}>
        <div className="stat-card">
          <div className="stat-label">Total Shipments</div>
          <div className="stat-value">{fleetItems.length}</div>
        </div>
        <div className="stat-card">
          <div className="stat-label">In Transit</div>
          <div className="stat-value">{fleetItems.filter(i => i.status === 'IN_TRANSIT').length}</div>
        </div>
        <div className="stat-card">
          <div className="stat-label">Total Est. Cost</div>
          <div className="stat-value">
            ${fleetItems.reduce((sum, i) => sum + (i.costEstimate || 0), 0).toLocaleString(undefined, { maximumFractionDigits: 0 })}
          </div>
        </div>
        <div className="stat-card">
          <div className="stat-label">Total CO₂</div>
          <div className="stat-value">
            {fleetItems.reduce((sum, i) => sum + (i.emissionEstimate || 0), 0).toLocaleString(undefined, { maximumFractionDigits: 0 })} kg
          </div>
        </div>
      </div>

      <div className="card">
        <div className="card-header">
          <h3 className="card-title">Fleet Operations</h3>
        </div>
        {fleetItems.length === 0 ? (
          <p style={{ padding: '2rem', textAlign: 'center', color: '#718096' }}>
            No fleet operations found
          </p>
        ) : (
          <div className="table-container">
            <table className="table">
              <thead>
                <tr>
                  <th>ID</th>
                  <th>Item</th>
                  <th>Route</th>
                  <th>Current Location</th>
                  <th>Priority</th>
                  <th>Status</th>
                  <th>Cost Est.</th>
                  <th>CO₂ Est.</th>
                  <th>Updated</th>
                </tr>
              </thead>
              <tbody>
                {fleetItems.map((item) => (
                  <tr key={item.id}>
                    <td><strong>{item.id}</strong></td>
                    <td>{item.itemToSend}</td>
                    <td>{item.source} → {item.destination}</td>
                    <td>
                      <span style={{ fontWeight: 600, color: '#667eea' }}>
                        📍 {item.currentLocation}
                      </span>
                    </td>
                    <td>
                      <span className="badge" style={{ backgroundColor: getPriorityColor(item.priority), color: 'white' }}>
                        {item.priority}
                      </span>
                    </td>
                    <td>
                      <span className="badge badge-success">
                        {item.status}
                      </span>
                    </td>
                    <td>${(item.costEstimate || 0).toFixed(2)}</td>
                    <td>{(item.emissionEstimate || 0).toFixed(1)} kg</td>
                    <td>{item.updatedAt ? new Date(item.updatedAt).toLocaleDateString() : 'N/A'}</td>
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

export default FleetTracking;
