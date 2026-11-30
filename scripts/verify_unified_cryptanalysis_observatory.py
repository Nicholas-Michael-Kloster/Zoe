#!/usr/bin/env python3
"""Independent Offline Verifier for Milestone M3 Unified Cryptanalysis Observatory (F11).

Executes `run_unified_cryptanalysis_observatory(...)`, enforces zero em-dash (U+2014)
and hygiene cleanliness, writes `evidence/kloster-cryptanalysis-expansion/unified-observatory-report.json`,
prints `[PASS]` / `[FAIL]` lines, and exits 0 iff `all_verified` is True.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "guiai-lab"))

from guiai.gem.kloster_unified_observatory import run_unified_cryptanalysis_observatory
from guiai.gem.presentation.ledger import find_hygiene_violations


def main(argv: list[str] | None = None) -> int:
    """Run unified cryptanalysis observatory verifier and persist canonical JSON evidence."""
    parser = argparse.ArgumentParser(description="Verify Zoe Unified Cryptanalysis Observatory (M3).")
    parser.add_argument(
        "--include-rings-1-to-4",
        action="store_true",
        help="Execute all 8 Ring 1-4 (C1-C33) suite runners live in memory.",
    )
    args = parser.parse_args(argv)

    report = run_unified_cryptanalysis_observatory(
        zoe_root=ROOT,
        include_rings_1_to_4=bool(args.include_rings_1_to_4),
    )
    out_path = ROOT / "evidence" / "kloster-cryptanalysis-expansion" / "unified-observatory-report.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    serialized = json.dumps(report, indent=2, sort_keys=True) + "\n"
    if "\u2014" in serialized:
        raise ValueError("Em dash (U+2014) detected in unified observatory report JSON.")
    violations = find_hygiene_violations(serialized)
    if violations:
        raise ValueError(f"Hygiene violations detected in report JSON: {violations}")
    out_path.write_text(serialized, encoding="utf-8")

    for name, passed in sorted(report["checks"].items()):
        tag = "PASS" if passed else "FAIL"
        print(f"[{tag}] {name}")
    print(f"Contract: {report['contract']}")
    print(f"Evidence: {out_path.relative_to(ROOT).as_posix()}")
    print(f"SHA-256 : {report['evidence_sha256']}")
    print(f"Verified: {report['all_verified']} ({sum(report['checks'].values())}/{len(report['checks'])})")
    return 0 if report["all_verified"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
