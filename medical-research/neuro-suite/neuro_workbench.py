#!/usr/bin/env python3
"""Standalone launcher for the Neuro-Suite Dark-Observatory PyQt6 Desktop Workbench."""

from __future__ import annotations

import sys

from neuro_suite.core.formatting import strip_em_dashes
from neuro_suite.core.validation import ValidationError
from neuro_suite.gui.app import launch_workbench


def main() -> int:
    """Launch the Neuro-Suite Desktop Workbench with CLI arguments."""
    try:
        return int(launch_workbench(sys.argv[1:]))
    except (ValidationError, ValueError) as exc:
        sys.stderr.write(strip_em_dashes(f"Validation error: {exc}\n"))
        return 2
    except Exception as exc:
        sys.stderr.write(strip_em_dashes(f"Error: {exc}\n"))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
