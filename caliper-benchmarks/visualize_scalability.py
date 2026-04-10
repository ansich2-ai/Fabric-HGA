#!/usr/bin/env python3
"""
Visualization for Benchmark Test 4: Transaction Throughput Scalability
Generates publication-quality graphs for journal paper
"""

import json
import matplotlib.pyplot as plt
import numpy as np
from datetime import datetime

# Load results
with open("results/scalability_results.json", "r") as f:
    data = json.load(f)

results = data["results"]
analysis = data["analysis"]

# Extract data
concurrency_levels = sorted([int(k) for k in results.keys()])
actual_tps = [results[str(c)]["stats"]["actual_tps"] for c in concurrency_levels]
avg_latencies = [results[str(c)]["stats"]["avg_latency"] for c in concurrency_levels]
p95_latencies = [results[str(c)]["stats"]["p95_latency"] for c in concurrency_levels]
p99_latencies = [results[str(c)]["stats"]["p99_latency"] for c in concurrency_levels]
success_rates = [results[str(c)]["stats"]["success_rate"] for c in concurrency_levels]

# Calculate efficiency
efficiency = [tps/c for tps, c in zip(actual_tps, concurrency_levels)]

# Set publication-quality style
plt.style.use('seaborn-v0_8-whitegrid')
plt.rcParams.update({
    'font.family': 'DejaVu Sans',
    'font.size': 11,
    'axes.labelsize': 12,
    'axes.titlesize': 14,
    'xtick.labelsize': 10,
    'ytick.labelsize': 10,
    'legend.fontsize': 10,
    'figure.titlesize': 14,
    'figure.dpi': 150
})

# Create figure with 2x2 subplots
fig = plt.figure(figsize=(14, 10))

# ===============================================
# Plot 1: Throughput vs Concurrency
# ===============================================
ax1 = fig.add_subplot(2, 2, 1)

ax1.plot(concurrency_levels, actual_tps, 'bo-', markersize=10, linewidth=2.5, label='Actual TPS')
ax1.axhline(y=analysis["max_tps"], color='r', linestyle='--', alpha=0.7, label=f'Max TPS: {analysis["max_tps"]:.1f}')

# Mark optimal point
optimal_idx = actual_tps.index(max(actual_tps))
ax1.scatter([concurrency_levels[optimal_idx]], [max(actual_tps)], 
            color='red', s=200, zorder=5, marker='*', label=f'Optimal: {concurrency_levels[optimal_idx]} workers')

ax1.set_xlabel('Concurrent Workers', fontweight='bold')
ax1.set_ylabel('Throughput (TPS)', fontweight='bold')
ax1.set_title('Throughput Scalability', fontweight='bold')
ax1.legend(loc='lower right')
ax1.grid(True, alpha=0.3)
ax1.set_xticks(concurrency_levels)

# Add value labels
for i, (x, y) in enumerate(zip(concurrency_levels, actual_tps)):
    ax1.annotate(f'{y:.1f}', xy=(x, y), xytext=(0, 8), textcoords="offset points", 
                ha='center', fontsize=9, fontweight='bold')

# ===============================================
# Plot 2: Latency vs Concurrency
# ===============================================
ax2 = fig.add_subplot(2, 2, 2)

ax2.plot(concurrency_levels, avg_latencies, 'go-', markersize=8, linewidth=2, label='Avg Latency')
ax2.plot(concurrency_levels, p95_latencies, 'rs--', markersize=8, linewidth=2, label='P95 Latency')
ax2.plot(concurrency_levels, p99_latencies, 'm^:', markersize=8, linewidth=2, label='P99 Latency')

ax2.set_xlabel('Concurrent Workers', fontweight='bold')
ax2.set_ylabel('Latency (ms)', fontweight='bold')
ax2.set_title('Latency vs Concurrency', fontweight='bold')
ax2.legend(loc='upper left')
ax2.grid(True, alpha=0.3)
ax2.set_xticks(concurrency_levels)

# ===============================================
# Plot 3: Throughput vs Latency (Trade-off curve)
# ===============================================
ax3 = fig.add_subplot(2, 2, 3)

# Create scatter with color gradient
colors = plt.cm.RdYlGn_r(np.linspace(0, 1, len(concurrency_levels)))
scatter = ax3.scatter(avg_latencies, actual_tps, c=concurrency_levels, cmap='RdYlGn_r', 
                      s=150, edgecolors='black', linewidth=1.5)

# Add labels for each point
for i, (lat, tps, conc) in enumerate(zip(avg_latencies, actual_tps, concurrency_levels)):
    ax3.annotate(f'{conc}', xy=(lat, tps), xytext=(5, 5), textcoords="offset points", 
                fontsize=10, fontweight='bold')

# Connect points with line
ax3.plot(avg_latencies, actual_tps, 'k--', alpha=0.3, linewidth=1)

ax3.set_xlabel('Average Latency (ms)', fontweight='bold')
ax3.set_ylabel('Throughput (TPS)', fontweight='bold')
ax3.set_title('Throughput-Latency Trade-off', fontweight='bold')
ax3.grid(True, alpha=0.3)

# Add colorbar
cbar = plt.colorbar(scatter, ax=ax3)
cbar.set_label('Concurrent Workers', fontweight='bold')

# Mark optimal operating region
ax3.axvspan(avg_latencies[optimal_idx]-30, avg_latencies[optimal_idx]+30, 
            alpha=0.2, color='green', label='Optimal Region')

# ===============================================
# Plot 4: Efficiency Analysis
# ===============================================
ax4 = fig.add_subplot(2, 2, 4)

