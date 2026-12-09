"""Tests for Zoe-GEM OS v2: 6 Suites / 55 Components, 40 Executable OS Units, Ablation, GEOS64, HAL, REFINE & CLI."""

from __future__ import annotations

import json
from pathlib import Path

from guiai.gem import gemos_view
from guiai.gem.geometry import verify as verify_scene
from guiai.gem.operating_environment import GemOperatingEnvironment
from guiai.gem.zoe_gem_os import (
    UNIFIED_OS_LAYERS,
    ablation_distillation_report,
    build_geos_gem_bundle,
    classify_host_silicon_tier,
    list_folded_components,
    list_os_units,
    list_unified_components,
    load_os_unification_manifest,
    os_suite_status,
    render_gem_desktop_catalog,
    resolve_silicon_tier,
    run_export_airlock,
    run_refinement_audit,
    spotlight_route,
    unified_os_document,
    verify_geos64_static,
    verify_hal_contract,
    verify_os_unification,
    verify_unified_os,
)
from guiai.gem.zoe_gem_os import zoe_os_runtime

REPO_ROOT = Path(__file__).resolve().parents[2]


def test_unified_os_v2_manifest_covers_55_active_and_5_folded_zero_orphans() -> None:
    report = verify_unified_os(REPO_ROOT, include_airlock=False)
    assert report["ok"] is True, report["checks"]
    assert report["contract"] == "zoe-gem-os-unification/v2"

    status = report["status"]
    assert status["total_components"] == 55
    assert status["sources_present"] == 55
    assert status["folded_count"] == 9
    assert status["suite_count"] == 6
    assert status["canonical_repository"] == "https://github.com/Nicholas-Michael-Kloster/Zoe"
    assert [s["component_count"] for s in status["suites"]] == [10, 9, 8, 13, 11, 4]

    ablation = report["ablation"]
    assert ablation["ok"] is True
    assert ablation["components_dir_total"] == 60
    assert ablation["active_component_dirs"] == 51
    assert ablation["folded_component_dirs"] == 9
    assert ablation["module_backed_units"] == 4
    assert ablation["orphan_count"] == 0
    assert ablation["coverage_percent"] == 100.0

    inv = status["constitutional_invariants"]
    assert inv["sentience_claimed"] is False
    assert inv["l5_agi_qualified"] is False
    assert inv["clinical_action_authorized"] is False
    assert inv["cure_claim"] is False
    assert inv["auto_flash_allowed"] is False
    assert inv["experimental_only"] is True
    assert inv["production_ready"] is False
    assert inv["unbreakable_claim"] is False
    assert inv["loopback_only"] is True
    assert inv["tokens_used"] == 0
    assert inv["external_actions"] == 0


def test_executable_os_units_and_42_portfolio_lock_coverage() -> None:
    report = verify_os_unification(REPO_ROOT)
    assert report["ok"] is True, json.dumps(report, indent=2)
    assert report["expected_component_count"] == 42
    assert report["mapped_component_count"] == 42
    assert report["unit_count"] == 40
    assert report["tier2_unit_count"] == 6
    assert report["unmapped_components"] == []
    assert report["extra_components"] == []
    assert report["duplicate_components"] == []
    assert report["missing_source_paths"] == []
    assert report["invalid_sisters"] == []
    assert report["sentience_claimed"] is False
    assert report["external_actions"] == 0
    assert report["clinical_action_authorized"] is False

    manifest = load_os_unification_manifest(REPO_ROOT)
    assert manifest["contract"] == "zoe-gem-os-unification/v2"
    all_units = list_os_units(repo_root=REPO_ROOT)
    assert len(all_units) == 40
    assert len(list_os_units(repo_root=REPO_ROOT, tier="wave1_2_portfolio")) == 34
    assert len(list_os_units(repo_root=REPO_ROOT, tier="tier2_standalone")) == 6

    sys_units = list_os_units(repo_root=REPO_ROOT, kind="sys")
    acc_units = list_os_units(repo_root=REPO_ROOT, kind="acc")
    app_units = list_os_units(repo_root=REPO_ROOT, kind="app")
    assert len(sys_units) + len(acc_units) + len(app_units) == len(all_units)
    assert all(u.unit_id.endswith(".SYS") for u in sys_units)
    assert all(u.unit_id.endswith(".ACC") for u in acc_units)
    assert all(u.unit_id.endswith(".APP") for u in app_units)


