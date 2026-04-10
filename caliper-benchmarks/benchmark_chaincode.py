#!/usr/bin/env python3
"""
Hyperledger Fabric Benchmark Test 5: Chaincode Execution Time Comparison
Compares execution time across different chaincodes with varying complexity

Test Configuration:
- Network: 4 Organizations, 12 Peers
- Channel: mychannel
- Chaincodes: submitrequest, collaterequests, compilecollated, optimizedproposal
- Operations: Simple writes, Complex writes, Queries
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

# Test parameters
NUM_OPERATIONS = 50  # Operations per chaincode/operation type
CONCURRENT_WORKERS = 5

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

# Chaincode configurations
CHAINCODES = {
    "submitrequest": {
        "name": "submitrequest",
        "description": "Simple transport request submission",
        "complexity": "Low",
        "write_function": "SubmitTransportRequest",
        "write_args": lambda id: [id, "Electronics", "Warehouse-A", "Customer-B", "HIGH", "2026-02-10", "2"],
        "read_function": "GetAllTransportRequests",
        "read_args": []
    },
    "collaterequests": {
        "name": "collaterequests",
        "description": "Collate multiple transport requests",
        "complexity": "Medium",
        "write_function": "AddSingleRequest",
        "write_args": lambda id: [id, "Machinery", "Factory-X", "Depot-Y", "MEDIUM", "2026-02-15", "PENDING", "3", "Org1MSP"],
        "read_function": "GetAllCollatedRequests",
        "read_args": []
    },
    "compilecollated": {
        "name": "compilecollated",
        "description": "Compile collated requests into reports",
        "complexity": "Medium-High",
        "write_function": "CompileCollatedRequests",
        "write_args": lambda id: [id, json.dumps([{"id": f"REQ_{id}", "item": "Test", "source": "A", "destination": "B", "priority": "HIGH", "date": "2026-02-10", "status": "PENDING", "vehicles": "2", "submittedBy": "Org1MSP"}])],
        "read_function": "GetAllCompiledReports",
        "read_args": []
    },
    "optimizedproposal": {
        "name": "optimizedproposal",
        "description": "Submit optimized logistics proposals",
        "complexity": "High",
        "write_function": "SubmitOptimizedProposal",
        "write_args": lambda id: [id, "Heavy Equipment", "Distribution-Center", "Remote-Site", "HIGH", "2026-02-20", "5", f"OPT_{id}", f"CONVOY_{id}", "150.5", "3", "25.5", "30.0"],
        "read_function": "GetAllOptimizedProposals",
        "read_args": []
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

def generate_id(prefix="CC"):
    """Generate unique ID"""
    return f"{prefix}_" + ''.join(random.choices(string.ascii_uppercase + string.digits, k=8))

def execute_invoke(env, chaincode, function, args):
    """Execute a chaincode invoke operation"""
    start_time = time.time()
    
    cmd = [
        "peer", "chaincode", "invoke",
        "-o", "localhost:7050",
        "--ordererTLSHostnameOverride", "orderer.example.com",
        "--tls",
        "--cafile", f"{FABRIC_PATH}/organizations/ordererOrganizations/example.com/orderers/orderer.example.com/msp/tlscacerts/tlsca.example.com-cert.pem",
        "-C", CHANNEL_NAME,
        "-n", chaincode,
    ]
    
    # Add all 4 org endorsers
    for org, config in PEER_CONFIG.items():
        cmd.extend(["--peerAddresses", config["address"]])
        cmd.extend(["--tlsRootCertFiles", config["tlsCert"]])
    
    cmd.extend(["-c", json.dumps({"function": function, "Args": args})])
    
    try:
        result = subprocess.run(cmd, env=env, capture_output=True, text=True, timeout=60)
        end_time = time.time()
        latency = (end_time - start_time) * 1000
        
        if result.returncode == 0:
            return {"success": True, "latency": latency, "chaincode": chaincode, "function": function}
        else:
            return {"success": False, "latency": latency, "chaincode": chaincode, "function": function, "error": result.stderr[:150]}
    except subprocess.TimeoutExpired:
        return {"success": False, "latency": 60000, "chaincode": chaincode, "function": function, "error": "Timeout"}
    except Exception as e:
        return {"success": False, "latency": 0, "chaincode": chaincode, "function": function, "error": str(e)}

def execute_query(env, chaincode, function, args):
    """Execute a chaincode query operation"""
    start_time = time.time()
    
    cmd = [
        "peer", "chaincode", "query",
        "-C", CHANNEL_NAME,
        "-n", chaincode,
        "-c", json.dumps({"function": function, "Args": args})
    ]
    
    try:
        result = subprocess.run(cmd, env=env, capture_output=True, text=True, timeout=60)
        end_time = time.time()
        latency = (end_time - start_time) * 1000
        
        if result.returncode == 0:
            return {"success": True, "latency": latency, "chaincode": chaincode, "function": function}
        else:
            return {"success": False, "latency": latency, "chaincode": chaincode, "function": function, "error": result.stderr[:150]}
    except subprocess.TimeoutExpired:
        return {"success": False, "latency": 60000, "chaincode": chaincode, "function": function, "error": "Timeout"}
    except Exception as e:
        return {"success": False, "latency": 0, "chaincode": chaincode, "function": function, "error": str(e)}

def run_chaincode_benchmark(env, chaincode_key, num_ops, workers):
    """Run benchmark for a specific chaincode"""
    cc_config = CHAINCODES[chaincode_key]
    write_results = []
    read_results = []
    
    # Run write operations
    print(f"    Running {num_ops} write operations ({cc_config['write_function']})...")
    with ThreadPoolExecutor(max_workers=workers) as executor:
        futures = []
        for i in range(num_ops):
            unique_id = generate_id(chaincode_key.upper()[:3])
            args = cc_config["write_args"](unique_id)
            futures.append(executor.submit(execute_invoke, env, cc_config["name"], cc_config["write_function"], args))
        
        for future in as_completed(futures):
            write_results.append(future.result())
    
    time.sleep(1)  # Brief pause
    
    # Run read operations
    print(f"    Running {num_ops} read operations ({cc_config['read_function']})...")
    with ThreadPoolExecutor(max_workers=workers) as executor:
        futures = []
        for i in range(num_ops):
            futures.append(executor.submit(execute_query, env, cc_config["name"], cc_config["read_function"], cc_config["read_args"]))
        
        for future in as_completed(futures):
            read_results.append(future.result())
    
    return write_results, read_results

def calculate_stats(results):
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
            "std_dev": 0
        }
    
    latencies = [r["latency"] for r in successful]
    latencies.sort()
    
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
        "std_dev": round(statistics.stdev(latencies), 2) if len(latencies) > 1 else 0
    }

def main():
    print("=" * 70)
    print("  HYPERLEDGER FABRIC BENCHMARK TEST 5")
    print("  Chaincode Execution Time Comparison")
    print(f"  Date: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 70)
    print(f"\n  Network: 4 Organizations, 12 Peers")
    print(f"  Operations per chaincode: {NUM_OPERATIONS} writes + {NUM_OPERATIONS} reads")
    print(f"  Concurrent Workers: {CONCURRENT_WORKERS}")
    
    env = setup_environment()
    os.makedirs(RESULTS_DIR, exist_ok=True)
    
    all_results = {}
    
    for cc_key, cc_config in CHAINCODES.items():
        print(f"\n{'='*70}")
        print(f"  CHAINCODE: {cc_config['name'].upper()}")
        print(f"  Description: {cc_config['description']}")
        print(f"  Complexity: {cc_config['complexity']}")
        print(f"{'='*70}")
        
        write_results, read_results = run_chaincode_benchmark(env, cc_key, NUM_OPERATIONS, CONCURRENT_WORKERS)
        
        write_stats = calculate_stats(write_results)
        read_stats = calculate_stats(read_results)
        
        all_results[cc_key] = {
            "chaincode": cc_config["name"],
            "description": cc_config["description"],
            "complexity": cc_config["complexity"],
            "write_function": cc_config["write_function"],
            "read_function": cc_config["read_function"],
            "write_stats": write_stats,
            "read_stats": read_stats
        }
        
        print(f"\n  WRITE Results ({cc_config['write_function']}):")
        print(f"  ├─ Successful: {write_stats['successful']}/{write_stats['count']} ({write_stats['success_rate']}%)")
        print(f"  ├─ Avg Latency: {write_stats['avg_latency']} ms")
        print(f"  ├─ P50 Latency: {write_stats['p50_latency']} ms")
        print(f"  └─ P95 Latency: {write_stats['p95_latency']} ms")
        
        print(f"\n  READ Results ({cc_config['read_function']}):")
        print(f"  ├─ Successful: {read_stats['successful']}/{read_stats['count']} ({read_stats['success_rate']}%)")
        print(f"  ├─ Avg Latency: {read_stats['avg_latency']} ms")
        print(f"  ├─ P50 Latency: {read_stats['p50_latency']} ms")
        print(f"  └─ P95 Latency: {read_stats['p95_latency']} ms")
        
        time.sleep(2)
    
    # =============================================
    # Summary Comparison
    # =============================================
    print(f"\n{'='*70}")
    print("  CHAINCODE EXECUTION TIME COMPARISON")
    print(f"{'='*70}")
    
    print(f"\n  WRITE OPERATIONS:")
    print(f"  {'Chaincode':<18} | {'Complexity':<12} | {'Avg Latency':<12} | {'P95 Latency':<12} | {'Success':<8}")
    print(f"  {'-'*18}-+-{'-'*12}-+-{'-'*12}-+-{'-'*12}-+-{'-'*8}")
    
    for cc_key in CHAINCODES.keys():
        data = all_results[cc_key]
        stats = data["write_stats"]
        print(f"  {data['chaincode']:<18} | {data['complexity']:<12} | {stats['avg_latency']:>8.2f} ms | {stats['p95_latency']:>8.2f} ms | {stats['success_rate']:>6.1f}%")
    
    print(f"\n  READ OPERATIONS:")
    print(f"  {'Chaincode':<18} | {'Complexity':<12} | {'Avg Latency':<12} | {'P95 Latency':<12} | {'Success':<8}")
    print(f"  {'-'*18}-+-{'-'*12}-+-{'-'*12}-+-{'-'*12}-+-{'-'*8}")
    
    for cc_key in CHAINCODES.keys():
        data = all_results[cc_key]
        stats = data["read_stats"]
        print(f"  {data['chaincode']:<18} | {data['complexity']:<12} | {stats['avg_latency']:>8.2f} ms | {stats['p95_latency']:>8.2f} ms | {stats['success_rate']:>6.1f}%")
    
    # Analysis
    print(f"\n📊 KEY FINDINGS:")
    
    # Find fastest and slowest for writes
    write_latencies = [(k, all_results[k]["write_stats"]["avg_latency"]) for k in CHAINCODES.keys() if all_results[k]["write_stats"]["avg_latency"] > 0]
    if write_latencies:
        fastest_write = min(write_latencies, key=lambda x: x[1])
        slowest_write = max(write_latencies, key=lambda x: x[1])
        print(f"  • Fastest write: {fastest_write[0]} ({fastest_write[1]:.2f} ms)")
        print(f"  • Slowest write: {slowest_write[0]} ({slowest_write[1]:.2f} ms)")
        if fastest_write[1] > 0:
            print(f"  • Write latency range: {slowest_write[1]/fastest_write[1]:.2f}x difference")
    
    # Find fastest and slowest for reads
    read_latencies = [(k, all_results[k]["read_stats"]["avg_latency"]) for k in CHAINCODES.keys() if all_results[k]["read_stats"]["avg_latency"] > 0]
    if read_latencies:
        fastest_read = min(read_latencies, key=lambda x: x[1])
        slowest_read = max(read_latencies, key=lambda x: x[1])
        print(f"  • Fastest read: {fastest_read[0]} ({fastest_read[1]:.2f} ms)")
        print(f"  • Slowest read: {slowest_read[0]} ({slowest_read[1]:.2f} ms)")
    
    # Save results
    output = {
        "benchmark": "Chaincode Execution Time Comparison",
        "date": datetime.now().isoformat(),
        "network": "4 Organizations, 12 Peers",
        "channel": CHANNEL_NAME,
        "config": {
            "operations_per_chaincode": NUM_OPERATIONS,
            "concurrent_workers": CONCURRENT_WORKERS
        },
        "results": all_results,
        "analysis": {
            "fastest_write": fastest_write[0] if write_latencies else None,
            "fastest_write_latency": fastest_write[1] if write_latencies else 0,
            "slowest_write": slowest_write[0] if write_latencies else None,
            "slowest_write_latency": slowest_write[1] if write_latencies else 0,
            "fastest_read": fastest_read[0] if read_latencies else None,
            "fastest_read_latency": fastest_read[1] if read_latencies else 0,
            "slowest_read": slowest_read[0] if read_latencies else None,
            "slowest_read_latency": slowest_read[1] if read_latencies else 0
        }
    }
    
    output_file = f"{RESULTS_DIR}/chaincode_comparison_results.json"
    with open(output_file, "w") as f:
        json.dump(output, f, indent=2)
    
    print(f"\n✓ Results saved to: {output_file}")
    print("=" * 70)

if __name__ == "__main__":
    main()
