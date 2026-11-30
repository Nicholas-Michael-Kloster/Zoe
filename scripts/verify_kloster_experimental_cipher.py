#!/usr/bin/env python3
"""Independent Offline Verifier for KLOSTER-ARX-SPN-128 (Milestone M1 / R1).

Executes `run_experimental_cipher_suite()`, persists SHA-256-sealed evidence to
`evidence/kloster-cryptanalysis-expansion/kloster-experimental-cipher-report.json`,
prints a per-check `[PASS]` / `[FAIL]` summary, and exits 0 iff `all_verified` is True.

Constitutional invariants:
  cloud_tokens_used = 0 | external_actions = 0 | sentience_claimed = False
  experimental_only = True | production_ready = False | unbreakable_claim = False
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "guiai-lab"))

from guiai.gem.kloster_experimental_cipher import run_experimental_cipher_suite


def main() -> int:
    """Run the M1 experimental cipher verification suite and write JSON evidence."""
    # Execute deterministic offline cipher diagnostics and self-attack probes
    report = run_experimental_cipher_suite()
    rel_out = Path("evidence") / "kloster-cryptanalysis-expansion" / "kloster-experimental-cipher-report.json"
    out_json = ROOT / rel_out
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    # Report per-check status without workstation absolute paths
    for check_name, passed in report["checks"].items():
        print(f"[{'PASS' if passed else 'FAIL'}] {check_name}")

    n_pass = sum(1 for ok in report["checks"].values() if ok)
    n_total = len(report["checks"])
    print(
        f"\nKLOSTER-ARX-SPN-128 VERIFIER: {n_pass}/{n_total} PASS "
        f"| SHA-256={report['evidence_sha256'][:16]}"
    )
    print(f"Evidence JSON: {rel_out.as_posix()}")
    return 0 if report["all_verified"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
