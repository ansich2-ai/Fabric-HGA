#!/usr/bin/env python3
"""
Visualization for Benchmark Test 3: Multi-Organization Endorsement Latency
Generates publication-quality graphs for journal paper
"""

import json
import matplotlib.pyplot as plt
import numpy as np
from datetime import datetime

# Load results
with open("results/endorsement_latency_results.json", "r") as f:
    data = json.load(f)

results = data["results"]
analysis = data["analysis"]

# Extract data
configs = ["2-Org", "3-Org", "4-Org"]
avg_latencies = [results[c]["stats"]["avg_latency"] for c in configs]
p50_latencies = [results[c]["stats"]["p50_latency"] for c in configs]
p95_latencies = [results[c]["stats"]["p95_latency"] for c in configs]
p99_latencies = [results[c]["stats"]["p99_latency"] for c in configs]
min_latencies = [results[c]["stats"]["min_latency"] for c in configs]
max_latencies = [results[c]["stats"]["max_latency"] for c in configs]
throughputs = [results[c]["stats"]["throughput"] for c in configs]
std_devs = [results[c]["stats"]["std_dev"] for c in configs]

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
# Plot 1: Average Latency with Error Bars
# ===============================================
ax1 = fig.add_subplot(2, 2, 1)

x = np.arange(len(configs))
colors = ['#3498DB', '#E67E22', '#E74C3C']
bars = ax1.bar(x, avg_latencies, color=colors, edgecolor='black', width=0.6, yerr=std_devs, capsize=5)

ax1.set_ylabel('Average Latency (ms)', fontweight='bold')
ax1.set_xlabel('Endorsement Configuration', fontweight='bold')
ax1.set_title('Average Latency by Endorser Count', fontweight='bold')
ax1.set_xticks(x)
ax1.set_xticklabels(configs)
ax1.grid(True, alpha=0.3, axis='y')

# Add value labels
for bar, val in zip(bars, avg_latencies):
    ax1.annotate(f'{val:.1f}', xy=(bar.get_x() + bar.get_width()/2, bar.get_height()),
                xytext=(0, 5), textcoords="offset points", ha='center', fontsize=11, fontweight='bold')

# Add trend line
z = np.polyfit(range(len(configs)), avg_latencies, 1)
p = np.poly1d(z)
ax1.plot(x, p(x), "r--", alpha=0.7, linewidth=2, label=f'Trend (+{z[0]:.1f} ms/org)')
ax1.legend()

# ===============================================
# Plot 2: Latency Percentile Comparison
# ===============================================
ax2 = fig.add_subplot(2, 2, 2)

width = 0.2
x = np.arange(len(configs))

bars1 = ax2.bar(x - width*1.5, min_latencies, width, label='Min', color='#2ECC71', edgecolor='black')
bars2 = ax2.bar(x - width*0.5, p50_latencies, width, label='P50', color='#3498DB', edgecolor='black')
bars3 = ax2.bar(x + width*0.5, p95_latencies, width, label='P95', color='#E67E22', edgecolor='black')
bars4 = ax2.bar(x + width*1.5, max_latencies, width, label='Max', color='#E74C3C', edgecolor='black')

ax2.set_ylabel('Latency (ms)', fontweight='bold')
ax2.set_xlabel('Endorsement Configuration', fontweight='bold')
ax2.set_title('Latency Distribution by Percentile', fontweight='bold')
ax2.set_xticks(x)
ax2.set_xticklabels(configs)
ax2.legend(loc='upper left')
ax2.grid(True, alpha=0.3, axis='y')

# ===============================================
# Plot 3: Throughput Comparison
# ===============================================
ax3 = fig.add_subplot(2, 2, 3)

bars = ax3.bar(x, throughputs, color=colors, edgecolor='black', width=0.6)
ax3.set_ylabel('Throughput (ops/sec)', fontweight='bold')
ax3.set_xlabel('Endorsement Configuration', fontweight='bold')
ax3.set_title('Throughput by Endorser Count', fontweight='bold')
ax3.set_xticks(x)
ax3.set_xticklabels(configs)
ax3.grid(True, alpha=0.3, axis='y')

# Add value labels
for bar, val in zip(bars, throughputs):
    ax3.annotate(f'{val:.2f}', xy=(bar.get_x() + bar.get_width()/2, bar.get_height()),
                xytext=(0, 5), textcoords="offset points", ha='center', fontsize=11, fontweight='bold')

# Calculate throughput decrease
throughput_decrease = ((throughputs[0] - throughputs[2]) / throughputs[0]) * 100
ax3.annotate(f'Throughput decreases\n{throughput_decrease:.1f}% from 2→4 Orgs', 
            xy=(1, min(throughputs)*0.95), fontsize=10, ha='center',
            bbox=dict(boxstyle='round', facecolor='lightyellow', alpha=0.8))

# ===============================================
# Plot 4: Summary Table & Analysis
# ===============================================
ax4 = fig.add_subplot(2, 2, 4)
ax4.axis('off')