def test_filtering_by_suite_sister_kind_and_folded_registry() -> None:
    suite1 = list_unified_components(REPO_ROOT, suite=1)
    assert len(suite1) == 10
    assert all(c["sister"] == "mono" for c in suite1)

    suite6 = list_unified_components(REPO_ROOT, suite=6)
    assert [c["os_unit"] for c in suite6] == ["CRYPTO.APP", "CIPHER.APP", "BOUNDS.SYS", "COLLIDER.APP"]
    assert all(c["source_present"] and c["source_kind"] == "file" for c in suite6)

    lumen_items = list_unified_components(REPO_ROOT, sister="lumen")
    assert {c["source_id"] for c in lumen_items} == {
        "nina",
        "dBA",
        "nuclide-color-framework-v2",
        "rhythm-lab",
    }

    sys_drivers = list_unified_components(REPO_ROOT, kind="sys")
    acc_units = list_unified_components(REPO_ROOT, kind="acc")
    app_units = list_unified_components(REPO_ROOT, kind="app")
    assert len(sys_drivers) + len(acc_units) + len(app_units) == 55

    folded = list_folded_components(REPO_ROOT)
    assert {f["source_id"] for f in folded} == {
        "Chalkboard",
        "hpux-tools",
        "pdf-signature-toolkit",
        "PALA",
        "zoe-os-crypto",
        "zoe-guided-vision",
        "zoe-swellmark",
        "zoe-sima-facetime",
        "zoe-metacognition",
    }
    assert all(f["source_present"] for f in folded)


def test_spotlight_acc_routes_across_all_6_suites_and_tier2() -> None:
    probes = [
        ("block prompt injection on shell syscall", "SYSCALL.SYS"),
        ("scrub audio metadata before whisper", "AUDIO.SYS"),
        ("check github tos compliance before push", "EXPORT.ACC"),
        ("draw animated svg block diagram", "DRAWPLUS.APP"),
        ("tiered virtual memory pager context", "MEMBUS.SYS"),
        ("custom vm bytecode disassembler onnx", "AUDIT.APP"),
        ("preclinical protein sequence homology dorothy", "DOROTHY.APP"),
        ("opa compliance scorecard constitution", "SCUBA.APP"),
        ("book grounded librarian citation verify", "LIBRARIAN.APP"),
        ("38-family cryptanalysis blind router observatory", "CRYPTO.APP"),
        ("kloster-arx-spn-128 boomerang experimental cipher", "CIPHER.APP"),
        ("shannon otp theorem13 impossibility bounds cliff", "BOUNDS.SYS"),
        ("synchrotron collider thermodynamics quantum optics", "COLLIDER.APP"),
        ("kevlar prompt-injection perimeter armor", "KEVLAR.SYS"),
        ("gem vdi aes geos64 c64 spatial compositor", "GEMVDI.SYS"),
        ("safeconvert emergency helpline 911 112 beacon", "SAFE.APP"),
    ]
    for query, expected_unit in probes:
        res = spotlight_route(query, REPO_ROOT, limit=3)
        assert res["match_count"] >= 1, query
        assert res["matches"][0]["os_unit"] == expected_unit, (query, res["matches"][0])
        assert res["best"]["id"] == expected_unit
        assert res["loopback_only"] is True
        assert res["external_actions"] == 0

    blank = spotlight_route("   ", REPO_ROOT)
    assert blank["match_count"] == 0
    assert blank["best"] is None


