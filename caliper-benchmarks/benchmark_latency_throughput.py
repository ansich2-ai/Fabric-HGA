#!/usr/bin/env python3
"""
Hyperledger Fabric Latency/Throughput Benchmark
Test 1: Saturation Point Analysis

This script measures transaction latency at different send rates to identify
the network's saturation point for journal publication.
"""

import subprocess
import time
import random
import json
import statistics
import os
import sys
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, asdict
from typing import List, Tuple

# Configuration
NETWORK_DIR = "/home/sachin/fabric-samples/test-network"
CHANNEL_NAME = "transportation"
CHAINCODE_NAME = "submitrequest"
RESULTS_DIR = "/home/sachin/hyperledger-transportation-optimization/caliper-benchmarks/results"

# Cities and items for generating test data
CITIES = ["Delhi", "Mumbai", "Kolkata", "Chennai", "Bangalore", 
          "Hyderabad", "Ahmedabad", "Pune", "Jaipur", "Lucknow"]
ITEMS = ["Military_Equipment", "Medical_Supplies", "Food_Rations", 
         "Ammunition", "Fuel", "Construction_Materials"]
PRIORITIES = ["P0", "P1", "P2"]

@dataclass
class TransactionResult:
    """Result of a single transaction"""
    tx_id: str
    success: bool
    latency_ms: float
    timestamp: float

@dataclass
class BenchmarkResult:
    """Aggregated benchmark results for a TPS test"""
    target_tps: int
    actual_tps: float
    total_transactions: int
    successful: int
    failed: int
    avg_latency_ms: float
    min_latency_ms: float
    max_latency_ms: float
    p50_latency_ms: float
    p95_latency_ms: float
    p99_latency_ms: float
    throughput_tps: float
    duration_seconds: float

def setup_environment():
    """Setup Fabric environment variables"""
    os.environ["PATH"] = f"/home/sachin/fabric-samples/bin:{os.environ.get('PATH', '')}"
    os.environ["FABRIC_CFG_PATH"] = "/home/sachin/fabric-samples/config"
    os.environ["CORE_PEER_TLS_ENABLED"] = "true"
    os.environ["CORE_PEER_LOCALMSPID"] = "Org1MSP"
    os.environ["CORE_PEER_TLS_ROOTCERT_FILE"] = f"{NETWORK_DIR}/organizations/peerOrganizations/org1.example.com/peers/peer0.org1.example.com/tls/ca.crt"
    os.environ["CORE_PEER_MSPCONFIGPATH"] = f"{NETWORK_DIR}/organizations/peerOrganizations/org1.example.com/users/User1@org1.example.com/msp"
    os.environ["CORE_PEER_ADDRESS"] = "localhost:7051"

def generate_request_data(tx_id: str) -> Tuple[str, str, str, str, str, str, str]:
    """Generate random transport request data"""
    src_idx = random.randint(0, len(CITIES) - 1)
    dst_idx = (src_idx + random.randint(1, len(CITIES) - 1)) % len(CITIES)
    
    return (
        f"REQ_PERF_{tx_id}",
        random.choice(ITEMS),
        CITIES[src_idx],
        CITIES[dst_idx],
        random.choice(PRIORITIES),
        f"2026-03-{random.randint(1, 28):02d}",
        str(random.randint(1, 5))
    )

