#!/usr/bin/env python3
"""
Real Live FDA Drug-Interaction, CYP450 & Seizure-Threshold Clash Auditor.

Thin backward-compatible standalone shim delegating to `neuro_suite.builds.clash_auditor`.
Strictly open computational pharmacology intelligence (NOT medical advice). Always verify
every finding with a licensed pharmacist, neuro-oncologist, or neurologist before changing therapy.
Zero simulations, zero personal PII, zero em dashes (U+2014).
"""

from __future__ import annotations

import sys
from collections.abc import Sequence

from neuro_suite.builds.clash_auditor import (
    CLASS_KEYWORDS,
    ENZYMES,
    RISK_PATTERNS,
    USER_AGENT,
    ValidationError,
    audit_regimen,
    clean_str,
    compute_cns_mpo,
    extract_cyp_roles,
    fetch_chembl_bbb,
    fetch_dailymed_spls,
    fetch_fda_label,
    fetch_json,
    fetch_rxnorm_info,
    find_excerpt,
    main as _clash_main,
    render_markdown,
    validate_regimen_drugs,
)


def main(argv: Sequence[str] | None = None) -> int:
    """Run standalone FDA Clash Auditor CLI."""
    return _clash_main(argv)


__all__ = [
    "USER_AGENT",
    "ENZYMES",
    "RISK_PATTERNS",
    "CLASS_KEYWORDS",
    "ValidationError",
    "clean_str",
    "compute_cns_mpo",
    "fetch_json",
    "validate_regimen_drugs",
    "fetch_rxnorm_info",
    "fetch_dailymed_spls",
    "fetch_fda_label",
    "fetch_chembl_bbb",
    "extract_cyp_roles",
    "find_excerpt",
    "audit_regimen",
    "render_markdown",
    "main",
]

if __name__ == "__main__":
    sys.exit(main())
