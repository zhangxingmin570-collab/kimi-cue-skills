---
name: monthly-variance-review
description: 分析月度经营中的预算、实际、预测及同比环比差异，精确拆解销量、价格、产品组合与人员成本并自动对账。用于经营复盘和差异说明，不用于证券估值或交易决策。
---

# Monthly Variance Review

Adapted from Anthropic variance-analysis; local corrected version, 2026-09-27. See NOTICE and LICENSE for source and changes. This is a personal adaptation, not an upstream release.

**Important**: This skill assists with variance analysis workflows but does not provide financial advice. All analyses should be reviewed by qualified financial professionals before use in reporting.

Techniques for decomposing variances, materiality thresholds, narrative generation, waterfall chart methodology, and budget vs actual vs forecast comparisons.

## Input Basis and Mandatory Reconciliation

Before comparing, identify periods/comparison basis, currency, amount and quantity units, tax/discount/return treatment, and data source. Normalize unlike bases first; do not quietly mix units or currencies. Label synthetic examples. Use the user's materiality threshold when supplied.

Every bridge must satisfy `baseline + sum(drivers) = actual` using unrounded values. Reconcile against reported totals when available; a computed total alone does not verify the ledger. If the identity fails, report the unexplained difference and missing data; do not label a plug as mix, timing or other. Round only for display and disclose any rounding-only difference. Aggregate "Other" only from identified, traceable items.

For amount-based quantity/price or FTE/payroll bridges, use the bundled exact-arithmetic calculator after normalizing inputs:

```bash
python3 scripts/variance_bridge.py examples/revenue.json
python3 scripts/test_variance_bridge.py
```

Use `examples/revenue.json` as the input schema; replace its synthetic values and context with the task data. Each period lists unique item IDs, quantity and unit price. Decimal strings retain exact precision. `metric_kind` is `revenue`, `expense` or `neutral`; positive/negative arithmetic and favorable/unfavorable business judgment are distinct. This calculator analyzes amounts, not margins/rates, FX or causal business drivers. It has no network or third-party dependencies and prints JSON without editing source files.

For comparable products with positive total volumes, use the three-way bridge below. A zero total, new/exited product with missing counterfactual price, or missing price at zero quantity must use a clearly labeled per-item amount bridge; do not invent a price or mix share. A missing price at positive quantity is an input error. Negative quantities/credits require an explicit separate amount bridge, not invalid mix weights. The calculator refuses inconsistent reported totals, duplicate IDs and invalid numeric values.

## Variance Decomposition Techniques

### Price / Volume Decomposition

The most fundamental variance decomposition. Used for revenue, cost of goods, and any metric that can be expressed as Price x Volume.

**Two-factor formula (quantity first, unit price second):**
```
Total Variance = q1*p1 - q0*p0
Volume Effect  = (q1-q0)*p0
Price Effect   = q1*(p1-p0)
Verification   = Volume Effect + Price Effect = Total Variance
```
Here 0 is baseline/budget/prior and 1 is actual/current. The price term already contains the quantity-price interaction; do not add a residual mix/interaction term again.

**Three-way decomposition for additive, comparable product quantities:**
Let Q be total quantity, m_i each product's quantity share (sum to 1 each period), and p_i its net unit price. Product scope and price definitions must match.
```
Baseline = Q0 * sum(m0_i*p0_i)
Actual   = Q1 * sum(m1_i*p1_i)
Volume   = (Q1-Q0) * sum(m0_i*p0_i)
Mix      = Q1 * sum((m1_i-m0_i)*p0_i)
Price    = Q1 * sum(m1_i*(p1_i-p0_i))
Verification: Baseline + Volume + Mix + Price = Actual
```
This is the sequential bridge **volume -> mix -> price**. Order determines allocation of interaction effects, not the total. Disclose the order; do not add interactions a second time. Cross-check intermediate states `Q1*sum(m0*p0)` then `Q1*sum(m1*p0)`.

Regression example: baseline quantities A/B=600/400 at prices 100/200; actual quantities 600/600 at 90/220. Baseline=140,000, actual=186,000; volume=28,000, mix=12,000, price=6,000, total=46,000, unexplained=0. The former formula explained only 43,000.

**Example — Revenue variance:**
- Budget: 10,000 units at $50 = $500,000
- Actual: 11,000 units at $48 = $528,000
- Total variance: +$28,000 favorable
  - Volume effect: +1,000 units x $50 = +$50,000 (favorable — sold more units)
  - Price effect: -$2 x 11,000 units = -$22,000 (unfavorable — lower ASP)
  - Net: +$28,000

### Rate / Mix Decomposition

