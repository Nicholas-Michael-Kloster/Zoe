#!/usr/bin/env python3
"""Independent Offline Verifier for Milestone M2 Next-Gen Primitives & Experimental Candidate.

Executes `run_nextgen_crypto_bench_suite()`, enforces zero em-dash (U+2014) and
hygiene cleanliness, writes `evidence/kloster-cryptanalysis-expansion/nextgen-crypto-bench-report.json`,
prints `[PASS]` / `[FAIL]` lines, and exits 0 iff `all_verified` is True.
"""

from __future__ import annotations

import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "guiai-lab"))

from guiai.gem.kloster_nextgen_crypto_bench import run_nextgen_crypto_bench_suite
from guiai.gem.presentation.ledger import find_hygiene_violations


def main() -> int:
    """Run next-gen primitive benchmark verifier and persist canonical JSON evidence."""
    report = run_nextgen_crypto_bench_suite()
    out_path = ROOT / "evidence" / "kloster-cryptanalysis-expansion" / "nextgen-crypto-bench-report.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)

    serialized = json.dumps(report, indent=2, sort_keys=True) + "\n"
    if "\u2014" in serialized:
        raise ValueError("Em dash (U+2014) detected in nextgen-crypto-bench report JSON.")
    violations = find_hygiene_violations(serialized)
    if violations:
        raise ValueError(f"Hygiene violations detected in nextgen-crypto-bench report JSON: {violations}")
    out_path.write_text(serialized, encoding="utf-8")

    for name, passed in sorted(report["checks"].items()):
        tag = "PASS" if passed else "FAIL"
        print(f"[{tag}] {name}")
    print(f"Contract         : {report['contract']}")
    print(f"Primitives       : {report['benchmark']['primitive_count']}")
    print(f"Sponge Cliff Rnd : {report['sponge_tree_self_audit']['cliff_round']}")
    print(f"Evidence         : {out_path.relative_to(ROOT).as_posix()}")
    print(f"SHA-256          : {report['evidence_sha256']}")
    print(f"Verified         : {report['all_verified']} ({sum(report['checks'].values())}/{len(report['checks'])})")
    return 0 if report["all_verified"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
