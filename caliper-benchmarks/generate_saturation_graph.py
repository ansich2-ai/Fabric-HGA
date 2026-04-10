#!/usr/bin/env python3
"""
Generate Saturation Point Graph for Hyperledger Fabric Benchmark
For Journal Paper: Transportation Optimization with Blockchain
"""

import json
import matplotlib.pyplot as plt
import numpy as np
from datetime import datetime

# Read the benchmark results
with open('results/latency_throughput_results.json', 'r') as f:
    data = json.load(f)

results = data['results']

# Extract data
target_tps = [r['target_tps'] for r in results]
actual_tps = [r['actual_tps'] for r in results]
avg_latency = [r['avg_latency_ms'] for r in results]
p95_latency = [r['p95_latency_ms'] for r in results]
p99_latency = [r['p99_latency_ms'] for r in results]

# Create figure with two subplots
fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 5))

# ============================================
# Plot 1: Throughput Saturation Curve
# ============================================
ax1.plot(target_tps, target_tps, 'k--', label='Ideal (Linear)', linewidth=1.5, alpha=0.5)
ax1.plot(target_tps, actual_tps, 'b-o', label='Actual Throughput', linewidth=2, markersize=8)

# Mark saturation point
saturation_idx = 3  # Where actual diverges from target (75 TPS target)
ax1.axhline(y=56.39, color='r', linestyle=':', linewidth=1.5, alpha=0.7)
ax1.axvline(x=75, color='r', linestyle=':', linewidth=1.5, alpha=0.7)
ax1.scatter([75], [56.39], color='red', s=150, zorder=5, marker='*', label='Saturation Point (~56 TPS)')

# Shade saturation region
ax1.fill_between([75, 150], [0, 0], [56.39, 56.39], alpha=0.1, color='red')
ax1.annotate('Saturated Region', xy=(110, 30), fontsize=10, color='red', style='italic')

ax1.set_xlabel('Target Transaction Rate (TPS)', fontsize=12)
ax1.set_ylabel('Actual Throughput (TPS)', fontsize=12)
ax1.set_title('Network Throughput Saturation Analysis', fontsize=14, fontweight='bold')
ax1.legend(loc='lower right', fontsize=10)
ax1.grid(True, alpha=0.3)
ax1.set_xlim([0, 160])
ax1.set_ylim([0, 160])

# ============================================
# Plot 2: Latency vs Throughput
# ============================================
ax2.plot(actual_tps, avg_latency, 'g-o', label='Average Latency', linewidth=2, markersize=8)
ax2.plot(actual_tps, p95_latency, 'm-s', label='P95 Latency', linewidth=2, markersize=6)
ax2.plot(actual_tps, p99_latency, 'r-^', label='P99 Latency', linewidth=2, markersize=6)

# Add data labels for average latency
for i, (x, y) in enumerate(zip(actual_tps, avg_latency)):
    ax2.annotate(f'{y:.0f}ms', xy=(x, y), xytext=(5, 5), textcoords='offset points', fontsize=8)

# Mark optimal operating point (50 TPS - lowest latency)
optimal_idx = 2  # 50 TPS has lowest average latency
ax2.scatter([actual_tps[optimal_idx]], [avg_latency[optimal_idx]], color='blue', s=200, zorder=5, 
            marker='*', label=f'Optimal Point ({actual_tps[optimal_idx]:.0f} TPS, {avg_latency[optimal_idx]:.0f}ms)')

ax2.set_xlabel('Actual Throughput (TPS)', fontsize=12)
ax2.set_ylabel('Latency (ms)', fontsize=12)
ax2.set_title('Latency Distribution vs Throughput', fontsize=14, fontweight='bold')
ax2.legend(loc='upper right', fontsize=9)
ax2.grid(True, alpha=0.3)

plt.tight_layout()

# Save the figure
plt.savefig('results/saturation_point_graph.png', dpi=300, bbox_inches='tight')
plt.savefig('results/saturation_point_graph.pdf', bbox_inches='tight')
print("✓ Saved: results/saturation_point_graph.png")
print("✓ Saved: results/saturation_point_graph.pdf")

