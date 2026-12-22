"""Zoe unified CLI and Operational Metacognition white-box control engine."""

from __future__ import annotations

__version__ = "1.1.0"

CONSTITUTIONAL_INVARIANTS: dict[str, bool] = {
    "advisory_only": True,
    "clinical_action_authorized": False,
    "cure_claim": False,
    "wet_lab_validation_required": True,
    "sentience_claimed": False,
    "zoe_clone_claimed": False,
    "l5_agi_qualified": False,
}

__all__ = ["__version__", "CONSTITUTIONAL_INVARIANTS"]
