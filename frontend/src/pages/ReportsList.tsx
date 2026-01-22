import React, { useEffect, useState } from 'react';
import { blockchainAPI, CompiledReport } from '../api/blockchain';
import { format } from 'date-fns';

const ReportsList: React.FC = () => {
  const [reports, setReports] = useState<CompiledReport[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    fetchReports();
  }, []);

  const fetchReports = async () => {
    try {
      setLoading(true);
      const data = await blockchainAPI.getAllReports();
      setReports(data);
      setError(null);
    } catch (err: any) {
      setError(err.response?.data?.message || 'Failed to fetch reports');
    } finally {
      setLoading(false);
    }
  };

  if (loading) {
    return (
      <div className="loading">
        <div className="spinner"></div>
        <p>Loading reports...</p>
      </div>
    );
  }

  return (
    <div>
      <div className="page-header">
        <h2>Compiled Reports</h2>
        <p>Route options and resource availability analysis</p>
      </div>

      {error && (
        <div className="alert alert-error">
          {error}
        </div>
      )}

      <div className="card">
        <div className="card-header">
          <h3 className="card-title">All Reports ({reports.length})</h3>
          <button className="btn btn-secondary" onClick={fetchReports}>
            🔄 Refresh
          </button>
        </div>

        {reports.length === 0 ? (
          <div style={{ textAlign: 'center', padding: '3rem', color: '#718096' }}>
            <p style={{ fontSize: '3rem' }}>📈</p>
            <p style={{ fontSize: '1.2rem', marginTop: '1rem' }}>No reports found</p>
            <p style={{ marginTop: '0.5rem' }}>Reports are generated after requests are collated</p>
          </div>
        ) : (
          <div style={{ display: 'grid', gap: '1rem' }}>
            {reports.map((report) => (
              <div key={report.reportId} className="card" style={{ marginBottom: 0 }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'start', marginBottom: '1rem' }}>
                  <div>
                    <h4 style={{ color: '#2d3748', marginBottom: '0.5rem' }}>{report.reportId}</h4>
                    <p style={{ color: '#718096', fontSize: '0.9rem' }}>
                      Collation: {report.collationId}
                    </p>
                    <p style={{ color: '#718096', fontSize: '0.9rem' }}>
                      {format(new Date(report.timestamp), 'MMM dd, yyyy HH:mm')}
                    </p>
                  </div>
                </div>

                <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '2rem', marginBottom: '1rem', padding: '1rem', backgroundColor: '#f7fafc', borderRadius: '5px' }}>
                  <div>
                    <strong>Resource Availability</strong>
                    <ul style={{ marginTop: '0.5rem', listStyle: 'none' }}>
                      <li>🚚 Vehicles: {report.resourceAvailability.vehicles}</li>
                      <li>👨‍✈️ Drivers: {report.resourceAvailability.drivers}</li>
                      <li>⛽ Fuel: {report.resourceAvailability.fuelCapacity} L</li>
                    </ul>
                  </div>
                  <div>
                    <strong>Route Options</strong>
                    <p style={{ marginTop: '0.5rem', color: '#718096' }}>
                      {report.routeOptions.length} possible routes generated
                    </p>
                  </div>
                </div>

                <div>
                  <strong>Route Options:</strong>
                  <div style={{ marginTop: '0.5rem' }}>
                    {report.routeOptions.map((route, idx) => (
                      <div key={idx} style={{ padding: '0.75rem', backgroundColor: '#f7fafc', borderRadius: '5px', marginBottom: '0.5rem' }}>
                        <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '0.5rem' }}>
                          <strong>Route {idx + 1}</strong>
                          <span className="badge badge-info">${route.cost}</span>
                        </div>
                        <div style={{ fontSize: '0.9rem', color: '#4a5568' }}>
                          {route.path.join(' → ')}
                        </div>
                        <div style={{ display: 'flex', gap: '1rem', marginTop: '0.5rem', fontSize: '0.85rem', color: '#718096' }}>
                          <span>📏 {route.distance} km</span>
                          <span>⏱️ {route.estimatedTime} hours</span>
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
};

export default ReportsList;
