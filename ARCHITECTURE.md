# System Architecture

## Overview

The Hyperledger Fabric Transportation Optimization System is a hybrid architecture combining blockchain's immutability and transparency with off-chain computational efficiency for complex optimization problems.

## Architecture Diagram

```
┌─────────────────────────────────────────────────────────────────────────┐
│                         BLOCKCHAIN LAYER (Hyperledger Fabric)            │
│                                                                           │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────────────────┐   │
│  │  Org1    │  │  Org2    │  │  Org3    │  │  Org4 (Optimizer)    │   │
│  │ (3 Peers)│  │ (3 Peers)│  │ (3 Peers)│  │     (3 Peers)        │   │
│  └────┬─────┘  └────┬─────┘  └────┬─────┘  └──────────┬───────────┘   │
│       │             │              │                    │                │
│       └─────────────┴──────────────┴────────────────────┘                │
│                              │                                            │
│                       ┌──────┴──────┐                                    │
│                       │   Orderer   │                                    │
│                       │   (Solo)    │                                    │
│                       └─────────────┘                                    │
│                                                                           │
│  Transportation Channel                                                   │
│  ┌────────────────────┬───────────────────┬────────────────────────┐   │
│  │ submitrequest      │ collaterequests   │ compilecollated        │   │
│  │ chaincode          │ chaincode         │ chaincode              │   │
│  └────────────────────┴───────────────────┴────────────────────────┘   │
│  ┌────────────────────────────────────────────────────────────────┐    │
│  │ optimizedproposal chaincode                                     │    │
│  └────────────────────────────────────────────────────────────────┘    │
└───────────────────────────────────────────────────────────────────────┘
                                    ▲
                                    │
                    ┌───────────────┴───────────────┐
                    │  INTEGRATION LAYER (Node.js)  │
                    │  - Fabric SDK                 │
                    │  - Workflow Orchestration     │
                    │  - Data Transformation        │
                    └───────────────┬───────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────────┐
│                    OFF-CHAIN OPTIMIZATION ENGINE (Python)                │
│                                                                           │
│  ┌───────────────────────────┐    ┌─────────────────────────────────┐  │
│  │  Resource Checker         │    │  Genetic Algorithm VRP          │  │
│  │  - Vehicle availability   │ -> │  - Population: 50               │  │
│  │  - Location validation    │    │  - Generations: 150             │  │
│  │  - Constraint checking    │    │  - Crossover: 0.85              │  │
│  └───────────────────────────┘    │  - Mutation: 0.15               │  │
│                                    │  - Convoy consolidation         │  │
│                                    └─────────────────────────────────┘  │
└───────────────────────────────────────────────────────────────────────┘
```

## Component Details

### 1. Blockchain Layer

#### Organizations
- **Org1, Org2, Org3**: Transportation service requesters
  - Submit transport requests with requirements
  - Query ledger state
  - Approve/reject optimization proposals
  
- **Org4**: Optimization coordinator
  - Collates pending requests
  - Compiles InputFile for optimization
  - Executes off-chain optimization
  - Submits optimized proposals

#### Peer Nodes
- 3 peers per organization (12 total)
- Each peer maintains a copy of the ledger
- Endorsing peers execute chaincode
- Anchor peers facilitate cross-org communication

#### Orderer
- Solo ordering service (test/dev)
- Sequences transactions into blocks
- Distributes blocks to all peers
- Can be upgraded to Raft/BFT for production

### 2. Smart Contracts (Chaincodes)

#### SubmitRequest Chaincode
```go
Type: State management
Authorization: Org1MSP, Org2MSP
Functions:
  - SubmitTransportRequest(): Create new transport request
  - UpdateRequestStatus(): Change request state
  - GetTransportRequest(): Query single request
  - GetAllTransportRequests(): Query all requests
  
State Schema:
{
  "id": "string",
  "itemToSend": "string",
  "source": "string",
  "destination": "string",
  "priority": "P0|P1|P2",
  "lastDateOfDespatch": "date",
  "status": "PENDING|IN_TRANSIT|DELIVERED",
  "vehiclesRequired": "number",
  "requestedBy": "mspid"
}
```

