#!/usr/bin/env python3
"""
Visualization for Benchmark Test 2: Read vs Write Performance
Generates publication-quality graphs for journal paper
"""

import json
import matplotlib.pyplot as plt
import numpy as np
from datetime import datetime

# Load results
with open("results/read_write_results.json", "r") as f:
    data = json.load(f)

write_stats = data["write_stats"]
read_stats = data["read_stats"]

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
# Plot 1: Latency Comparison Bar Chart
# ===============================================
ax1 = fig.add_subplot(2, 2, 1)

categories = ['Avg', 'Min', 'Max', 'P50', 'P95', 'P99']
write_latencies = [write_stats['avg_latency'], write_stats['min_latency'], write_stats['max_latency'],
                   write_stats['p50_latency'], write_stats['p95_latency'], write_stats['p99_latency']]
read_latencies = [read_stats['avg_latency'], read_stats['min_latency'], read_stats['max_latency'],
                  read_stats['p50_latency'], read_stats['p95_latency'], read_stats['p99_latency']]

x = np.arange(len(categories))
width = 0.35

bars1 = ax1.bar(x - width/2, write_latencies, width, label='Write (Invoke)', color='#E74C3C', edgecolor='black')
bars2 = ax1.bar(x + width/2, read_latencies, width, label='Read (Query)', color='#27AE60', edgecolor='black')

ax1.set_ylabel('Latency (ms)', fontweight='bold')
ax1.set_xlabel('Percentile', fontweight='bold')
ax1.set_title('Latency Distribution: Read vs Write', fontweight='bold')
ax1.set_xticks(x)
ax1.set_xticklabels(categories)
ax1.legend()
ax1.grid(True, alpha=0.3)

# Add value labels on bars
for bar in bars1:
    height = bar.get_height()
    ax1.annotate(f'{height:.1f}', xy=(bar.get_x() + bar.get_width()/2, height),
                xytext=(0, 3), textcoords="offset points", ha='center', va='bottom', fontsize=8)
for bar in bars2:
    height = bar.get_height()
    ax1.annotate(f'{height:.1f}', xy=(bar.get_x() + bar.get_width()/2, height),
                xytext=(0, 3), textcoords="offset points", ha='center', va='bottom', fontsize=8)

# ===============================================
# Plot 2: Throughput Comparison
# ===============================================
ax2 = fig.add_subplot(2, 2, 2)

operations = ['Write (Invoke)', 'Read (Query)']
throughputs = [write_stats['throughput'], read_stats['throughput']]
colors = ['#E74C3C', '#27AE60']

bars = ax2.bar(operations, throughputs, color=colors, edgecolor='black', width=0.5)
ax2.set_ylabel('Throughput (ops/sec)', fontweight='bold')
ax2.set_title('Throughput Comparison', fontweight='bold')
ax2.grid(True, alpha=0.3, axis='y')

# Add value labels
for bar, val in zip(bars, throughputs):
    ax2.annotate(f'{val:.2f}', xy=(bar.get_x() + bar.get_width()/2, bar.get_height()),
                xytext=(0, 5), textcoords="offset points", ha='center', fontsize=12, fontweight='bold')

# Add speedup annotation
speedup = read_stats['throughput'] / write_stats['throughput']
ax2.annotate(f'Read is {speedup:.2f}x faster', 
            xy=(0.5, max(throughputs)*0.85), fontsize=11, ha='center',
            bbox=dict(boxstyle='round', facecolor='yellow', alpha=0.7))

# ===============================================
# Plot 3: Average Latency Pie Chart
# ===============================================
ax3 = fig.add_subplot(2, 2, 3)

# Show breakdown of where write time goes
write_latency = write_stats['avg_latency']
read_latency = read_stats['avg_latency']
consensus_overhead = write_latency - read_latency

sizes = [read_latency, consensus_overhead]
labels = [f'Local Query\n({read_latency:.1f} ms)', 
          f'Consensus/Ordering\n({consensus_overhead:.1f} ms)']
colors_pie = ['#27AE60', '#E74C3C']
explode = (0, 0.05)

wedges, texts, autotexts = ax3.pie(sizes, explode=explode, labels=labels, colors=colors_pie, 
                                    autopct='%1.1f%%', shadow=True, startangle=90,
                                    textprops={'fontsize': 10})
ax3.set_title('Write Latency Breakdown\n(Consensus Overhead Analysis)', fontweight='bold')

# ===============================================
# Plot 4: Summary Metrics Table
# ===============================================
ax4 = fig.add_subplot(2, 2, 4)
ax4.axis('off')

