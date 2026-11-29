#!/usr/bin/env python3
"""
Generate traffic trend charts from SimilarWeb data.
Usage: python generate_chart.py <domain>

Reads data from /home/ubuntu/<domain>_traffic/ directory (output of fetch_traffic.py)
Outputs chart to /home/ubuntu/<domain>_traffic/growth_chart.png
"""
import sys
import os
import json
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

def load_json(path):
    if not os.path.exists(path):
        return None
    with open(path) as f:
        return json.load(f)

def main():
    if len(sys.argv) < 2:
        print("Usage: python generate_chart.py <domain>")
        sys.exit(1)

    domain = sys.argv[1]
    data_dir = f'/home/ubuntu/{domain.replace(".", "_")}_traffic'

    if not os.path.exists(data_dir):
        print(f"Error: Data directory not found: {data_dir}")
        print("Run fetch_traffic.py first.")
        sys.exit(1)

    visits_data = load_json(f'{data_dir}/visits_total.json')
    unique_data = load_json(f'{data_dir}/unique_visitors.json')

    if not visits_data or 'visits' not in visits_data:
        print("Error: visits_total.json missing or invalid")
        sys.exit(1)

    # Extract visits data
    visits_list = visits_data['visits']
    months = [v['date'][:7] for v in visits_list]
    visits_m = [v['visits'] / 1_000_000 for v in visits_list]

    # Extract unique visitors if available
    unique_m = None
    if unique_data and 'unique_visitors' in unique_data:
        uv_list = unique_data['unique_visitors']
        unique_m = [u['dedup_data']['total_deduplicated_audience'] / 1_000_000 for u in uv_list]

    # Determine number of subplots
    n_plots = 2 if unique_m else 1
    fig, axes = plt.subplots(n_plots, 1, figsize=(12, 4.5 * n_plots))
    if n_plots == 1:
        axes = [axes]

    # Color scheme: highlight recent months
    n = len(months)
    colors = ['#4CAF50' if i >= n - 3 else '#2196F3' for i in range(n)]

    # Plot 1: Total Visits
    ax = axes[0]
    ax.bar(months, visits_m, color=colors, edgecolor='white', linewidth=0.5)
    ax.plot(months, visits_m, 'o-', color='#FF5722', linewidth=2, markersize=5)
    ax.set_title(f'{domain} - Monthly Total Visits (Millions)', fontsize=13, fontweight='bold')
    ax.set_ylabel('Visits (M)')
    ax.grid(axis='y', alpha=0.3)
    for i, v in enumerate(visits_m):
        ax.text(i, v + max(visits_m) * 0.02, f'{v:.1f}M', ha='center', fontsize=7)
    plt.setp(ax.xaxis.get_majorticklabels(), rotation=45, ha='right')

    # Plot 2: Unique Visitors
    if unique_m:
        ax2 = axes[1]
        ax2.bar(months, unique_m, color=colors, edgecolor='white', linewidth=0.5)
        ax2.plot(months, unique_m, 'o-', color='#FF5722', linewidth=2, markersize=5)
        ax2.set_title(f'{domain} - Monthly Unique Visitors (Millions)', fontsize=13, fontweight='bold')
        ax2.set_ylabel('Unique Visitors (M)')
        ax2.grid(axis='y', alpha=0.3)
        for i, v in enumerate(unique_m):
            ax2.text(i, v + max(unique_m) * 0.02, f'{v:.2f}M', ha='center', fontsize=7)
        plt.setp(ax2.xaxis.get_majorticklabels(), rotation=45, ha='right')

    plt.tight_layout()
    out_path = f'{data_dir}/growth_chart.png'
    plt.savefig(out_path, dpi=150, bbox_inches='tight')
    print(f"✅ Chart saved: {out_path}")

    # Print growth summary
    print(f"\n=== Growth Summary for {domain} ===")
    if len(visits_m) >= 2:
        last = visits_m[-1]
        prev = visits_m[-2]
        mom = ((last - prev) / prev) * 100
        print(f"Latest month visits: {last:.2f}M (MoM: {'+' if mom >= 0 else ''}{mom:.1f}%)")
    if len(visits_m) >= 4:
        recent_avg = sum(visits_m[-2:]) / 2
        prior_avg = sum(visits_m[-4:-2]) / 2
        trend = ((recent_avg - prior_avg) / prior_avg) * 100
        print(f"2-month avg vs prior 2-month avg: {'+' if trend >= 0 else ''}{trend:.1f}%")
    if unique_m and len(unique_m) >= 2:
        last_u = unique_m[-1]
        prev_u = unique_m[-2]
        mom_u = ((last_u - prev_u) / prev_u) * 100
        print(f"Latest month unique visitors: {last_u:.2f}M (MoM: {'+' if mom_u >= 0 else ''}{mom_u:.1f}%)")

if __name__ == '__main__':
    main()