#### CollateRequests Chaincode
```go
Type: Aggregation
Authorization: Org4MSP
Functions:
  - CollateRequests(): Aggregate multiple requests
  - GetCollatedRequest(): Query collation
  - GetAllCollatedRequests(): Query all collations

State Schema:
{
  "id": "string (original request ID)",
  "itemToSend": "string",
  "source": "string",
  "destination": "string",
  "priority": "string",
  "lastDateOfDespatch": "date",
  "status": "string",
  "vehiclesRequired": "string",
  "submittedBy": "mspid",
  "collatedBy": "mspid",
  "collatedAt": "timestamp"
}
```

#### CompileCollated Chaincode
```go
Type: Report generation
Authorization: Org4MSP
Functions:
  - CompileCollatedRequests(): Generate InputFile
  - GetCompiledReport(): Query report
  - GetAllCompiledReports(): Query all reports

State Schema:
{
  "inputFileId": "string",
  "totalRequests": "number",
  "pendingCount": "number",
  "inTransitCount": "number",
  "requests": [array],
  "bySubmitter": {map},
  "byPriority": {map},
  "byStatus": {map},
  "totalVehicles": "number",
  "compiledBy": "mspid",
  "compiledAt": "timestamp"
}
```

#### OptimizedProposal Chaincode
```go
Type: Proposal management
Authorization: Org4MSP (submit), All orgs (query)
Functions:
  - SubmitOptimizedProposal(): Submit optimization result
  - UpdateProposalStatus(): Approve/reject proposal
  - GetOptimizedProposal(): Query proposal
  - GetAllOptimizedProposals(): Query all proposals

State Schema:
{
  "id": "string",
  "itemToSend": "string",
  "source": "string",
  "destination": "string",
  "priority": "string",
  "lastDateOfDespatch": "date",
  "status": "PROPOSAL|APPROVED|REJECTED",
  "vehiclesRequired": "number",
  "proposedBy": "mspid",
  "optimizationId": "string",
  "convoyId": "string",
  "distanceKm": "float",
  "consolidatedRequests": "number",
  "distanceSavedPercent": "float",
  "movementsSavedPercent": "float"
}
```

### 3. Integration Layer

#### Org4 Optimization Integration (Node.js)
```javascript
Responsibilities:
  - Connect to Fabric network via SDK
  - Query blockchain state
  - Transform data for optimization
  - Execute off-chain algorithms
  - Submit results back to blockchain

Key Components:
  - enrollAdminCryptogen.js: Identity management
  - index.js: Main workflow orchestrator
  - connection-org4.json: Network connection profile

Workflow:
  1. Initialize gateway connection
  2. Fetch pending requests from blockchain
  3. Collate requests (invoke chaincode)
  4. Compile InputFile (invoke chaincode)
  5. Call resource checker
  6. Call genetic algorithm optimizer
  7. Submit optimized proposal (invoke chaincode)
```

### 4. Optimization Engine

#### Resource Checker (Python)
```python
Input: inputfile.json
  - List of movements with source/destination
  - Vehicle requirements per movement

Processing:
  1. Load city-vehicle availability map
  2. For each movement, check source city vehicles
  3. Validate vehicle count >= required
  4. Mark as feasible/unfeasible

Output:
  - movements_feasible.json: Viable movements
  - movements_not_feasible.json: Blocked movements
  
Metrics:
  - Fulfillment rate: feasible / total
```

#### Genetic Algorithm VRP (Python)
```python
Input: movements_feasible.json

Algorithm Parameters:
  - Population size: 50
  - Generations: 150
  - Crossover rate: 0.85
  - Mutation rate: 0.15

Processing:
  1. Initialize population with random routes
  2. Calculate fitness (distance + time)
  3. Selection (tournament)
  4. Crossover (order-based)
  5. Mutation (swap cities)
  6. Convoy consolidation
  7. Repeat for N generations

Output: optimized_routes.json
  - Convoy ID and details
  - Consolidated requests
  - Total distance and time
  - Efficiency metrics
```

