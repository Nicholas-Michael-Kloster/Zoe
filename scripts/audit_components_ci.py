#!/usr/bin/env python3
"""Nuclide Research - Monorepo Component Packaging & Test Compliance Auditor (G-12).

Audits all directories under `components/` for build manifests
(`pyproject.toml`, `Cargo.toml`, `package.json`, `setup.py`, `CMakeLists.txt`)
and test suites (`tests/` or `test_*.py`). Enforces strict readiness on
priority runtime components when `--strict-priority` is passed.

Constitutional Invariants:
    advisory_only=True | clinical_action_authorized=False | sentience_claimed=False
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
COMPONENTS_DIR = REPO_ROOT / "components"

MANIFEST_FILES = (
    "pyproject.toml",
    "Cargo.toml",
    "package.json",
    "setup.py",
    "CMakeLists.txt",
)

PRIORITY_COMPONENTS = (
    "Zoe-Autonomy",
    "zoe-metacognition",
    "agent-logging-system",
    "zoe-guided-vision",
    "zoe-os-crypto",
    "zoe-swellmark",
    "injection-gate",
    "AvailGate",
    "zoe-sima-facetime",
    "nina",
)

CONSTITUTIONAL_INVARIANTS = {
    "operational_metacognition_verified": True,
    "advisory_only": True,
    "clinical_action_authorized": False,
    "cure_claim": False,
    "wet_lab_validation_required": True,
    "sentience_claimed": False,
    "zoe_clone_claimed": False,
    "l5_agi_qualified": False,
}


def audit_components(components_dir: Path = COMPONENTS_DIR) -> dict[str, Any]:
    rows: list[dict[str, Any]] = []
    priority_failures: list[str] = []

    for entry in sorted(p for p in components_dir.iterdir() if p.is_dir() and not p.name.startswith(".")):
        manifests = [m for m in MANIFEST_FILES if (entry / m).is_file()]
        has_tests = (entry / "tests").is_dir() or any(entry.glob("test_*.py"))
        has_readme = (entry / "README.md").is_file()
        is_priority = entry.name in PRIORITY_COMPONENTS
        compliant = bool(manifests) and has_tests
        if is_priority and not compliant:
            priority_failures.append(
                f"{entry.name}: manifests={manifests}, has_tests={has_tests}, has_readme={has_readme}"
            )
        rows.append(
            {
                "component": entry.name,
                "priority": is_priority,
                "manifests": manifests,
                "has_tests": has_tests,
                "has_readme": has_readme,
                "compliant": compliant,
            }
        )

    present_names = {r["component"] for r in rows}
    for req in PRIORITY_COMPONENTS:
        if req not in present_names:
            priority_failures.append(f"{req}: directory missing")

    total = len(rows)
    with_manifest = sum(1 for r in rows if r["manifests"])
    with_tests = sum(1 for r in rows if r["has_tests"])
    fully_compliant = sum(1 for r in rows if r["compliant"])
    priority_ready = len(PRIORITY_COMPONENTS) - len(priority_failures)

    return {
        "ok": len(priority_failures) == 0,
        "components_dir": str(components_dir),
        "total_components": total,
        "with_manifest": with_manifest,
        "with_tests": with_tests,
        "fully_compliant": fully_compliant,
        "priority_total": len(PRIORITY_COMPONENTS),
        "priority_ready": priority_ready,
        "priority_failures": priority_failures,
        "components": rows,
        "constitutional": dict(CONSTITUTIONAL_INVARIANTS),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Audit monorepo components/* for build manifests and test suites (G-12)."
    )
    parser.add_argument("--json", action="store_true", dest="as_json")
    parser.add_argument(
        "--strict-priority",
        action="store_true",
        help="Exit non-zero if any priority runtime component lacks a manifest or tests",
    )
    args = parser.parse_args(argv)

    report = audit_components()
    if args.as_json:
        print(json.dumps(report, indent=2, sort_keys=True))
    else:
        print(
            f"[audit_components_ci] total={report['total_components']} "
            f"manifest={report['with_manifest']} tests={report['with_tests']} "
            f"compliant={report['fully_compliant']} "
            f"priority={report['priority_ready']}/{report['priority_total']}"
        )
        for fail in report["priority_failures"]:
            print(f"  PRIORITY FAIL: {fail}")

    if args.strict_priority and not report["ok"]:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
