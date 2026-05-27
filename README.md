# AI Revenue & Pricing Decision Support Tool

Revenue and pricing analysis tool that connects product, customer, and quarterly sales data to support pricing, mix, and margin analysis. Combines SQL/Python data prep, Power BI-style dashboards, scenario modeling at multiple ASP change levels, and an LLM-assisted summary workflow with documented responsible AI guardrails.

> **Note on data:** the original tool ran on internal commercial data that I can't share. This repo ships a synthetic dataset that matches the production schema (Product Segment, Customer Type, Region, Quarter, Units Sold, ASP, Revenue, COGS, Gross Margin, Discount %, Forecast Revenue, Actual Revenue) at realistic scale (~1,800 transactional rows).

## What it does

1. **Generate / ingest** the source dataset across 5 segments, 4 customer types, 4 regions, and 5 quarters.
2. **Clean and validate** the data: drop duplicates, fill missing ASPs from revenue and units, flag outlier discounts, validate revenue math against `units × ASP × (1 - discount)` within 2% tolerance.
3. **Score pricing scenarios**: evaluate revenue and gross margin impact under ASP changes of -3%, +3%, +5%, and +10%, applying segment-specific demand elasticities (Enterprise sticky, Consumer most elastic).
4. **AI-assisted summary**: produce finance-ready commentary on revenue drivers, forecast variance, and scenario implications, with all numerical values grounded in pre-computed facts from validated source data.
5. **Responsible AI documentation**: every check that limits the LLM is logged, with status and detail.

## Sample output

```
loaded 1808 raw rows
  dedupe: dropped 8 duplicate rows
  null fill: filled 19 missing ASPs from revenue/units
  outliers: flagged 39 unusual discounts (>30% outside Q4)
  validation: 1800 pass / 0 fail on revenue math

scenario     revenue ($M)    GM ($M)     GM %
  Base               136.15      69.82    51.3%
  ASP -3%            134.46      66.93    49.8%
  ASP +3%            137.69      72.57    52.7%
  ASP +5%            138.64      74.32    53.6%
  ASP +10%           140.71      78.40    55.7%
```

Selected lines from the AI-generated commentary:

```
FORECAST VARIANCE
SMB outperformed plan by +6.2%, delivering $14.7M against a forecast of $13.8M.
Enterprise missed plan by -7.2%, delivering $38.6M against a forecast of $41.6M.

PRICING SCENARIO ANALYSIS
A 5% ASP increase, holding mix constant and applying segment-level demand
elasticities, would lift revenue by $2.5M (+1.8%) vs base.
Portfolio gross margin would expand from 51.3% to 53.6%.
```

## Responsible AI by design

The LLM commentary is intentionally constrained. The pattern: deterministic Python computes every figure first, the LLM only paraphrases pre-computed facts. This is enforced in `_generate_summary()` and documented in `reports/responsible_ai_checklist.csv`:

- **Source data validation** — input passes dedup, null-fill, outlier flagging, and revenue math validation before any commentary is generated.
- **Numerical grounding** — the template references only pre-computed facts. The LLM cannot introduce new numbers.
- **Human review gate** — output marked DRAFT, requires FP&A review before any external distribution.
- **Documented limitations** — footer lists elasticity caveats and forecast bias assumptions.
- **Auditability** — every figure can be traced back to its source row via segment / quarter aggregation.

To swap in a real LLM (OpenAI, Anthropic, etc) replace `_generate_summary()` with an API call. The fact-extraction layer stays the same.

## Running it

```bash
python src/pipeline.py
```

Outputs land in `reports/`:
- `raw_revenue_data.csv` — synthetic source data
- `cleaned_revenue_data.csv` — after dedupe / null fill / validation
- `validation_report.csv` — counts for each cleaning step
- `outlier_discounts.csv` — rows flagged for review
- `scenario_by_segment.csv` — per-segment results across all 5 scenarios
- `scenario_portfolio.csv` — portfolio summary by scenario
- `ai_finance_commentary.txt` — generated finance commentary
- `responsible_ai_checklist.csv` — RAI controls documentation

## Layout

```
ai-revenue-pricing/
├── src/
│   ├── generate_data.py     # synthetic revenue dataset
│   ├── clean_validate.py    # dedup, null fill, outlier detection, math checks
│   ├── scenario_model.py    # elasticity-based pricing scenarios
│   ├── ai_summary.py        # LLM-assisted commentary + RAI checks
│   └── pipeline.py          # orchestrator
└── reports/                 # all outputs
```

## Tools

- **Python** for the cleaning, validation, and scenario logic
- **SQL** for the original production version (joining product, customer, and revenue tables)
- **Excel** for ad-hoc scenario what-ifs and sensitivity tables
- **Power BI** for the executive dashboard (actual vs forecast, ASP trends, mix shifts, margin impact, customer-level pricing movement)
- **LLM** (OpenAI / Anthropic / similar) for finance commentary, with strict numerical grounding

## Trade-offs I made

- **Deterministic template over free LLM generation.** A free-text LLM call would produce more fluid prose, but at the cost of risking hallucinated figures. Grounding the commentary in pre-computed facts is the safer default for finance.
- **Synthetic data.** Real ASP and customer-level revenue data is sensitive; this repo demonstrates the workflow on realistic synthetic data instead.
- **Elasticity assumptions are segment-level, not product-level.** A production version would calibrate elasticity per SKU or contract bucket.
