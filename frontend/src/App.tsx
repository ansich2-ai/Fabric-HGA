import React from 'react';
import { BrowserRouter as Router, Routes, Route, Link } from 'react-router-dom';
import './App.css';
import Dashboard from './pages/Dashboard';
import SubmitRequest from './pages/SubmitRequest';
import RequestsList from './pages/RequestsList';
import CollationsList from './pages/CollationsList';
import ReportsList from './pages/ReportsList';
import ProposalsList from './pages/ProposalsList';
import ProposalDetail from './pages/ProposalDetail';
import FleetTracking from './pages/FleetTracking';
import CostEmissions from './pages/CostEmissions';

function App() {
  return (
    <Router>
      <div className="App">
        <nav className="navbar">
          <div className="nav-brand">
            <h1>🚛 Transportation Optimization</h1>
            <p>Hyperledger Fabric Blockchain System</p>
          </div>
          <ul className="nav-links">
            <li><Link to="/">Dashboard</Link></li>
            <li><Link to="/submit">Submit Request</Link></li>
            <li><Link to="/requests">Requests</Link></li>
            <li><Link to="/collations">Collations</Link></li>
            <li><Link to="/reports">Reports</Link></li>
            <li><Link to="/proposals">Proposals</Link></li>
            <li><Link to="/fleet">Fleet</Link></li>
            <li><Link to="/cost-emissions">Cost/CO₂</Link></li>
          </ul>
        </nav>

        <main className="main-content">
          <Routes>
            <Route path="/" element={<Dashboard />} />
            <Route path="/submit" element={<SubmitRequest />} />
            <Route path="/requests" element={<RequestsList />} />
            <Route path="/collations" element={<CollationsList />} />
            <Route path="/reports" element={<ReportsList />} />
            <Route path="/proposals" element={<ProposalsList />} />
            <Route path="/proposals/:proposalId" element={<ProposalDetail />} />
            <Route path="/fleet" element={<FleetTracking />} />
            <Route path="/cost-emissions" element={<CostEmissions />} />
          </Routes>
        </main>

        <footer className="footer">
          <p>© 2026 Transportation Optimization System | Powered by Hyperledger Fabric</p>
        </footer>
      </div>
    </Router>
  );
}

export default App;