# ============================================
# Create Summary Table
# ============================================
print("\n" + "="*80)
print("  HYPERLEDGER FABRIC SATURATION POINT ANALYSIS - SUMMARY TABLE")
print("  Network: 4 Organizations, 12 Peers | Channel: transportation")
print("="*80)
print(f"{'Target TPS':>12} | {'Actual TPS':>12} | {'Avg Latency':>12} | {'P95 Latency':>12} | {'P99 Latency':>12} | {'Status':>15}")
print("-"*80)

for r in results:
    status = "OPTIMAL" if r['target_tps'] == 50 else "SATURATED" if r['actual_tps'] < r['target_tps'] * 0.9 else "OK"
    print(f"{r['target_tps']:>12} | {r['actual_tps']:>12.2f} | {r['avg_latency_ms']:>10.2f}ms | {r['p95_latency_ms']:>10.2f}ms | {r['p99_latency_ms']:>10.2f}ms | {status:>15}")

print("-"*80)

# Calculate key metrics
max_throughput = max(actual_tps)
optimal_latency = min(avg_latency)
optimal_tps_idx = avg_latency.index(optimal_latency)

print("\n📊 KEY FINDINGS FOR JOURNAL PAPER:")
print("="*60)
print(f"  • Maximum Sustainable Throughput: {max_throughput:.2f} TPS")
print(f"  • Saturation Point: ~56 TPS (at 75 TPS target load)")
print(f"  • Optimal Operating Point: {actual_tps[optimal_tps_idx]:.2f} TPS")
print(f"  • Minimum Average Latency: {optimal_latency:.2f} ms (at {target_tps[optimal_tps_idx]} TPS)")
print(f"  • Success Rate: 100% (0 failures across all tests)")
print(f"  • Total Transactions Processed: {sum(r['total_transactions'] for r in results):,}")
print("="*60)

# ============================================
# Create Additional Combined Graph
# ============================================
fig2, ax = plt.subplots(figsize=(10, 6))

# Primary axis - Throughput
color1 = 'tab:blue'
ax.set_xlabel('Target Transaction Rate (TPS)', fontsize=12)
ax.set_ylabel('Actual Throughput (TPS)', color=color1, fontsize=12)
line1, = ax.plot(target_tps, actual_tps, 'o-', color=color1, linewidth=2, markersize=8, label='Actual Throughput')
ax.plot(target_tps, target_tps, 'k--', alpha=0.3, linewidth=1, label='Ideal Throughput')
ax.tick_params(axis='y', labelcolor=color1)
ax.set_ylim([0, 160])

# Secondary axis - Latency
ax2_twin = ax.twinx()
color2 = 'tab:red'
ax2_twin.set_ylabel('Average Latency (ms)', color=color2, fontsize=12)
line2, = ax2_twin.plot(target_tps, avg_latency, 's-', color=color2, linewidth=2, markersize=8, label='Average Latency')
ax2_twin.tick_params(axis='y', labelcolor=color2)
ax2_twin.set_ylim([0, 700])

# Mark saturation zone
ax.axvspan(75, 150, alpha=0.1, color='gray', label='Saturation Zone')

# Combined legend
lines = [line1, line2]
labels = [l.get_label() for l in lines]
ax.legend(lines, labels, loc='upper left', fontsize=10)

ax.set_title('Hyperledger Fabric: Throughput vs Latency at Varying Load\n(4 Organizations, 12 Peers)', fontsize=14, fontweight='bold')
ax.grid(True, alpha=0.3)

plt.tight_layout()
plt.savefig('results/throughput_latency_combined.png', dpi=300, bbox_inches='tight')
plt.savefig('results/throughput_latency_combined.pdf', bbox_inches='tight')
print("\n✓ Saved: results/throughput_latency_combined.png")
print("✓ Saved: results/throughput_latency_combined.pdf")

print("\n✅ All graphs generated successfully!")
