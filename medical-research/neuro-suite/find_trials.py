#!/usr/bin/env python3
"""
Instant U.S. Brain Tumor Clinical Trial & Molecular Biomarker Matcher (Live NIH ClinicalTrials.gov v2).

Thin backward-compatible standalone shim delegating to `neuro_suite.builds.trials`.
Zero simulations, zero tracking, zero third-party PII, zero em dashes (U+2014).
Strictly open clinical trial navigation (NOT medical advice).
"""

from __future__ import annotations

import sys
from collections.abc import Sequence

from neuro_suite.builds.trials import (
    US_STATES,
    ValidationError,
    clean_str,
    normalize_phase,
    normalize_state,
    render_brief,
    render_pdf_brief,
    search_trials,
    standalone_main,
)


def main(argv: Sequence[str] | None = None) -> int:
    """Run standalone Clinical Trial & Biomarker Matcher CLI."""
    return standalone_main(argv)


__all__ = [
    "US_STATES",
    "ValidationError",
    "clean_str",
    "normalize_phase",
    "normalize_state",
    "render_brief",
    "render_pdf_brief",
    "search_trials",
    "main",
]

if __name__ == "__main__":
    sys.exit(main())
