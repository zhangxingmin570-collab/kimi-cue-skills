#!/usr/bin/env python3
"""
Fetch SimilarWeb traffic data for a given domain.
Usage: python fetch_traffic.py <domain> [start_date] [end_date]
  domain: e.g. manus.im, openai.com
  start_date: YYYY-MM (default: 6 months ago)
  end_date: YYYY-MM (default: last complete month)

Output: saves JSON files to /home/ubuntu/<domain>_traffic/ directory
"""
import sys
import os
import json
from datetime import datetime, timedelta

sys.path.append('/opt/.manus/.sandbox-runtime')
from data_api import ApiClient

def get_default_dates():
    now = datetime.now()
    # End date: last complete month
    end = now.replace(day=1) - timedelta(days=1)
    end_str = end.strftime('%Y-%m')
    # Start date: 6 months before end
    start = (end.replace(day=1) - timedelta(days=150)).replace(day=1)
    start_str = start.strftime('%Y-%m')
    return start_str, end_str

def main():
    if len(sys.argv) < 2:
        print("Usage: python fetch_traffic.py <domain> [start_date] [end_date]")
        print("Example: python fetch_traffic.py manus.im 2025-11 2026-04")
        sys.exit(1)

    domain = sys.argv[1]
    default_start, default_end = get_default_dates()
    start_date = sys.argv[2] if len(sys.argv) > 2 else default_start
    end_date = sys.argv[3] if len(sys.argv) > 3 else default_end

    # Create output directory
    out_dir = f'/home/ubuntu/{domain.replace(".", "_")}_traffic'
    os.makedirs(out_dir, exist_ok=True)

    client = ApiClient()
    results = {}

    # 1. Global Rank
    print(f"[1/4] Fetching global rank for {domain}...")
    try:
        rank = client.call_api('SimilarWeb/get_global_rank',
            path_params={'domain': domain})
        results['global_rank'] = rank
        with open(f'{out_dir}/global_rank.json', 'w') as f:
            json.dump(rank, f, indent=2)
        print(f"  ✓ Global rank saved")
    except Exception as e:
        print(f"  ✗ Error: {e}")

    # 2. Total Visits
    print(f"[2/4] Fetching total visits ({start_date} to {end_date})...")
    try:
        visits = client.call_api('SimilarWeb/get_visits_total',
            path_params={'domain': domain},
            query={'country': 'world', 'granularity': 'monthly',
                   'start_date': start_date, 'end_date': end_date})
        results['visits'] = visits
        with open(f'{out_dir}/visits_total.json', 'w') as f:
            json.dump(visits, f, indent=2)
        print(f"  ✓ Total visits saved")
    except Exception as e:
        print(f"  ✗ Error: {e}")

    # 3. Unique Visitors
    print(f"[3/4] Fetching unique visitors ({start_date} to {end_date})...")
    try:
        unique = client.call_api('SimilarWeb/get_unique_visit',
            path_params={'domain': domain},
            query={'start_date': start_date, 'end_date': end_date})
        results['unique_visitors'] = unique
        with open(f'{out_dir}/unique_visitors.json', 'w') as f:
            json.dump(unique, f, indent=2)
        print(f"  ✓ Unique visitors saved")
    except Exception as e:
        print(f"  ✗ Error: {e}")

    # 4. Bounce Rate
    print(f"[4/4] Fetching bounce rate ({start_date} to {end_date})...")
    try:
        bounce = client.call_api('SimilarWeb/get_bounce_rate',
            path_params={'domain': domain},
            query={'country': 'world', 'granularity': 'monthly',
                   'start_date': start_date, 'end_date': end_date})
        results['bounce_rate'] = bounce
        with open(f'{out_dir}/bounce_rate.json', 'w') as f:
            json.dump(bounce, f, indent=2)
        print(f"  ✓ Bounce rate saved")
    except Exception as e:
        print(f"  ✗ Error: {e}")

    # Save combined results
    with open(f'{out_dir}/all_data.json', 'w') as f:
        json.dump(results, f, indent=2)

    print(f"\n✅ All data saved to: {out_dir}/")
    print(f"   Files: global_rank.json, visits_total.json, unique_visitors.json, bounce_rate.json, all_data.json")
    return results

if __name__ == '__main__':
    main()
