#!/usr/bin/env python3
"""Unified Zero-Residual SymPy Proof Runner for Zoe Cycles 25-27 (Theorems B37-B48).

Verifies all 12 theorems across the Unified Trillion Helix Performance Braiding + Bio-Helix stack:
  - Cycle 25 (B37-B40): 1B -> 1T -> 10T Compositional Kronecker-CSK4, Shannon bound & F19 floor
  - Cycle 26 (B41-B44): Trillion Helix Performance Braiding (16.78T -> 100.66T Monarch-CSK4, F19 closure)
  - Cycle 27 (B45-B48): Bio-Helix 1.0T-Expert Single Layer (Radix-8 supercoil, FRTM, Hill n_H=3,
                        Divisive Lateral Inhibition, Genetic Canalization & Counterexample F20)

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

from proofs.verify_zoe_10t_theorems import run_all as run_b37_b40  # noqa: E402
from proofs.verify_zoe_bio_helix_theorems import run_all as run_b45_b48  # noqa: E402
from proofs.verify_zoe_ltb_braided_theorems import run_all as run_b41_b44  # noqa: E402


def run_all() -> dict[str, Any]:
    s25 = run_b37_b40()
    s26 = run_b41_b44()
    s27 = run_b45_b48()
    theorems = [*s25["theorems"], *s26["theorems"], *s27["theorems"]]
    all_proved = bool(s25["all_proved"] and s26["all_proved"] and s27["all_proved"])
    payload: dict[str, Any] = {
        "contract": "zoe-unified-thpb-bio-helix-theorems/v1.0",
        "architecture_name": "Trillion Helix Performance Braiding x Bio-Helix",
        "axiom": "measurement != evidence != belief update != action",
        "sympy_version": s27["sympy_version"],
        "theorem_range": "B37-B48",
        "passed": sum(1 for t in theorems if t.get("status") == "PROVED"),
        "total": len(theorems),
        "all_proved": all_proved,
        "counterexamples_proved": ["F19", "F20"],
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
