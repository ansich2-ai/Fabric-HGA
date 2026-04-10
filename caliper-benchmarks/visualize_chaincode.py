#!/usr/bin/env python3
"""
Visualization for Benchmark Test 5: Chaincode Execution Time Comparison
Generates publication-quality graphs for journal paper
"""

import json
import matplotlib.pyplot as plt
import numpy as np
from datetime import datetime

# Load results
with open("results/chaincode_comparison_results.json", "r") as f:
    data = json.load(f)

results = data["results"]

# Extract data
chaincodes = list(results.keys())
chaincode_names = [results[cc]["chaincode"] for cc in chaincodes]
complexities = [results[cc]["complexity"] for cc in chaincodes]
write_latencies = [results[cc]["write_stats"]["avg_latency"] for cc in chaincodes]
write_p95 = [results[cc]["write_stats"]["p95_latency"] for cc in chaincodes]
read_latencies = [results[cc]["read_stats"]["avg_latency"] for cc in chaincodes]
read_p95 = [results[cc]["read_stats"]["p95_latency"] for cc in chaincodes]
write_success = [results[cc]["write_stats"]["success_rate"] for cc in chaincodes]
read_success = [results[cc]["read_stats"]["success_rate"] for cc in chaincodes]

# Set publication-quality style
plt.style.use('seaborn-v0_8-whitegrid')
plt.rcParams.update({
    'font.family': 'DejaVu Sans',
    'font.size': 11,
    'axes.labelsize': 12,
    'axes.titlesize': 14,
    'xtick.labelsize': 9,
    'ytick.labelsize': 10,
    'legend.fontsize': 10,
    'figure.titlesize': 14,
    'figure.dpi': 150
})

# Create figure with 2x2 subplots
fig = plt.figure(figsize=(14, 10))

# ===============================================
# Plot 1: Write Latency Comparison
# ===============================================
ax1 = fig.add_subplot(2, 2, 1)

x = np.arange(len(chaincodes))
width = 0.35

# Color based on success rate
write_colors = ['#27AE60' if ws == 100 else '#E74C3C' for ws in write_success]

bars1 = ax1.bar(x - width/2, write_latencies, width, label='Avg Latency', color=write_colors, edgecolor='black')
bars2 = ax1.bar(x + width/2, write_p95, width, label='P95 Latency', color='#3498DB', edgecolor='black', alpha=0.7)

ax1.set_ylabel('Latency (ms)', fontweight='bold')
ax1.set_xlabel('Chaincode', fontweight='bold')
ax1.set_title('Write (Invoke) Latency by Chaincode', fontweight='bold')
ax1.set_xticks(x)
ax1.set_xticklabels(chaincode_names, rotation=15, ha='right')
ax1.legend()
ax1.grid(True, alpha=0.3, axis='y')

# Add value labels (only for successful)
for i, (bar, val, success) in enumerate(zip(bars1, write_latencies, write_success)):
    if success == 100:
        ax1.annotate(f'{val:.1f}', xy=(bar.get_x() + bar.get_width()/2, bar.get_height()),
                    xytext=(0, 5), textcoords="offset points", ha='center', fontsize=9, fontweight='bold')
    else:
        ax1.annotate('N/A', xy=(bar.get_x() + bar.get_width()/2, 5),
                    ha='center', fontsize=9, color='red')

# ===============================================
# Plot 2: Read Latency Comparison
# ===============================================
ax2 = fig.add_subplot(2, 2, 2)

read_colors = ['#27AE60' if rs == 100 else '#E74C3C' for rs in read_success]

bars1 = ax2.bar(x - width/2, read_latencies, width, label='Avg Latency', color=read_colors, edgecolor='black')
bars2 = ax2.bar(x + width/2, read_p95, width, label='P95 Latency', color='#9B59B6', edgecolor='black', alpha=0.7)

ax2.set_ylabel('Latency (ms)', fontweight='bold')
ax2.set_xlabel('Chaincode', fontweight='bold')
ax2.set_title('Read (Query) Latency by Chaincode', fontweight='bold')
ax2.set_xticks(x)
ax2.set_xticklabels(chaincode_names, rotation=15, ha='right')
ax2.legend()
ax2.grid(True, alpha=0.3, axis='y')

