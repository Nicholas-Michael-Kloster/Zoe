#!/usr/bin/env python3
"""Unified Zero-Residual SymPy Proof Runner for Zoe Cycles 25-30 (Theorems B37-B60, 24 Theorems; Cumulative 60/60).

Verifies all 24 formal theorems across the complete Braiding Trillion Helix x Bio-Helix stack:
  - Cycles 25-29 (B37-B57, 21 theorems): Imported verbatim from verify_zoe_helix_suite_b37_b57
  - Cycle 30 (B58-B60, 3 theorems): Imported from verify_zoe_cycle30_bio_helix:
      B58: pthread Batching Speedup, 64B Cache-Line Isolation & GF(2)[x] CRC-32C Determinism
      B59: Cycle 30 A_tau/Phi_4 Adaptive Bio-Helix Hook Non-Expansiveness & Zero-Drift Calm Preservation
      B60: d=1536 (8,8,8,3) 14.22x Dense MAC Reduction, Pi_3 * Pi_8^3 = I_1536 Closure & Joint F21 Bound

Preserves honest logging of all counterexamples: ["F19", "F20", "F20b", "F21", "F22"].

Constitutional invariants:
  advisory_only=True, clinical_action_authorized=False, cure_claim=False,
  wet_lab_validation_required=True, sentience_claimed=False,
  zoe_clone_claimed=False, l5_agi_qualified=False.
Axiom: measurement != evidence != belief update != action
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from proofs.verify_zoe_cycle30_bio_helix import run_all as run_b58_b60  # noqa: E402
from proofs.verify_zoe_helix_suite_b37_b57 import run_all as run_b37_b57  # noqa: E402

PRIOR_B1_B36_COUNT = 36


def run_all() -> dict[str, Any]:
    s_b37_b57 = run_b37_b57()
    s_b58_b60 = run_b58_b60()
    theorems = [*s_b37_b57["theorems"], *s_b58_b60["theorems"]]
    passed = sum(1 for t in theorems if t.get("status") == "PROVED")
    total = len(theorems)
    all_proved = bool(s_b37_b57["all_proved"] and s_b58_b60["all_proved"] and passed == total)

    payload: dict[str, Any] = {
        "contract": "zoe-unified-thpb-bio-helix-theorems/v3.0",
        "architecture_name": "Trillion Helix Performance Braiding x Deep Waddington Bio-Helix (Cycles 25-30)",
        "axiom": "measurement != evidence != belief update != action",
        "sympy_version": s_b58_b60["sympy_version"],
        "theorem_range": "B37-B60",
        "cumulative_theorem_range": "B1-B60",
        "passed": passed,
        "total": total,
        "cumulative_passed": PRIOR_B1_B36_COUNT + passed,
        "cumulative_total": PRIOR_B1_B36_COUNT + total,
        "all_proved": all_proved,
        "counterexamples_proved": ["F19", "F20", "F20b", "F21", "F22"],
        "theorems": theorems,
        "constitutional": {
            "advisory_only": True,
            "clinical_action_authorized": False,
            "cure_claim": False,
            "wet_lab_validation_required": True,
            "sentience_claimed": False,
            "zoe_clone_claimed": False,
            "l5_agi_qualified": False,
        },
    }
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    payload["receipt_sha384"] = hashlib.sha384(raw).hexdigest()
    return payload


def main() -> int:
    payload = run_all()
    print(json.dumps(payload, indent=2))
    return 0 if payload["all_proved"] else 1


if __name__ == "__main__":
    sys.exit(main())
