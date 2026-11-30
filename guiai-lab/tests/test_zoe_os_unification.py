"""Unit and CLI integration tests for Zoe-GEM OS 42-component unification."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from guiai.gem import gemos_view
from guiai.gem.zoe_gem_os import (
    list_os_units,
    load_os_unification_manifest,
    render_gem_desktop_catalog,
    run_export_airlock,
    spotlight_route,
    verify_os_unification,
)

REPO_ROOT = Path(__file__).resolve().parents[2]


def test_unification_covers_all_42_portfolio_components() -> None:
    report = verify_os_unification(REPO_ROOT)
    assert report["ok"] is True, json.dumps(report, indent=2)
    assert report["expected_component_count"] == 42
    assert report["mapped_component_count"] == 42
    assert report["unmapped_components"] == []
    assert report["extra_components"] == []
    assert report["duplicate_components"] == []
    assert report["missing_source_paths"] == []
    assert report["invalid_sisters"] == []
    assert report["sentience_claimed"] is False
    assert report["external_actions"] == 0
    assert report["clinical_action_authorized"] is False
    assert report["cure_claim"] is False
    assert report["auto_flash_allowed"] is False


def test_unification_manifest_and_filters() -> None:
    manifest = load_os_unification_manifest(REPO_ROOT)
    assert manifest["contract"] == "zoe-gem-os-unification/v1"
    all_units = list_os_units(repo_root=REPO_ROOT)
    assert len(all_units) == 34

    sys_units = list_os_units(repo_root=REPO_ROOT, kind="sys")
    acc_units = list_os_units(repo_root=REPO_ROOT, kind="acc")
    app_units = list_os_units(repo_root=REPO_ROOT, kind="app")
    assert len(sys_units) + len(acc_units) + len(app_units) == len(all_units)
    assert all(u.unit_id.endswith(".SYS") for u in sys_units)
    assert all(u.unit_id.endswith(".ACC") for u in acc_units)
    assert all(u.unit_id.endswith(".APP") for u in app_units)

    for suite_id in range(1, 6):
        suite_units = list_os_units(repo_root=REPO_ROOT, suite=suite_id)
        assert len(suite_units) >= 5

    mono_units = list_os_units(repo_root=REPO_ROOT, sister="mono")
    assert any(u.unit_id == "SYSCALL.SYS" for u in mono_units)
    assert any(u.unit_id == "EXPORT.ACC" for u in mono_units)


@pytest.mark.parametrize(
    ("query", "expected"),
    [
        ("block prompt injection on shell syscall", "SYSCALL.SYS"),
        ("lint capability policy trust planes and authorization intent", "CAPO.ACC"),
        ("encrypt private poetry drawer with chacha20", "VAULT.SYS"),
        ("audit github tos compliance before publish", "EXPORT.ACC"),
        ("sqlite blake3 event journal ledger", "JOURNAL.SYS"),
        ("live local docker localhost topology blast radius", "SYSMAP.APP"),
        ("custom vm bytecode rxvm disassembler", "AUDIT.APP"),
        ("kloster accessible volume a_tau metacognition", "VOLUME.SYS"),
        ("tiered virtual memory paging and chainsaw lobe router", "MEMBUS.SYS"),
        ("scrub whisper audio metadata firewall", "AUDIO.SYS"),
        ("oklab perceptual color cusum drift cascade", "COLOR.SYS"),
        ("preclinical protein sequence homology dorothy", "DOROTHY.APP"),
        ("zero js animated svg architecture block diagram", "DRAWPLUS.APP"),
    ],
)
def test_spotlight_semantic_routing(query: str, expected: str) -> None:
    result = spotlight_route(query, repo_root=REPO_ROOT, top_k=3)
    assert result["best"] is not None
    assert result["best"]["id"] == expected
    assert result["sentience_claimed"] is False
    assert result["external_actions"] == 0


def test_spotlight_rejects_blank_query() -> None:
    with pytest.raises(ValueError):
        spotlight_route("   ", repo_root=REPO_ROOT)


def test_export_airlock_validates_allowlist() -> None:
    airlock = run_export_airlock(REPO_ROOT)
    assert airlock["ok"] is True
    assert airlock["audit_tool_present"] is True
    assert airlock["allowlist_entries"] > 0
    assert airlock["valid_entries"] == airlock["allowlist_entries"]


def test_desktop_catalog_and_gemos_cli(capsys: pytest.CaptureFixture[str]) -> None:
    text = render_gem_desktop_catalog(repo_root=REPO_ROOT)
    assert "ZOE-GEM OS (GEMZ) UNIFIED CATALOG" in text
    assert "SYSCALL.SYS" in text
    assert "SPOTLIGHT.ACC" in text
    assert "DRAWPLUS.APP" in text

    assert gemos_view.main(["status", "--json"]) == 0
    st = json.loads(capsys.readouterr().out)
    assert st["unified_source_components"] == 42
    assert st["unified_os_units"] == 34

    assert gemos_view.main(["catalog", "--suite", "5", "--json"]) == 0
    cat = json.loads(capsys.readouterr().out)
    assert cat["unit_count"] == 8
    assert all(u["suite"] == 5 for u in cat["units"])

    assert gemos_view.main(["spotlight", "scrub audio metadata for whisper", "--json"]) == 0
    sp = json.loads(capsys.readouterr().out)
    assert sp["best"]["id"] == "AUDIO.SYS"

    assert gemos_view.main(["airlock", "--json"]) == 0
    al = json.loads(capsys.readouterr().out)
    assert al["ok"] is True

    assert gemos_view.main(["unify-verify", "--json"]) == 0
    uv = json.loads(capsys.readouterr().out)
    assert uv["ok"] is True