def submit_transaction(tx_num: int, target_tps: int) -> TransactionResult:
    """Submit a single transaction and measure latency"""
    tx_id = f"{target_tps}_{tx_num}_{int(time.time()*1000)}"
    params = generate_request_data(tx_id)
    
    # Build peer command
    cmd = [
        "peer", "chaincode", "invoke",
        "-o", "localhost:7050",
        "--ordererTLSHostnameOverride", "orderer.example.com",
        "--tls",
        "--cafile", f"{NETWORK_DIR}/organizations/ordererOrganizations/example.com/orderers/orderer.example.com/msp/tlscacerts/tlsca.example.com-cert.pem",
        "-C", CHANNEL_NAME,
        "-n", CHAINCODE_NAME,
        "--peerAddresses", "localhost:7051",
        "--tlsRootCertFiles", f"{NETWORK_DIR}/organizations/peerOrganizations/org1.example.com/peers/peer0.org1.example.com/tls/ca.crt",
        "--peerAddresses", "localhost:9051",
        "--tlsRootCertFiles", f"{NETWORK_DIR}/organizations/peerOrganizations/org2.example.com/peers/peer0.org2.example.com/tls/ca.crt",
        "--peerAddresses", "localhost:11051",
        "--tlsRootCertFiles", f"{NETWORK_DIR}/organizations/peerOrganizations/org3.example.com/peers/peer0.org3.example.com/tls/ca.crt",
        "--peerAddresses", "localhost:13051",
        "--tlsRootCertFiles", f"{NETWORK_DIR}/organizations/peerOrganizations/org4.example.com/peers/peer0.org4.example.com/tls/ca.crt",
        "-c", json.dumps({
            "function": "SubmitTransportRequest",
            "Args": list(params)
        }),
        "--waitForEvent"
    ]
    
    start_time = time.time()
    try:
        result = subprocess.run(
            cmd, 
            capture_output=True, 
            text=True, 
            timeout=60
        )
        end_time = time.time()
        latency_ms = (end_time - start_time) * 1000
        
        success = result.returncode == 0
        return TransactionResult(
            tx_id=tx_id,
            success=success,
            latency_ms=latency_ms,
            timestamp=start_time
        )
    except subprocess.TimeoutExpired:
        return TransactionResult(
            tx_id=tx_id,
            success=False,
            latency_ms=60000,  # Timeout value
            timestamp=start_time
        )
    except Exception as e:
        return TransactionResult(
            tx_id=tx_id,
            success=False,
            latency_ms=-1,
            timestamp=time.time()
        )

