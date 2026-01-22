import axios from 'axios';

const API_BASE_URL = process.env.REACT_APP_API_URL || 'http://localhost:3001';

export interface TransportRequest {
  requestId: string;
  orgId: string;
  origin: string;
  destination: string;
  cargo: string;
  priority: string;
  deadline: string;
  timestamp?: string;
}

export interface CollatedRequest {
  collationId: string;
  orgIds: string[];
  requests: TransportRequest[];
  status: string;
  timestamp: string;
}

export interface CompiledReport {
  reportId: string;
  collationId: string;
  routeOptions: RouteOption[];
  resourceAvailability: ResourceAvailability;
  timestamp: string;
}

export interface RouteOption {
  routeId: string;
  path: string[];
  distance: number;
  estimatedTime: number;
  cost: number;
}

export interface ResourceAvailability {
  vehicles: number;
  drivers: number;
  fuelCapacity: number;
}

export interface OptimizedProposal {
  proposalId: string;
  reportId: string;
  optimizedRoute: OptimizedRoute;
  score: number;
  timestamp: string;
}

export interface OptimizedRoute {
  vehicles: Vehicle[];
  totalDistance: number;
  totalCost: number;
  estimatedCompletionTime: string;
}

export interface Vehicle {
  vehicleId: string;
  route: string[];
  cargo: string[];
  distance: number;
  cost: number;
}

export const blockchainAPI = {
  // Submit Request
  submitRequest: async (request: Omit<TransportRequest, 'timestamp'>) => {
    const response = await axios.post(`${API_BASE_URL}/api/submit-request`, request);
    return response.data;
  },

  // Get all requests
  getAllRequests: async (): Promise<TransportRequest[]> => {
    const response = await axios.get(`${API_BASE_URL}/api/requests`);
    return response.data;
  },

  // Get request by ID
  getRequest: async (requestId: string): Promise<TransportRequest> => {
    const response = await axios.get(`${API_BASE_URL}/api/requests/${requestId}`);
    return response.data;
  },

  // Get collations
  getAllCollations: async (): Promise<CollatedRequest[]> => {
    const response = await axios.get(`${API_BASE_URL}/api/collations`);
    return response.data;
  },

  // Get compiled reports
  getAllReports: async (): Promise<CompiledReport[]> => {
    const response = await axios.get(`${API_BASE_URL}/api/reports`);
    return response.data;
  },

  // Get optimized proposals
  getAllProposals: async (): Promise<OptimizedProposal[]> => {
    const response = await axios.get(`${API_BASE_URL}/api/proposals`);
    return response.data;
  },

  // Get proposal by ID
  getProposal: async (proposalId: string): Promise<OptimizedProposal> => {
    const response = await axios.get(`${API_BASE_URL}/api/proposals/${proposalId}`);
    return response.data;
  },

  // Get dashboard statistics
  getDashboardStats: async () => {
    const response = await axios.get(`${API_BASE_URL}/api/dashboard/stats`);
    return response.data;
  },
};