def test_export_acc_airlock_passes_clean_zero_unsuppressed() -> None:
    airlock = run_export_airlock(REPO_ROOT, fail_on="MEDIUM")
    assert airlock["ok"] is True, airlock["unsuppressed_samples"]
    assert airlock["exit_code"] == 0
    assert airlock["unsuppressed_at_or_above_fail_on"] == 0
    assert airlock["files_scanned"] > 1000
    assert len(airlock["manifest_merkle_sha384"]) == 96
    assert airlock["elapsed_ms"] >= 0.0
    assert airlock["allowlist_entries"] > 0
    assert airlock["audit_tool_present"] is True


def test_all_7_unified_os_gem_layers_verify_and_export(tmp_path: Path) -> None:
    assert len(UNIFIED_OS_LAYERS) == 7
    assert "suite6-cryptophysics" in UNIFIED_OS_LAYERS
    env = GemOperatingEnvironment(zoe_root=REPO_ROOT)
    for layer_id in UNIFIED_OS_LAYERS:
        scene, rep = unified_os_document(layer_id, REPO_ROOT)
        check = verify_scene(scene)
        assert check.passed, (layer_id, check.text())
        assert rep["module"] == layer_id
        opened = env.open(layer_id)
        assert opened["layer"] == layer_id
        gem_out = tmp_path / f"{layer_id}.gem"
        exported = env.export(layer_id, gem_out)
        assert gem_out.is_file() and gem_out.stat().st_size > 128
        assert exported["layer"] == layer_id


def test_geos64_hal_and_refine_kernel_subsystems(tmp_path: Path) -> None:
    geos = verify_geos64_static(tmp_path / "geos_verify")
    assert geos["ok"] is True
    assert geos["deterministic"] is True
    assert geos["d64_bytes"] == 174848
    assert geos["auto_flash_allowed"] is False
    assert geos["sentience_claimed"] is False

    bundle = build_geos_gem_bundle(tmp_path / "geos_bundle", write_preview=True)
    assert bundle["d64_spec_valid"] is True
    assert bundle["geos_disk_signature_present"] is True
    assert Path(bundle["artifacts"]["d64"]["path"]).stat().st_size == 174848
    assert Path(bundle["artifacts"]["prg"]["path"]).read_bytes()[:2] == b"\x01\x08"

    hal = verify_hal_contract()
    assert hal["ok"] is True
    assert hal["tier_count"] == 6
    assert resolve_silicon_tier("c64")["tier"] == "T0"
    assert resolve_silicon_tier("atari")["tier"] == "T1"
    assert resolve_silicon_tier("pixel")["tier"] == "T3"
    host = classify_host_silicon_tier({"profile": "LAPTOP_BARE_METAL", "probe": {"memory": {"ram_total_mb": 16384}}})
    assert host["resolved_tier"]["tier"] == "T4"

    ledger = tmp_path / "refine_ledger.jsonl"
    refine = run_refinement_audit(REPO_ROOT, ledger_path=ledger)
    assert refine["ok"] is True, refine["files"]
    assert refine["promotion_state"] == "VERIFIED"
    assert refine["total_em_dashes"] == 0
    assert ledger.is_file() and len(ledger.read_text(encoding="utf-8").splitlines()) == 1