def run_benchmark(target_tps: int, duration_seconds: int = 30, workers: int = 10) -> BenchmarkResult:
    """Run benchmark at specified TPS rate"""
    total_transactions = target_tps * duration_seconds
    interval = 1.0 / target_tps  # Time between transactions
    
    print(f"\n{'='*60}")
    print(f"  Running benchmark: {target_tps} TPS for {duration_seconds}s")
    print(f"  Total transactions: {total_transactions}")
    print(f"  Workers: {workers}")
    print(f"{'='*60}")
    
    results: List[TransactionResult] = []
    start_time = time.time()
    
    # Use thread pool for concurrent transactions
    with ThreadPoolExecutor(max_workers=workers) as executor:
        futures = []
        
        for i in range(total_transactions):
            # Schedule transaction
            future = executor.submit(submit_transaction, i, target_tps)
            futures.append(future)
            
            # Rate limiting - schedule at target rate
            target_time = start_time + (i + 1) * interval
            sleep_time = target_time - time.time()
            if sleep_time > 0:
                time.sleep(sleep_time)
            
            # Progress indicator
            if (i + 1) % 50 == 0:
                elapsed = time.time() - start_time
                current_tps = (i + 1) / elapsed if elapsed > 0 else 0
                print(f"  Progress: {i+1}/{total_transactions} ({current_tps:.1f} TPS)")
        
        # Collect results
        for future in as_completed(futures):
            try:
                result = future.result()
                results.append(result)
            except Exception as e:
                print(f"  Error: {e}")
    
    end_time = time.time()
    actual_duration = end_time - start_time
    
    # Calculate statistics
    successful_results = [r for r in results if r.success]
    failed_count = len(results) - len(successful_results)
    
    if successful_results:
        latencies = [r.latency_ms for r in successful_results]
        latencies.sort()
        
        avg_latency = statistics.mean(latencies)
        min_latency = min(latencies)
        max_latency = max(latencies)
        p50_latency = latencies[len(latencies) // 2]
        p95_latency = latencies[int(len(latencies) * 0.95)]
        p99_latency = latencies[int(len(latencies) * 0.99)]
        actual_tps = len(successful_results) / actual_duration
        throughput = len(successful_results) / actual_duration
    else:
        avg_latency = min_latency = max_latency = 0
        p50_latency = p95_latency = p99_latency = 0
        actual_tps = throughput = 0
    
    benchmark_result = BenchmarkResult(
        target_tps=target_tps,
        actual_tps=round(actual_tps, 2),
        total_transactions=total_transactions,
        successful=len(successful_results),
        failed=failed_count,
        avg_latency_ms=round(avg_latency, 2),
        min_latency_ms=round(min_latency, 2),
        max_latency_ms=round(max_latency, 2),
        p50_latency_ms=round(p50_latency, 2),
        p95_latency_ms=round(p95_latency, 2),
        p99_latency_ms=round(p99_latency, 2),
        throughput_tps=round(throughput, 2),
        duration_seconds=round(actual_duration, 2)
    )
    
    # Print results
    print(f"\n  Results for {target_tps} TPS:")
    print(f"  ├─ Successful: {benchmark_result.successful}/{benchmark_result.total_transactions}")
    print(f"  ├─ Failed: {benchmark_result.failed}")
    print(f"  ├─ Actual TPS: {benchmark_result.actual_tps}")
    print(f"  ├─ Throughput: {benchmark_result.throughput_tps} TPS")
    print(f"  ├─ Avg Latency: {benchmark_result.avg_latency_ms} ms")
    print(f"  ├─ Min Latency: {benchmark_result.min_latency_ms} ms")
    print(f"  ├─ Max Latency: {benchmark_result.max_latency_ms} ms")
    print(f"  ├─ P50 Latency: {benchmark_result.p50_latency_ms} ms")
    print(f"  ├─ P95 Latency: {benchmark_result.p95_latency_ms} ms")
    print(f"  └─ P99 Latency: {benchmark_result.p99_latency_ms} ms")
    
    return benchmark_result

def verify_chaincode():
    """Verify chaincode is deployed and working"""
    print("Verifying chaincode deployment...")
    cmd = [
        "peer", "chaincode", "query",
        "-C", CHANNEL_NAME,
        "-n", CHAINCODE_NAME,
        "-c", '{"Args":["GetAllTransportRequests"]}'
    ]
    
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        print(f"Error: Chaincode verification failed!")
        print(result.stderr)
        return False
    
    print("✓ Chaincode verified!")
    return True

def main():
    """Main benchmark execution"""
    print("="*60)
    print("  HYPERLEDGER FABRIC LATENCY/THROUGHPUT BENCHMARK")
    print("  Test 1: Saturation Point Analysis")
    print("  Date:", datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
    print("="*60)
    
    # Setup
    setup_environment()
    os.makedirs(RESULTS_DIR, exist_ok=True)
    
    # Verify chaincode
    if not verify_chaincode():
        sys.exit(1)
    
    # TPS rates to test (finding saturation point)
    tps_rates = [10, 25, 50, 75, 100, 125, 150]
    duration = 30  # seconds per test
    workers = 15   # concurrent workers
    
    all_results = []
    
    for tps in tps_rates:
        result = run_benchmark(tps, duration, workers)
        all_results.append(asdict(result))
        
        # Cool down between tests
        print(f"\n  Cooling down for 5 seconds...")
        time.sleep(5)
    
    # Save results
    results_file = f"{RESULTS_DIR}/latency_throughput_results.json"
    with open(results_file, 'w') as f:
        json.dump({
            "benchmark": "Latency/Throughput Saturation Test",
            "date": datetime.now().isoformat(),
            "network": "4 Organizations, 12 Peers",
            "channel": CHANNEL_NAME,
            "chaincode": CHAINCODE_NAME,
            "results": all_results
        }, f, indent=2)
    
    print("\n" + "="*60)
    print("  BENCHMARK COMPLETE!")
    print(f"  Results saved to: {results_file}")
    print("="*60)
    
    # Generate summary table
    print("\n  SUMMARY TABLE:")
    print("  " + "-"*80)
    print(f"  {'TPS':>6} | {'Actual':>8} | {'Success':>8} | {'Avg(ms)':>10} | {'P95(ms)':>10} | {'P99(ms)':>10}")
    print("  " + "-"*80)
    for r in all_results:
        print(f"  {r['target_tps']:>6} | {r['actual_tps']:>8.1f} | {r['successful']:>8} | {r['avg_latency_ms']:>10.1f} | {r['p95_latency_ms']:>10.1f} | {r['p99_latency_ms']:>10.1f}")
    print("  " + "-"*80)

if __name__ == "__main__":
    main()