# Create summary table
table_data = [
    ['Metric', '2-Org', '3-Org', '4-Org', 'Change (2→4)'],
    ['Avg Latency (ms)', f'{avg_latencies[0]:.2f}', f'{avg_latencies[1]:.2f}', f'{avg_latencies[2]:.2f}', 
     f'+{avg_latencies[2]-avg_latencies[0]:.2f}'],
    ['P50 Latency (ms)', f'{p50_latencies[0]:.2f}', f'{p50_latencies[1]:.2f}', f'{p50_latencies[2]:.2f}',
     f'+{p50_latencies[2]-p50_latencies[0]:.2f}'],
    ['P95 Latency (ms)', f'{p95_latencies[0]:.2f}', f'{p95_latencies[1]:.2f}', f'{p95_latencies[2]:.2f}',
     f'+{p95_latencies[2]-p95_latencies[0]:.2f}'],
    ['Throughput (ops/s)', f'{throughputs[0]:.2f}', f'{throughputs[1]:.2f}', f'{throughputs[2]:.2f}',
     f'{throughputs[2]-throughputs[0]:.2f}'],
    ['Std Dev (ms)', f'{std_devs[0]:.2f}', f'{std_devs[1]:.2f}', f'{std_devs[2]:.2f}', '-'],
]

# Create table
table = ax4.table(cellText=table_data, loc='center', cellLoc='center',
                  colWidths=[0.3, 0.15, 0.15, 0.15, 0.25])
table.auto_set_font_size(False)
table.set_fontsize(10)
table.scale(1.2, 1.8)

# Style header row
for i in range(5):
    table[(0, i)].set_facecolor('#3498DB')
    table[(0, i)].set_text_props(color='white', fontweight='bold')

# Style data rows with alternating colors
for i in range(1, len(table_data)):
    for j in range(5):
        if i % 2 == 0:
            table[(i, j)].set_facecolor('#ECF0F1')
        else:
            table[(i, j)].set_facecolor('white')

ax4.set_title('Performance Summary', fontweight='bold', y=0.95)

# Add key finding annotation
key_finding = f"Key Finding: Each additional endorsing organization\nadds approximately {analysis['avg_latency_per_endorser']:.1f} ms to transaction latency"
ax4.text(0.5, 0.15, key_finding, transform=ax4.transAxes, fontsize=11, ha='center',
         bbox=dict(boxstyle='round', facecolor='lightyellow', alpha=0.9))

# Add footer
fig.text(0.5, 0.01, 
         f"Test Configuration: {data['network']} | Channel: {data['channel']} | "
         f"Chaincode: {data['chaincode']} | Operations: {data['config']['operations_per_config']} per config | "
         f"Date: {data['date'][:10]}", 
         ha='center', fontsize=9, style='italic')

plt.suptitle('Benchmark Test 3: Multi-Organization Endorsement Latency\nHyperledger Fabric Transportation Network', 
             fontsize=14, fontweight='bold', y=0.98)
plt.tight_layout(rect=[0, 0.03, 1, 0.95])

# Save figures
plt.savefig('results/endorsement_latency_comparison.png', dpi=300, bbox_inches='tight', facecolor='white')
plt.savefig('results/endorsement_latency_comparison.pdf', dpi=300, bbox_inches='tight', facecolor='white')
print("✓ Saved: results/endorsement_latency_comparison.png")
print("✓ Saved: results/endorsement_latency_comparison.pdf")

# Create focused figure for paper - line chart showing latency increase
fig2, ax = plt.subplots(figsize=(8, 6))

num_endorsers = [2, 3, 4]

# Plot average latency line
ax.plot(num_endorsers, avg_latencies, 'bo-', markersize=12, linewidth=2.5, label='Average Latency')
ax.fill_between(num_endorsers, 
                [a - s for a, s in zip(avg_latencies, std_devs)],
                [a + s for a, s in zip(avg_latencies, std_devs)],
                alpha=0.2, color='blue', label='±1 Std Dev')

# Plot P95 latency line
ax.plot(num_endorsers, p95_latencies, 'rs--', markersize=10, linewidth=2, label='P95 Latency')

ax.set_xlabel('Number of Endorsing Organizations', fontweight='bold', fontsize=12)
ax.set_ylabel('Latency (ms)', fontweight='bold', fontsize=12)
ax.set_title('Transaction Latency vs. Number of Endorsers\nHyperledger Fabric (4 Organizations Available)', fontweight='bold', fontsize=14)
ax.set_xticks(num_endorsers)
ax.legend(loc='upper left')
ax.grid(True, alpha=0.3)

# Add annotation with key metric
latency_per_endorser = analysis['avg_latency_per_endorser']
ax.annotate(f'~{latency_per_endorser:.1f} ms per\nadditional endorser', 
            xy=(3, avg_latencies[1]), xytext=(3.3, avg_latencies[1]-15),
            fontsize=10, ha='left',
            arrowprops=dict(arrowstyle='->', color='gray'),
            bbox=dict(boxstyle='round', facecolor='lightyellow', alpha=0.8))

# Add value labels
for i, (x, y) in enumerate(zip(num_endorsers, avg_latencies)):
    ax.annotate(f'{y:.1f} ms', xy=(x, y), xytext=(0, 10), textcoords="offset points", 
               ha='center', fontsize=10, fontweight='bold')

plt.tight_layout()
plt.savefig('results/endorsement_latency_trend.png', dpi=300, bbox_inches='tight', facecolor='white')
plt.savefig('results/endorsement_latency_trend.pdf', dpi=300, bbox_inches='tight', facecolor='white')
print("✓ Saved: results/endorsement_latency_trend.png")
print("✓ Saved: results/endorsement_latency_trend.pdf")

print("\n📊 All visualizations generated successfully!")
