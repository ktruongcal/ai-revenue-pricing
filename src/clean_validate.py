"""
Data cleaning & validation for the revenue/pricing dataset.

Workflow:
  1. Load raw CSV
  2. Deduplicate exact-row duplicates
  3. Fill null ASPs from Revenue / Units Sold where possible
  4. Flag outlier discounts (> 30% is unusual outside Q4 promotional period)
  5. Validate Revenue == Units * ASP * (1 - Discount) within tolerance
  6. Write cleaned dataset + validation report
"""

from __future__ import annotations

import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPORTS = ROOT / "reports"


def load_raw() -> list[dict]:
    rows = []
    with open(REPORTS / "raw_revenue_data.csv") as f:
        reader = csv.DictReader(f)
        for r in reader:
            for col in ["Units Sold", "ASP", "Revenue", "COGS", "Gross Margin",
                        "Discount %", "Forecast Revenue", "Actual Revenue"]:
                if r[col] == "" or r[col] is None or r[col] == "None":
                    r[col] = None
                else:
                    r[col] = float(r[col])
            rows.append(r)
    return rows


def dedupe(rows: list[dict]) -> tuple[list[dict], int]:
    seen = set()
    out = []
    dropped = 0
    for r in rows:
        key = (r["Product Segment"], r["Customer Type"], r["Region"], r["Quarter"],
               r["Units Sold"], r["Revenue"], r["Discount %"])
        if key in seen:
            dropped += 1
            continue
        seen.add(key)
        out.append(r)
    return out, dropped


def fill_null_asp(rows: list[dict]) -> int:
    """Where ASP is null but Revenue and Units are known, back-compute ASP."""
    filled = 0
    for r in rows:
        if r["ASP"] is None and r["Revenue"] and r["Units Sold"]:
            # Revenue = units * asp * (1 - discount), solve for ASP
            disc = (r["Discount %"] or 0) / 100
            if 1 - disc > 0:
                r["ASP"] = round(r["Revenue"] / (r["Units Sold"] * (1 - disc)), 2)
                filled += 1
    return filled


def flag_outliers(rows: list[dict]) -> list[dict]:
    """Discount > 30% outside of Q4 is unusual; flag for review."""
    flagged = []
    for r in rows:
        disc = r["Discount %"] or 0
        if disc > 30 and r["Quarter"] != "Q4 2025":
            flagged.append({
                "Product Segment": r["Product Segment"],
                "Customer Type": r["Customer Type"],
                "Region": r["Region"],
                "Quarter": r["Quarter"],
                "Discount %": disc,
                "Revenue": r["Revenue"],
                "Flag Reason": "Discount > 30% outside Q4 promotional period",
            })
    return flagged


def validate_math(rows: list[dict]) -> tuple[int, int]:
    """Check Revenue ~= Units * ASP * (1 - Discount). Allow 2% tolerance."""
    passed = 0
    failed = 0
    for r in rows:
        if r["ASP"] is None or r["Units Sold"] is None:
            continue
        disc = (r["Discount %"] or 0) / 100
        expected = r["Units Sold"] * r["ASP"] * (1 - disc)
        if expected == 0:
            continue
        tolerance = abs(r["Revenue"] - expected) / expected
        if tolerance < 0.02:
            passed += 1
        else:
            failed += 1
    return passed, failed


def write_clean(rows: list[dict]) -> None:
    out = REPORTS / "cleaned_revenue_data.csv"
    fields = list(rows[0].keys())
    with open(out, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    print(f"wrote {out.name} ({len(rows)} rows)")


def write_validation(dropped: int, filled: int, flagged: list[dict],
                     passed: int, failed: int) -> None:
    report = REPORTS / "validation_report.csv"
    with open(report, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["check", "result"])
        w.writerow(["duplicate_rows_dropped", dropped])
        w.writerow(["null_asp_filled_from_revenue", filled])
        w.writerow(["outlier_discounts_flagged", len(flagged)])
        w.writerow(["revenue_math_validated_pass", passed])
        w.writerow(["revenue_math_validated_fail", failed])
    print(f"wrote {report.name}")

    if flagged:
        out = REPORTS / "outlier_discounts.csv"
        with open(out, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=flagged[0].keys())
            w.writeheader()
            w.writerows(flagged)
        print(f"wrote {out.name} ({len(flagged)} flagged)")


def main() -> None:
    raw = load_raw()
    print(f"loaded {len(raw)} raw rows")

    deduped, dropped = dedupe(raw)
    print(f"  dedupe: dropped {dropped} duplicate rows")

    filled = fill_null_asp(deduped)
    print(f"  null fill: filled {filled} missing ASPs from revenue/units")

    flagged = flag_outliers(deduped)
    print(f"  outliers: flagged {len(flagged)} unusual discounts")

    passed, failed = validate_math(deduped)
    print(f"  validation: {passed} pass / {failed} fail on revenue math")

    write_clean(deduped)
    write_validation(dropped, filled, flagged, passed, failed)


if __name__ == "__main__":
    main()
