#!/usr/bin/env python3
"""End-to-end deterministic runner for Zoe 9-Brain Cephalopod Embodiment (M1+M2+M3)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

PACKAGE_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = PACKAGE_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from zoe_cephalopod.cli import run_full_suite  # noqa: E402


def main() -> int:
    report = run_full_suite(PACKAGE_ROOT)
    summary = {
        "contract_id": report["contract_id"],
        "ok": report["ok"],
        "all_parts_watertight": report["stage3_metrics"]["all_parts_watertight"],
        "unified_sculpture_watertight": report["stage3_metrics"]["sculpture_stats"]["is_watertight"],
        "total_vertices": report["stage3_metrics"]["total_vertices"],
        "total_triangles": report["stage3_metrics"]["total_faces"],
        "min_joint_overlap_mm": report["stage3_metrics"]["min_joint_overlap_mm"],
        "dof_count": report["dof_count"],
        "sensory_all_passed": report["sensory_suite"]["all_passed"],
        "nine_brain_c_k": report["nine_brain_arbitration"]["theorem15_consensus"]["C_K"],
        "ergo_offline_tier": report["ergo_cortex_offline"]["active_tier"],
        "ergo_cloud_cost_usd": report["ergo_cortex_offline"]["cloud_cost_usd"],
        "sha256sums_file_count": report["sha256sums_manifest"]["file_count"],
        "provenance_sha256": report["provenance"]["sha256"],
        "provenance_sha384": report["provenance"]["sha384"],
        "provenance_sha3_384": report["provenance"]["sha3_384"],
    }
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
