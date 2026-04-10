#!/bin/bash
#===============================================================================
# Hyperledger Fabric Latency/Throughput Benchmark Script
# Test 1: Saturation Point Analysis
#
# This script measures transaction latency at different send rates to find
# the system's saturation point.
#===============================================================================

set -e

# Configuration
export PATH=$PATH:/home/sachin/fabric-samples/bin
export FABRIC_CFG_PATH=/home/sachin/fabric-samples/config
NETWORK_DIR="/home/sachin/fabric-samples/test-network"
RESULTS_DIR="/home/sachin/hyperledger-transportation-optimization/caliper-benchmarks/results"
CHANNEL_NAME="transportation"
CHAINCODE_NAME="submitrequest"

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

mkdir -p $RESULTS_DIR

# Set environment for Org1
setOrg1Env() {
    export CORE_PEER_TLS_ENABLED=true
    export CORE_PEER_LOCALMSPID="Org1MSP"
    export CORE_PEER_TLS_ROOTCERT_FILE=${NETWORK_DIR}/organizations/peerOrganizations/org1.example.com/peers/peer0.org1.example.com/tls/ca.crt
    export CORE_PEER_MSPCONFIGPATH=${NETWORK_DIR}/organizations/peerOrganizations/org1.example.com/users/User1@org1.example.com/msp
    export CORE_PEER_ADDRESS=localhost:7051
}

# Get peer addresses for endorsement
getPeerAddresses() {
    echo "--peerAddresses localhost:7051 --tlsRootCertFiles ${NETWORK_DIR}/organizations/peerOrganizations/org1.example.com/peers/peer0.org1.example.com/tls/ca.crt \
    --peerAddresses localhost:9051 --tlsRootCertFiles ${NETWORK_DIR}/organizations/peerOrganizations/org2.example.com/peers/peer0.org2.example.com/tls/ca.crt \
    --peerAddresses localhost:11051 --tlsRootCertFiles ${NETWORK_DIR}/organizations/peerOrganizations/org3.example.com/peers/peer0.org3.example.com/tls/ca.crt \
    --peerAddresses localhost:13051 --tlsRootCertFiles ${NETWORK_DIR}/organizations/peerOrganizations/org4.example.com/peers/peer0.org4.example.com/tls/ca.crt"
}