# Create summary table
table_data = [
    ['Metric', 'Write', 'Read', 'Difference'],
    ['Avg Latency (ms)', f'{write_stats["avg_latency"]:.2f}', f'{read_stats["avg_latency"]:.2f}', 
     f'-{write_stats["avg_latency"] - read_stats["avg_latency"]:.2f} ms'],
    ['P95 Latency (ms)', f'{write_stats["p95_latency"]:.2f}', f'{read_stats["p95_latency"]:.2f}',
     f'-{write_stats["p95_latency"] - read_stats["p95_latency"]:.2f} ms'],
    ['Throughput (ops/s)', f'{write_stats["throughput"]:.2f}', f'{read_stats["throughput"]:.2f}',
     f'+{read_stats["throughput"] - write_stats["throughput"]:.2f}'],
    ['Success Rate', f'{write_stats["successful"]/write_stats["count"]*100:.0f}%', 
     f'{read_stats["successful"]/read_stats["count"]*100:.0f}%', 'Same'],
    ['Operations', f'{write_stats["count"]}', f'{read_stats["count"]}', '-']
]

# Create table
table = ax4.table(cellText=table_data, loc='center', cellLoc='center',
                  colWidths=[0.35, 0.2, 0.2, 0.25])
table.auto_set_font_size(False)
table.set_fontsize(10)
table.scale(1.2, 1.8)

# Style header row
for i in range(4):
    table[(0, i)].set_facecolor('#3498DB')
    table[(0, i)].set_text_props(color='white', fontweight='bold')

# Style data rows with alternating colors
for i in range(1, len(table_data)):
    for j in range(4):
        if i % 2 == 0:
            table[(i, j)].set_facecolor('#ECF0F1')
        else:
            table[(i, j)].set_facecolor('white')

ax4.set_title('Performance Summary', fontweight='bold', y=0.95)

# Add footer with test configuration
fig.text(0.5, 0.01, 
         f"Test Configuration: {data['network']} | Channel: {data['channel']} | "
         f"Chaincode: {data['chaincode']} | Workers: {data['config']['concurrent_workers']} | "
         f"Date: {data['date'][:10]}", 
         ha='center', fontsize=9, style='italic')

plt.suptitle('Benchmark Test 2: Read vs Write Performance\nHyperledger Fabric Transportation Network', 
             fontsize=14, fontweight='bold', y=0.98)
plt.tight_layout(rect=[0, 0.03, 1, 0.95])

# Save figures
plt.savefig('results/read_write_comparison.png', dpi=300, bbox_inches='tight', facecolor='white')
plt.savefig('results/read_write_comparison.pdf', dpi=300, bbox_inches='tight', facecolor='white')
print("✓ Saved: results/read_write_comparison.png")
print("✓ Saved: results/read_write_comparison.pdf")

# Create additional focused figure for paper - just latency comparison
fig2, ax = plt.subplots(figsize=(8, 6))

categories = ['Average', 'P50', 'P95', 'P99']
write_lat = [write_stats['avg_latency'], write_stats['p50_latency'], 
             write_stats['p95_latency'], write_stats['p99_latency']]
read_lat = [read_stats['avg_latency'], read_stats['p50_latency'], 
            read_stats['p95_latency'], read_stats['p99_latency']]

x = np.arange(len(categories))
width = 0.35

bars1 = ax.bar(x - width/2, write_lat, width, label='Write (Invoke)', color='#E74C3C', edgecolor='black')
bars2 = ax.bar(x + width/2, read_lat, width, label='Read (Query)', color='#27AE60', edgecolor='black')

ax.set_ylabel('Latency (ms)', fontweight='bold', fontsize=12)
ax.set_xlabel('Percentile', fontweight='bold', fontsize=12)
ax.set_title('Read vs Write Latency Comparison\nHyperledger Fabric (4 Organizations)', fontweight='bold', fontsize=14)
ax.set_xticks(x)
ax.set_xticklabels(categories)
ax.legend(loc='upper left')
ax.grid(True, alpha=0.3)
ax.set_ylim(0, max(max(write_lat), max(read_lat)) * 1.2)

# Add value labels
for bar in bars1:
    height = bar.get_height()
    ax.annotate(f'{height:.1f}', xy=(bar.get_x() + bar.get_width()/2, height),
               xytext=(0, 3), textcoords="offset points", ha='center', va='bottom', fontsize=10)
for bar in bars2:
    height = bar.get_height()
    ax.annotate(f'{height:.1f}', xy=(bar.get_x() + bar.get_width()/2, height),
               xytext=(0, 3), textcoords="offset points", ha='center', va='bottom', fontsize=10)

# Add annotation box
textstr = f'Write Avg: {write_stats["avg_latency"]:.2f} ms\nRead Avg: {read_stats["avg_latency"]:.2f} ms\nSpeedup: {speedup:.2f}x'
props = dict(boxstyle='round', facecolor='lightyellow', alpha=0.8)
ax.text(0.97, 0.97, textstr, transform=ax.transAxes, fontsize=10,
        verticalalignment='top', horizontalalignment='right', bbox=props)

plt.tight_layout()
plt.savefig('results/read_write_latency_focused.png', dpi=300, bbox_inches='tight', facecolor='white')
plt.savefig('results/read_write_latency_focused.pdf', dpi=300, bbox_inches='tight', facecolor='white')
print("✓ Saved: results/read_write_latency_focused.png")
print("✓ Saved: results/read_write_latency_focused.pdf")

print("\n📊 All visualizations generated successfully!")
