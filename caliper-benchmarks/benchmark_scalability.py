#!/usr/bin/env python3
"""
Hyperledger Fabric Benchmark Test 4: Transaction Throughput Scalability
Measures how the network scales with increasing transaction load/concurrency

Test Configuration:
- Network: 4 Organizations, 12 Peers
- Channel: mychannel  
- Chaincode: submitrequest
- Test: Vary concurrent workers to measure scalability
"""

import subprocess
import time
import json
import statistics
import os
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor, as_completed
import random
import string

# Configuration
FABRIC_PATH = "/home/sachin/fabric-samples/test-network"
CHANNEL_NAME = "mychannel"
CHAINCODE_NAME = "submitrequest"

# Test parameters
OPERATIONS_PER_TEST = 100
CONCURRENCY_LEVELS = [1, 5, 10, 20, 30, 40]  # Different concurrency levels to test

# Results storage
RESULTS_DIR = "/home/sachin/hyperledger-transportation-optimization/caliper-benchmarks/results"

# Peer configuration for all 4 orgs
PEER_CONFIG = {
    "Org1": {
        "address": "localhost:7051",
        "tlsCert": f"{FABRIC_PATH}/organizations/peerOrganizations/org1.example.com/peers/peer0.org1.example.com/tls/ca.crt"
    },
    "Org2": {
        "address": "localhost:9051",
        "tlsCert": f"{FABRIC_PATH}/organizations/peerOrganizations/org2.example.com/peers/peer0.org2.example.com/tls/ca.crt"
    },
    "Org3": {
        "address": "localhost:11051",
        "tlsCert": f"{FABRIC_PATH}/organizations/peerOrganizations/org3.example.com/peers/peer0.org3.example.com/tls/ca.crt"
    },
    "Org4": {
        "address": "localhost:13051",
        "tlsCert": f"{FABRIC_PATH}/organizations/peerOrganizations/org4.example.com/peers/peer0.org4.example.com/tls/ca.crt"
    }
}

def setup_environment():
    """Setup Fabric environment variables"""
    env = os.environ.copy()
    env["PATH"] = f"{FABRIC_PATH}/../bin:" + env.get("PATH", "")
    env["FABRIC_CFG_PATH"] = f"{FABRIC_PATH}/../config/"
    env["CORE_PEER_TLS_ENABLED"] = "true"
    env["CORE_PEER_LOCALMSPID"] = "Org1MSP"
    env["CORE_PEER_TLS_ROOTCERT_FILE"] = f"{FABRIC_PATH}/organizations/peerOrganizations/org1.example.com/peers/peer0.org1.example.com/tls/ca.crt"
    env["CORE_PEER_MSPCONFIGPATH"] = f"{FABRIC_PATH}/organizations/peerOrganizations/org1.example.com/users/Admin@org1.example.com/msp"
    env["CORE_PEER_ADDRESS"] = "localhost:7051"
    return env

def generate_request_id():
    """Generate unique request ID"""
    return 'SCALE_' + ''.join(random.choices(string.ascii_uppercase + string.digits, k=10))

def execute_transaction(env, request_id):
    """Execute a transaction with all 4 org endorsement"""
    start_time = time.time()
    
    cmd = [
        "peer", "chaincode", "invoke",
        "-o", "localhost:7050",
        "--ordererTLSHostnameOverride", "orderer.example.com",
        "--tls",
        "--cafile", f"{FABRIC_PATH}/organizations/ordererOrganizations/example.com/orderers/orderer.example.com/msp/tlscacerts/tlsca.example.com-cert.pem",
        "-C", CHANNEL_NAME,
        "-n", CHAINCODE_NAME,
    ]
    
    # Add all 4 org endorsers
    for org, config in PEER_CONFIG.items():
        cmd.extend(["--peerAddresses", config["address"]])
        cmd.extend(["--tlsRootCertFiles", config["tlsCert"]])
    
    cmd.extend([
        "-c", json.dumps({
            "function": "SubmitTransportRequest",
            "Args": [
                request_id,
                "Electronics",
                "Warehouse-A", 
                "Customer-B",
                "HIGH",
                "2026-02-10",
                "2"
            ]
        })
    ])
    
    try:
        result = subprocess.run(cmd, env=env, capture_output=True, text=True, timeout=60)
        end_time = time.time()
        latency = (end_time - start_time) * 1000
        
        if result.returncode == 0:
            return {"success": True, "latency": latency, "id": request_id}
        else:
            return {"success": False, "latency": latency, "error": result.stderr[:150]}
    except subprocess.TimeoutExpired:
        return {"success": False, "latency": 60000, "error": "Timeout"}
    except Exception as e:
        return {"success": False, "latency": 0, "error": str(e)}

