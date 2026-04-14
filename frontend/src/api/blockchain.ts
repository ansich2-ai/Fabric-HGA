import axios from 'axios';

const API_BASE_URL = process.env.REACT_APP_API_URL || 'http://localhost:3001';

// ======================== JWT Token helpers ========================

const TOKEN_KEY = 'jwt_token';
const USER_KEY  = 'jwt_user';

export interface AuthUser {
  username: string;
  role: string;
  org: string;
}

export function getStoredToken(): string | null {
  return localStorage.getItem(TOKEN_KEY);
}

export function getStoredUser(): AuthUser | null {
  const raw = localStorage.getItem(USER_KEY);
  return raw ? JSON.parse(raw) : null;
}

export function clearAuth(): void {
  localStorage.removeItem(TOKEN_KEY);
  localStorage.removeItem(USER_KEY);
}

function storeAuth(token: string, user: AuthUser): void {
  localStorage.setItem(TOKEN_KEY, token);
  localStorage.setItem(USER_KEY, JSON.stringify(user));
}

// Axios instance with automatic Bearer token injection
const api = axios.create({ baseURL: API_BASE_URL });

api.interceptors.request.use((config) => {
  const token = getStoredToken();
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

api.interceptors.response.use(
  (res) => res,
  (err) => {
    if (err.response?.status === 401 || err.response?.status === 403) {
      clearAuth();
      // Optionally trigger a redirect to login
      window.dispatchEvent(new Event('auth:logout'));
    }
    return Promise.reject(err);
  },
);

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

export interface FleetItem {
  id: string;
  itemToSend: string;
  source: string;
  destination: string;
  priority: string;
  lastDateOfDespatch: string;
  status: string;
  vehiclesRequired: string;
  operatedBy: string;
  currentLocation: string;
  updatedAt: string;
  proposalId?: string;
  routePlanHash?: string;
  costEstimate: number;
  emissionEstimate: number;
  dieselPriceUsed: number;
}

export interface CompletedRoute {
  id: string;
  itemToSend: string;
  source: string;
  destination: string;
  priority: string;
  lastDateOfDespatch: string;
  status: string;
  vehiclesRequired: string;
  completedBy: string;
  completionDate: string;
  proposalId?: string;
  routePlanHash?: string;
  actualCost: number;
  actualEmission: number;
  actualDistanceKm: number;
}

export interface DieselPriceInfo {
  pricePerLitre: number;
  pricePerGallon: number;
  source: string;
  period: string;
  fetchedAt: string;
  cached: boolean;
}

export interface CostEmissionResult {
  distanceKm: number;
  dieselLitres: number;
  costUSD: number;
  emissionKgCO2: number;
  dieselPricePerLitre: number;
  dieselPricePerGallon: number;
  dieselSource: string;
  dieselPeriod: string;
  fuelConsumptionLPerKm: number;
  co2FactorKgPerLitre: number;
}

export interface ExplorerConfig {
  explorerUrl: string;
  transactionUrlPattern: string;
  blockUrlPattern: string;
  channelUrlPattern: string;
}

export const blockchainAPI = {
  // ===== Auth =====
  login: async (username: string, password: string): Promise<{ token: string; user: AuthUser }> => {
    const response = await api.post('/api/v1/auth/login', { username, password });
    const { token, user } = response.data;
    storeAuth(token, user);
    return { token, user };
  },

  logout: () => {
    clearAuth();
  },

  isAuthenticated: (): boolean => !!getStoredToken(),

  // ===== Submit Request =====
  submitRequest: async (request: Omit<TransportRequest, 'timestamp'>) => {
    const response = await api.post('/api/v1/submit-request', request);
    return response.data;
  },

  // Get all requests
  getAllRequests: async (): Promise<TransportRequest[]> => {
    const response = await api.get('/api/v1/requests');
    return response.data;
  },

  // Get request by ID
  getRequest: async (requestId: string): Promise<TransportRequest> => {
    const response = await api.get(`/api/v1/requests/${requestId}`);
    return response.data;
  },

  // Get collations
  getAllCollations: async (): Promise<CollatedRequest[]> => {
    const response = await api.get('/api/v1/collations');
    return response.data;
  },

  // Get compiled reports
  getAllReports: async (): Promise<CompiledReport[]> => {
    const response = await api.get('/api/v1/reports');
    return response.data;
  },

  // Get optimized proposals
  getAllProposals: async (): Promise<OptimizedProposal[]> => {
    const response = await api.get('/api/v1/proposals');
    return response.data;
  },

  // Get proposal by ID
  getProposal: async (proposalId: string): Promise<OptimizedProposal> => {
    const response = await api.get(`/api/v1/proposals/${proposalId}`);
    return response.data;
  },

  // Get dashboard statistics
  getDashboardStats: async () => {
    const response = await api.get('/api/v1/dashboard/stats');
    return response.data;
  },

  // Fleet tracking
  getFleetOperations: async (): Promise<FleetItem[]> => {
    const response = await api.get('/api/v1/fleet');
    return response.data;
  },

  getInTransitItems: async (): Promise<FleetItem[]> => {
    const response = await api.get('/api/v1/fleet/in-transit');
    return response.data;
  },

  // Completed routes
  getCompletedRoutes: async (): Promise<CompletedRoute[]> => {
    const response = await api.get('/api/v1/routes/completed');
    return response.data;
  },

  // Diesel price oracle
  getDieselPrice: async (): Promise<DieselPriceInfo> => {
    const response = await api.get('/api/v1/diesel-price');
    return response.data;
  },

  // Cost & emission estimate
  getCostEmission: async (distanceKm: number): Promise<CostEmissionResult> => {
    const response = await api.get(`/api/v1/cost-emission/${distanceKm}`);
    return response.data;
  },

  // Approve proposal
  approveProposal: async (proposalId: string) => {
    const response = await api.post(`/api/v1/proposals/${proposalId}/approve`);
    return response.data;
  },

  // Dispatch fleet
  dispatchFleet: async (proposalId: string) => {
    const response = await api.post(`/api/v1/proposals/${proposalId}/dispatch`);
    return response.data;
  },

  // Verify route plan hash
  verifyHash: async (proposalId: string, routePlanJSON: string) => {
    const response = await api.post(`/api/v1/proposals/${proposalId}/verify-hash`, { routePlanJSON });
    return response.data;
  },

  // Explorer deep links (#17)
  getExplorerConfig: async (): Promise<ExplorerConfig> => {
    const response = await api.get('/api/v1/explorer/config');
    return response.data;
  },

  // Optimizer service (#7)
  runOptimization: async (params: {
    instance?: string;
    instanceData?: string;
    mode?: 'hga' | 'alns';
    timeLimit?: number;
    capacity?: number;
    targetVehicles?: number;
  }) => {
    const response = await api.post('/api/v1/optimize', params);
    return response.data;
  },

  getOptimizerHealth: async () => {
    const response = await api.get('/api/v1/optimizer/health');
    return response.data;
  },

  getOptimizerInstances: async () => {
    const response = await api.get('/api/v1/optimizer/instances');
    return response.data;
  },
};
