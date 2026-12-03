#!/usr/bin/env python3
"""Deterministic end-to-end runner for Zoe 3D/4D CAD Morphogenesis & Body-to-Mind suite."""

from __future__ import annotations

import json
import sys
from pathlib import Path

PACKAGE_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = PACKAGE_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from zoe_morphogenesis.cli import run_full_suite  # noqa: E402


def main() -> int:
    report = run_full_suite(PACKAGE_ROOT)
    summary = {
        "contract_id": report["contract_id"],
        "all_parts_watertight": report["stage3_metrics"]["all_parts_watertight"],
        "total_vertices": report["stage3_metrics"]["total_vertices"],
        "total_triangles": report["stage3_metrics"]["total_triangles"],
        "sympy_all_verified": report["sympy_proofs"]["all_verified"],
        "sensorimotor_passed": report["sensorimotor_suite"]["all_passed"],
        "sensorimotor_passed_count": report["sensorimotor_suite"]["passed_count"],
        "literature_passed": report["literature_validation"]["passed"],
        "provenance_sha256": report["provenance"]["sha256"],
        "provenance_sha384": report["provenance"]["sha384"],
        "provenance_sha3_384": report["provenance"]["sha3_384"],
    }
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