# Bar chart for efficiency
bars = ax4.bar(range(len(concurrency_levels)), efficiency, color=plt.cm.Blues(np.linspace(0.3, 0.9, len(concurrency_levels))),
               edgecolor='black', width=0.6)

ax4.set_xlabel('Concurrent Workers', fontweight='bold')
ax4.set_ylabel('Efficiency (TPS/Worker)', fontweight='bold')
ax4.set_title('Scalability Efficiency', fontweight='bold')
ax4.set_xticks(range(len(concurrency_levels)))
ax4.set_xticklabels(concurrency_levels)
ax4.grid(True, alpha=0.3, axis='y')

# Add value labels
for bar, val in zip(bars, efficiency):
    ax4.annotate(f'{val:.2f}', xy=(bar.get_x() + bar.get_width()/2, bar.get_height()),
                xytext=(0, 5), textcoords="offset points", ha='center', fontsize=9, fontweight='bold')

# Add annotation
ax4.annotate('Efficiency decreases\nwith higher concurrency\n(diminishing returns)', 
            xy=(4, efficiency[0]*0.4), fontsize=10, ha='center',
            bbox=dict(boxstyle='round', facecolor='lightyellow', alpha=0.8))

# Add footer
fig.text(0.5, 0.01, 
         f"Test Configuration: {data['network']} | Channel: {data['channel']} | "
         f"Chaincode: {data['chaincode']} | {data['config']['operations_per_test']} ops/test | "
         f"Date: {data['date'][:10]}", 
         ha='center', fontsize=9, style='italic')

plt.suptitle('Benchmark Test 4: Transaction Throughput Scalability\nHyperledger Fabric Transportation Network', 
             fontsize=14, fontweight='bold', y=0.98)
plt.tight_layout(rect=[0, 0.03, 1, 0.95])

# Save figures
plt.savefig('results/scalability_analysis.png', dpi=300, bbox_inches='tight', facecolor='white')
plt.savefig('results/scalability_analysis.pdf', dpi=300, bbox_inches='tight', facecolor='white')
print("✓ Saved: results/scalability_analysis.png")
print("✓ Saved: results/scalability_analysis.pdf")

# ===============================================
# Create focused figure for paper
# ===============================================
fig2, (ax_left, ax_right) = plt.subplots(1, 2, figsize=(12, 5))

# Left: TPS and Latency on same plot with dual y-axis
ax_left.plot(concurrency_levels, actual_tps, 'b-o', markersize=10, linewidth=2.5, label='Throughput (TPS)')
ax_left.set_xlabel('Concurrent Workers', fontweight='bold', fontsize=12)
ax_left.set_ylabel('Throughput (TPS)', fontweight='bold', fontsize=12, color='blue')
ax_left.tick_params(axis='y', labelcolor='blue')
ax_left.set_xticks(concurrency_levels)

# Mark saturation point
ax_left.axhline(y=analysis["max_tps"], color='blue', linestyle='--', alpha=0.5)
ax_left.scatter([concurrency_levels[optimal_idx]], [max(actual_tps)], 
               color='red', s=200, zorder=5, marker='*')

# Second y-axis for latency
ax_left2 = ax_left.twinx()
ax_left2.plot(concurrency_levels, avg_latencies, 'r-s', markersize=8, linewidth=2, label='Avg Latency')
ax_left2.set_ylabel('Average Latency (ms)', fontweight='bold', fontsize=12, color='red')
ax_left2.tick_params(axis='y', labelcolor='red')

ax_left.set_title('Throughput & Latency vs Concurrency', fontweight='bold', fontsize=13)
ax_left.grid(True, alpha=0.3)

# Combined legend
lines1, labels1 = ax_left.get_legend_handles_labels()
lines2, labels2 = ax_left2.get_legend_handles_labels()
ax_left.legend(lines1 + lines2, labels1 + labels2, loc='center right')

# Right: Throughput-Latency trade-off
ax_right.scatter(avg_latencies, actual_tps, c=concurrency_levels, cmap='coolwarm', 
                s=200, edgecolors='black', linewidth=2)
ax_right.plot(avg_latencies, actual_tps, 'k--', alpha=0.4, linewidth=1)

for i, (lat, tps, conc) in enumerate(zip(avg_latencies, actual_tps, concurrency_levels)):
    ax_right.annotate(f'{conc}w', xy=(lat, tps), xytext=(8, 0), textcoords="offset points", 
                fontsize=10, fontweight='bold')

ax_right.set_xlabel('Average Latency (ms)', fontweight='bold', fontsize=12)
ax_right.set_ylabel('Throughput (TPS)', fontweight='bold', fontsize=12)
ax_right.set_title('Throughput-Latency Trade-off Curve', fontweight='bold', fontsize=13)
ax_right.grid(True, alpha=0.3)

# Add optimal region annotation
ax_right.annotate(f'Optimal: {analysis["optimal_concurrency"]} workers\n'
                  f'TPS: {analysis["max_tps"]:.1f}, Latency: {avg_latencies[optimal_idx]:.0f}ms',
                  xy=(avg_latencies[optimal_idx], analysis["max_tps"]),
                  xytext=(avg_latencies[optimal_idx]+80, analysis["max_tps"]-10),
                  fontsize=10, ha='left',
                  arrowprops=dict(arrowstyle='->', color='red', lw=2),
                  bbox=dict(boxstyle='round', facecolor='lightyellow', alpha=0.9))

plt.tight_layout()
plt.savefig('results/scalability_focused.png', dpi=300, bbox_inches='tight', facecolor='white')
plt.savefig('results/scalability_focused.pdf', dpi=300, bbox_inches='tight', facecolor='white')
print("✓ Saved: results/scalability_focused.png")
print("✓ Saved: results/scalability_focused.pdf")

print("\n📊 All visualizations generated successfully!")
