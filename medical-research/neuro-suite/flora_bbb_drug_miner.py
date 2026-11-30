#!/usr/bin/env python3
"""
Build #6 (Flora -2,1): Real FDA-Approved Drug-Repurposing & BBB Bioactivity Miner.

Thin backward-compatible standalone shim delegating to `neuro_suite.builds.bbb_miner`.
Zero simulations, zero synthetic numbers, zero third-party PII, zero em dashes (U+2014).
Strictly open computational pharmacology research (NOT medical advice or treatment recommendation).
"""

from __future__ import annotations

import sys
from collections.abc import Sequence

from neuro_suite.builds.bbb_miner import (
    TARGETS,
    TARGET_BY_GENE,
    USER_AGENT,
    ValidationError,
    _ramp,
    compute_cns_mpo,
    cross_check_clinical_trials,
    fetch_approved_bbb_drugs,
    fetch_json,
    main as _bbb_main,
    mine_wetlab_activities,
    parse_targets,
    render_markdown,
    run_bbb_miner,
)


def main(argv: Sequence[str] | None = None) -> int:
    """Run standalone Flora BBB Drug Miner CLI."""
    return _bbb_main(argv)


__all__ = [
    "USER_AGENT",
    "TARGETS",
    "TARGET_BY_GENE",
    "ValidationError",
    "_ramp",
    "compute_cns_mpo",
    "fetch_json",
    "parse_targets",
    "fetch_approved_bbb_drugs",
    "mine_wetlab_activities",
    "cross_check_clinical_trials",
    "run_bbb_miner",
    "render_markdown",
    "main",
]

if __name__ == "__main__":
    sys.exit(main())
