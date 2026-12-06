"""Tier 4: Realistic Multi-Step Operator Workflows (8 workflows)."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from .conftest import (
    ORBIT_SUMS_PATH,
    PRES_SUMS_PATH,
    REPO_ROOT,
    assert_no_em_dashes,
    assert_v2_constitutional_invariants,
    dispatch_shell_sequence,
    import_m2_verifier,
    inspect_png_image,
    parse_json_stdout,
    run_gemos_cli,
    run_suite_verifier,
    verify_sha256sums_manifest,
)

pytestmark = pytest.mark.tier4


def test_t4_w01_full_os_status_verify_and_airlock_release_gate(tmp_path: Path) -> None:
    # Step 1: status
    st = parse_json_stdout(run_gemos_cli(["status", "--json"], tmp_path))
    assert st["unified_components"] == 55
    assert st["folded_components"] == 8
    assert st["os_suites"] == 6
    assert st["hal_silicon_tiers"] == 6

    # Step 2: ablation
    ab = parse_json_stdout(run_gemos_cli(["ablation", "--json"], tmp_path))
    assert ab["ok"] is True and ab["coverage_percent"] == 100.0 and ab["orphan_count"] == 0

    # Step 3: 10-check suite verifier (--no-write)
    sv = parse_json_stdout(run_suite_verifier(("--no-write", "--json"), tmp_path))
    assert sv["passed"] is True and sv["checks_passed"] == 10 and sv["checks_total"] == 10

    # Step 4: REFINE.SYS gate
    rf = parse_json_stdout(run_gemos_cli(["refine", "--json"], tmp_path))
    assert rf["ok"] is True and rf["promotion_state"] == "VERIFIED" and rf["total_em_dashes"] == 0

    # Step 5: EXPORT.ACC airlock
    al = parse_json_stdout(run_gemos_cli(["airlock", "--fail-on", "MEDIUM", "--json"], tmp_path))
    assert al["ok"] is True and al["exit_code"] == 0 and al["unsuppressed_at_or_above_fail_on"] == 0

    # Step 6: Sealed Orbit (47) + Presentations (159) checksums
    orbit_n, orbit_fail = verify_sha256sums_manifest(ORBIT_SUMS_PATH, REPO_ROOT)
    pres_n, pres_fail = verify_sha256sums_manifest(PRES_SUMS_PATH, PRES_SUMS_PATH.parent)
    assert orbit_n == 47 and not orbit_fail
    assert pres_n == 159 and not pres_fail


@pytest.mark.m2_geos64
def test_t4_w02_c64_release_packaging_6502_execution_and_preview_inspection(tmp_path: Path) -> None:
    from guiai.gem.zoe_gem_os.geos64 import C64_PALETTE

    verify_d64_image = import_m2_verifier("verify_d64_image")
    verify_geos_cvt = import_m2_verifier("verify_geos_cvt")
    verify_c64_prg_6502 = import_m2_verifier("verify_c64_prg_6502")

    # Step 1: Forge fresh bundle via CLI
    forged_dir = tmp_path / "forged_release"
    proc = run_gemos_cli(["geos", "--build-d64", "--out-dir", str(forged_dir), "--json"], tmp_path)
    assert proc.returncode == 0, proc.stderr
    manifest = parse_json_stdout(proc)
    assert manifest["d64_spec_valid"] is True

    # Step 2: Compare byte-for-byte against evidence/geos64-release/
    rel_dir = REPO_ROOT / "evidence" / "geos64-release"
    assert rel_dir.is_dir(), f"Missing release folder: {rel_dir}"
    for fname in ("ZOE_C64.PRG", "ZOE_GEOS.CVT", "ZOE_GEOS_GEM.D64"):
        assert (forged_dir / fname).read_bytes() == (rel_dir / fname).read_bytes(), f"Mismatch on {fname}"

    # Step 3: Pure-Python binary + 6502 execution verification
    d64_res = verify_d64_image((rel_dir / "ZOE_GEOS_GEM.D64").read_bytes())
    cvt_res = verify_geos_cvt((rel_dir / "ZOE_GEOS.CVT").read_bytes())
    prg_res = verify_c64_prg_6502((rel_dir / "ZOE_C64.PRG").read_bytes())
    assert d64_res["ok"] is True
    assert cvt_res["ok"] is True
    assert prg_res["ok"] is True

    # Step 4: Preview PNG and PSU safety README check
    inspect_png_image(
        rel_dir / "zoe_geos_gem_c64_preview.png",
        expected_size=(960, 600),
        min_colors=5,
        min_stddev=10.0,
        allowed_palette=set(C64_PALETTE),
    )
    readme_text = (rel_dir / "README.md").read_text(encoding="utf-8")
    assert_no_em_dashes(readme_text, "evidence/geos64-release/README.md")
    assert any(tok in readme_text.lower() for tok in ("1980", "7805", "5.8", "power supply"))


def test_t4_w03_all_7_spatial_ir_layers_export_and_programmatic_png_audit(tmp_path: Path) -> None:
    from guiai.gem.operating_environment import GemOperatingEnvironment
    from guiai.gem.zoe_gem_os import UNIFIED_OS_LAYERS

    env = GemOperatingEnvironment(zoe_root=REPO_ROOT)
    exports_dir = tmp_path / "exports"
    for layer_id in UNIFIED_OS_LAYERS:
        opened = env.open(layer_id)
        assert opened["source_spatial_ir_verified"] is True
        png_path = exports_dir / f"{layer_id}.png"
        gem_path = exports_dir / f"{layer_id}.gem"
        env.export(layer_id, png_path)
        env.export(layer_id, gem_path)
        inspect_png_image(png_path, expected_size=(1200, 712), min_colors=4, min_stddev=8.0)
        assert gem_path.is_file() and gem_path.stat().st_size > 128
        with pytest.raises(FileExistsError):
            env.export(layer_id, png_path)


def test_t4_w04_interactive_shell_operator_session_across_reboots(
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
) -> None:
    from guiai.gem.zoe_gem_os import zoe_os_runtime

    state_dir = tmp_path / "zoe_state"
    boot_json = tmp_path / "run" / "zoe-boot-state.json"

    boot1 = zoe_os_runtime.run_boot_sync(state_dir, boot_json)
    assert boot1["boot_count"] == 1
    assert boot1["chain_intact"] is True
    assert (state_dir / "artline" / "ZOE_GEM.RSC").is_file()

    cmds = [
        "status",
        "hw",
        "hal",
        "sisters",
        "suite6",
        "ablation",
        "crypto",
        "geos",
        "refine",
        "spotlight theorem13",
        "drawer add Check C64 PSU rail",
        "drawer",
        "quit",
    ]
    res = dispatch_shell_sequence(cmds, state_dir, boot1, capsys)
    assert all(keep is True for _, keep, _ in res[:-1])
    assert res[-1][1] is False
    assert "Check C64 PSU rail" in res[-2][2]

    boot2 = zoe_os_runtime.run_boot_sync(state_dir, boot_json)
    assert boot2["boot_count"] == 2
    assert boot2["restored_from_prior"] is True
    assert boot2["chain_intact"] is True
    assert boot2["drawer_latest"] == "Check C64 PSU rail"


def test_t4_w05_refine_sys_rotation_and_ledger_progression_workflow(tmp_path: Path) -> None:
    from guiai.gem.zoe_gem_os import run_refinement_audit

    workspace = tmp_path / "refine_ws"
    workspace.mkdir()
    mod = workspace / "candidate.py"
    ledger = workspace / "ledger.jsonl"

    # Stage 1-3: Candidate module fails V(G) > 10 and contains U+2014 em dash
    branches = "\n".join(f"    if x == {i}: return {i}" for i in range(12))
    mod.write_text(
        f"# note \u2014 needs refactor\ndef complex_fn(x: int) -> int:\n{branches}\n    return -1\n",
        encoding="utf-8",
    )
    cand_rep = run_refinement_audit(workspace, target_paths=[mod], max_vg=10, ledger_path=ledger)
    assert cand_rep["ok"] is False
    assert cand_rep["promotion_state"] == "CANDIDATE"
    assert cand_rep["total_em_dashes"] == 1

    # Stage 4: Refactored module passes and promotes CANDIDATE -> VERIFIED
    mod.write_text(
        "# clean lookup\n_TABLE = {i: i for i in range(12)}\n"
        "def clean_fn(x: int) -> int:\n    return _TABLE.get(x, -1)\n",
        encoding="utf-8",
    )
    ver_rep = run_refinement_audit(workspace, target_paths=[mod], max_vg=10, ledger_path=ledger)
    assert ver_rep["ok"] is True
    assert ver_rep["promotion_state"] == "VERIFIED"
    assert ver_rep["total_em_dashes"] == 0

    entries = [json.loads(line) for line in ledger.read_text(encoding="utf-8").splitlines()]
    assert [e["promotion_state"] for e in entries] == ["CANDIDATE", "VERIFIED"]


@pytest.mark.m1_hardening
def test_t4_w06_hal_6_tier_cross_silicon_provisioning_workflow(tmp_path: Path) -> None:
    from guiai.gem.zoe_gem_os import classify_host_silicon_tier

    profiles = (
        ("RETRO_C64", 0.0625, "T0", "gear1_symbolic"),
        ("ATARI_ST", 2, "T1", "gear1_eliza"),
        ("MICRO_HUD_HEADLAMP", 4, "T2", "gear1_eliza"),
        ("PORTRAIT_PHONE_TOUCH", 8192, "T3", "local_qwen"),
        ("LAPTOP_BARE_METAL", 16384, "T4", "pro"),
        ("BEOWULF_COMPUTE_NODE", 65536, "T5", "teamwork"),
    )
    for prof, ram_mb, expected_tier, expected_cap in profiles:
        res = classify_host_silicon_tier({
            "profile": prof,
            "probe": {"memory": {"ram_total_mb": ram_mb}},
        })
        assert res["resolved_tier"]["tier"] == expected_tier
        assert res["resolved_tier"]["stem_tier_cap"] == expected_cap
        assert res["auto_flash_allowed"] is False

        cli = parse_json_stdout(run_gemos_cli(["hal", "--tier", expected_tier, "--json"], tmp_path))
        assert cli["tier"] == expected_tier
        assert cli["stem_tier_cap"] == expected_cap
        assert cli["auto_flash_allowed"] is False


def test_t4_w07_spotlight_to_suite_detail_layer_and_cli_drilldown_workflow(tmp_path: Path) -> None:
    from guiai.gem.operating_environment import GemOperatingEnvironment

    sp = parse_json_stdout(
        run_gemos_cli(["spotlight", "synchrotron", "thermodynamics", "collider", "--json"], tmp_path)
    )
    assert sp["matches"][0]["os_unit"] == "COLLIDER.APP"
    assert sp["matches"][0]["gem_layer"] == "suite6-cryptophysics"

    apps = parse_json_stdout(run_gemos_cli(["apps", "--suite", "6", "--json"], tmp_path))
    assert any(c["os_unit"] == "COLLIDER.APP" for c in apps["components"])

    env = GemOperatingEnvironment(zoe_root=REPO_ROOT)
    png_out = tmp_path / "suite6.png"
    svg_out = tmp_path / "suite6.svg"
    env.export("suite6-cryptophysics", png_out)
    env.export("suite6-cryptophysics", svg_out)
    inspect_png_image(png_out, expected_size=(1200, 712), min_colors=4, min_stddev=8.0)
    assert "<svg" in svg_out.read_text(encoding="utf-8")


def test_t4_w08_uma_mutual_consent_and_loopback_security_workflow(tmp_path: Path) -> None:
    from guiai.gem.operating_environment import GemOperatingEnvironment
    from guiai.gem.zoe_gem_os import UmaBridge
    from guiai.gem.zoe_gem_os.zoe_phone_codex_sync import assert_loopback_url

    env = GemOperatingEnvironment(zoe_root=REPO_ROOT)
    plate = tmp_path / "unified_plate.gem"
    env.export("unified-os", plate)

    uma = UmaBridge(tmp_path / "uma", shm_path=tmp_path / "uma.shm")
    assert uma.ensure_initialized()["gate"] == "PRIVATE"
    with pytest.raises(PermissionError):
        uma.transfer_file("nick", plate)

    uma.set_consent("nick", True, reason="operator_grant")
    uma.set_zoe_consent(True, reason="zoe_grant")
    xfer = uma.transfer_file("nick", plate)
    assert xfer["ok"] is True
    assert uma.verify_audit_chain()["valid"] is True

    assert assert_loopback_url("http://127.0.0.1:8774") == "http://127.0.0.1:8774"
    with pytest.raises(ValueError):
        assert_loopback_url("http://169.254.169.254/latest/meta-data")

    al = parse_json_stdout(run_gemos_cli(["airlock", "--json"], tmp_path))
    assert al["ok"] is True and al["exit_code"] == 0
