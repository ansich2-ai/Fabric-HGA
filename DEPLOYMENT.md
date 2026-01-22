# Deployment Guide

## Prerequisites Installation

### 1. Install Docker
```bash
# Ubuntu/WSL
curl -fsSL https://get.docker.com -o get-docker.sh
sudo sh get-docker.sh
sudo usermod -aG docker $USER
sudo service docker start
```

### 2. Install Hyperledger Fabric Binaries
```bash
curl -sSL https://bit.ly/2ysbOFE | bash -s -- 2.5.14 1.5.13
export PATH=$PATH:$(pwd)/bin
export FABRIC_CFG_PATH=$(pwd)/config
```

### 3. Install Node.js Dependencies
```bash
cd org4-optimization-integration
npm install fabric-network@2.2.20
```

### 4. Install Python Dependencies
```bash
cd optimization-engine
pip install numpy geopy
```

## Step-by-Step Deployment

### Phase 1: Network Setup (5 minutes)

```bash
cd test-network

# Start network with 4 organizations
./network.sh up

# Create transportation channel
./network.sh createChannel -c transportation

# Verify all peers joined
docker ps --format "table {{.Names}}\t{{.Status}}"
```

Expected output: 12 peers (peer0-2 for Org1-4) and 1 orderer running

### Phase 2: Chaincode Deployment (10 minutes)

Deploy each chaincode in sequence:

```bash
# 1. Submit Request Chaincode
./network.sh deployCC -c transportation \
  -ccn submitrequest \
  -ccp ../submitrequest-chaincode/chaincode-go \
  -ccl go

# 2. Collate Requests Chaincode
./network.sh deployCC -c transportation \
  -ccn collaterequests \
  -ccp ../collate-requests-chaincode/chaincode-go \
  -ccl go

# 3. Compile Collated Chaincode
./network.sh deployCC -c transportation \
  -ccn compilecollated \
  -ccp ../compile-collated-chaincode/chaincode-go \
  -ccl go

# 4. Optimized Proposal Chaincode
./network.sh deployCC -c transportation \
  -ccn optimizedproposal \
  -ccp ../optimized-proposal-chaincode/chaincode-go \
  -ccl go
```

Verify deployment:
```bash
docker ps --format "table {{.Names}}\t{{.Image}}" | grep chaincode
```

### Phase 3: Identity Setup (2 minutes)

```bash
cd ../org4-optimization-integration

# Enroll Org4 Admin using cryptogen certificates
node enrollAdminCryptogen.js
```

Expected output: "✅ Admin enrolled successfully"

### Phase 4: Testing (5 minutes)

#### Submit Test Requests

```bash
cd ../test-network
export PATH=$PATH:$(realpath ../bin)
export FABRIC_CFG_PATH=$(realpath ../config)
export $(./setOrgEnv.sh Org1 | xargs)

# Submit 4 test requests
peer chaincode invoke -C transportation -n submitrequest \
  --peerAddresses peer0.org1.example.com:7051 --tlsRootCertFiles $PEER0_ORG1_CA \
  --peerAddresses peer0.org2.example.com:9051 --tlsRootCertFiles $PEER0_ORG2_CA \
  --peerAddresses peer0.org3.example.com:11051 --tlsRootCertFiles $PEER0_ORG3_CA \
  --peerAddresses peer0.org4.example.com:13051 --tlsRootCertFiles $PEER0_ORG4_CA \
  -c '{"function":"SubmitTransportRequest","Args":["REQ_001","Medical_Supplies","Delhi","Mumbai","P0","2026-01-25","2"]}'

peer chaincode invoke -C transportation -n submitrequest \
  --peerAddresses peer0.org1.example.com:7051 --tlsRootCertFiles $PEER0_ORG1_CA \
  --peerAddresses peer0.org2.example.com:9051 --tlsRootCertFiles $PEER0_ORG2_CA \
  --peerAddresses peer0.org3.example.com:11051 --tlsRootCertFiles $PEER0_ORG3_CA \
  --peerAddresses peer0.org4.example.com:13051 --tlsRootCertFiles $PEER0_ORG4_CA \
  -c '{"function":"SubmitTransportRequest","Args":["REQ_002","Food_Supplies","Bangalore","Hyderabad","P1","2026-01-26","3"]}'

peer chaincode invoke -C transportation -n submitrequest \
  --peerAddresses peer0.org1.example.com:7051 --tlsRootCertFiles $PEER0_ORG1_CA \
  --peerAddresses peer0.org2.example.com:9051 --tlsRootCertFiles $PEER0_ORG2_CA \
  --peerAddresses peer0.org3.example.com:11051 --tlsRootCertFiles $PEER0_ORG3_CA \
  --peerAddresses peer0.org4.example.com:13051 --tlsRootCertFiles $PEER0_ORG4_CA \
  -c '{"function":"SubmitTransportRequest","Args":["REQ_003","Construction_Materials","Chennai","Kolkata","P2","2026-01-28","5"]}'

peer chaincode invoke -C transportation -n submitrequest \
  --peerAddresses peer0.org1.example.com:7051 --tlsRootCertFiles $PEER0_ORG1_CA \
  --peerAddresses peer0.org2.example.com:9051 --tlsRootCertFiles $PEER0_ORG2_CA \
  --peerAddresses peer0.org3.example.com:11051 --tlsRootCertFiles $PEER0_ORG3_CA \
  --peerAddresses peer0.org4.example.com:13051 --tlsRootCertFiles $PEER0_ORG4_CA \
  -c '{"function":"SubmitTransportRequest","Args":["REQ_004","Electronics","Pune","Ahmedabad","P0","2026-01-25","4"]}'
```