Keep rate and amount bridges separate. For blended gross margin, use **revenue shares**, not physical unit shares: `w_i = product revenue / total revenue`, `r_i = product gross profit / product revenue`. With defined comparable rates and shares:
```
Baseline rate = sum(w0_i*r0_i)
Actual rate   = sum(w1_i*r1_i)
Mix effect    = sum((w1_i-w0_i)*r0_i)
Rate effect   = sum(w1_i*(r1_i-r0_i))
Verification: baseline rate + mix effect + rate effect = actual rate
```
Rates are decimal fractions; multiply effects by 100 to report **percentage points**, not currency or relative percent. Example: A/B margins 60%/40%, revenue shares change 50/50 to 40/60 with unchanged rates: blended margin 50% -> 48%, mix=-2 percentage points. Undefined rates (zero segment revenue), zero total revenue or incompatible weights require another justified bridge, not fabricated shares. Gross profit **amount** additionally needs total revenue scale; do not call the rate bridge an amount reconciliation.

### Headcount / Compensation Decomposition

Use comparable **period-average paid FTE** (full-time equivalent) and compensation per FTE for the same period, rather than end-of-period headcount times annual pay.
```
Baseline compensation = H0*C0
Actual compensation   = H1*C1
FTE effect            = (H1-H0)*C0
Pay-per-FTE effect    = H1*(C1-C0)
Verification: baseline + FTE effect + pay-per-FTE effect = actual
```
For 100 FTE at 1,000 versus 120 at 1,100, total difference is 32,000: FTE=20,000 and pay=12,000. Using baseline FTE in both effects misses 2,000.

The amount calculator supports this case as one item with quantity=period-average FTE and price=period pay/FTE, `metric_kind=expense`; mix is zero. Department/level mix can use the three-way formula if FTE and pay definitions match. Hiring/attrition/timing explanations often already affect average FTE; treat them as evidence-backed subdrivers, not extra additive bars on top of the same cost change. Zero FTE or unavailable counterfactual pay follows the amount fallback rule.

### Spend Category Decomposition

Used for operating expense analysis when price/volume is not applicable.

```
Total OpEx Variance = Actual OpEx - Budget OpEx

Decompose by:
1. Headcount-driven costs    (salaries, benefits, payroll taxes, recruiting)
2. Volume-driven costs       (hosting, transaction fees, commissions, shipping)
3. Discretionary spend       (travel, events, professional services, marketing programs)
4. Contractual/fixed costs   (rent, insurance, software licenses, subscriptions)
5. One-time / non-recurring  (severance, legal settlements, write-offs, project costs)
6. Timing / phasing          (spend shifted between periods vs plan)
```

## Materiality Thresholds and Investigation Triggers

### Setting Thresholds

These are adjustable management-review examples, not accounting/audit materiality standards. Set investigation thresholds based on:

1. **Approved reporting threshold:** Use the organization's documented benchmark and threshold, if available
2. **Line item size:** Larger line items warrant lower percentage thresholds
3. **Volatility:** More volatile line items may need higher thresholds to avoid noise
4. **Management attention:** What level of variance would change a decision?

### Recommended Threshold Framework

| Comparison Type | Dollar Threshold | Percentage Threshold | Trigger |
|----------------|-----------------|---------------------|---------|
| Actual vs Budget | Organization-specific | 10% | Either exceeded |
| Actual vs Prior Period | Organization-specific | 15% | Either exceeded |
| Actual vs Forecast | Organization-specific | 5% | Either exceeded |
| Sequential (MoM) | Organization-specific | 20% | Either exceeded |

*The percentages above are optional starting examples. Agree a relevant absolute and relative threshold; do not present them as a regulatory or accounting requirement.*

### Investigation Priority

When multiple variances exceed thresholds, prioritize investigation by:

1. **Largest absolute dollar variance** — biggest P&L impact
2. **Largest percentage variance** — may indicate process issue or error
3. **Unexpected direction** — variance opposite to trend or expectation
4. **New variance** — item that was on track and is now off
5. **Cumulative/trending variance** — growing each period

## Narrative Generation for Variance Explanations

### Structure for Each Variance Narrative

```
[Line Item]: [Favorable/Unfavorable] variance of $[amount] ([percentage]%)
vs [comparison basis] for [period]

Driver: [Primary driver description]
[2-3 sentences explaining the business reason for the variance, with specific
quantification of contributing factors]

Outlook: [One-time / Expected to continue / Improving / Deteriorating]
Action: [None required / Monitor / Investigate further / Update forecast]
```

### Narrative Quality Checklist

Good variance narratives should be:

- [ ] **Specific:** Names the actual driver, not just "higher than expected"
- [ ] **Quantified:** Includes dollar and percentage impact of each driver
- [ ] **Evidence-based:** Distinguishes arithmetic attribution from supported business causes; unsupported causes remain hypotheses
- [ ] **Forward-looking:** States whether the variance is expected to continue
- [ ] **Actionable:** Identifies any required follow-up or decision
- [ ] **Concise:** 2-4 sentences, not a paragraph of filler

### Common Narrative Anti-Patterns to Avoid