def run_scalability_test(env, num_ops, concurrency):
    """Run scalability test with specific concurrency level"""
    results = []
    
    start_time = time.time()
    
    with ThreadPoolExecutor(max_workers=concurrency) as executor:
        futures = []
        
        for i in range(num_ops):
            request_id = generate_request_id()
            futures.append(executor.submit(execute_transaction, env, request_id))
        
        completed = 0
        for future in as_completed(futures):
            result = future.result()
            results.append(result)
            completed += 1
            if completed % 20 == 0:
                print(f"    Progress: {completed}/{num_ops}")
    
    total_duration = time.time() - start_time
    
    return results, total_duration

def calculate_stats(results, total_duration):
    """Calculate statistics from results"""
    successful = [r for r in results if r["success"]]
    failed = [r for r in results if not r["success"]]
    
    if not successful:
        return {
            "count": len(results),
            "successful": 0,
            "failed": len(failed),
            "success_rate": 0,
            "avg_latency": 0,
            "min_latency": 0,
            "max_latency": 0,
            "p50_latency": 0,
            "p95_latency": 0,
            "p99_latency": 0,
            "throughput": 0,
            "actual_tps": 0,
            "std_dev": 0
        }
    
    latencies = [r["latency"] for r in successful]
    latencies.sort()
    
    # Calculate throughput based on total wall-clock time
    actual_tps = len(successful) / total_duration if total_duration > 0 else 0
    
    # Calculate throughput based on latencies (theoretical)
    total_latency_time = sum(latencies) / 1000
    theoretical_throughput = len(successful) / total_latency_time if total_latency_time > 0 else 0
    
    return {
        "count": len(results),
        "successful": len(successful),
        "failed": len(failed),
        "success_rate": round(len(successful) / len(results) * 100, 2),
        "avg_latency": round(statistics.mean(latencies), 2),
        "min_latency": round(min(latencies), 2),
        "max_latency": round(max(latencies), 2),
        "p50_latency": round(latencies[len(latencies)//2], 2),
        "p95_latency": round(latencies[int(len(latencies)*0.95)], 2),
        "p99_latency": round(latencies[int(len(latencies)*0.99)], 2),
        "throughput": round(theoretical_throughput, 2),
        "actual_tps": round(actual_tps, 2),
        "std_dev": round(statistics.stdev(latencies), 2) if len(latencies) > 1 else 0,
        "total_duration": round(total_duration, 2)
    }

def main():
    print("=" * 70)
    print("  HYPERLEDGER FABRIC BENCHMARK TEST 4")
    print("  Transaction Throughput Scalability")
    print(f"  Date: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 70)
    print(f"\n  Network: 4 Organizations, 12 Peers")
    print(f"  Endorsement: All 4 organizations")
    print(f"  Operations per test: {OPERATIONS_PER_TEST}")
    print(f"  Concurrency levels: {CONCURRENCY_LEVELS}")
    
    env = setup_environment()
    os.makedirs(RESULTS_DIR, exist_ok=True)
    
    all_results = {}
    
    for concurrency in CONCURRENCY_LEVELS:
        print(f"\n{'='*70}")
        print(f"  CONCURRENCY LEVEL: {concurrency} WORKERS")
        print(f"{'='*70}")
        
        results, duration = run_scalability_test(env, OPERATIONS_PER_TEST, concurrency)
        stats = calculate_stats(results, duration)
        
        all_results[concurrency] = {
            "concurrency": concurrency,
            "stats": stats
        }
        
        print(f"\n  Results (Concurrency={concurrency}):")
        print(f"  ├─ Successful: {stats['successful']}/{stats['count']} ({stats['success_rate']}%)")
        print(f"  ├─ Avg Latency: {stats['avg_latency']} ms")
        print(f"  ├─ P50 Latency: {stats['p50_latency']} ms")
        print(f"  ├─ P95 Latency: {stats['p95_latency']} ms")
        print(f"  ├─ P99 Latency: {stats['p99_latency']} ms")
        print(f"  ├─ Actual TPS: {stats['actual_tps']} tx/sec")
        print(f"  └─ Total Duration: {stats['total_duration']}s")
        
        # Brief pause between tests
        time.sleep(3)
    
    # =============================================
    # Summary Comparison
    # =============================================
    print(f"\n{'='*70}")
    print("  SCALABILITY SUMMARY")
    print(f"{'='*70}")
    
    print(f"\n  {'Concurrency':<12} | {'Actual TPS':<12} | {'Avg Latency':<12} | {'P95 Latency':<12} | {'Success %':<10}")
    print(f"  {'-'*12}-+-{'-'*12}-+-{'-'*12}-+-{'-'*12}-+-{'-'*10}")
    
    for concurrency in CONCURRENCY_LEVELS:
        stats = all_results[concurrency]["stats"]
        print(f"  {concurrency:<12} | {stats['actual_tps']:>8.2f} tx/s | {stats['avg_latency']:>8.2f} ms | {stats['p95_latency']:>8.2f} ms | {stats['success_rate']:>8.1f}%")
    
    # Calculate scalability metrics
    print(f"\n📊 SCALABILITY ANALYSIS:")
    
    baseline_tps = all_results[1]["stats"]["actual_tps"]
    max_tps = max(all_results[c]["stats"]["actual_tps"] for c in CONCURRENCY_LEVELS)
    max_tps_concurrency = max(CONCURRENCY_LEVELS, key=lambda c: all_results[c]["stats"]["actual_tps"])
    
    baseline_latency = all_results[1]["stats"]["avg_latency"]
    
    print(f"  • Baseline TPS (1 worker): {baseline_tps:.2f} tx/sec")
    print(f"  • Maximum TPS achieved: {max_tps:.2f} tx/sec at concurrency={max_tps_concurrency}")
    print(f"  • Scalability factor: {max_tps/baseline_tps:.2f}x improvement")
    
    # Calculate efficiency at each level
    print(f"\n  Scalability Efficiency (TPS per worker):")
    for concurrency in CONCURRENCY_LEVELS:
        tps = all_results[concurrency]["stats"]["actual_tps"]
        efficiency = tps / concurrency
        latency = all_results[concurrency]["stats"]["avg_latency"]
        latency_increase = ((latency / baseline_latency) - 1) * 100 if baseline_latency > 0 else 0
        print(f"    • {concurrency} workers: {efficiency:.3f} TPS/worker, latency +{latency_increase:.1f}%")
    
    # Save results
    output = {
        "benchmark": "Transaction Throughput Scalability",
        "date": datetime.now().isoformat(),
        "network": "4 Organizations, 12 Peers",
        "channel": CHANNEL_NAME,
        "chaincode": CHAINCODE_NAME,
        "config": {
            "operations_per_test": OPERATIONS_PER_TEST,
            "concurrency_levels": CONCURRENCY_LEVELS,
            "endorsement": "4-org (all organizations)"
        },
        "results": {str(k): v for k, v in all_results.items()},
        "analysis": {
            "baseline_tps": baseline_tps,
            "max_tps": max_tps,
            "optimal_concurrency": max_tps_concurrency,
            "scalability_factor": round(max_tps/baseline_tps, 2),
            "baseline_latency": baseline_latency
        }
    }
    
    output_file = f"{RESULTS_DIR}/scalability_results.json"
    with open(output_file, "w") as f:
        json.dump(output, f, indent=2)
    
    print(f"\n✓ Results saved to: {output_file}")
    print("=" * 70)

if __name__ == "__main__":
    main()
