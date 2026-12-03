#!/usr/bin/env python3
"""Independent Offline Verifier for Milestone M1 SHA-512 Cryptanalysis Observatory.

Executes `run_sha512_observatory_suite()`, enforces zero em-dash (U+2014) and
hygiene cleanliness, writes `evidence/kloster-cryptanalysis-expansion/sha512-observatory-report.json`,
prints `[PASS]` / `[FAIL]` lines, and exits 0 iff `all_verified` is True.
"""

from __future__ import annotations

import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "guiai-lab"))

from guiai.gem.kloster_sha512_observatory import run_sha512_observatory_suite
from guiai.gem.presentation.ledger import find_hygiene_violations


def main() -> int:
    """Run SHA-512 observatory verifier and persist canonical JSON evidence."""
    report = run_sha512_observatory_suite()
    out_path = ROOT / "evidence" / "kloster-cryptanalysis-expansion" / "sha512-observatory-report.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)

    serialized = json.dumps(report, indent=2, sort_keys=True) + "\n"
    if "\u2014" in serialized:
        raise ValueError("Em dash (U+2014) detected in SHA-512 observatory report JSON.")
    violations = find_hygiene_violations(serialized)
    if violations:
        raise ValueError(f"Hygiene violations detected in SHA-512 observatory report JSON: {violations}")
    out_path.write_text(serialized, encoding="utf-8")

    for name, passed in sorted(report["checks"].items()):
        tag = "PASS" if passed else "FAIL"
        print(f"[{tag}] {name}")
    print(f"Contract   : {report['contract']}")
    print(f"Cliff Round: {report['round_cliff_observatory']['cliff_round']}")
    print(f"Evidence   : {out_path.relative_to(ROOT).as_posix()}")
    print(f"SHA-256    : {report['evidence_sha256']}")
    print(f"Verified   : {report['all_verified']} ({sum(report['checks'].values())}/{len(report['checks'])})")
    return 0 if report["all_verified"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