- "Revenue was higher than budget due to higher revenue" (circular — no actual explanation)
- "Expenses were elevated this period" (vague — which expenses? why?)
- "Timing" without specifying what was early/late and when it will normalize
- "One-time" without explaining what the item was
- "Various small items" for a material variance (must decompose further)
- Focusing only on the largest driver and ignoring offsetting items

## Waterfall Chart Methodology

### Concept

A waterfall (or bridge) chart shows how you get from one value to another through a series of positive and negative contributors. Used to visualize variance decomposition.

### Data Structure

```
Starting value:  [Base/Budget/Prior period amount]
Drivers:         [List of contributing factors with signed amounts]
Ending value:    [Actual/Current period amount]

Verification:    Starting value + Sum of all drivers = Ending value
```

### Text-Based Waterfall Format

When a charting tool is not available, present as a text waterfall:

```
WATERFALL: Revenue — Q4 Actual vs Q4 Budget

Q4 Budget Revenue                                    $10,000K
  |
  |--[+] Volume growth (new customers)               +$800K
  |--[+] Expansion revenue (existing customers)      +$400K
  |--[-] Price reductions / discounting               -$200K
  |--[-] Churn / contraction                          -$350K
  |--[+] FX tailwind                                  +$50K
  |--[-] Timing (deals slipped to Q1)                 -$150K
  |
Q4 Actual Revenue                                    $10,550K

Net Variance: +$550K (+5.5% favorable)
```

### Bridge Reconciliation Table

Complement the waterfall with a reconciliation table:

| Driver | Amount | % of Variance | Cumulative |
|--------|--------|---------------|------------|
| Volume growth | +$800K | 145% | +$800K |
| Expansion revenue | +$400K | 73% | +$1,200K |
| Price reductions | -$200K | -36% | +$1,000K |
| Churn / contraction | -$350K | -64% | +$650K |
| FX tailwind | +$50K | 9% | +$700K |
| Timing (deal slippage) | -$150K | -27% | +$550K |
| **Total variance** | **+$550K** | **100%** | |

*Note: Percentages can exceed 100% for individual drivers when there are offsetting items.*

### Waterfall Best Practices

1. Order drivers from largest positive to largest negative (or in logical business sequence)
2. Aim for a readable number of drivers; aggregate only identified items with a traceable breakdown into "Other"
3. Verify the waterfall reconciles (start + drivers = end)
4. Color-code using metric meaning (for example, higher revenue vs higher expense), not just arithmetic sign
5. Label each bar with both the amount and a brief description
6. Include a "Total Variance" summary bar

## Budget vs Actual vs Forecast Comparisons

### Three-Way Comparison Framework

| Metric | Budget | Forecast | Actual | Bud Var ($) | Bud Var (%) | Fcast Var ($) | Fcast Var (%) |
|--------|--------|----------|--------|-------------|-------------|---------------|---------------|
| Revenue | $X | $X | $X | $X | X% | $X | X% |
| COGS | $X | $X | $X | $X | X% | $X | X% |
| Gross Profit | $X | $X | $X | $X | X% | $X | X% |

### When to Use Each Comparison

- **Actual vs Budget:** Annual performance measurement, compensation decisions, board reporting. Budget is set at the beginning of the year and typically not changed.
- **Actual vs Forecast:** Operational management, identifying emerging issues. Forecast is updated periodically (monthly or quarterly) to reflect current expectations.
- **Forecast vs Budget:** Understanding how expectations have changed since planning. Useful for identifying planning accuracy issues.
- **Actual vs Prior Period:** Trend analysis, sequential performance. Useful when budget is not meaningful (new business lines, post-acquisition).
- **Actual vs Prior Year:** Year-over-year growth analysis, seasonality-adjusted comparison.

### Forecast Accuracy Analysis

Track forecast error on comparable periods and units:

```
Absolute percentage error = |Actual-Forecast| / |Actual|, only if Actual != 0
MAPE = mean(absolute percentage error), with included/excluded count disclosed
```
If actual is zero, percentage error is N/A; retain the absolute error and disclose any excluded period. `1-MAPE` can be negative and is not a bounded 0-100% accuracy score. Prefer error metrics with clear denominators. For ordinary variance percentages, state the convention `delta/abs(baseline)`; baseline zero gives N/A and a visible absolute difference. Driver share of total variance is N/A if total variance is zero; offsetting effects can otherwise exceed 100%.

### Variance Trending

Track how variances evolve over the year to identify systematic bias:

- **Consistently favorable:** Budget may be too conservative (sandbagging)
- **Consistently unfavorable:** Budget may be too aggressive or execution issues
- **Growing unfavorable:** Deteriorating performance or unrealistic targets
- **Shrinking variance:** Forecast accuracy improving through the year (normal pattern)
- **Volatile:** Unpredictable business or poor forecasting methodology
