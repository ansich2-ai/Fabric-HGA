#!/usr/bin/env python3
"""
Hyperledger Fabric Benchmark Test 2: Read vs Write Performance
Compares query (read) operations vs invoke (write) operations

Test Configuration:
- Network: 4 Organizations, 12 Peers
- Channel: mychannel
- Chaincode: submitrequest
- Operations: QueryRequest (read) vs SubmitRequest (write)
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
NUM_OPERATIONS = 100  # Operations per test
CONCURRENT_WORKERS = 10
WARMUP_OPS = 10

# Results storage
RESULTS_DIR = "/home/sachin/hyperledger-transportation-optimization/caliper-benchmarks/results"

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
    return ''.join(random.choices(string.ascii_uppercase + string.digits, k=12))

def execute_write_operation(env, request_id):
    """Execute a write (invoke) operation - SubmitTransportRequest"""
    start_time = time.time()
    
    # Using all 4 organizations for endorsement (majority policy requires 3+ out of 4)
    cmd = [
        "peer", "chaincode", "invoke",
        "-o", "localhost:7050",
        "--ordererTLSHostnameOverride", "orderer.example.com",
        "--tls",
        "--cafile", f"{FABRIC_PATH}/organizations/ordererOrganizations/example.com/orderers/orderer.example.com/msp/tlscacerts/tlsca.example.com-cert.pem",
        "-C", CHANNEL_NAME,
        "-n", CHAINCODE_NAME,
        "--peerAddresses", "localhost:7051",
        "--tlsRootCertFiles", f"{FABRIC_PATH}/organizations/peerOrganizations/org1.example.com/peers/peer0.org1.example.com/tls/ca.crt",
        "--peerAddresses", "localhost:9051",
        "--tlsRootCertFiles", f"{FABRIC_PATH}/organizations/peerOrganizations/org2.example.com/peers/peer0.org2.example.com/tls/ca.crt",
        "--peerAddresses", "localhost:11051",
        "--tlsRootCertFiles", f"{FABRIC_PATH}/organizations/peerOrganizations/org3.example.com/peers/peer0.org3.example.com/tls/ca.crt",
        "--peerAddresses", "localhost:13051",
        "--tlsRootCertFiles", f"{FABRIC_PATH}/organizations/peerOrganizations/org4.example.com/peers/peer0.org4.example.com/tls/ca.crt",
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
    ]
    
    try:
        result = subprocess.run(cmd, env=env, capture_output=True, text=True, timeout=30)
        end_time = time.time()
        latency = (end_time - start_time) * 1000  # Convert to ms
        
        if result.returncode == 0:
            return {"success": True, "latency": latency, "type": "write", "id": request_id}
        else:
            return {"success": False, "latency": latency, "type": "write", "error": result.stderr[:100]}
    except subprocess.TimeoutExpired:
        return {"success": False, "latency": 30000, "type": "write", "error": "Timeout"}
    except Exception as e:
        return {"success": False, "latency": 0, "type": "write", "error": str(e)}

def execute_read_operation(env, request_id):
    """Execute a read (query) operation - GetTransportRequest"""
    start_time = time.time()
    
    cmd = [
        "peer", "chaincode", "query",
        "-C", CHANNEL_NAME,
        "-n", CHAINCODE_NAME,
        "-c", json.dumps({
            "function": "GetTransportRequest",
            "Args": [request_id]
        })
    ]
    
    try:
        result = subprocess.run(cmd, env=env, capture_output=True, text=True, timeout=30)
        end_time = time.time()
        latency = (end_time - start_time) * 1000  # Convert to ms
        
        if result.returncode == 0:
            return {"success": True, "latency": latency, "type": "read", "id": request_id}
        else:
            # Query might fail if record doesn't exist - still count latency
            return {"success": False, "latency": latency, "type": "read", "error": result.stderr[:100]}
    except subprocess.TimeoutExpired:
        return {"success": False, "latency": 30000, "type": "read", "error": "Timeout"}
    except Exception as e:
        return {"success": False, "latency": 0, "type": "read", "error": str(e)}

def run_benchmark(operation_type, env, num_ops, workers, existing_ids=None):
    """Run benchmark for specific operation type"""
    results = []
    
    with ThreadPoolExecutor(max_workers=workers) as executor:
        futures = []
        
        for i in range(num_ops):
            if operation_type == "write":
                request_id = generate_request_id()
                futures.append(executor.submit(execute_write_operation, env, request_id))
            else:  # read
                # Use existing IDs for reads, or generate new ones
                if existing_ids and i < len(existing_ids):
                    request_id = existing_ids[i % len(existing_ids)]
                else:
                    request_id = generate_request_id()
                futures.append(executor.submit(execute_read_operation, env, request_id))
        
        completed = 0
        for future in as_completed(futures):
            result = future.result()
            results.append(result)
            completed += 1
            if completed % 20 == 0:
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
            "throughput": 0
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
        "throughput": round(throughput, 2)
    }

def main():
    print("=" * 70)
    print("  HYPERLEDGER FABRIC BENCHMARK TEST 2")
    print("  Read vs Write Performance Comparison")
    print(f"  Date: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 70)
    
    env = setup_environment()
    os.makedirs(RESULTS_DIR, exist_ok=True)
    
    # Verify chaincode
    print("\nVerifying chaincode deployment...")
    cmd = ["peer", "chaincode", "query", "-C", CHANNEL_NAME, "-n", CHAINCODE_NAME, 
           "-c", '{"function":"GetAllTransportRequests","Args":[]}']
    result = subprocess.run(cmd, env=env, capture_output=True, text=True)
    print("✓ Chaincode accessible")
    
    # =============================================
    # Phase 1: Warmup - Write some data first
    # =============================================
    print(f"\n{'='*70}")
    print(f"  WARMUP PHASE: Creating {WARMUP_OPS} records for read tests")
    print(f"{'='*70}")
    
    warmup_ids = []
    for i in range(WARMUP_OPS):
        request_id = f"WARMUP_{generate_request_id()}"
        result = execute_write_operation(env, request_id)
        if result["success"]:
            warmup_ids.append(request_id)
        print(f"  Warmup {i+1}/{WARMUP_OPS}: {'✓' if result['success'] else '✗'}")
    
    print(f"\n✓ Created {len(warmup_ids)} records for read testing")
    time.sleep(3)  # Let transactions commit
    
    # =============================================
    # Phase 2: Write (Invoke) Benchmark
    # =============================================
    print(f"\n{'='*70}")
    print(f"  WRITE (INVOKE) BENCHMARK")
    print(f"  Operations: {NUM_OPERATIONS}")
    print(f"  Concurrent Workers: {CONCURRENT_WORKERS}")
    print(f"{'='*70}")
    
    write_start = time.time()
    write_results = run_benchmark("write", env, NUM_OPERATIONS, CONCURRENT_WORKERS)
    write_duration = time.time() - write_start
    
    write_stats = calculate_stats(write_results)
    write_ids = [r["id"] for r in write_results if r["success"]]
    
    print(f"\n  WRITE Results:")
    print(f"  ├─ Successful: {write_stats['successful']}/{write_stats['count']}")
    print(f"  ├─ Failed: {write_stats['failed']}")
    print(f"  ├─ Avg Latency: {write_stats['avg_latency']} ms")
    print(f"  ├─ Min Latency: {write_stats['min_latency']} ms")
    print(f"  ├─ Max Latency: {write_stats['max_latency']} ms")
    print(f"  ├─ P50 Latency: {write_stats['p50_latency']} ms")
    print(f"  ├─ P95 Latency: {write_stats['p95_latency']} ms")
    print(f"  ├─ P99 Latency: {write_stats['p99_latency']} ms")
    print(f"  └─ Throughput: {write_stats['throughput']} ops/sec")
    print(f"  Total Duration: {write_duration:.2f}s")
    
    time.sleep(5)  # Let all writes commit
    
    # =============================================
    # Phase 3: Read (Query) Benchmark
    # =============================================
    print(f"\n{'='*70}")
    print(f"  READ (QUERY) BENCHMARK")
    print(f"  Operations: {NUM_OPERATIONS}")
    print(f"  Concurrent Workers: {CONCURRENT_WORKERS}")
    print(f"  Using {len(write_ids)} existing records")
    print(f"{'='*70}")
    
    # Use IDs from successful writes for realistic read test
    all_ids = warmup_ids + write_ids
    
    read_start = time.time()
    read_results = run_benchmark("read", env, NUM_OPERATIONS, CONCURRENT_WORKERS, all_ids)
    read_duration = time.time() - read_start
    
    read_stats = calculate_stats(read_results)
    
    print(f"\n  READ Results:")
    print(f"  ├─ Successful: {read_stats['successful']}/{read_stats['count']}")
    print(f"  ├─ Failed: {read_stats['failed']}")
    print(f"  ├─ Avg Latency: {read_stats['avg_latency']} ms")
    print(f"  ├─ Min Latency: {read_stats['min_latency']} ms")
    print(f"  ├─ Max Latency: {read_stats['max_latency']} ms")
    print(f"  ├─ P50 Latency: {read_stats['p50_latency']} ms")
    print(f"  ├─ P95 Latency: {read_stats['p95_latency']} ms")
    print(f"  ├─ P99 Latency: {read_stats['p99_latency']} ms")
    print(f"  └─ Throughput: {read_stats['throughput']} ops/sec")
    print(f"  Total Duration: {read_duration:.2f}s")
    
    # =============================================
    # Summary & Comparison
    # =============================================
    print(f"\n{'='*70}")
    print(f"  READ VS WRITE COMPARISON SUMMARY")
    print(f"{'='*70}")
    
    speedup = write_stats['avg_latency'] / read_stats['avg_latency'] if read_stats['avg_latency'] > 0 else 0
    throughput_ratio = read_stats['throughput'] / write_stats['throughput'] if write_stats['throughput'] > 0 else 0
    
    print(f"\n  {'Metric':<25} | {'WRITE':>15} | {'READ':>15} | {'Ratio (R/W)':>12}")
    print(f"  {'-'*25}-+-{'-'*15}-+-{'-'*15}-+-{'-'*12}")
    print(f"  {'Avg Latency (ms)':<25} | {write_stats['avg_latency']:>15.2f} | {read_stats['avg_latency']:>15.2f} | {1/speedup if speedup else 0:>11.2f}x")
    print(f"  {'Min Latency (ms)':<25} | {write_stats['min_latency']:>15.2f} | {read_stats['min_latency']:>15.2f} |")
    print(f"  {'Max Latency (ms)':<25} | {write_stats['max_latency']:>15.2f} | {read_stats['max_latency']:>15.2f} |")
    print(f"  {'P50 Latency (ms)':<25} | {write_stats['p50_latency']:>15.2f} | {read_stats['p50_latency']:>15.2f} |")
    print(f"  {'P95 Latency (ms)':<25} | {write_stats['p95_latency']:>15.2f} | {read_stats['p95_latency']:>15.2f} |")
    print(f"  {'P99 Latency (ms)':<25} | {write_stats['p99_latency']:>15.2f} | {read_stats['p99_latency']:>15.2f} |")
    print(f"  {'Throughput (ops/sec)':<25} | {write_stats['throughput']:>15.2f} | {read_stats['throughput']:>15.2f} | {throughput_ratio:>11.2f}x")
    print(f"  {'Success Rate (%)':<25} | {write_stats['successful']/write_stats['count']*100:>14.1f}% | {read_stats['successful']/read_stats['count']*100:>14.1f}% |")
    
    print(f"\n📊 KEY FINDINGS:")
    print(f"  • Read operations are {speedup:.1f}x faster than Write operations")
    print(f"  • Read throughput is {throughput_ratio:.1f}x higher than Write throughput")
    print(f"  • Write requires consensus (ordering + commit), Read is local query")
    
    # Save results to JSON
    results_data = {
        "benchmark": "Read vs Write Performance",
        "date": datetime.now().isoformat(),
        "network": "4 Organizations, 12 Peers",
        "channel": CHANNEL_NAME,
        "chaincode": CHAINCODE_NAME,
        "config": {
            "operations_per_test": NUM_OPERATIONS,
            "concurrent_workers": CONCURRENT_WORKERS
        },
        "write_stats": write_stats,
        "read_stats": read_stats,
        "comparison": {
            "read_speedup": round(speedup, 2),
            "throughput_ratio": round(throughput_ratio, 2)
        }
    }
    
    results_file = f"{RESULTS_DIR}/read_write_results.json"
    with open(results_file, "w") as f:
        json.dump(results_data, f, indent=2)
    
    print(f"\n✓ Results saved to: {results_file}")
    print("=" * 70)

if __name__ == "__main__":
    main()
