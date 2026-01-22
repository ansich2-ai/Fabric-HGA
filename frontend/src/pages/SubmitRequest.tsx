import React, { useState } from 'react';
import { blockchainAPI } from '../api/blockchain';

const SubmitRequest: React.FC = () => {
  const [formData, setFormData] = useState({
    requestId: '',
    orgId: 'Org1',
    origin: '',
    destination: '',
    cargo: '',
    priority: 'Medium',
    deadline: '',
  });

  const [loading, setLoading] = useState(false);
  const [success, setSuccess] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleInputChange = (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => {
    const { name, value } = e.target;
    setFormData(prev => ({ ...prev, [name]: value }));
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError(null);
    setSuccess(false);

    try {
      await blockchainAPI.submitRequest(formData);
      setSuccess(true);
      // Reset form
      setFormData({
        requestId: '',
        orgId: 'Org1',
        origin: '',
        destination: '',
        cargo: '',
        priority: 'Medium',
        deadline: '',
      });
      setTimeout(() => setSuccess(false), 5000);
    } catch (err: any) {
      setError(err.response?.data?.message || 'Failed to submit request');
    } finally {
      setLoading(false);
    }
  };

  const generateRequestId = () => {
    const timestamp = Date.now();
    const random = Math.floor(Math.random() * 1000);
    setFormData(prev => ({
      ...prev,
      requestId: `REQ_${formData.orgId}_${timestamp}_${random}`
    }));
  };

  return (
    <div>
      <div className="page-header">
        <h2>Submit Transportation Request</h2>
        <p>Create a new transportation request to be processed by the blockchain network</p>
      </div>

      {success && (
        <div className="alert alert-success">
          ✅ Request submitted successfully! It will be collated with other requests for optimization.
        </div>
      )}

      {error && (
        <div className="alert alert-error">
          ❌ {error}
        </div>
      )}

      <div className="card">
        <form onSubmit={handleSubmit} className="form-container">
          <div className="form-group">
            <label htmlFor="requestId">Request ID *</label>
            <div style={{ display: 'flex', gap: '0.5rem' }}>
              <input
                type="text"
                id="requestId"
                name="requestId"
                value={formData.requestId}
                onChange={handleInputChange}
                placeholder="e.g., REQ_ORG1_001"
                required
                style={{ flex: 1 }}
              />
              <button
                type="button"
                className="btn btn-secondary"
                onClick={generateRequestId}
              >
                Generate
              </button>
            </div>
          </div>

          <div className="form-group">
            <label htmlFor="orgId">Organization *</label>
            <select
              id="orgId"
              name="orgId"
              value={formData.orgId}
              onChange={handleInputChange}
              required
            >
              <option value="Org1">Organization 1</option>
              <option value="Org2">Organization 2</option>
              <option value="Org3">Organization 3</option>
              <option value="Org4">Organization 4 (Optimization)</option>
            </select>
          </div>

          <div className="form-group">
            <label htmlFor="origin">Origin Location *</label>
            <input
              type="text"
              id="origin"
              name="origin"
              value={formData.origin}
              onChange={handleInputChange}
              placeholder="e.g., New York, NY"
              required
            />
          </div>

          <div className="form-group">
            <label htmlFor="destination">Destination Location *</label>
            <input
              type="text"
              id="destination"
              name="destination"
              value={formData.destination}
              onChange={handleInputChange}
              placeholder="e.g., Los Angeles, CA"
              required
            />
          </div>

          <div className="form-group">
            <label htmlFor="cargo">Cargo Details *</label>
            <textarea
              id="cargo"
              name="cargo"
              value={formData.cargo}
              onChange={handleInputChange}
              placeholder="Describe the cargo to be transported"
              required
            />
          </div>

          <div className="form-group">
            <label htmlFor="priority">Priority *</label>
            <select
              id="priority"
              name="priority"
              value={formData.priority}
              onChange={handleInputChange}
              required
            >
              <option value="Low">Low</option>
              <option value="Medium">Medium</option>
              <option value="High">High</option>
              <option value="Urgent">Urgent</option>
            </select>
          </div>

          <div className="form-group">
            <label htmlFor="deadline">Deadline *</label>
            <input
              type="datetime-local"
              id="deadline"
              name="deadline"
              value={formData.deadline}
              onChange={handleInputChange}
              required
            />
          </div>

          <div style={{ display: 'flex', gap: '1rem' }}>
            <button
              type="submit"
              className="btn btn-primary"
              disabled={loading}
            >
              {loading ? 'Submitting...' : '📤 Submit Request'}
            </button>
            <button
              type="button"
              className="btn btn-secondary"
              onClick={() => window.location.href = '/requests'}
            >
              View All Requests
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};

export default SubmitRequest;