def test_gemos_cli_unified_v2_and_catalog_subcommands(capsys, tmp_path: Path) -> None:
    text = render_gem_desktop_catalog(repo_root=REPO_ROOT)
    assert "ZOE-GEM OS (GEMZ) UNIFIED CATALOG" in text
    assert "SYSCALL.SYS" in text
    assert "SAFE.APP" in text

    assert gemos_view.main(["status", "--json"]) == 0
    st = json.loads(capsys.readouterr().out)
    assert st["unified_components"] == 55
    assert st["folded_components"] == 9
    assert st["os_suites"] == 6
    assert st["unified_os_units"] == 40
    assert st["unified_source_components"] == 42
    assert st["hal_silicon_tiers"] == 6
    assert st["geos64_ready"] is True
    assert st["canonical_repository"] == "https://github.com/Nicholas-Michael-Kloster/Zoe"

    assert gemos_view.main(["apps", "--suite", "6", "--json"]) == 0
    apps6 = json.loads(capsys.readouterr().out)
    assert apps6["count"] == 4
    assert {c["os_unit"] for c in apps6["components"]} == {"CRYPTO.APP", "CIPHER.APP", "BOUNDS.SYS", "COLLIDER.APP"}

    assert gemos_view.main(["catalog", "--suite", "5", "--json"]) == 0
    cat5 = json.loads(capsys.readouterr().out)
    assert cat5["unit_count"] == 11
    assert all(u["suite"] == 5 for u in cat5["units"])

    assert gemos_view.main(["ablation", "--json"]) == 0
    ab = json.loads(capsys.readouterr().out)
    assert ab["ok"] is True
    assert ab["orphan_count"] == 0
    assert ab["coverage_percent"] == 100.0

    assert gemos_view.main(["geos", "--build-d64", "--out-dir", str(tmp_path / "cli_geos"), "--json"]) == 0
    ge = json.loads(capsys.readouterr().out)
    assert ge["d64_spec_valid"] is True
    assert ge["auto_flash_allowed"] is False

    assert gemos_view.main(["hal", "--tier", "c64", "--json"]) == 0
    ha = json.loads(capsys.readouterr().out)
    assert ha["tier"] == "T0"

    assert gemos_view.main(["refine", "--json"]) == 0
    rf = json.loads(capsys.readouterr().out)
    assert rf["ok"] is True
    assert rf["promotion_state"] == "VERIFIED"

    assert gemos_view.main(["spotlight", "encrypt private poetry drawer", "--json"]) == 0
    sp = json.loads(capsys.readouterr().out)
    assert sp["matches"][0]["os_unit"] == "VAULT.SYS"

    assert gemos_view.main(["airlock", "--json"]) == 0
    al = json.loads(capsys.readouterr().out)
    assert al["ok"] is True
    assert al["exit_code"] == 0

    assert gemos_view.main(["unify-verify", "--json"]) == 0
    uv = json.loads(capsys.readouterr().out)
    assert uv["ok"] is True


def test_runtime_shell_v2_commands(capsys, tmp_path: Path) -> None:
    report = {"boot_count": 1, "hw_profile": "LAPTOP_BARE_METAL"}
    for cmd, expected in (
        ("suite6", "CRYPTO.APP"),
        ("ablation", "orphans=0"),
        ("crypto", "KLOSTER-ARX-SPN-128"),
        ("crypto", "sha512_observatory="),
        ("crypto", "nextgen_bench="),
        ("geos", "GEOS64.SYS"),
        ("hal", "HAL.SYS"),
        ("refine", "VERIFIED"),
        ("spotlight shannon otp impossibility bounds", "BOUNDS.SYS"),
    ):
        keep_running = zoe_os_runtime._dispatch_shell_cmd(cmd, tmp_path, report)
        assert keep_running is True
        out = capsys.readouterr().out
        assert expected in out, (cmd, out)


def test_compute_manifest_merkle_sha384_deterministic_and_tamper_sensitive(tmp_path: Path) -> None:
    from guiai.gem.zoe_gem_os.os_unification import compute_manifest_merkle_sha384

    a = tmp_path / "a.txt"
    b = tmp_path / "b.txt"
    c = tmp_path / "c.txt"
    a.write_text("alpha", encoding="utf-8")
    b.write_text("beta", encoding="utf-8")
    c.write_text("gamma", encoding="utf-8")

    r1 = compute_manifest_merkle_sha384(["b.txt", "a.txt", "c.txt"], root=tmp_path)
    r2 = compute_manifest_merkle_sha384([a, c, b], root=tmp_path)
    assert len(r1) == 96
    assert r1 == r2

    b.write_text("beta!", encoding="utf-8")
    r3 = compute_manifest_merkle_sha384(["a.txt", "b.txt", "c.txt"], root=tmp_path)
    assert r3 != r1
