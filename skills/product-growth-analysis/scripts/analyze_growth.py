#!/usr/bin/env python3
"""
Analyze growth trends from fetched traffic data and output a structured summary.
Usage: python analyze_growth.py <domain>

Reads data from /home/ubuntu/<domain>_traffic/ directory
Outputs analysis to /home/ubuntu/<domain>_traffic/growth_analysis.md
"""
import sys
import os
import json
from datetime import datetime

def load_json(path):
    if not os.path.exists(path):
        return None
    with open(path) as f:
        return json.load(f)

def format_number(n):
    if n >= 1_000_000:
        return f"{n/1_000_000:.2f}M"
    elif n >= 1_000:
        return f"{n/1_000:.1f}K"
    return str(int(n))

def calc_mom(current, previous):
    if previous == 0:
        return "N/A"
    pct = ((current - previous) / previous) * 100
    return f"{'+' if pct >= 0 else ''}{pct:.1f}%"

def main():
    if len(sys.argv) < 2:
        print("Usage: python analyze_growth.py <domain>")
        sys.exit(1)

    domain = sys.argv[1]
    data_dir = f'/home/ubuntu/{domain.replace(".", "_")}_traffic'

    if not os.path.exists(data_dir):
        print(f"Error: Data directory not found: {data_dir}")
        sys.exit(1)

    # Load all data
    all_data = load_json(f'{data_dir}/all_data.json')
    if not all_data:
        print("Error: all_data.json not found. Run fetch_traffic.py first.")
        sys.exit(1)

    report_lines = []
    report_lines.append(f"# {domain} - User Growth Analysis Report\n")
    report_lines.append(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}\n")

    # Global Rank
    if 'global_rank' in all_data and 'global_rank' in all_data['global_rank']:
        ranks = all_data['global_rank']['global_rank']
        if ranks:
            latest_rank = ranks[-1]
            report_lines.append(f"## Global Rank\n")
            report_lines.append(f"**Current Rank: #{latest_rank['global_rank']:,}** (as of {latest_rank['date']})\n")

    # Visits Analysis
    if 'visits' in all_data and 'visits' in all_data['visits']:
        visits = all_data['visits']['visits']
        report_lines.append(f"## Monthly Visits Trend\n")
        report_lines.append("| Month | Visits | MoM Change |")
        report_lines.append("|-------|--------|------------|")
        for i, v in enumerate(visits):
            month = v['date'][:7]
            vis = v['visits']
            mom = calc_mom(vis, visits[i-1]['visits']) if i > 0 else "—"
            report_lines.append(f"| {month} | {format_number(vis)} | {mom} |")
        report_lines.append("")

        # Key metrics
        if len(visits) >= 2:
            latest = visits[-1]['visits']
            prev = visits[-2]['visits']
            first = visits[0]['visits']
            peak = max(v['visits'] for v in visits)
            trough = min(v['visits'] for v in visits)

            report_lines.append("### Key Metrics\n")
            report_lines.append(f"- **Latest month**: {format_number(latest)} ({calc_mom(latest, prev)} MoM)")
            report_lines.append(f"- **Period high**: {format_number(peak)}")
            report_lines.append(f"- **Period low**: {format_number(trough)}")
            report_lines.append(f"- **Total period growth**: {calc_mom(latest, first)}")
            report_lines.append("")

    # Unique Visitors Analysis
    if 'unique_visitors' in all_data and 'unique_visitors' in all_data['unique_visitors']:
        uvs = all_data['unique_visitors']['unique_visitors']
        report_lines.append(f"## Monthly Unique Visitors Trend\n")
        report_lines.append("| Month | Unique Visitors | MoM Change |")
        report_lines.append("|-------|----------------|------------|")
        for i, u in enumerate(uvs):
            month = u['date'][:7]
            uv = u['dedup_data']['total_deduplicated_audience']
            mom = calc_mom(uv, uvs[i-1]['dedup_data']['total_deduplicated_audience']) if i > 0 else "—"
            report_lines.append(f"| {month} | {format_number(uv)} | {mom} |")
        report_lines.append("")

    # Bounce Rate
    if 'bounce_rate' in all_data and 'bounce_rate' in all_data['bounce_rate']:
        brs = all_data['bounce_rate']['bounce_rate']
        report_lines.append(f"## Bounce Rate Trend\n")
        report_lines.append("| Month | Bounce Rate |")
        report_lines.append("|-------|-------------|")
        for b in brs:
            month = b['date'][:7]
            br = b['bounce_rate'] * 100
            report_lines.append(f"| {month} | {br:.1f}% |")
        report_lines.append("")

    # Growth Verdict
    report_lines.append("## Growth Verdict\n")
    if 'visits' in all_data and 'visits' in all_data['visits']:
        visits = all_data['visits']['visits']
        if len(visits) >= 3:
            last3 = [v['visits'] for v in visits[-3:]]
            if last3[-1] > last3[-2] > last3[-3]:
                verdict = "ACCELERATING GROWTH"
                desc = "Consecutive month-over-month increases indicate strong momentum."
            elif last3[-1] > last3[-2]:
                verdict = "GROWING"
                desc = "Latest month shows growth, trend is positive."
            elif last3[-1] > last3[-3]:
                verdict = "GROWING (with fluctuation)"
                desc = "Overall upward trend with some month-to-month variation."
            elif last3[-1] < last3[-2] < last3[-3]:
                verdict = "DECLINING"
                desc = "Consecutive month-over-month decreases indicate weakening momentum."
            elif last3[-1] < last3[-2]:
                verdict = "SLOWING / DECLINING"
                desc = "Latest month shows decline from prior month."
            else:
                verdict = "STABLE"
                desc = "Traffic is relatively flat."
            report_lines.append(f"**Verdict: {verdict}**\n")
            report_lines.append(f"{desc}\n")

    # Write report
    report_path = f'{data_dir}/growth_analysis.md'
    with open(report_path, 'w') as f:
        f.write('\n'.join(report_lines))

    print(f"✅ Analysis report saved: {report_path}")
    print(f"\n{'='*50}")
    print('\n'.join(report_lines[-10:]))

if __name__ == '__main__':
    main()
