"""Tier 3: Pairwise Cross-Feature E2E Tests (14 tests)."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from .conftest import (
    REPO_ROOT,
    assert_no_em_dashes,
    assert_v2_constitutional_invariants,
    dispatch_shell_sequence,
    import_m2_verifier,
    inspect_png_image,
    parse_json_stdout,
    run_gemos_cli,
)

pytestmark = pytest.mark.tier3


def test_t3_p01_cli_and_hal_resolve_all_tiers_and_host(tmp_path: Path) -> None:
    from guiai.gem.zoe_gem_os import resolve_silicon_tier, verify_hal_contract

    rep_map = {
        "c64": "T0",
        "atari": "T1",
        "esp32": "T2",
        "pixel": "T3",
        "x86_64": "T4",
        "cluster": "T5",
    }
    for alias, expected_tier in rep_map.items():
        proc = run_gemos_cli(["hal", "--tier", alias, "--json"], tmp_path)
        assert proc.returncode == 0, (alias, proc.stderr)
        cli_spec = parse_json_stdout(proc)
        api_spec = resolve_silicon_tier(alias)
        assert cli_spec == json.loads(json.dumps(api_spec))
        assert cli_spec["tier"] == expected_tier
        assert cli_spec["auto_flash_allowed"] is False

    p_all = run_gemos_cli(["hal", "--json"], tmp_path)
    assert p_all.returncode == 0
    cli_all = parse_json_stdout(p_all)
    api_all = verify_hal_contract()
    assert cli_all["tier_ids"] == api_all["tier_ids"]
    assert cli_all["primitives"] == api_all["primitives"]
    assert_v2_constitutional_invariants(cli_all)


def test_t3_p02_cli_and_refine_max_vg_threshold_sweep(tmp_path: Path) -> None:
    from guiai.gem.zoe_gem_os import run_refinement_audit

    p_pass = run_gemos_cli(["refine", "--max-vg", "25", "--json"], tmp_path)
    assert p_pass.returncode == 0, p_pass.stderr
    cli_pass = parse_json_stdout(p_pass)
    api_pass = run_refinement_audit(REPO_ROOT, max_vg=25)
    assert cli_pass["promotion_state"] == api_pass["promotion_state"] == "VERIFIED"
    assert cli_pass["peak_vg"] == api_pass["peak_vg"]

    p_fail = run_gemos_cli(["refine", "--max-vg", "1", "--json"], tmp_path)
    assert p_fail.returncode == 1
    cli_fail = parse_json_stdout(p_fail)
    api_fail = run_refinement_audit(REPO_ROOT, max_vg=1)
    assert cli_fail["promotion_state"] == api_fail["promotion_state"] == "CANDIDATE"


@pytest.mark.m2_geos64
def test_t3_p03_cli_and_geos64_build_d64_verified_by_parsers(tmp_path: Path) -> None:
    verify_d64_image = import_m2_verifier("verify_d64_image")
    verify_geos_cvt = import_m2_verifier("verify_geos_cvt")
    verify_c64_prg_6502 = import_m2_verifier("verify_c64_prg_6502")

    out_dir = tmp_path / "cli_geos_bundle"
    proc = run_gemos_cli(["geos", "--build-d64", "--out-dir", str(out_dir), "--json"], tmp_path)
    assert proc.returncode == 0, proc.stderr
    manifest = parse_json_stdout(proc)
    assert manifest["d64_spec_valid"] is True

    d64_res = verify_d64_image((out_dir / "ZOE_GEOS_GEM.D64").read_bytes())
    cvt_res = verify_geos_cvt((out_dir / "ZOE_GEOS.CVT").read_bytes())
    prg_res = verify_c64_prg_6502((out_dir / "ZOE_C64.PRG").read_bytes())
    assert d64_res["ok"] is True
    assert cvt_res["ok"] is True
    assert prg_res["ok"] is True


def test_t3_p04_unification_and_spatial_ir_7_layers_png_export(tmp_path: Path) -> None:
    from guiai.gem.operating_environment import GemOperatingEnvironment
    from guiai.gem.zoe_gem_os import UNIFIED_OS_LAYERS, os_suite_status

    status = os_suite_status(REPO_ROOT)
    suite_counts = {s["slug"]: s["component_count"] for s in status["suites"]}
    env = GemOperatingEnvironment(zoe_root=REPO_ROOT)

    for layer_id in UNIFIED_OS_LAYERS:
        opened = env.open(layer_id)
        assert opened["layer"] == layer_id
        out_png = tmp_path / f"{layer_id}.png"
        env.export(layer_id, out_png)
        inspect_png_image(out_png, expected_size=(1200, 712), min_colors=4, min_stddev=8.0)
        if layer_id in suite_counts:
            assert suite_counts[layer_id] >= 4


def test_t3_p05_unification_spotlight_and_shell_consistency(
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
) -> None:
    from guiai.gem.zoe_gem_os import spotlight_route

    report = {"boot_count": 1, "hw_profile": "LAPTOP_BARE_METAL"}
    queries = (
        "cryptanalysis observatory",
        "c64 geos bitmap",
        "ast mccabe refine",
    )
    for q in queries:
        api_res = spotlight_route(q, REPO_ROOT, limit=3)
        cli_proc = run_gemos_cli(["spotlight", *q.split(), "--limit", "3", "--json"], tmp_path)
        assert cli_proc.returncode == 0
        cli_res = parse_json_stdout(cli_proc)
        shell_res = dispatch_shell_sequence([f"spotlight {q}"], tmp_path / "st", report, capsys)

        top_unit = api_res["matches"][0]["os_unit"]
        assert cli_res["matches"][0]["os_unit"] == top_unit
        assert top_unit in shell_res[0][2]


def test_t3_p06_shell_and_hal_hardware_observation_sync(
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
) -> None:
    from guiai.gem.zoe_gem_os import classify_host_silicon_tier, zoe_os_runtime

    state_dir = tmp_path / "zoe_state"
    obs = zoe_os_runtime.observe_hardware(state_dir=state_dir)
    (state_dir / "hw_observation.json").write_text(json.dumps(obs, indent=2), encoding="utf-8")
    expected_tier = classify_host_silicon_tier(obs)["resolved_tier"]["tier"]

    report = {"boot_count": 1, "hw_profile": obs["profile"]}
    res = dispatch_shell_sequence(["hw", "hal"], state_dir, report, capsys)
    assert obs["profile"] in res[0][2]
    assert f"tier={expected_tier}" in res[1][2]


def test_t3_p07_shell_and_geos_refine_suite6_ablation_alignment(
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
) -> None:
    from guiai.gem.zoe_gem_os import (
        ablation_distillation_report,
        list_unified_components,
        run_refinement_audit,
        verify_geos64_static,
    )

    state_dir = tmp_path / "zoe_state"
    report = {"boot_count": 1, "hw_profile": "LAPTOP_BARE_METAL"}
    res = dispatch_shell_sequence(["suite6", "ablation", "geos", "refine"], state_dir, report, capsys)
    s6_out, ab_out, ge_out, rf_out = [row[2] for row in res]

    for comp in list_unified_components(REPO_ROOT, suite=6):
        assert comp["os_unit"] in s6_out

    ab = ablation_distillation_report(REPO_ROOT)
    assert f"orphans={ab['orphan_count']}" in ab_out

    ge = verify_geos64_static(tmp_path / "geos_cmp")
    assert f"kernal_vectors={ge['kernal_vector_count']}" in ge_out
    assert f"bridges={ge['bridge_count']}" in ge_out

    rf = run_refinement_audit(REPO_ROOT)
    assert f"state={rf['promotion_state']}" in rf_out


@pytest.mark.m2_geos64
def test_t3_p08_geos64_and_hal_t0_contract_consistency(tmp_path: Path) -> None:
    from guiai.gem.zoe_gem_os import build_geos_gem_bundle, resolve_silicon_tier

    verify_c64_prg_6502 = import_m2_verifier("verify_c64_prg_6502")
    t0 = resolve_silicon_tier("T0")
    bundle = build_geos_gem_bundle(tmp_path / "t0_bundle", write_preview=False)
    prg_res = verify_c64_prg_6502(Path(bundle["artifacts"]["prg"]["path"]).read_bytes())

    assert "VIC-II" in t0["display_backend"] and "SID" in t0["sound_backend"]
    assert "ZOE_C64.PRG" in t0["native_runtime"]
    assert t0["auto_flash_allowed"] is False
    assert bundle["auto_flash_allowed"] is False
    assert "Commodore 64" in bundle["target_hardware"]
    assert prg_res["ok"] is True


@pytest.mark.m2_geos64
def test_t3_p09_airlock_and_geos64_release_folder_compliance() -> None:
    from guiai.gem.zoe_gem_os import run_export_airlock

    rel_dir = REPO_ROOT / "evidence" / "geos64-release"
    assert rel_dir.is_dir(), f"Missing release folder: {rel_dir}"
    for fname in (
        "README.md",
        "zoe_geos_gem_manifest.json",
        "ZOE_C64.PRG",
        "ZOE_GEOS.CVT",
        "ZOE_GEOS_GEM.D64",
        "zoe_geos_gem_c64_preview.png",
    ):
        assert (rel_dir / fname).is_file(), f"Missing {fname} in release folder"

    assert_no_em_dashes((rel_dir / "README.md").read_text(encoding="utf-8"), "README.md")
    manifest = json.loads((rel_dir / "zoe_geos_gem_manifest.json").read_text(encoding="utf-8"))
    assert_v2_constitutional_invariants(manifest, require_offline_keys=True)

    airlock = run_export_airlock(REPO_ROOT, fail_on="MEDIUM")
    assert airlock["ok"] is True and airlock["exit_code"] == 0


def test_t3_p10_unification_and_cli_apps_suite_sister_kind_cross_filter(tmp_path: Path) -> None:
    from guiai.gem.zoe_gem_os import list_unified_components

    combos = (
        ({"suite": 3, "kind": "app"}, ["--suite", "3", "--kind", "app", "--json"]),
        ({"suite": 4, "sister": "gemma"}, ["--suite", "4", "--sister", "gemma", "--json"]),
        ({"suite": 5, "sister": "tosi", "kind": "sys"}, ["--suite", "5", "--sister", "tosi", "--kind", "sys", "--json"]),
    )
    for api_kw, cli_args in combos:
        api_items = list_unified_components(REPO_ROOT, **api_kw)
        proc = run_gemos_cli(["apps", *cli_args], tmp_path)
        assert proc.returncode == 0
        cli_data = parse_json_stdout(proc)
        assert cli_data["count"] == len(api_items)
        assert [c["os_unit"] for c in cli_data["components"]] == [c["os_unit"] for c in api_items]


def test_t3_p11_spatial_ir_and_c64_preview_png_dual_backend_check(tmp_path: Path) -> None:
    from guiai.gem.operating_environment import GemOperatingEnvironment
    from guiai.gem.zoe_gem_os.geos64 import C64_PALETTE, build_zoe_geos_gem_screen

    env = GemOperatingEnvironment(zoe_root=REPO_ROOT)
    ir_png = tmp_path / "suite5-studio.png"
    env.export("suite5-studio", ir_png)
    inspect_png_image(ir_png, expected_size=(1200, 712), min_colors=4, min_stddev=10.0)

    fb, _ = build_zoe_geos_gem_screen()
    c64_png = tmp_path / "c64_preview.png"
    assert fb.to_png(c64_png, scale=3) is True
    inspect_png_image(
        c64_png,
        expected_size=(960, 600),
        min_colors=5,
        min_stddev=10.0,
        allowed_palette=set(C64_PALETTE),
    )


def test_t3_p12_refine_and_airlock_dual_gate_consistency() -> None:
    from guiai.gem.zoe_gem_os import run_export_airlock, run_refinement_audit

    ref = run_refinement_audit(REPO_ROOT)
    air = run_export_airlock(REPO_ROOT, fail_on="MEDIUM")
    assert ref["ok"] is True and ref["promotion_state"] == "VERIFIED"
    assert ref["total_em_dashes"] == 0
    assert air["ok"] is True and air["exit_code"] == 0
    assert_v2_constitutional_invariants(ref, require_offline_keys=True)
    assert_v2_constitutional_invariants(air, require_offline_keys=True)


def test_t3_p13_boot_sync_and_sisters_hal_telemetry(tmp_path: Path) -> None:
    from guiai.gem.zoe_gem_os import classify_host_silicon_tier, zoe_os_runtime

    state_dir = tmp_path / "boot_state"
    boot_json = tmp_path / "run" / "boot.json"
    rep = zoe_os_runtime.run_boot_sync(state_dir, boot_json)
    assert rep["sisters_count"] == 9
    assert rep["chain_intact"] is True
    assert_v2_constitutional_invariants(rep)

    hw_obs = json.loads((state_dir / "hw_observation.json").read_text(encoding="utf-8"))
    hal_res = classify_host_silicon_tier(hw_obs)
    assert hal_res["resolved_tier"]["tier"] in {"T0", "T1", "T2", "T3", "T4", "T5"}
    assert_v2_constitutional_invariants(hal_res)


def test_t3_p14_cli_themes_realms_pixel_and_constitutional_invariants(tmp_path: Path) -> None:
    th = parse_json_stdout(run_gemos_cli(["themes", "--json"], tmp_path))
    rl = parse_json_stdout(run_gemos_cli(["realms", "--json"], tmp_path))
    px = parse_json_stdout(run_gemos_cli(["pixel", "--json"], tmp_path))
    st = parse_json_stdout(run_gemos_cli(["status", "--json"], tmp_path))

    assert len(th["eras"]) == 8
    assert len(th["schemes"]) == 10
    assert len(rl["realms"]) == 9
    assert px["ok"] is True and px["devices_count"] == 9
    assert st["unified_components"] == 55
    assert_v2_constitutional_invariants(px)
    assert_v2_constitutional_invariants(st, require_offline_keys=True)
