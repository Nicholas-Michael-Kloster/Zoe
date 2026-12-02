"""Tier 0: Suite infrastructure self-checks (collection safety, counts, isolation, guarded hygiene)."""
from __future__ import annotations

import ast
import configparser
import os
from pathlib import Path
import re

import pytest

from .conftest import (
    ALL_10_PERSONA_KEYS,
    CANONICAL_9_SISTER_KEYS,
    CANONICAL_PERSONAS,
    LIVE_RESERVED_PORTS,
    REPO_ROOT,
    SUITE_DIR,
    ensure_monorepo_sys_path,
)
from .helpers import assert_no_forbidden_imports, check_sealed_protected_files_intact

pytestmark = pytest.mark.tier0


def test_pytest_markers_registered_without_warnings(pytestconfig: pytest.Config) -> None:
    """Verify tier0..tier5 are registered in both pytest.ini and runtime pytest config."""
    ini_path = SUITE_DIR / "pytest.ini"
    assert ini_path.is_file(), "Missing tests/e2e_sisters_voice_apps/pytest.ini"
    cp = configparser.ConfigParser()
    cp.read(ini_path, encoding="utf-8")
    ini_markers = cp.get("pytest", "markers", fallback="")
    registered = {
        line.split(":", 1)[0].strip()
        for line in pytestconfig.getini("markers")
        if ":" in line
    }
    for marker in ("tier0", "tier1", "tier2", "tier3", "tier4", "tier5"):
        assert f"{marker}:" in ini_markers, f"{marker} missing from pytest.ini"
        assert marker in registered, f"{marker} missing from runtime pytestconfig markers"


def test_tier_minimum_test_counts_via_ast() -> None:
    """AST-verify Tiers 1-4 meet all TEST_INFRA.md thresholds (>=40, >=40, >=8, >=5, total >=93)."""
    expected_modules = {
        "test_tier1_features.py": 40,
        "test_tier2_boundaries.py": 40,
        "test_tier3_pairwise.py": 8,
        "test_tier4_workloads.py": 5,
    }
    counts: dict[str, int] = {}
    for fname, min_req in expected_modules.items():
        path = SUITE_DIR / fname
        assert path.is_file(), f"Missing tier module {fname}"
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        fn_names = [
            n.name for n in tree.body
            if isinstance(n, ast.FunctionDef) and n.name.startswith("test_")
        ]
        counts[fname] = len(fn_names)
        assert len(fn_names) >= min_req, f"{fname} has {len(fn_names)} tests, expected >= {min_req}"

    # Verify Tier 1 and Tier 2 each have >=5 tests per feature F1..F8
    for fname in ("test_tier1_features.py", "test_tier2_boundaries.py"):
        tree = ast.parse((SUITE_DIR / fname).read_text(encoding="utf-8"), filename=fname)
        fn_names = [n.name for n in tree.body if isinstance(n, ast.FunctionDef) and n.name.startswith("test_")]
        for f_idx in range(1, 9):
            f_tests = [name for name in fn_names if f"_f{f_idx}_" in name]
            assert len(f_tests) >= 5, f"{fname} has only {len(f_tests)} tests for F{f_idx} (expected >=5)"

    total_t1_t4 = sum(counts.values())
    assert total_t1_t4 >= 93, f"Total Tiers 1-4 count {total_t1_t4} < 93"


def test_canonical_10_persona_spec_integrity() -> None:
    """Verify CANONICAL_PERSONAS matches guiai.gem.zoe_sisters + Clara schema."""
    ensure_monorepo_sys_path()
    from guiai.gem.zoe_sisters import CANONICAL_SISTER_COORDS, ZOE_SISTERS

    assert len(CANONICAL_PERSONAS) == 10
    assert tuple(CANONICAL_PERSONAS.keys()) == ALL_10_PERSONA_KEYS
    assert len(ZOE_SISTERS) == 9

    coords_seen: set[tuple[int, int]] = set()
    shortcuts_seen: set[str] = set()
    for spec in ZOE_SISTERS:
        key = spec.name.lower()
        assert key in CANONICAL_9_SISTER_KEYS
        row = CANONICAL_PERSONAS[key]
        assert row["name"] == spec.name
        assert row["signet"] == spec.signet
        assert row["coord"] == CANONICAL_SISTER_COORDS[key]
        assert row["accent_hex"].lower() == spec.accent_hex.lower()
        assert row["voice_shortcut"] == spec.voice_shortcut
        assert row["pitch_hz"] == spec.pitch_hz
        assert row["rate_pct"] == spec.rate_pct
        assert row["eq_curve"] == spec.eq_curve
        assert row["fx_preset"] == spec.fx_preset
        coords_seen.add(row["coord"])
        shortcuts_seen.add(row["voice_shortcut"])

    assert len(coords_seen) == 9
    clara = CANONICAL_PERSONAS["clara"]
    assert clara["is_peer"] is True
    assert clara["coord"] == "peer"
    assert clara["voice_shortcut"] not in shortcuts_seen
    for row in CANONICAL_PERSONAS.values():
        assert re.match(r"^#[0-9a-fA-F]{6}$", row["accent_hex"]), f"Bad accent_hex in {row['key']}"


def test_ephemeral_port_and_home_isolation_fixtures(
    isolated_home: Path,
    closed_loopback_port: int,
) -> None:
    """Verify isolated_home redirects HOME/Path.home() and closed_loopback_port avoids reserved ports."""
    assert isolated_home.is_dir()
    assert Path.home() == isolated_home
    assert Path(os.environ["HOME"]) == isolated_home
    assert not str(Path.home()).startswith("/home/cowboy/.zoe")
    assert Path("/home/cowboy").resolve() != isolated_home
    assert isinstance(closed_loopback_port, int) and closed_loopback_port > 1024
    assert closed_loopback_port not in LIVE_RESERVED_PORTS


def test_no_forbidden_imports_or_guarded_path_mutations_in_suite() -> None:
    """Confirm the E2E suite never imports 4b68ef7a guarded modules or mutates sealed files."""
    assert_no_forbidden_imports(SUITE_DIR)
    check_sealed_protected_files_intact(REPO_ROOT)


def test_collection_safe_lazy_import_discipline() -> None:
    """Verify Tier 1-4 test modules have zero top-level imports of M1-M4 implementation modules."""
    disallowed_top_level = {
        "zoe_desktop",
        "zoe_gem_desktop",
        "zoe_rome_fusion",
        "zoe_sisters",
        "zoe_clara",
        "zoe_voice",
        "code_elegance_analyzer",
    }
    for fname in (
        "test_tier1_features.py",
        "test_tier2_boundaries.py",
        "test_tier3_pairwise.py",
        "test_tier4_workloads.py",
    ):
        path = SUITE_DIR / fname
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=fname)
        for node in tree.body:
            if isinstance(node, ast.Import):
                for alias in node.names:
                    for bad in disallowed_top_level:
                        assert bad not in alias.name, f"Top-level import {alias.name} violates lazy discipline in {fname}"
            elif isinstance(node, ast.ImportFrom):
                mod = node.module or ""
                for bad in disallowed_top_level:
                    assert bad not in mod, f"Top-level import from {mod} violates lazy discipline in {fname}"
