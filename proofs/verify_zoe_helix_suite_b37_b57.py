#!/usr/bin/env python3
"""Unified Zero-Residual SymPy Proof Runner for Zoe Cycles 25-29 (Theorems B37-B57, 21 Theorems).

Verifies all 21 formal theorems across the complete Braiding Trillion Helix x Bio-Helix stack:
  - Cycle 25 (B37-B40): 1B -> 1T -> 10T Compositional Kronecker-CSK4, Shannon bound & F19 floor
  - Cycle 26 (B41-B44): Trillion Helix Performance Braiding (16.78T -> 100.66T Monarch-CSK4, F19 closure)
  - Cycle 27 (B45-B48): Bio-Helix 1.0T-Expert Single Layer (Radix-8 supercoil, FRTM, Hill n_H=3,
                        Divisive Lateral Inhibition, Genetic Canalization & Counterexample F20)
  - Cycle 28 (B49-B52): Differentiable Cayley Bio-Helix Exon Splicing, Lateral Inhibition Gradient Proof,
                        Multi-Family Base-Competence Bound & Counterexample F21 Sentinel Closure
  - Cycle 29 (B53-B57): Multi-Layer Convex-Isometry Depth Stability & Cayley Zero-Init Gradient (B53),
                        Waddington Exon Dropout Strict-Convexity Closure of F20b (B54), Iterative
                        Sandbox Traceback Repair Markov Convergence (B55), Counterexample F22 Self-Fuzz
                        Blindspot & Differential Fuzzing F21 Closure (B56), and PyTorch-to-C99 Compilation
                        Equivalence (B57).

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
from proofs.verify_zoe_cycle28_real_bio_helix import run_all as run_b49_b52  # noqa: E402
from proofs.verify_zoe_cycle29_deep_bio_helix import run_all as run_b53_b57  # noqa: E402
from proofs.verify_zoe_ltb_braided_theorems import run_all as run_b41_b44  # noqa: E402


def run_all() -> dict[str, Any]:
    s25 = run_b37_b40()
    s26 = run_b41_b44()
    s27 = run_b45_b48()
    s28 = run_b49_b52()
    s29 = run_b53_b57()
    theorems = [*s25["theorems"], *s26["theorems"], *s27["theorems"], *s28["theorems"], *s29["theorems"]]
    all_proved = bool(
        s25["all_proved"]
        and s26["all_proved"]
        and s27["all_proved"]
        and s28["all_proved"]
        and s29["all_proved"]
    )
    payload: dict[str, Any] = {
        "contract": "zoe-unified-thpb-bio-helix-theorems/v2.0",
        "architecture_name": "Trillion Helix Performance Braiding x Deep Waddington Bio-Helix (Cycles 25-29)",
        "axiom": "measurement != evidence != belief update != action",
        "sympy_version": s29["sympy_version"],
        "theorem_range": "B37-B57",
        "passed": sum(1 for t in theorems if t.get("status") == "PROVED"),
        "total": len(theorems),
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
