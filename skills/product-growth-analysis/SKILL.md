---
name: product-growth-analysis
description: "Analyze product/website user growth trends using SimilarWeb traffic data and news research. Use when asked about user growth, traffic trends, DAU/MAU changes, or whether a product is growing or declining. Covers data fetching, visualization, and structured growth verdict delivery."
---

# Product Growth Analysis

Analyze any product or website's user growth trend by combining SimilarWeb quantitative data with qualitative news research, then deliver a structured verdict with visualization.

## Workflow

1. **News research** — Search for recent news about the product (funding, launches, open registration, partnerships) to establish context
2. **Fetch traffic data** — Run `fetch_traffic.py` to pull SimilarWeb metrics
3. **Generate chart** — Run `generate_chart.py` to create trend visualization
4. **Analyze growth** — Run `analyze_growth.py` to produce structured analysis
5. **Synthesize and deliver** — Combine quantitative data with qualitative context, deliver using report template format

## Step 1: News Research

Search for recent news using search tool with queries like:
- `"{product_name}" user growth {year}`
- `"{product_name}" MAU DAU {year}`
- `"{product_name}" open registration OR launch OR funding`

Save key findings (dates, user numbers, events) before proceeding.

## Step 2: Fetch Traffic Data

```bash
python /home/ubuntu/skills/product-growth-analysis/scripts/fetch_traffic.py <domain> [start_date] [end_date]
```

Parameters:
- `domain`: Website domain (e.g., `manus.im`, `openai.com`)
- `start_date`: YYYY-MM format (default: 6 months ago)
- `end_date`: YYYY-MM format (default: last complete month)

**Note**: SimilarWeb data has a ~1 month lag. If API returns date range errors, adjust dates per the error message.

Output: JSON files saved to `/home/ubuntu/<domain>_traffic/`

## Step 3: Generate Chart

```bash
python /home/ubuntu/skills/product-growth-analysis/scripts/generate_chart.py <domain>
```

Output: `growth_chart.png` in the data directory. Always attach this chart in the final delivery.

## Step 4: Analyze Growth

```bash
python /home/ubuntu/skills/product-growth-analysis/scripts/analyze_growth.py <domain>
```

Output: `growth_analysis.md` with tables, metrics, and automated growth verdict.

## Step 5: Synthesize and Deliver

Combine the automated analysis with news context. Final output must follow this structure:

1. **One-line verdict** (growing / declining / accelerating / slowing)
2. **Data table** — Monthly visits + unique visitors + MoM change
3. **Three key conclusions** — Each with data backing
4. **Risk table** — Factors that could change the trend
5. **Decision advice** — One sentence
6. **Three next actions** — Concrete follow-ups

See `templates/report_template.md` for the exact output format.

## Growth Verdict Logic

| Pattern (last 3 months) | Verdict |
|--------------------------|---------|
| M3 > M2 > M1 | ACCELERATING GROWTH |
| M3 > M2 but M2 < M1 | GROWING (with fluctuation) |
| M3 > M1 overall | GROWING |
| M3 < M2 < M1 | DECLINING |
| M3 < M2 but M3 > M1 | SLOWING |
| Flat (< 5% change) | STABLE |

## Tips

- SimilarWeb max history is 12 months; for longer trends, note the limitation
- Always cross-reference traffic data with product events (launches, pricing changes, outages)
- Bounce rate increasing + visits increasing = new user quality concern
- Unique visitors growing faster than visits = healthy new user acquisition
- Visits growing faster than unique visitors = existing users engaging more
