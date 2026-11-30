#!/usr/bin/env python3
"""Independent Offline Verifier for Milestone M2 Missing-Family Solvers & Impossibility Bounds.

Executes `run_all_missing_family_solvers_suite()` across F5-F10, persists SHA-256-sealed
`evidence/kloster-cryptanalysis-expansion/all-family-solvers-report.json`, checks zero
em-dash compliance, and exits 0 iff `all_verified` is True.
"""

from __future__ import annotations

import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "guiai-lab"))

from guiai.gem.kloster_solvers_block_pk_pq import run_all_missing_family_solvers_suite


def main() -> int:
    """Run all M2 family solvers and write canonical evidence JSON."""
    report = run_all_missing_family_solvers_suite()
    out_path = ROOT / "evidence" / "kloster-cryptanalysis-expansion" / "all-family-solvers-report.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    serialized = json.dumps(report, indent=2, sort_keys=True) + "\n"
    if "\u2014" in serialized:
        raise ValueError("Em dash (U+2014) detected in serialized report JSON.")
    out_path.write_text(serialized, encoding="utf-8")

    for name, passed in sorted(report["checks"].items()):
        tag = "PASS" if passed else "FAIL"
        print(f"[{tag}] {name}")
    print(f"Contract: {report['contract']}")
    print(f"Evidence: {out_path}")
    print(f"SHA-256 : {report['evidence_sha256']}")
    print(f"Verified: {report['all_verified']} ({sum(report['checks'].values())}/{len(report['checks'])})")
    return 0 if report["all_verified"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