# Generate random request data
generateRequestData() {
    local id=$1
    local cities=("Delhi" "Mumbai" "Kolkata" "Chennai" "Bangalore" "Hyderabad" "Ahmedabad" "Pune" "Jaipur" "Lucknow")
    local items=("Military_Equipment" "Medical_Supplies" "Food_Rations" "Ammunition" "Fuel" "Construction_Materials")
    local priorities=("P0" "P1" "P2")
    
    local src_idx=$((RANDOM % ${#cities[@]}))
    local dst_idx=$(((src_idx + 1 + RANDOM % (${#cities[@]} - 1)) % ${#cities[@]}))
    local item_idx=$((RANDOM % ${#items[@]}))
    local pri_idx=$((RANDOM % ${#priorities[@]}))
    local vehicles=$((RANDOM % 5 + 1))
    local date="2026-03-$((RANDOM % 28 + 1))"
    
    echo "REQ_BENCH_${id},${items[$item_idx]},${cities[$src_idx]},${cities[$dst_idx]},${priorities[$pri_idx]},${date},${vehicles}"
}

# Submit a single transaction and measure latency
submitTransaction() {
    local request_data=$1
    IFS=',' read -ra PARAMS <<< "$request_data"
    
    local start_time=$(date +%s%N)
    
    peer chaincode invoke -o localhost:7050 \
        --ordererTLSHostnameOverride orderer.example.com \
        --tls --cafile ${NETWORK_DIR}/organizations/ordererOrganizations/example.com/orderers/orderer.example.com/msp/tlscacerts/tlsca.example.com-cert.pem \
        -C ${CHANNEL_NAME} -n ${CHAINCODE_NAME} \
        $(getPeerAddresses) \
        -c "{\"function\":\"SubmitTransportRequest\",\"Args\":[\"${PARAMS[0]}\",\"${PARAMS[1]}\",\"${PARAMS[2]}\",\"${PARAMS[3]}\",\"${PARAMS[4]}\",\"${PARAMS[5]}\",\"${PARAMS[6]}\"]}" \
        --waitForEvent 2>/dev/null
    
    local end_time=$(date +%s%N)
    local latency=$(( (end_time - start_time) / 1000000 )) # Convert to milliseconds
    
    echo $latency
}

# Run benchmark at specific TPS rate
runBenchmark() {
    local target_tps=$1
    local duration=$2  # seconds
    local total_tx=$((target_tps * duration))
    local interval_ms=$((1000 / target_tps))
    
    echo -e "${BLUE}Running benchmark: ${target_tps} TPS for ${duration}s (${total_tx} transactions)${NC}"
    
    local latencies=()
    local successful=0
    local failed=0
    local test_start=$(date +%s)
    
    for ((i=1; i<=total_tx; i++)); do
        local tx_start=$(date +%s%N)
        local request_data=$(generateRequestData "${target_tps}_${i}_$(date +%s%N)")
        
        local latency=$(submitTransaction "$request_data" 2>/dev/null)
        
        if [ -n "$latency" ] && [ "$latency" -gt 0 ] 2>/dev/null; then
            latencies+=($latency)
            ((successful++))
        else
            ((failed++))
        fi
        
        # Rate control
        local tx_end=$(date +%s%N)
        local tx_time=$(( (tx_end - tx_start) / 1000000 ))
        local sleep_time=$((interval_ms - tx_time))
        if [ $sleep_time -gt 0 ]; then
            sleep $(echo "scale=3; $sleep_time/1000" | bc)
        fi
        
        # Progress indicator
        if [ $((i % 10)) -eq 0 ]; then
            echo -ne "\r  Progress: $i/$total_tx transactions"
        fi
    done
    
    local test_end=$(date +%s)
    local actual_duration=$((test_end - test_start))
    
    echo ""
    
    # Calculate statistics
    if [ ${#latencies[@]} -gt 0 ]; then
        # Sort latencies
        IFS=$'\n' sorted=($(sort -n <<<"${latencies[*]}")); unset IFS
        
        local sum=0
        for lat in "${latencies[@]}"; do
            sum=$((sum + lat))
        done
        
        local avg=$((sum / ${#latencies[@]}))
        local min=${sorted[0]}
        local max=${sorted[-1]}
        local p50_idx=$((${#sorted[@]} / 2))
        local p95_idx=$((${#sorted[@]} * 95 / 100))
        local p99_idx=$((${#sorted[@]} * 99 / 100))
        local p50=${sorted[$p50_idx]}
        local p95=${sorted[$p95_idx]}
        local p99=${sorted[$p99_idx]}
        local actual_tps=$(echo "scale=2; $successful / $actual_duration" | bc)
        
        echo -e "${GREEN}Results for ${target_tps} TPS:${NC}"
        echo "  Successful: $successful / $total_tx"
        echo "  Failed: $failed"
        echo "  Actual TPS: $actual_tps"
        echo "  Avg Latency: ${avg}ms"
        echo "  Min Latency: ${min}ms"
        echo "  Max Latency: ${max}ms"
        echo "  P50 Latency: ${p50}ms"
        echo "  P95 Latency: ${p95}ms"
        echo "  P99 Latency: ${p99}ms"
        
        # Return results as JSON line
        echo "{\"target_tps\": $target_tps, \"actual_tps\": $actual_tps, \"successful\": $successful, \"failed\": $failed, \"avg_latency\": $avg, \"min_latency\": $min, \"max_latency\": $max, \"p50_latency\": $p50, \"p95_latency\": $p95, \"p99_latency\": $p99}" >> ${RESULTS_DIR}/latency_throughput_results.json
    else
        echo -e "${RED}No successful transactions at ${target_tps} TPS${NC}"
        echo "{\"target_tps\": $target_tps, \"actual_tps\": 0, \"successful\": 0, \"failed\": $total_tx, \"error\": \"All transactions failed\"}" >> ${RESULTS_DIR}/latency_throughput_results.json
    fi
    
    echo ""
}

# Main execution
main() {
    echo -e "${YELLOW}============================================${NC}"
    echo -e "${YELLOW}  Hyperledger Fabric Latency/Throughput Test${NC}"
    echo -e "${YELLOW}  Test 1: Saturation Point Analysis${NC}"
    echo -e "${YELLOW}============================================${NC}"
    echo ""
    
    # Set Org1 environment
    setOrg1Env
    
    # Verify chaincode is deployed
    echo -e "${BLUE}Verifying chaincode deployment...${NC}"
    peer chaincode query -C ${CHANNEL_NAME} -n ${CHAINCODE_NAME} -c '{"Args":["GetAllTransportRequests"]}' > /dev/null 2>&1 && echo -e "${GREEN}Chaincode verified!${NC}" || { echo -e "${RED}Chaincode not found!${NC}"; exit 1; }
    
    # Initialize results file
    echo "[" > ${RESULTS_DIR}/latency_throughput_results.json
    
    # Run benchmarks at different TPS rates
    # Lower rates for finding saturation point
    local tps_rates=(10 25 50 75 100 125 150)
    local duration=30  # 30 seconds per test
    
    for tps in "${tps_rates[@]}"; do
        runBenchmark $tps $duration
        sleep 5  # Cool down between tests
    done
    
    # Fix JSON formatting
    sed -i '$ s/,$//' ${RESULTS_DIR}/latency_throughput_results.json
    echo "]" >> ${RESULTS_DIR}/latency_throughput_results.json
    
    echo -e "${GREEN}============================================${NC}"
    echo -e "${GREEN}  Benchmark Complete!${NC}"
    echo -e "${GREEN}  Results saved to: ${RESULTS_DIR}/latency_throughput_results.json${NC}"
    echo -e "${GREEN}============================================${NC}"
}

main "$@"