# Add value labels
for bar, val in zip(bars1, read_latencies):
    ax2.annotate(f'{val:.1f}', xy=(bar.get_x() + bar.get_width()/2, bar.get_height()),
                xytext=(0, 5), textcoords="offset points", ha='center', fontsize=9, fontweight='bold')

# ===============================================
# Plot 3: Write vs Read Comparison (for successful chaincodes)
# ===============================================
ax3 = fig.add_subplot(2, 2, 3)

# Filter for successful writes
successful_chaincodes = [i for i, ws in enumerate(write_success) if ws == 100]
successful_names = [chaincode_names[i] for i in successful_chaincodes]
successful_write = [write_latencies[i] for i in successful_chaincodes]
successful_read = [read_latencies[i] for i in successful_chaincodes]

if successful_chaincodes:
    x_success = np.arange(len(successful_chaincodes))
    
    bars1 = ax3.bar(x_success - width/2, successful_write, width, label='Write (Invoke)', color='#E74C3C', edgecolor='black')
    bars2 = ax3.bar(x_success + width/2, successful_read, width, label='Read (Query)', color='#27AE60', edgecolor='black')
    
    ax3.set_ylabel('Latency (ms)', fontweight='bold')
    ax3.set_xlabel('Chaincode', fontweight='bold')
    ax3.set_title('Write vs Read Latency (Successful Chaincodes)', fontweight='bold')
    ax3.set_xticks(x_success)
    ax3.set_xticklabels(successful_names, rotation=15, ha='right')
    ax3.legend()
    ax3.grid(True, alpha=0.3, axis='y')
    
    # Add value labels
    for bar, val in zip(bars1, successful_write):
        ax3.annotate(f'{val:.1f}', xy=(bar.get_x() + bar.get_width()/2, bar.get_height()),
                    xytext=(0, 5), textcoords="offset points", ha='center', fontsize=9, fontweight='bold')
    for bar, val in zip(bars2, successful_read):
        ax3.annotate(f'{val:.1f}', xy=(bar.get_x() + bar.get_width()/2, bar.get_height()),
                    xytext=(0, 5), textcoords="offset points", ha='center', fontsize=9, fontweight='bold')

# ===============================================
# Plot 4: Summary Table
# ===============================================
ax4 = fig.add_subplot(2, 2, 4)
ax4.axis('off')

# Create summary table
table_data = [
    ['Chaincode', 'Complexity', 'Write (ms)', 'Read (ms)', 'W Status', 'R Status'],
]

for i, cc in enumerate(chaincodes):
    w_lat = f'{write_latencies[i]:.1f}' if write_success[i] == 100 else 'Failed'
    r_lat = f'{read_latencies[i]:.1f}'
    w_status = '✓' if write_success[i] == 100 else '✗'
    r_status = '✓' if read_success[i] == 100 else '✗'
    table_data.append([chaincode_names[i], complexities[i], w_lat, r_lat, w_status, r_status])

# Create table
table = ax4.table(cellText=table_data, loc='center', cellLoc='center',
                  colWidths=[0.22, 0.18, 0.15, 0.15, 0.15, 0.15])
table.auto_set_font_size(False)
table.set_fontsize(10)
table.scale(1.2, 1.8)

# Style header row
for i in range(6):
    table[(0, i)].set_facecolor('#3498DB')
    table[(0, i)].set_text_props(color='white', fontweight='bold')

# Style data rows
for i in range(1, len(table_data)):
    for j in range(6):
        if i % 2 == 0:
            table[(i, j)].set_facecolor('#ECF0F1')
        else:
            table[(i, j)].set_facecolor('white')
        # Color status columns
        if j == 4:  # Write status
            if table_data[i][j] == '✓':
                table[(i, j)].set_text_props(color='green', fontweight='bold')
            else:
                table[(i, j)].set_text_props(color='red', fontweight='bold')
        if j == 5:  # Read status
            if table_data[i][j] == '✓':
                table[(i, j)].set_text_props(color='green', fontweight='bold')
            else:
                table[(i, j)].set_text_props(color='red', fontweight='bold')

