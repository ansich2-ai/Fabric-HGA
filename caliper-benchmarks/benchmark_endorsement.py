#!/usr/bin/env python3
"""
Hyperledger Fabric Benchmark Test 3: Multi-Organization Endorsement Latency
Measures how the number of endorsing organizations affects transaction latency

Test Configuration:
- Network: 4 Organizations, 12 Peers
- Channel: mychannel
- Chaincode: submitrequest
- Endorsement Configurations: 2-org, 3-org, 4-org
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
NUM_OPERATIONS = 100  # Operations per endorsement configuration
CONCURRENT_WORKERS = 10  # Moderate concurrency for accurate latency measurement

# Results storage
RESULTS_DIR = "/home/sachin/hyperledger-transportation-optimization/caliper-benchmarks/results"

# Peer addresses for each organization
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
    return 'END_' + ''.join(random.choices(string.ascii_uppercase + string.digits, k=10))

def execute_invoke_with_endorsers(env, request_id, endorser_orgs):
    """Execute an invoke operation with specified endorsing organizations"""
    start_time = time.time()
    
    # Build command with specified endorsers
    cmd = [
        "peer", "chaincode", "invoke",
        "-o", "localhost:7050",
        "--ordererTLSHostnameOverride", "orderer.example.com",
        "--tls",
        "--cafile", f"{FABRIC_PATH}/organizations/ordererOrganizations/example.com/orderers/orderer.example.com/msp/tlscacerts/tlsca.example.com-cert.pem",
        "-C", CHANNEL_NAME,
        "-n", CHAINCODE_NAME,
    ]
    
    # Add peer addresses for each endorsing organization
    for org in endorser_orgs:
        cmd.extend(["--peerAddresses", PEER_CONFIG[org]["address"]])
        cmd.extend(["--tlsRootCertFiles", PEER_CONFIG[org]["tlsCert"]])
    
    # Add the function call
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
        latency = (end_time - start_time) * 1000  # Convert to ms
        
        if result.returncode == 0:
            return {"success": True, "latency": latency, "endorsers": len(endorser_orgs), "id": request_id}
        else:
            return {"success": False, "latency": latency, "endorsers": len(endorser_orgs), "error": result.stderr[:200]}
    except subprocess.TimeoutExpired:
        return {"success": False, "latency": 60000, "endorsers": len(endorser_orgs), "error": "Timeout"}
    except Exception as e:
        return {"success": False, "latency": 0, "endorsers": len(endorser_orgs), "error": str(e)}

def run_endorsement_benchmark(env, endorser_orgs, num_ops, workers):
    """Run benchmark for specific endorsement configuration"""
    results = []
    org_names = ", ".join(endorser_orgs)
    
    with ThreadPoolExecutor(max_workers=workers) as executor:
        futures = []
        
        for i in range(num_ops):
            request_id = generate_request_id()
            futures.append(executor.submit(execute_invoke_with_endorsers, env, request_id, endorser_orgs))
        
        completed = 0
        for future in as_completed(futures):
            result = future.result()
            results.append(result)
            completed += 1
            if completed % 10 == 0:
                print(f"  Progress: {completed}/{num_ops}")
    
    return results

def calculate_stats(results):
    """Calculate statistics from results"""
    successful = [r for r in results if r["success"]]
    failed = [r for r in results if not r["success"]]
    
    if not successful:
        return {
            "count": len(results),
            "successful": 0,
            "failed": len(failed),
            "avg_latency": 0,
            "min_latency": 0,
            "max_latency": 0,
            "p50_latency": 0,
            "p95_latency": 0,
            "p99_latency": 0,
            "throughput": 0,
            "std_dev": 0
        }
    
    latencies = [r["latency"] for r in successful]
    latencies.sort()
    
    total_time = sum(latencies) / 1000  # Convert to seconds
    throughput = len(successful) / total_time if total_time > 0 else 0
    
    return {
        "count": len(results),
        "successful": len(successful),
        "failed": len(failed),
        "avg_latency": round(statistics.mean(latencies), 2),
        "min_latency": round(min(latencies), 2),
        "max_latency": round(max(latencies), 2),
        "p50_latency": round(latencies[len(latencies)//2], 2),
        "p95_latency": round(latencies[int(len(latencies)*0.95)], 2),
        "p99_latency": round(latencies[int(len(latencies)*0.99)], 2),
        "throughput": round(throughput, 2),
        "std_dev": round(statistics.stdev(latencies), 2) if len(latencies) > 1 else 0
    }

def main():
    print("=" * 70)
    print("  HYPERLEDGER FABRIC BENCHMARK TEST 3")
    print("  Multi-Organization Endorsement Latency")
    print(f"  Date: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 70)
    
    env = setup_environment()
    os.makedirs(RESULTS_DIR, exist_ok=True)
    
    # Define endorsement configurations to test
    endorsement_configs = [
        (["Org1", "Org2"], "2-Org"),
        (["Org1", "Org2", "Org3"], "3-Org"),
        (["Org1", "Org2", "Org3", "Org4"], "4-Org"),
    ]
    
    all_results = {}
    
    for endorser_orgs, config_name in endorsement_configs:
        print(f"\n{'='*70}")
        print(f"  {config_name.upper()} ENDORSEMENT BENCHMARK")
        print(f"  Endorsing Organizations: {', '.join(endorser_orgs)}")
        print(f"  Operations: {NUM_OPERATIONS}")
        print(f"  Concurrent Workers: {CONCURRENT_WORKERS}")
        print(f"{'='*70}")
        
        start_time = time.time()
        results = run_endorsement_benchmark(env, endorser_orgs, NUM_OPERATIONS, CONCURRENT_WORKERS)
        duration = time.time() - start_time
        
        stats = calculate_stats(results)
        all_results[config_name] = {
            "endorsers": endorser_orgs,
            "stats": stats,
            "duration": round(duration, 2)
        }
        
        # Print results
        print(f"\n  {config_name} Results:")
        print(f"  ├─ Successful: {stats['successful']}/{stats['count']}")
        print(f"  ├─ Failed: {stats['failed']}")
        print(f"  ├─ Avg Latency: {stats['avg_latency']} ms")
        print(f"  ├─ Min Latency: {stats['min_latency']} ms")
        print(f"  ├─ Max Latency: {stats['max_latency']} ms")
        print(f"  ├─ P50 Latency: {stats['p50_latency']} ms")
        print(f"  ├─ P95 Latency: {stats['p95_latency']} ms")
        print(f"  ├─ P99 Latency: {stats['p99_latency']} ms")
        print(f"  ├─ Std Dev: {stats['std_dev']} ms")
        print(f"  └─ Throughput: {stats['throughput']} ops/sec")
        print(f"  Total Duration: {duration:.2f}s")
        
        # Small delay between tests
        time.sleep(2)
    
    # =============================================
    # Summary Comparison
    # =============================================
    print(f"\n{'='*70}")
    print("  ENDORSEMENT LATENCY COMPARISON SUMMARY")
    print(f"{'='*70}")
    
    print(f"\n  {'Config':<12} | {'Endorsers':<20} | {'Avg Latency':<12} | {'P95 Latency':<12} | {'Throughput':<12}")
    print(f"  {'-'*12}-+-{'-'*20}-+-{'-'*12}-+-{'-'*12}-+-{'-'*12}")
    
    baseline_latency = all_results["2-Org"]["stats"]["avg_latency"]
    
    for config_name, data in all_results.items():
        stats = data["stats"]
        endorsers = ", ".join(data["endorsers"])
        latency_increase = ((stats["avg_latency"] / baseline_latency) - 1) * 100 if baseline_latency > 0 else 0
        print(f"  {config_name:<12} | {endorsers:<20} | {stats['avg_latency']:>8.2f} ms | {stats['p95_latency']:>8.2f} ms | {stats['throughput']:>8.2f} ops/s")
    
    # Calculate latency increase per additional endorser
    print(f"\n📊 KEY FINDINGS:")
    
    two_org_latency = all_results["2-Org"]["stats"]["avg_latency"]
    three_org_latency = all_results["3-Org"]["stats"]["avg_latency"]
    four_org_latency = all_results["4-Org"]["stats"]["avg_latency"]
    
    latency_2_to_3 = three_org_latency - two_org_latency
    latency_3_to_4 = four_org_latency - three_org_latency
    latency_2_to_4 = four_org_latency - two_org_latency
    
    pct_increase_2_to_4 = ((four_org_latency / two_org_latency) - 1) * 100 if two_org_latency > 0 else 0
    
    print(f"  • 2-Org → 3-Org: +{latency_2_to_3:.2f} ms latency increase")
    print(f"  • 3-Org → 4-Org: +{latency_3_to_4:.2f} ms latency increase")
    print(f"  • 2-Org → 4-Org: +{latency_2_to_4:.2f} ms total increase ({pct_increase_2_to_4:.1f}%)")
    print(f"  • Average latency per additional endorser: {latency_2_to_4/2:.2f} ms")
    
    # Save results
    output = {
        "benchmark": "Multi-Organization Endorsement Latency",
        "date": datetime.now().isoformat(),
        "network": "4 Organizations, 12 Peers",
        "channel": CHANNEL_NAME,
        "chaincode": CHAINCODE_NAME,
        "config": {
            "operations_per_config": NUM_OPERATIONS,
            "concurrent_workers": CONCURRENT_WORKERS
        },
        "results": all_results,
        "analysis": {
            "baseline_2org_latency": two_org_latency,
            "latency_increase_2_to_3": round(latency_2_to_3, 2),
            "latency_increase_3_to_4": round(latency_3_to_4, 2),
            "latency_increase_2_to_4": round(latency_2_to_4, 2),
            "percent_increase_2_to_4": round(pct_increase_2_to_4, 2),
            "avg_latency_per_endorser": round(latency_2_to_4/2, 2)
        }
    }
    
    output_file = f"{RESULTS_DIR}/endorsement_latency_results.json"
    with open(output_file, "w") as f:
        json.dump(output, f, indent=2)
    
    print(f"\n✓ Results saved to: {output_file}")
    print("=" * 70)

if __name__ == "__main__":
    main()
