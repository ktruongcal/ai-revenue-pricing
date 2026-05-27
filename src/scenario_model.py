"""
Pricing scenario modeling.

Evaluates revenue and margin impact under multiple ASP change scenarios:
   -3%, +3%, +5%, +10%.

Uses an elasticity assumption: a +X% ASP move loses some units to demand
elasticity. Different segments have different elasticities (Enterprise is
sticky, Consumer is price-sensitive).

Outputs per-segment results plus a portfolio summary.
"""

from __future__ import annotations

import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPORTS = ROOT / "reports"

# Demand elasticity by segment: how much volume drops per 1% ASP increase
# (negative = price elastic; closer to 0 = inelastic / sticky)
ELASTICITY = {
    "Enterprise": -0.3,   # sticky contracts, low elasticity
    "Mid-Market": -0.7,
    "SMB":        -1.0,
    "Services":   -0.4,
    "Consumer":   -1.3,   # most price-sensitive
}

SCENARIOS = [
    ("Base",         0.00),
    ("ASP -3%",     -0.03),
    ("ASP +3%",      0.03),
    ("ASP +5%",      0.05),
    ("ASP +10%",     0.10),
]


def load_cleaned() -> list[dict]:
    rows = []
    with open(REPORTS / "cleaned_revenue_data.csv") as f:
        reader = csv.DictReader(f)
        for r in reader:
            for col in ["Units Sold", "ASP", "Revenue", "COGS",
                         "Gross Margin", "Discount %"]:
                r[col] = float(r[col]) if r[col] not in ("", None, "None") else 0
            rows.append(r)
    return rows


def apply_scenario(rows: list[dict], asp_change: float) -> dict:
    by_segment: dict[str, dict] = {}
    for r in rows:
        seg = r["Product Segment"]
        elast = ELASTICITY[seg]
        # New volume = old × (1 + elasticity × asp_change)
        volume_mult = 1 + elast * asp_change
        new_units = r["Units Sold"] * volume_mult
        new_asp = r["ASP"] * (1 + asp_change)
        # Discount holds; revenue uses new units and new effective price
        eff_asp = new_asp * (1 - r["Discount %"] / 100)
        new_revenue = new_units * eff_asp
        # Unit cost holds; new COGS scales with units
        cogs_per_unit = r["COGS"] / r["Units Sold"] if r["Units Sold"] else 0
        new_cogs = new_units * cogs_per_unit
        new_gm = new_revenue - new_cogs

        if seg not in by_segment:
            by_segment[seg] = {"segment": seg, "units": 0, "revenue": 0,
                                "cogs": 0, "gross_margin": 0}
        by_segment[seg]["units"]        += new_units
        by_segment[seg]["revenue"]      += new_revenue
        by_segment[seg]["cogs"]         += new_cogs
        by_segment[seg]["gross_margin"] += new_gm

    return by_segment


def main() -> None:
    rows = load_cleaned()
    print(f"loaded {len(rows)} cleaned rows for scenario modeling\n")

    # Run all scenarios
    scenario_results = []
    portfolio = []
    for name, change in SCENARIOS:
        segs = apply_scenario(rows, change)
        for seg_data in segs.values():
            seg_data["scenario"] = name
            seg_data["asp_change_pct"] = round(change * 100, 1)
            seg_data["gm_pct"] = round(
                seg_data["gross_margin"] / seg_data["revenue"] * 100, 2
            )
            for k in ["units", "revenue", "cogs", "gross_margin"]:
                seg_data[k] = round(seg_data[k], 2)
            scenario_results.append(seg_data)

        # Portfolio totals
        total_rev = sum(s["revenue"]      for s in segs.values())
        total_gm  = sum(s["gross_margin"] for s in segs.values())
        portfolio.append({
            "scenario": name,
            "asp_change_pct": round(change * 100, 1),
            "total_revenue": round(total_rev, 2),
            "total_gross_margin": round(total_gm, 2),
            "portfolio_gm_pct": round(total_gm / total_rev * 100, 2),
        })

    # Write per-segment scenario results
    out_seg = REPORTS / "scenario_by_segment.csv"
    fields = ["scenario", "asp_change_pct", "segment", "units",
              "revenue", "cogs", "gross_margin", "gm_pct"]
    with open(out_seg, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for r in scenario_results:
            w.writerow({k: r[k] for k in fields})
    print(f"wrote {out_seg.name} ({len(scenario_results)} rows)")

    # Portfolio summary
    out_port = REPORTS / "scenario_portfolio.csv"
    with open(out_port, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=portfolio[0].keys())
        w.writeheader()
        w.writerows(portfolio)
    print(f"wrote {out_port.name} ({len(portfolio)} scenarios)")

    # Print summary
    print(f"\n{'scenario':<10} {'revenue ($M)':>14} {'GM ($M)':>10} {'GM %':>8}")
    for p in portfolio:
        print(f"  {p['scenario']:<10} "
              f"{p['total_revenue']/1_000_000:>14,.2f} "
              f"{p['total_gross_margin']/1_000_000:>10,.2f} "
              f"{p['portfolio_gm_pct']:>7.1f}%")


if __name__ == "__main__":
    main()