ax4.set_title('Chaincode Performance Summary', fontweight='bold', y=0.95)

# Add note
ax4.text(0.5, 0.1, 
         'Note: collaterequests and compilecollated write operations failed due to\norganization-specific access control policies in chaincode logic.',
         transform=ax4.transAxes, fontsize=9, ha='center', style='italic',
         bbox=dict(boxstyle='round', facecolor='lightyellow', alpha=0.8))

# Add footer
fig.text(0.5, 0.01, 
         f"Test Configuration: {data['network']} | Channel: {data['channel']} | "
         f"{data['config']['operations_per_chaincode']} ops/chaincode | Workers: {data['config']['concurrent_workers']} | "
         f"Date: {data['date'][:10]}", 
         ha='center', fontsize=9, style='italic')

plt.suptitle('Benchmark Test 5: Chaincode Execution Time Comparison\nHyperledger Fabric Transportation Network', 
             fontsize=14, fontweight='bold', y=0.98)
plt.tight_layout(rect=[0, 0.03, 1, 0.95])

# Save figures
plt.savefig('results/chaincode_comparison.png', dpi=300, bbox_inches='tight', facecolor='white')
plt.savefig('results/chaincode_comparison.pdf', dpi=300, bbox_inches='tight', facecolor='white')
print("✓ Saved: results/chaincode_comparison.png")
print("✓ Saved: results/chaincode_comparison.pdf")

# ===============================================
# Create focused figure for paper - successful chaincodes only
# ===============================================
if len(successful_chaincodes) >= 2:
    fig2, ax = plt.subplots(figsize=(10, 6))
    
    # Group bar chart
    x = np.arange(len(successful_chaincodes))
    width = 0.35
    
    bars1 = ax.bar(x - width/2, successful_write, width, label='Write (Invoke)', 
                   color='#E74C3C', edgecolor='black')
    bars2 = ax.bar(x + width/2, successful_read, width, label='Read (Query)', 
                   color='#27AE60', edgecolor='black')
    
    ax.set_ylabel('Latency (ms)', fontweight='bold', fontsize=12)
    ax.set_xlabel('Chaincode', fontweight='bold', fontsize=12)
    ax.set_title('Chaincode Execution Time: Write vs Read\nHyperledger Fabric (4 Organizations)', fontweight='bold', fontsize=14)
    ax.set_xticks(x)
    ax.set_xticklabels(successful_names)
    ax.legend(loc='upper right')
    ax.grid(True, alpha=0.3, axis='y')
    
    # Add value labels
    for bar, val in zip(bars1, successful_write):
        ax.annotate(f'{val:.1f} ms', xy=(bar.get_x() + bar.get_width()/2, bar.get_height()),
                   xytext=(0, 5), textcoords="offset points", ha='center', fontsize=11, fontweight='bold')
    for bar, val in zip(bars2, successful_read):
        ax.annotate(f'{val:.1f} ms', xy=(bar.get_x() + bar.get_width()/2, bar.get_height()),
                   xytext=(0, 5), textcoords="offset points", ha='center', fontsize=11, fontweight='bold')
    
    # Add complexity labels below x-axis
    for i, comp in enumerate([complexities[j] for j in successful_chaincodes]):
        ax.annotate(f'({comp})', xy=(i, -15), ha='center', fontsize=9, color='gray')
    
    plt.tight_layout()
    plt.savefig('results/chaincode_comparison_focused.png', dpi=300, bbox_inches='tight', facecolor='white')
    plt.savefig('results/chaincode_comparison_focused.pdf', dpi=300, bbox_inches='tight', facecolor='white')
    print("✓ Saved: results/chaincode_comparison_focused.png")
    print("✓ Saved: results/chaincode_comparison_focused.pdf")

print("\n📊 All visualizations generated successfully!")
