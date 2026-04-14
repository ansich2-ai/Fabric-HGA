import React, { useEffect, useState } from 'react';
import { blockchainAPI, DieselPriceInfo, CostEmissionResult } from '../api/blockchain';

const CostEmissions: React.FC = () => {
  const [dieselPrice, setDieselPrice] = useState<DieselPriceInfo | null>(null);
  const [distanceInput, setDistanceInput] = useState<string>('500');
  const [costResult, setCostResult] = useState<CostEmissionResult | null>(null);
  const [loading, setLoading] = useState(false);
  const [priceLoading, setPriceLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    fetchDieselPrice();
  }, []);

  const fetchDieselPrice = async () => {
    try {
      setPriceLoading(true);
      const data = await blockchainAPI.getDieselPrice();
      setDieselPrice(data);
    } catch (err: any) {
      setError('Failed to fetch diesel price');
    } finally {
      setPriceLoading(false);
    }
  };

  const handleCalculate = async () => {
    const km = parseFloat(distanceInput);
    if (isNaN(km) || km <= 0) {
      setError('Please enter a valid distance');
      return;
    }
    try {
      setLoading(true);
      setError(null);
      const data = await blockchainAPI.getCostEmission(km);
      setCostResult(data);
    } catch (err: any) {
      setError(err.response?.data?.message || 'Failed to compute cost/emissions');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div>
      <div className="page-header">
        <h2>Cost & Emissions Calculator</h2>
        <p>Live diesel price oracle with transport cost and CO₂ emission estimates</p>
      </div>

      {error && <div className="alert alert-error">{error}</div>}

      {/* Live Diesel Price Card */}
      <div className="card" style={{ marginBottom: '1.5rem' }}>
        <div className="card-header">
          <h3 className="card-title">⛽ Live Diesel Price</h3>
        </div>
        {priceLoading ? (
          <div style={{ padding: '2rem', textAlign: 'center' }}>
            <div className="spinner"></div>
            <p>Fetching live diesel price...</p>
          </div>
        ) : dieselPrice ? (
          <div className="stats-grid" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(180px, 1fr))' }}>
            <div className="stat-card">
              <div className="stat-label">Price per Litre</div>
              <div className="stat-value" style={{ color: '#e53e3e' }}>
                ${dieselPrice.pricePerLitre.toFixed(4)}
              </div>
            </div>
            <div className="stat-card">
              <div className="stat-label">Price per Gallon</div>
              <div className="stat-value" style={{ color: '#e53e3e' }}>
                ${dieselPrice.pricePerGallon.toFixed(3)}
              </div>
            </div>
            <div className="stat-card">
              <div className="stat-label">Data Source</div>
              <div className="stat-value" style={{ fontSize: '1rem' }}>
                {dieselPrice.source}
              </div>
            </div>
            <div className="stat-card">
              <div className="stat-label">Period</div>
              <div className="stat-value" style={{ fontSize: '1rem' }}>
                {dieselPrice.period}
              </div>
            </div>
          </div>
        ) : (
          <p style={{ padding: '1rem', color: '#718096' }}>Diesel price unavailable</p>
        )}
      </div>

      {/* Calculator */}
      <div className="card" style={{ marginBottom: '1.5rem' }}>
        <div className="card-header">
          <h3 className="card-title">🧮 Transport Cost Calculator</h3>
        </div>
        <div style={{ padding: '1rem', display: 'flex', gap: '1rem', alignItems: 'flex-end' }}>
          <div style={{ flex: 1 }}>
            <label style={{ display: 'block', marginBottom: '0.5rem', fontWeight: 600 }}>
              Distance (km)
            </label>
            <input
              type="number"
              value={distanceInput}
              onChange={(e) => setDistanceInput(e.target.value)}
              className="form-input"
              style={{ width: '100%', padding: '0.75rem', border: '1px solid #e2e8f0', borderRadius: '8px', fontSize: '1rem' }}
              min="1"
              placeholder="Enter distance in km"
            />
          </div>
          <button
            className="btn btn-primary"
            onClick={handleCalculate}
            disabled={loading}
            style={{ height: '48px' }}
          >
            {loading ? 'Calculating...' : 'Calculate'}
          </button>
        </div>
      </div>

      {/* Results */}
      {costResult && (
        <div className="card">
          <div className="card-header">
            <h3 className="card-title">📊 Estimate Results</h3>
          </div>
          <div className="stats-grid" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))' }}>
            <div className="stat-card">
              <div className="stat-label">Distance</div>
              <div className="stat-value">{costResult.distanceKm} km</div>
            </div>
            <div className="stat-card">
              <div className="stat-label">Diesel Required</div>
              <div className="stat-value">{costResult.dieselLitres} L</div>
            </div>
            <div className="stat-card">
              <div className="stat-label">Transport Cost</div>
              <div className="stat-value" style={{ color: '#e53e3e' }}>
                ${costResult.costUSD.toLocaleString()}
              </div>
            </div>
            <div className="stat-card">
              <div className="stat-label">CO₂ Emissions</div>
              <div className="stat-value" style={{ color: '#dd6b20' }}>
                {costResult.emissionKgCO2.toLocaleString()} kg
              </div>
            </div>
          </div>

          <div style={{ padding: '1rem', marginTop: '1rem', backgroundColor: '#f7fafc', borderRadius: '8px' }}>
            <h4 style={{ marginBottom: '0.5rem' }}>Calculation Parameters</h4>
            <div style={{ display: 'grid', gridTemplateColumns: '250px 1fr', gap: '0.5rem', fontSize: '0.9rem', color: '#4a5568' }}>
              <span>Fuel consumption rate:</span>
              <span>{costResult.fuelConsumptionLPerKm} L/km (heavy truck)</span>
              <span>CO₂ emission factor:</span>
              <span>{costResult.co2FactorKgPerLitre} kg CO₂/litre (IPCC)</span>
              <span>Diesel price source:</span>
              <span>{costResult.dieselSource} ({costResult.dieselPeriod})</span>
              <span>Diesel price used:</span>
              <span>${costResult.dieselPricePerLitre.toFixed(4)}/L (${costResult.dieselPricePerGallon}/gal)</span>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

export default CostEmissions;