## Data Flow

### Request Submission Flow
```
Org1 Client -> SubmitRequest Chaincode -> Ledger
                    |
                    v
            Endorsement (Org1, Org2, Org3, Org4)
                    |
                    v
                 Orderer
                    |
                    v
            Block committed to all peers
```

### Optimization Flow
```
Org4 Integration
    |
    v
Query SubmitRequest Chaincode -> Get all PENDING requests
    |
    v
Invoke CollateRequests Chaincode -> Store collated data
    |
    v
Invoke CompileCollated Chaincode -> Generate InputFile
    |
    v
Extract InputFile from ledger
    |
    v
[OFF-CHAIN] Resource Checker -> Filter feasible movements
    |
    v
[OFF-CHAIN] Genetic Algorithm -> Optimize routes
    |
    v
Invoke OptimizedProposal Chaincode -> Submit proposal
    |
    v
Proposal stored on ledger (immutable)
```

## Security Architecture

### Identity Management
- X.509 certificate-based authentication
- MSP (Membership Service Provider) per organization
- Private keys stored securely (not in wallet for production)

### Authorization
- Chaincode-level access control
- MSP-based function restrictions
- Endorsement policies enforcing multi-org agreement

### Data Privacy
- Private data collections (future enhancement)
- Off-chain computation for sensitive optimization
- TLS for all network communication

### Audit Trail
- Immutable transaction history
- Block-level cryptographic linking
- Complete provenance of all proposals

## Network Topology

### Ports
```
Org1 Peers:
  - peer0: 7051 (operations: 7052)
  - peer1: 8051 (operations: 8052)
  - peer2: 9051 (operations: 9052)

Org2 Peers:
  - peer0: 9051 (operations: 9052)
  - peer1: 10051 (operations: 10052)
  - peer2: 11051 (operations: 11052)

Org3 Peers:
  - peer0: 11051 (operations: 11052)
  - peer1: 12051 (operations: 12052)
  - peer2: 13051 (operations: 13052)

Org4 Peers:
  - peer0: 13051 (operations: 13052)
  - peer1: 14051 (operations: 14052)
  - peer2: 15051 (operations: 15052)

Orderer: 7050
```

### Network Configuration
- Consensus: Solo (dev), Raft (production)
- Batch timeout: 2s
- Max message count: 10
- Block size: 98 MB

## Performance Characteristics

### Blockchain Layer
- Transaction throughput: ~100-500 tps (Solo orderer)
- Block generation: Every 2s or 10 transactions
- Query latency: <100ms (local peer)
- Endorsement latency: 200-500ms (4 peers)

### Optimization Engine
- Resource check: <1s for 100 movements
- Genetic algorithm: 2-5 minutes for 150 generations
- Scales linearly with movement count

## Scalability Considerations

### Horizontal Scaling
- Add more peers per organization
- Deploy peers across geographic regions
- Implement state database read replicas

### Vertical Scaling
- Increase peer resources (CPU, memory)
- Use CouchDB for complex queries
- Optimize chaincode with caching

### Optimization Scaling
- Parallel processing for independent convoys
- Distributed genetic algorithm (island model)
- Incremental optimization for large datasets

## High Availability

### Blockchain Layer
- Multiple peers per organization
- Raft orderer cluster (3-7 nodes)
- Geographic distribution of nodes

### Application Layer
- Load-balanced integration services
- Redundant optimization workers
- Queue-based workflow management

## Future Enhancements

1. **Private Data Collections**: Sensitive request details
2. **State-Based Endorsement**: Dynamic endorsement policies
3. **Event-Driven Architecture**: Real-time notifications
4. **Analytics Dashboard**: Grafana + Prometheus monitoring
5. **Machine Learning**: Predictive demand forecasting
6. **IoT Integration**: Real-time vehicle tracking
7. **Multi-Channel**: Separate channels per route type