#### Verify Requests

```bash
peer chaincode query -C transportation -n submitrequest \
  -c '{"function":"GetAllTransportRequests","Args":[]}'
```

Expected: 4 requests with PENDING status

### Phase 5: Run Optimization (3 minutes)

```bash
cd ../org4-optimization-integration
node index.js
```

This will:
1. Fetch all pending requests
2. Collate requests
3. Compile into InputFile
4. Run resource checker
5. Execute genetic algorithm
6. Push optimized proposal to blockchain

### Phase 6: Verify Results

```bash
cd ../test-network
export $(./setOrgEnv.sh Org1 | xargs)

peer chaincode query -C transportation -n optimizedproposal \
  -c '{"function":"GetAllOptimizedProposals","Args":[]}'
```

## Troubleshooting

### Network Not Starting
```bash
# Clean and restart
./network.sh down
docker system prune -f
./network.sh up
```

### Chaincode Deployment Fails
```bash
# Check logs
docker logs peer0.org1.example.com

# Redeploy specific chaincode
./network.sh deployCC -c transportation -ccn <chaincode-name> -ccp <path> -ccl go
```

### Endorsement Policy Failures
Ensure all 4 peers are included in invoke commands:
```bash
--peerAddresses peer0.org1.example.com:7051 --tlsRootCertFiles $PEER0_ORG1_CA \
--peerAddresses peer0.org2.example.com:9051 --tlsRootCertFiles $PEER0_ORG2_CA \
--peerAddresses peer0.org3.example.com:11051 --tlsRootCertFiles $PEER0_ORG3_CA \
--peerAddresses peer0.org4.example.com:13051 --tlsRootCertFiles $PEER0_ORG4_CA
```

### Optimization Fails
```bash
# Check Python dependencies
pip install numpy geopy

# Run resource checker manually
cd optimization-engine/resource-available
python resource_checker.py ../inputfile.json
```

## Production Considerations

1. **Certificate Authority**: Replace cryptogen with Fabric CA for production
2. **Ordering Service**: Use Raft or BFT instead of Solo orderer
3. **Database**: Configure CouchDB for rich queries
4. **Monitoring**: Implement Prometheus + Grafana
5. **High Availability**: Deploy multiple peers per organization
6. **Security**: Enable mutual TLS, configure firewall rules
7. **Backup**: Regular ledger and state database backups

## Performance Tuning

### Chaincode Optimization
- Use composite keys for efficient queries
- Implement pagination for large result sets
- Cache frequently accessed data

### Network Tuning
```yaml
# orderer.yaml
BatchTimeout: 1s
BatchSize:
  MaxMessageCount: 50
  AbsoluteMaxBytes: 10 MB
```

### Resource Allocation
```yaml
# docker-compose.yaml
services:
  peer0.org1.example.com:
    mem_limit: 2g
    cpus: 2
```

## Monitoring Commands

```bash
# Check peer health
curl -k https://localhost:7051/healthz

# View ledger height
peer channel getinfo -c transportation

# Check chaincode logs
docker logs peer0.org1.example.com 2>&1 | grep submitrequest

# Monitor resource usage
docker stats
```

## Cleanup

```bash
# Stop network
cd test-network
./network.sh down

# Remove all artifacts
docker system prune -af
docker volume prune -f
```

## Next Steps

1. Implement approval workflow for proposals
2. Add route execution tracking
3. Integrate with real logistics systems
4. Implement analytics dashboard
5. Add automated testing suite
