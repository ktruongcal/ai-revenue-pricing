"""
Synthetic revenue & pricing dataset generator.

Produces a transactional dataset with the columns specified for the project:
  Product Segment, Customer Type, Region, Quarter, Units Sold,
  ASP (Average Selling Price), Revenue, COGS, Gross Margin,
  Discount %, Forecast Revenue, Actual Revenue.

The data is realistic enough to exercise:
  - SQL/pandas cleaning (some null ASPs, outlier discounts, duplicate rows)
  - Pricing analysis (ASP trends, product mix shifts, margin impact)
  - Forecast variance (actual vs forecast by segment / customer / region)
  - Scenario modeling (3%, 5%, 10% ASP changes)
"""

from __future__ import annotations

import csv
import random
from pathlib import Path

random.seed(2026)

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "reports"
DATA_DIR.mkdir(parents=True, exist_ok=True)


SEGMENTS = ["Enterprise", "Mid-Market", "SMB", "Services", "Consumer"]
CUSTOMER_TYPES = ["New", "Existing", "Strategic", "Self-Serve"]
REGIONS = ["NA", "EMEA", "APAC", "LATAM"]
QUARTERS = ["Q1 2025", "Q2 2025", "Q3 2025", "Q4 2025", "Q1 2026"]

# Base economics per segment (ASP, unit cost, typical discount)
SEGMENT_ECON = {
    "Enterprise":  {"asp_base": 12_500, "cost_pct": 0.42, "discount_avg": 0.12},
    "Mid-Market":  {"asp_base":  6_400, "cost_pct": 0.48, "discount_avg": 0.08},
    "SMB":         {"asp_base":  2_100, "cost_pct": 0.52, "discount_avg": 0.05},
    "Services":    {"asp_base":  8_800, "cost_pct": 0.60, "discount_avg": 0.10},
    "Consumer":    {"asp_base":    320, "cost_pct": 0.45, "discount_avg": 0.03},
}

# Regional ASP modifiers
REGION_ASP_MULT = {"NA": 1.00, "EMEA": 0.92, "APAC": 0.85, "LATAM": 0.78}

# Quarterly ASP drift (Q4 had pricing pressure; Q1 2026 a price increase)
QUARTER_ASP_DRIFT = {
    "Q1 2025": 1.00,
    "Q2 2025": 1.01,
    "Q3 2025": 1.005,
    "Q4 2025": 0.97,   # discount-heavy quarter
    "Q1 2026": 1.04,   # pricing reset
}


def generate_rows(n: int = 1800) -> list[dict]:
    rows: list[dict] = []
    for i in range(n):
        segment = random.choice(SEGMENTS)
        customer = random.choice(CUSTOMER_TYPES)
        region = random.choice(REGIONS)
        quarter = random.choice(QUARTERS)

        econ = SEGMENT_ECON[segment]
        # ASP: segment base × region × quarter drift × random noise
        asp_base = econ["asp_base"] * REGION_ASP_MULT[region] * QUARTER_ASP_DRIFT[quarter]
        asp = asp_base * random.uniform(0.88, 1.12)

        # Discount: typical for segment, occasional outlier (will be flagged later)
        if random.random() < 0.03:
            discount = random.uniform(0.35, 0.65)   # outlier discount
        else:
            discount = max(0, econ["discount_avg"] + random.gauss(0, 0.04))

        # Effective price
        effective_asp = asp * (1 - discount)

        # Units sold: bigger segments sell fewer; consumer sells in volume
        if segment == "Consumer":
            units = max(1, int(random.lognormvariate(4.5, 0.7)))
        elif segment in ("Enterprise", "Services"):
            units = max(1, int(random.lognormvariate(2.0, 0.8)))
        else:
            units = max(1, int(random.lognormvariate(3.0, 0.7)))

        revenue = round(units * effective_asp, 2)
        cogs = round(revenue * econ["cost_pct"] * random.uniform(0.92, 1.08), 2)
        gross_margin = round(revenue - cogs, 2)

        # Forecast revenue: noisy version of actual, with systematic bias
        # Sales team forecasts ran slightly hot for Enterprise; conservative for SMB
        forecast_bias = {
            "Enterprise": 1.08, "Mid-Market": 1.02, "SMB": 0.94,
            "Services": 1.05, "Consumer": 0.98,
        }[segment]
        forecast_revenue = round(revenue * forecast_bias * random.uniform(0.85, 1.15), 2)

        # Inject some null ASPs (data quality issues that the cleaner will fix)
        asp_field = round(asp, 2) if random.random() > 0.012 else None

        rows.append({
            "Product Segment": segment,
            "Customer Type": customer,
            "Region": region,
            "Quarter": quarter,
            "Units Sold": units,
            "ASP": asp_field,
            "Revenue": revenue,
            "COGS": cogs,
            "Gross Margin": gross_margin,
            "Discount %": round(discount * 100, 2),
            "Forecast Revenue": forecast_revenue,
            "Actual Revenue": revenue,
        })

    # Inject ~0.4% duplicate rows (data quality)
    duplicates = random.sample(rows, k=8)
    rows.extend(duplicates)
    random.shuffle(rows)
    return rows


def main() -> None:
    rows = generate_rows(1800)
    out = DATA_DIR / "raw_revenue_data.csv"
    with open(out, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    print(f"wrote {out.name} ({len(rows)} rows)")
    print(f"  segments:  {len(set(r['Product Segment'] for r in rows))}")
    print(f"  customers: {len(set(r['Customer Type']  for r in rows))}")
    print(f"  regions:   {len(set(r['Region']         for r in rows))}")
    print(f"  quarters:  {len(set(r['Quarter']        for r in rows))}")
    print(f"  null ASPs: {sum(1 for r in rows if r['ASP'] is None)}")


if __name__ == "__main__":
    main()
