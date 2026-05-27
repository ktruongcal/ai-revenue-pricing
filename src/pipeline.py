"""End-to-end pipeline orchestrator: generate -> clean -> model -> summarize."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PY = sys.executable


def run(label: str, module: str) -> None:
    print(f"\n=== {label} ===")
    result = subprocess.run([PY, "-m", module], cwd=ROOT, check=False)
    if result.returncode != 0:
        sys.exit(result.returncode)


if __name__ == "__main__":
    run("1/4  generate synthetic revenue data", "src.generate_data")
    run("2/4  clean + validate",                 "src.clean_validate")
    run("3/4  pricing scenarios",                "src.scenario_model")
    run("4/4  AI-assisted summary + RAI checks", "src.ai_summary")
    print("\nDone. See reports/ for outputs.")
