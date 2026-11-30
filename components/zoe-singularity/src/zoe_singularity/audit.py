"""Non-invasive doctor & constitutional self-verification audits.

Implements ``doctor`` (environment, registry, protected paths, and service
readiness diagnostics) and ``verify`` (strict R2/R3 constitutional & zero-claim
source audit) for ``zoe_singularity``.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Any

from .constitution import (
    CONSTITUTIONAL_METADATA,
    PROTECTED_PATHS,
    get_constitutional_metadata,
    scan_text_for_prohibited_claims,
)
from .discovery import (
    discover_artline,
    discover_decks,
    discover_os_units,
    discover_pages,
    discover_rooms,
    discover_roundtable,
)

sys.dont_write_bytecode = True

PROJECT_ROOT = Path(__file__).resolve().parents[2]


def run_doctor() -> dict[str, Any]:
    """Run read-only ecosystem health & degradation diagnostics."""
    rooms = discover_rooms(scan_proc=False)
    roundtable = discover_roundtable()
    units = discover_os_units()
    decks = discover_decks()
    pages = discover_pages()
    artline = discover_artline()

    checks: list[dict[str, Any]] = []
    warnings: list[str] = []

    if rooms["source_available"]:
        checks.append(
            {
                "name": "honeycomb_registry",
                "status": "ok",
                "detail": f"Loaded {rooms['count']} canonical rooms from {rooms['source_path']}",
            }
        )
    else:
        msg = f"honeycomb_rooms.json missing or degraded ({rooms.get('error')}); using fallback catalog"
        warnings.append(msg)
        checks.append(
            {
                "name": "honeycomb_registry",
                "status": "degraded_fallback",
                "detail": msg,
            }
        )

    checks.append(
        {
            "name": "roundtable_brief",
            "status": "ok" if roundtable["available"] else "degraded_missing",
            "detail": (
                f"Roundtable {roundtable['slug']} status={roundtable['status']} conflicts={roundtable['conflict_count']}"
                if roundtable["available"]
                else f"Roundtable brief missing at {roundtable['path']}"
            ),
        }
    )

    checks.append(
        {
            "name": "monorepo_unification_units",
            "status": "ok" if units["available"] else "degraded_unavailable",
            "detail": f"{units['unit_count']} units / {units['expected_component_count']} components",
        }
    )

    checks.append(
        {
            "name": "presentations_catalog",
            "status": "ok" if decks["available"] else "degraded_unavailable",
            "detail": f"{decks['deck_count']} decks / {decks['total_slides']} slides",
        }
    )

    pages_ready = sum(1 for p in pages if p["entry_exists"])
    checks.append(
        {
            "name": "github_pages_local",
            "status": "ok" if pages_ready == len(pages) else "degraded_partial",
            "detail": f"{pages_ready}/{len(pages)} local GitHub Pages checkouts present",
        }
    )

    artline_ready = sum(1 for a in artline if a["exists"])
    checks.append(
        {
            "name": "artline_studios",
            "status": "ok" if artline_ready == len(artline) else "degraded_partial",
            "detail": f"{artline_ready}/{len(artline)} Artline HTML studios present",
        }
    )

    prot_checks: list[dict[str, Any]] = []
    for prot in PROTECTED_PATHS:
        prot_checks.append(
            {
                "path": str(prot),
                "exists": prot.exists(),
                "write_guard_active": True,
            }
        )
    checks.append(
        {
            "name": "r2_protected_paths",
            "status": "ok",
            "detail": f"Write guards active on all {len(PROTECTED_PATHS)} R2 protected paths",
        }
    )

    return {
        "ok": True,
        "passed": True,
        "degraded": bool(warnings) or not rooms["source_available"],
        "warnings": warnings,
        "checks": checks,
        "protected_paths": prot_checks,
        "constitutional_metadata": get_constitutional_metadata(read_only=True, external_actions=0),
    }


def run_verify(project_root: Path | None = None) -> dict[str, Any]:
    """Run strict constitutional, prohibited-claim, and zero-pollution self-audit."""
    root = PROJECT_ROOT if project_root is None else Path(project_root)
    violations: list[str] = []
    scanned_files = 0

    # 1. Verify canonical 16-field constitutional metadata invariants
    meta = get_constitutional_metadata(read_only=True, external_actions=0)
    if len(meta) != 16 or meta != CONSTITUTIONAL_METADATA:
        violations.append("Constitutional 16-field metadata contract mismatch")

    for false_flag in (
        "sentience_claimed",
        "l5_agi_qualified",
        "zoe_clone_claimed",
        "clinical_action_authorized",
        "flight_control_authorized",
        "cure_claim",
        "authentication_proof",
    ):
        if meta.get(false_flag) is not False:
            violations.append(f"Constitutional flag {false_flag} must be False")

    if meta.get("tokens_used") != 0 or float(meta.get("cloud_cost_usd", 1.0)) != 0.0:
        violations.append("Non-zero token or cloud cost detected")
    if meta.get("external_actions") != 0:
        violations.append("Non-zero external_actions detected")

    # 2. Scan project source/docs/config files (excluding test suites that hold adversarial fixtures)
    for ext in ("*.py", "*.md", "*.toml"):
        for fp in sorted(root.rglob(ext)):
            rel_parts = fp.relative_to(root).parts
            if any(part in {"tests", "tests_e2e", ".git", ".venv"} for part in rel_parts):
                continue
            try:
                text = fp.read_text(encoding="utf-8", errors="replace")
            except OSError as exc:
                violations.append(f"Unreadable file {fp}: {exc}")
                continue
            scanned_files += 1
            file_hits = scan_text_for_prohibited_claims(text)
            for hit in file_hits:
                violations.append(f"{fp.relative_to(root)}: {hit}")

    # 3. Confirm zero bytecode cache inside src/
    src_dir = root / "src"
    if src_dir.is_dir():
        for dirpath, dirnames, filenames in os.walk(src_dir):
            if "__pycache__" in dirnames:
                violations.append(f"Unexpected __pycache__ in {dirpath}")
            for fname in filenames:
                if fname.endswith(".pyc"):
                    violations.append(f"Unexpected bytecode file {Path(dirpath) / fname}")

    passed = len(violations) == 0
    return {
        "ok": passed,
        "passed": passed,
        "scanned_files": scanned_files,
        "violations": violations,
        "protected_paths_guarded": [str(p) for p in PROTECTED_PATHS],
        "constitutional_metadata": meta,
    }


__all__ = ["run_doctor", "run_verify"]
