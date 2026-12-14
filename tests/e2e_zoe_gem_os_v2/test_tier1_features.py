"""Tier 1: Isolated Feature Happy-Path E2E Tests (48 tests across F1-F8)."""
from __future__ import annotations

import hashlib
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
    run_runtime_cli,
    run_suite_verifier,
    verify_sha256sums_manifest,
)

pytestmark = pytest.mark.tier1


# ---------------------------------------------------------------------------
# Feature Area F1: OS Unification v2 (Manifest, Ablation, Spotlight, Suite)
# ---------------------------------------------------------------------------


def test_t1_f1_manifest_schema_and_counts() -> None:
    from guiai.gem.zoe_gem_os import load_os_unification_manifest, os_suite_status

    manifest = load_os_unification_manifest(REPO_ROOT)
    assert manifest["schema_version"] == 2
    assert manifest["contract"] == "zoe-gem-os-unification/v2"

    status = os_suite_status(REPO_ROOT)
    assert status["contract"] == "zoe-gem-os-unification/v2"
    assert status["schema_version"] == 2
    assert status["total_components"] == 55
    assert status["sources_present"] == 55
    assert status["folded_count"] == 9
    assert status["all_sources_present"] is True
    assert status["suite_count"] == 6
    assert [s["component_count"] for s in status["suites"]] == [10, 9, 8, 13, 11, 4]
    kernel_units = [sub["os_unit"] for sub in status["kernel_subsystems"]]
    assert kernel_units == ["REFINE.SYS", "HAL.SYS", "GEOS64.SYS"]
    assert len(status["sisters_covered"]) == 9


def test_t1_f1_ablation_distillation_100_percent_zero_orphans() -> None:
    from guiai.gem.zoe_gem_os import ablation_distillation_report, list_folded_components

    report = ablation_distillation_report(REPO_ROOT)
    assert report["ok"] is True
    assert report["components_dir_total"] == 60
    assert report["active_component_dirs"] == 51
    assert report["folded_component_dirs"] == 9
    assert report["module_backed_units"] == 4
    assert report["total_active_os_units"] == 55
    assert report["coverage_percent"] == 100.0
    assert report["orphan_count"] == 0
    assert report["orphans"] == []
    assert report["missing_from_disk"] == []
    assert report["overlap_active_vs_folded"] == []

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
    assert all(f["source_present"] is True for f in folded)


def test_t1_f1_filter_by_suite_sister_and_kind() -> None:
    from guiai.gem.zoe_gem_os import list_unified_components

    suite6 = list_unified_components(REPO_ROOT, suite=6)
    assert [c["os_unit"] for c in suite6] == [
        "CRYPTO.APP",
        "CIPHER.APP",
        "BOUNDS.SYS",
        "COLLIDER.APP",
    ]
    assert all(c["source_present"] and c["source_kind"] == "file" for c in suite6)

    lumen = list_unified_components(REPO_ROOT, sister="lumen")
    assert len(lumen) == 4
    assert {c["source_id"] for c in lumen} == {
        "nina",
        "dBA",
        "nuclide-color-framework-v2",
        "rhythm-lab",
    }

    n_sys = len(list_unified_components(REPO_ROOT, kind="sys"))
    n_acc = len(list_unified_components(REPO_ROOT, kind="acc"))
    n_app = len(list_unified_components(REPO_ROOT, kind="app"))
    assert n_sys > 0 and n_acc > 0 and n_app > 0
    assert n_sys + n_acc + n_app == 55


def test_t1_f1_verify_unified_os_all_checks_pass() -> None:
    from guiai.gem.zoe_gem_os import verify_unified_os

    report = verify_unified_os(REPO_ROOT, include_airlock=False)
    assert report["ok"] is True, report["checks"]
    expected_checks = (
        "exact_55_active_components",
        "unique_source_ids",
        "all_55_sources_present",
        "all_6_suites_populated",
        "zero_orphaned_component_dirs",
        "all_6_folded_present",
        "kernel_subsystems_present",
        "valid_9_sister_seats",
        "constitutional_invariants",
    )
    for key in expected_checks:
        assert report["checks"].get(key) is True, f"Check {key} failed"


def test_t1_f1_spotlight_routes_across_all_6_suites() -> None:
    from guiai.gem.zoe_gem_os import spotlight_route

    probes = (
        ("kevlar prompt-injection", "KEVLAR.SYS"),
        ("opa compliance scorecard", "SCUBA.APP"),
        ("cerotto forensic", "CEROTTO.APP"),
        ("autonomous stem layering", "AUTONOMY.SYS"),
        ("gem vdi aes geos64", "GEMVDI.SYS"),
        ("38-family cryptanalysis", "CRYPTO.APP"),
        ("shannon otp theorem13", "BOUNDS.SYS"),
    )
    for query, expected_unit in probes:
        res = spotlight_route(query, REPO_ROOT, limit=3)
        assert res["contract"] == "zoe-spotlight-acc/v1"
        assert res["match_count"] >= 1
        assert res["matches"][0]["os_unit"] == expected_unit, (query, res["matches"][0])
        assert_v2_constitutional_invariants(res, require_offline_keys=True)


def test_t1_f1_suite_verifier_check09_passes_offline(tmp_path: Path) -> None:
    proc = run_suite_verifier(("--no-write", "--json"), tmp_path)
    assert proc.returncode == 0, proc.stderr
    data = parse_json_stdout(proc)
    assert data["passed"] is True
    assert data["checks_passed"] == 10
    assert data["checks_total"] == 10
    by_name = {c["name"]: c for c in data["checks"]}
    assert by_name["09_suite6_cryptophysics_and_ablation_distillation"]["ok"] is True


# ---------------------------------------------------------------------------
# Feature Area F2: HAL.SYS 6-Tier Universal Silicon Contract
# ---------------------------------------------------------------------------


def test_t1_f2_list_silicon_tiers_t0_to_t5() -> None:
    from guiai.gem.zoe_gem_os import list_silicon_tiers

    tiers = list_silicon_tiers()
    assert [t["tier"] for t in tiers] == ["T0", "T1", "T2", "T3", "T4", "T5"]
    assert all(t["auto_flash_allowed"] is False for t in tiers)
    caps = {t["tier"]: t["stem_tier_cap"] for t in tiers}
    assert caps == {
        "T0": "gear1_symbolic",
        "T1": "gear1_eliza",
        "T2": "gear1_eliza",
        "T3": "local_qwen",
        "T4": "pro",
        "T5": "teamwork",
    }


def test_t1_f2_six_minimal_hal_primitives() -> None:
    from guiai.gem.zoe_gem_os import HAL_PRIMITIVES, verify_hal_contract

    assert tuple(HAL_PRIMITIVES) == ("draw", "input", "sound", "storage", "airlock", "stem_tier_cap")
    res = verify_hal_contract()
    assert res["ok"] is True
    assert res["tier_count"] == 6
    assert res["primitives"] == list(HAL_PRIMITIVES)
    assert res["auto_flash_allowed"] is False


def test_t1_f2_resolve_tier_keys_and_aliases() -> None:
    from guiai.gem.zoe_gem_os import resolve_silicon_tier

    for tid in ("T0", "T1", "T2", "T3", "T4", "T5"):
        spec = resolve_silicon_tier(tid)
        assert spec["tier"] == tid
        assert spec["auto_flash_allowed"] is False

    alias_map = {
        "c64": "T0",
        "atari": "T1",
        "esp32": "T2",
        "pixel": "T3",
        "x86_64": "T4",
        "cluster": "T5",
    }
    for alias, expected in alias_map.items():
        spec = resolve_silicon_tier(alias)
        assert spec["tier"] == expected
        assert spec["auto_flash_allowed"] is False


def test_t1_f2_classify_desktop_host_profile_t4() -> None:
    from guiai.gem.zoe_gem_os import classify_host_silicon_tier

    res = classify_host_silicon_tier({
        "profile": "LAPTOP_BARE_METAL",
        "probe": {"memory": {"ram_total_mb": 16384}},
    })
    assert res["resolved_tier"]["tier"] == "T4"
    assert len(res["primitives"]) == 6
    assert_v2_constitutional_invariants(res)


def test_t1_f2_classify_cluster_mobile_and_micro_profiles() -> None:
    from guiai.gem.zoe_gem_os import classify_host_silicon_tier

    cases = (
        ("BEOWULF_COMPUTE_NODE", 32768, "T5", "teamwork"),
        ("PORTRAIT_PHONE_TOUCH", 8192, "T3", "local_qwen"),
        ("EDGE_SBC_PI", 4096, "T3", "local_qwen"),
        ("MICRO_HUD_HEADLAMP", 512, "T2", "gear1_eliza"),
    )
    for profile, ram_mb, expected_tier, expected_cap in cases:
        res = classify_host_silicon_tier({
            "profile": profile,
            "probe": {"memory": {"ram_total_mb": ram_mb}},
        })
        assert res["resolved_tier"]["tier"] == expected_tier
        assert res["resolved_tier"]["stem_tier_cap"] == expected_cap
        assert res["auto_flash_allowed"] is False


def test_t1_f2_verify_hal_contract_honesty_flags() -> None:
    from guiai.gem.zoe_gem_os import verify_hal_contract

    res = verify_hal_contract()
    assert res["contract"] == "zoe-hal-sys/v1"
    assert res["os_unit"] == "HAL.SYS"
    assert res["ok"] is True
    assert_v2_constitutional_invariants(res, require_offline_keys=True)


# ---------------------------------------------------------------------------
# Feature Area F3: REFINE.SYS 4-Stage Rotation, AST V(G) & Em-Dash Gate
# ---------------------------------------------------------------------------


def test_t1_f3_rotation_stages_contract() -> None:
    from guiai.gem.zoe_gem_os import ROTATION_STAGES

    assert len(ROTATION_STAGES) == 4
    assert [s["stage"] for s in ROTATION_STAGES] == [
        "01_build_rewrite",
        "02_reverse_engineer",
        "03_break_ablate",
        "04_deterministic_gate",
    ]
    assert [s["owner_unit"] for s in ROTATION_STAGES] == [
        "AUTONOMY.SYS",
        "AUDIT.APP",
        "ABLATION.APP / REDLAB.APP",
        "METHOD.SYS / JOURNAL.SYS",
    ]


def test_t1_f3_audit_clean_python_file(tmp_path: Path) -> None:
    from guiai.gem.zoe_gem_os import audit_python_file

    clean_file = tmp_path / "clean_mod.py"
    clean_file.write_text(
        "def add(a: int, b: int) -> int:\n    return a + b\n",
        encoding="utf-8",
    )
    rep = audit_python_file(clean_file, max_vg=25)
    assert rep["ok"] is True
    assert rep["em_dash_count"] == 0
    assert rep["max_vg"] <= 25
    assert len(rep["sha256_prefix"]) == 16


def test_t1_f3_run_refinement_audit_repo_verified() -> None:
    from guiai.gem.zoe_gem_os import run_refinement_audit

    rep = run_refinement_audit(REPO_ROOT)
    assert rep["ok"] is True
    assert rep["promotion_state"] == "VERIFIED"
    assert rep["files_audited"] == 5
    assert rep["missing_files"] == []
    assert rep["peak_vg"] <= 25
    assert rep["total_em_dashes"] == 0
    assert_v2_constitutional_invariants(rep, require_offline_keys=True)


def test_t1_f3_refinement_ledger_append_jsonl(tmp_path: Path) -> None:
    from guiai.gem.zoe_gem_os import run_refinement_audit

    ledger = tmp_path / "refine_ledger.jsonl"
    run_refinement_audit(REPO_ROOT, ledger_path=ledger)
    run_refinement_audit(REPO_ROOT, ledger_path=ledger)
    lines = ledger.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 2
    for line in lines:
        rec = json.loads(line)
        assert rec["promotion_state"] == "VERIFIED"
        assert rec["total_em_dashes"] == 0
        assert rec["ok"] is True
        assert isinstance(rec["peak_vg"], int)


def test_t1_f3_custom_target_paths_verified(tmp_path: Path) -> None:
    from guiai.gem.zoe_gem_os import run_refinement_audit

    p1 = tmp_path / "m1.py"
    p2 = tmp_path / "m2.py"
    p1.write_text("def alpha(x: int) -> int:\n    return x if x > 0 else 0\n", encoding="utf-8")
    p2.write_text("def beta(y: str) -> str:\n    return y.strip()\n", encoding="utf-8")
    rep = run_refinement_audit(tmp_path, target_paths=[p1, p2], max_vg=10)
    assert rep["files_audited"] == 2
    assert rep["ok"] is True
    assert rep["promotion_state"] == "VERIFIED"


def test_t1_f3_verify_unified_os_complexity_budget() -> None:
    from guiai.gem.zoe_gem_os import audit_python_file

    target = REPO_ROOT / "guiai-lab" / "guiai" / "gem" / "zoe_gem_os" / "os_unification.py"
    rep = audit_python_file(target, max_vg=25)
    assert rep["ok"] is True
    assert rep["max_vg"] <= 25
    assert rep["em_dash_count"] == 0


# ---------------------------------------------------------------------------
# Feature Area F4: GEOS64.SYS Binary Forge, D64/CVT/6502 Verifiers & Release
# ---------------------------------------------------------------------------


def test_t1_f4_build_bundle_produces_exact_sizes_and_determinism(tmp_path: Path) -> None:
    from guiai.gem.zoe_gem_os import build_geos_gem_bundle, verify_geos64_static

    bundle = build_geos_gem_bundle(tmp_path / "bundle", write_preview=True)
    prg_path = Path(bundle["artifacts"]["prg"]["path"])
    cvt_path = Path(bundle["artifacts"]["cvt"]["path"])
    d64_path = Path(bundle["artifacts"]["d64"]["path"])
    assert prg_path.stat().st_size == 23553
    assert prg_path.read_bytes()[:2] == b"\x01\x08"
    assert cvt_path.stat().st_size == 1016
    assert d64_path.stat().st_size == 174848
    assert bundle["d64_spec_valid"] is True
    assert bundle["geos_disk_signature_present"] is True
    assert_v2_constitutional_invariants(bundle, require_offline_keys=True)

    static_rep = verify_geos64_static(tmp_path / "static")
    assert static_rep["ok"] is True
    assert static_rep["deterministic"] is True
    assert static_rep["d64_bytes"] == 174848
    assert static_rep["auto_flash_allowed"] is False


@pytest.mark.m2_geos64
def test_t1_f4_pure_python_d64_verifier_passes(tmp_path: Path) -> None:
    from guiai.gem.zoe_gem_os import build_geos_gem_bundle

    verify_d64_image = import_m2_verifier("verify_d64_image")
    bundle = build_geos_gem_bundle(tmp_path / "d64_check", write_preview=False)
    d64_bytes = Path(bundle["artifacts"]["d64"]["path"]).read_bytes()
    res = verify_d64_image(d64_bytes)
    assert isinstance(res, dict)
    assert res.get("ok") is True, res
    serialized = json.dumps(res)
    assert "ZOE-GEM" in serialized and "ZOE.CVT" in serialized


@pytest.mark.m2_geos64
def test_t1_f4_pure_python_cvt_verifier_passes(tmp_path: Path) -> None:
    from guiai.gem.zoe_gem_os import build_geos_gem_bundle

    verify_geos_cvt = import_m2_verifier("verify_geos_cvt")
    bundle = build_geos_gem_bundle(tmp_path / "cvt_check", write_preview=False)
    cvt_bytes = Path(bundle["artifacts"]["cvt"]["path"]).read_bytes()
    res = verify_geos_cvt(cvt_bytes)
    assert isinstance(res, dict)
    assert res.get("ok") is True, res


@pytest.mark.m2_geos64
def test_t1_f4_pure_python_6502_subset_vm_verifies_prg_execution(tmp_path: Path) -> None:
    from guiai.gem.zoe_gem_os import build_geos_gem_bundle

    verify_c64_prg_6502 = import_m2_verifier("verify_c64_prg_6502")
    bundle = build_geos_gem_bundle(tmp_path / "prg_check", write_preview=False)
    prg_bytes = Path(bundle["artifacts"]["prg"]["path"]).read_bytes()
    res = verify_c64_prg_6502(prg_bytes)
    assert isinstance(res, dict)
    assert res.get("ok") is True, res


@pytest.mark.m2_geos64
def test_t1_f4_release_folder_complete_and_psu_warning_present() -> None:
    rel_dir = REPO_ROOT / "evidence" / "geos64-release"
    assert rel_dir.is_dir(), f"Missing M2 release folder: {rel_dir}"

    prg = rel_dir / "ZOE_C64.PRG"
    cvt = rel_dir / "ZOE_GEOS.CVT"
    d64 = rel_dir / "ZOE_GEOS_GEM.D64"
    png = rel_dir / "zoe_geos_gem_c64_preview.png"
    manifest_p = rel_dir / "zoe_geos_gem_manifest.json"
    readme_p = rel_dir / "README.md"

    for artifact in (prg, cvt, d64, png, manifest_p, readme_p):
        assert artifact.is_file(), f"Missing release artifact: {artifact}"

    assert prg.stat().st_size == 23553
    assert cvt.stat().st_size == 1016
    assert d64.stat().st_size == 174848

    manifest = json.loads(manifest_p.read_text(encoding="utf-8"))
    for key, fpath in (("prg", prg), ("cvt", cvt), ("d64", d64)):
        expected_sha = manifest["artifacts"][key]["sha256"]
        actual_sha = hashlib.sha256(fpath.read_bytes()).hexdigest()
        assert actual_sha == expected_sha, f"Manifest SHA-256 mismatch for {key}"

    readme_text = readme_p.read_text(encoding="utf-8")
    assert_no_em_dashes(readme_text, str(readme_p))
    low = readme_text.lower()
    assert "power supply" in low or "psu" in low
    assert "1980" in low or "7805" in low or "5.8" in low or "5v" in low


def test_t1_f4_geos_kernal_vectors_and_bridge_map() -> None:
    from guiai.gem.zoe_gem_os import GEOS_GEM_BRIDGE_MAP, GEOS_KERNAL_VECTORS
    from guiai.gem.zoe_gem_os.geos64 import build_geos_icon_24x21

    assert len(GEOS_KERNAL_VECTORS) == 17
    assert GEOS_KERNAL_VECTORS["GraphicsString"] == 0xC136
    assert len(GEOS_GEM_BRIDGE_MAP) == 8
    icon = build_geos_icon_24x21()
    assert len(icon) == 63
    assert any(b != 0 for b in icon)


# ---------------------------------------------------------------------------
# Feature Area F5: gemos_view.py CLI (13 Subcommands & --json Output)
# ---------------------------------------------------------------------------


def test_t1_f5_cli_status_and_verify_json(tmp_path: Path) -> None:
    proc = run_gemos_cli(["status", "--json"], tmp_path)
    assert proc.returncode == 0, proc.stderr
    st = parse_json_stdout(proc)
    assert st["contract"] == "zoe-gemos-cli/v2"
    assert st["unified_components"] == 55
    assert st["folded_components"] == 9
    assert st["os_suites"] == 6
    assert st["hal_silicon_tiers"] == 6
    assert_v2_constitutional_invariants(st, require_offline_keys=True)

    # Verify via scripts/verify_zoe_gem_os_suite.py --no-write to avoid mutating REPO_ROOT evidence.
    vproc = run_suite_verifier(("--no-write", "--json"), tmp_path)
    assert vproc.returncode == 0, vproc.stderr
    ver = parse_json_stdout(vproc)
    assert ver["passed"] is True
    assert ver["checks_passed"] == 10


def test_t1_f5_cli_apps_ablation_and_spotlight_json(tmp_path: Path) -> None:
    p_apps = run_gemos_cli(["apps", "--suite", "6", "--kind", "app", "--json"], tmp_path)
    assert p_apps.returncode == 0, p_apps.stderr
    apps = parse_json_stdout(p_apps)
    assert apps["count"] == 3
    assert [c["os_unit"] for c in apps["components"]] == ["CRYPTO.APP", "CIPHER.APP", "COLLIDER.APP"]

    p_ab = run_gemos_cli(["ablation", "--json"], tmp_path)
    assert p_ab.returncode == 0, p_ab.stderr
    ab = parse_json_stdout(p_ab)
    assert ab["ok"] is True
    assert ab["orphan_count"] == 0

    p_sp = run_gemos_cli(["spotlight", "cryptanalysis", "observatory", "--limit", "3", "--json"], tmp_path)
    assert p_sp.returncode == 0, p_sp.stderr
    sp = parse_json_stdout(p_sp)
    assert sp["match_count"] >= 1
    assert sp["matches"][0]["os_unit"] == "CRYPTO.APP"


def test_t1_f5_cli_hal_and_refine_json(tmp_path: Path) -> None:
    p_hal = run_gemos_cli(["hal", "--json"], tmp_path)
    assert p_hal.returncode == 0, p_hal.stderr
    hal = parse_json_stdout(p_hal)
    assert hal["ok"] is True
    assert hal["tier_count"] == 6

    p_c64 = run_gemos_cli(["hal", "--tier", "c64", "--json"], tmp_path)
    assert p_c64.returncode == 0, p_c64.stderr
    c64 = parse_json_stdout(p_c64)
    assert c64["tier"] == "T0"
    assert c64["auto_flash_allowed"] is False

    p_ref = run_gemos_cli(["refine", "--json"], tmp_path)
    assert p_ref.returncode == 0, p_ref.stderr
    ref = parse_json_stdout(p_ref)
    assert ref["ok"] is True
    assert ref["promotion_state"] == "VERIFIED"


def test_t1_f5_cli_geos_build_d64_to_isolated_out_dir(tmp_path: Path) -> None:
    p_verify = run_gemos_cli(["geos", "--json"], tmp_path)
    assert p_verify.returncode == 0, p_verify.stderr
    gv = parse_json_stdout(p_verify)
    assert gv["ok"] is True
    assert gv["d64_bytes"] == 174848

    out_dir = tmp_path / "cli_geos_out"
    p_build = run_gemos_cli(["geos", "--build-d64", "--out-dir", str(out_dir), "--json"], tmp_path)
    assert p_build.returncode == 0, p_build.stderr
    gb = parse_json_stdout(p_build)
    assert gb["d64_spec_valid"] is True
    assert gb["auto_flash_allowed"] is False
    assert (out_dir / "ZOE_C64.PRG").is_file()
    assert (out_dir / "ZOE_GEOS.CVT").is_file()
    assert (out_dir / "ZOE_GEOS_GEM.D64").is_file()


def test_t1_f5_cli_pixel_themes_realms_json(tmp_path: Path) -> None:
    p_px = run_gemos_cli(["pixel", "--device", "panther", "--json"], tmp_path)
    assert p_px.returncode == 0, p_px.stderr
    px = parse_json_stdout(p_px)
    assert px["ok"] is True
    assert px["device"] == "panther"
    assert px["auto_flash_allowed"] is False

    p_th = run_gemos_cli(["themes", "--scheme", "1", "--json"], tmp_path)
    assert p_th.returncode == 0, p_th.stderr
    th = parse_json_stdout(p_th)
    assert th["slot"] == 1
    assert "[ViewMAX]" in th["ini"]

    p_rl = run_gemos_cli(["realms", "--realm", "stem", "--json"], tmp_path)
    assert p_rl.returncode == 0, p_rl.stderr
    rl = parse_json_stdout(p_rl)
    assert rl["key"] == "stem"
    assert rl["sister_signet"] == "ruby"


def test_t1_f5_cli_braille_and_airlock_json(tmp_path: Path) -> None:
    p_br = run_gemos_cli(["braille", "zoe", "--cols", "36"], tmp_path)
    assert p_br.returncode == 0, p_br.stderr
    assert any(0x2800 <= ord(ch) <= 0x28FF for ch in p_br.stdout)

    p_al = run_gemos_cli(["airlock", "--json"], tmp_path)
    assert p_al.returncode == 0, p_al.stderr
    al = parse_json_stdout(p_al)
    assert al["ok"] is True
    assert al["exit_code"] == 0
    assert_v2_constitutional_invariants(al, require_offline_keys=True)


# ---------------------------------------------------------------------------
# Feature Area F6: zoe_os_runtime.py Interactive Shell & Boot Brain
# ---------------------------------------------------------------------------


def test_t1_f6_shell_core_info_commands(capsys: pytest.CaptureFixture[str], tmp_path: Path) -> None:
    state_dir = tmp_path / "zoe_state"
    report = {"boot_count": 1, "hw_profile": "LAPTOP_BARE_METAL", "tokens_used": 0, "external_actions": 0}
    results = dispatch_shell_sequence(["status", "hw", "hal", "sisters"], state_dir, report, capsys)
    by_cmd = {cmd: (keep, out) for cmd, keep, out in results}
    assert all(keep is True for keep, _ in by_cmd.values())
    assert '"boot_count": 1' in by_cmd["status"][1]
    assert "Hardware Observation" in by_cmd["hw"][1]
    assert "HAL.SYS" in by_cmd["hal"][1]
    assert "Zoe Sisters" in by_cmd["sisters"][1] and "count=9" in by_cmd["sisters"][1]


def test_t1_f6_shell_v2_suite6_ablation_crypto(capsys: pytest.CaptureFixture[str], tmp_path: Path) -> None:
    state_dir = tmp_path / "zoe_state"
    report = {"boot_count": 1, "hw_profile": "LAPTOP_BARE_METAL"}
    results = dispatch_shell_sequence(["suite6", "ablation", "crypto"], state_dir, report, capsys)
    by_cmd = {cmd: (keep, out) for cmd, keep, out in results}
    assert all(keep is True for keep, _ in by_cmd.values())
    assert "CRYPTO.APP" in by_cmd["suite6"][1]
    assert "orphans=0" in by_cmd["ablation"][1]
    crypto_out = by_cmd["crypto"][1]
    assert "KLOSTER-ARX-SPN-128" in crypto_out
    assert "experimental_only=True" in crypto_out
    assert "production_ready=False" in crypto_out
    assert "unbreakable_claim=False" in crypto_out


def test_t1_f6_shell_geos_refine_and_spotlight(capsys: pytest.CaptureFixture[str], tmp_path: Path) -> None:
    state_dir = tmp_path / "zoe_state"
    report = {"boot_count": 1, "hw_profile": "LAPTOP_BARE_METAL"}
    results = dispatch_shell_sequence(
        ["geos", "refine", "spotlight shannon otp bounds"],
        state_dir,
        report,
        capsys,
    )
    by_cmd = {cmd: (keep, out) for cmd, keep, out in results}
    assert all(keep is True for keep, _ in by_cmd.values())
    assert "GEOS64.SYS" in by_cmd["geos"][1] and "auto_flash_allowed=False" in by_cmd["geos"][1]
    assert "REFINE.SYS" in by_cmd["refine"][1] and "VERIFIED" in by_cmd["refine"][1]
    assert "BOUNDS.SYS" in by_cmd["spotlight shannon otp bounds"][1]


def test_t1_f6_shell_drawer_add_and_list_persistence(capsys: pytest.CaptureFixture[str], tmp_path: Path) -> None:
    state_dir = tmp_path / "zoe_state"
    report = {"boot_count": 2, "hw_profile": "LAPTOP_BARE_METAL"}
    results = dispatch_shell_sequence(["drawer add First note", "drawer"], state_dir, report, capsys)
    assert results[0][1] is True
    assert results[1][1] is True
    assert "[1] boot #2: First note" in results[1][2]
    notes = json.loads((state_dir / "nick_drawer.json").read_text(encoding="utf-8"))
    assert notes[-1]["text"] == "First note"


def test_t1_f6_shell_artline_and_quit_exit(capsys: pytest.CaptureFixture[str], tmp_path: Path) -> None:
    from guiai.gem.zoe_gem_os import zoe_os_runtime

    state_dir = tmp_path / "zoe_state"
    boot_json = tmp_path / "run" / "boot.json"
    report = zoe_os_runtime.run_boot_sync(state_dir, boot_json)
    results = dispatch_shell_sequence(["artline", "quit", "exit"], state_dir, report, capsys)
    assert results[0][1] is True
    assert ".gem" in results[0][2] and "ZOE_GEM.RSC" in results[0][2]
    assert results[1][1] is False
    assert results[2][1] is False


def test_t1_f6_shell_interactive_piped_stdin_subprocess(tmp_path: Path) -> None:
    proc = run_runtime_cli(["--shell"], tmp_path, stdin_text="status\nhal\nquit\n")
    assert proc.returncode == 0, proc.stderr
    assert "Zoe-GEM OS v2.0" in proc.stdout
    assert "HAL.SYS" in proc.stdout
    assert '"tokens_used": 0' in proc.stdout


# ---------------------------------------------------------------------------
# Feature Area F7: 7 GEM Spatial IR Layers & PNG Rendering
# ---------------------------------------------------------------------------


def test_t1_f7_all_7_layers_open_and_verify_scene() -> None:
    from guiai.gem.geometry import verify as verify_scene
    from guiai.gem.operating_environment import GemOperatingEnvironment
    from guiai.gem.zoe_gem_os import UNIFIED_OS_LAYERS, unified_os_document

    assert len(UNIFIED_OS_LAYERS) == 7
    env = GemOperatingEnvironment(zoe_root=REPO_ROOT)
    for layer_id in UNIFIED_OS_LAYERS:
        scene, rep = unified_os_document(layer_id, REPO_ROOT)
        check = verify_scene(scene)
        assert check.passed, (layer_id, check.text())
        assert rep["module"] == layer_id
        opened = env.open(layer_id)
        assert opened["layer"] == layer_id
        assert opened["source_spatial_ir_verified"] is True
        assert opened["process_launched"] is False
        assert opened["external_actions"] == 0


def test_t1_f7_export_unified_os_and_suite6_png_dimensions(tmp_path: Path) -> None:
    from guiai.gem.operating_environment import GemOperatingEnvironment

    env = GemOperatingEnvironment(zoe_root=REPO_ROOT)
    for layer_id in ("unified-os", "suite6-cryptophysics"):
        out_png = tmp_path / f"{layer_id}.png"
        env.export(layer_id, out_png)
        stats = inspect_png_image(out_png, expected_size=(1200, 712), min_colors=4, min_stddev=10.0)
        assert stats["bytes"] > 5000


def test_t1_f7_export_all_7_layers_to_gem_and_svg(tmp_path: Path) -> None:
    from guiai.gem.operating_environment import GemOperatingEnvironment
    from guiai.gem.zoe_gem_os import UNIFIED_OS_LAYERS

    env = GemOperatingEnvironment(zoe_root=REPO_ROOT)
    for layer_id in UNIFIED_OS_LAYERS:
        gem_out = tmp_path / f"{layer_id}.gem"
        svg_out = tmp_path / f"{layer_id}.svg"
        gem_res = env.export(layer_id, gem_out)
        svg_res = env.export(layer_id, svg_out)
        assert gem_res["vdi_verified"] is True
        assert gem_out.is_file() and gem_out.stat().st_size > 128
        svg_text = svg_out.read_text(encoding="utf-8")
        assert svg_res["bytes"] > 500 and "<svg" in svg_text


def test_t1_f7_export_json_html_rsc_gsx_img_formats(tmp_path: Path) -> None:
    from guiai.gem.operating_environment import GemOperatingEnvironment

    env = GemOperatingEnvironment(zoe_root=REPO_ROOT)
    for ext in (".json", ".html", ".rsc", ".gsx", ".img"):
        out_p = tmp_path / f"unified-os{ext}"
        res = env.export("unified-os", out_p)
        assert out_p.is_file() and out_p.stat().st_size > 64
        assert res["no_overwrite"] is True
        if ext == ".json":
            parsed = json.loads(out_p.read_text(encoding="utf-8"))
            assert parsed["id"] == "zoe-os-unified-os"
        elif ext == ".html":
            assert "<html" in out_p.read_text(encoding="utf-8").lower()


def test_t1_f7_c64_vicii_preview_png_dimensions_and_colodore_palette(tmp_path: Path) -> None:
    from guiai.gem.zoe_gem_os.geos64 import C64_PALETTE, build_zoe_geos_gem_screen

    fb, _ = build_zoe_geos_gem_screen()
    png_path = tmp_path / "c64_preview.png"
    written = fb.to_png(png_path, scale=3)
    assert written is True
    inspect_png_image(
        png_path,
        expected_size=(960, 600),
        min_colors=5,
        min_stddev=10.0,
        allowed_palette=set(C64_PALETTE),
    )


def test_t1_f7_png_region_layout_and_contrast_sanity(tmp_path: Path) -> None:
    from PIL import Image, ImageStat
    from guiai.gem.operating_environment import GemOperatingEnvironment

    env = GemOperatingEnvironment(zoe_root=REPO_ROOT)
    for layer_id in ("unified-os", "suite6-cryptophysics"):
        out_png = tmp_path / f"{layer_id}_regions.png"
        env.export(layer_id, out_png)
        with Image.open(out_png) as im:
            rgb = im.convert("RGB")
            menubar = rgb.crop((10, 4, 1190, 30))
            titlebar = rgb.crop((40, 52, 1160, 80))
            content = rgb.crop((60, 140, 1140, 650))
            bottom_margin = rgb.crop((10, 695, 1190, 710))

            assert max(ImageStat.Stat(menubar).stddev) > 5.0, f"{layer_id} menubar blank"
            assert max(ImageStat.Stat(titlebar).stddev) > 5.0, f"{layer_id} titlebar blank"
            assert max(ImageStat.Stat(content).stddev) > 10.0, f"{layer_id} content blank"
            assert max(ImageStat.Stat(bottom_margin).stddev) < 40.0, f"{layer_id} bottom margin clipped"


# ---------------------------------------------------------------------------
# Feature Area F8: EXPORT.ACC Airlock & Constitutional / Offline Seals
# ---------------------------------------------------------------------------


def test_t1_f8_export_acc_airlock_passes_clean() -> None:
    from guiai.gem.zoe_gem_os import run_export_airlock

    res = run_export_airlock(REPO_ROOT, fail_on="MEDIUM")
    assert res["contract"] == "zoe-export-acc/v1"
    assert res["ok"] is True, res["unsuppressed_samples"]
    assert res["exit_code"] == 0
    assert res["unsuppressed_at_or_above_fail_on"] == 0
    assert res["files_scanned"] > 1000
    assert_v2_constitutional_invariants(res, require_offline_keys=True)


def test_t1_f8_constitutional_invariants_in_manifest_and_verifier(tmp_path: Path) -> None:
    from guiai.gem.zoe_gem_os import os_suite_status

    inv = os_suite_status(REPO_ROOT)["constitutional_invariants"]
    assert_v2_constitutional_invariants(inv, require_offline_keys=True)

    proc = run_suite_verifier(("--no-write", "--json"), tmp_path)
    assert proc.returncode == 0
    data = parse_json_stdout(proc)
    assert_v2_constitutional_invariants(data["constitutional"], require_offline_keys=True)


def test_t1_f8_zero_em_dashes_across_v2_modules_and_configs() -> None:
    targets = [
        REPO_ROOT / "config" / "zoe-os-unification.json",
        REPO_ROOT / "scripts" / "verify_zoe_gem_os_suite.py",
        REPO_ROOT / "guiai-lab" / "tests" / "test_zoe_os_unification.py",
        REPO_ROOT / "guiai-lab" / "guiai" / "gem" / "zoe_gem_os" / "os_unification.py",
        REPO_ROOT / "guiai-lab" / "guiai" / "gem" / "zoe_gem_os" / "hal.py",
        REPO_ROOT / "guiai-lab" / "guiai" / "gem" / "zoe_gem_os" / "refine.py",
        REPO_ROOT / "guiai-lab" / "guiai" / "gem" / "zoe_gem_os" / "geos64.py",
        REPO_ROOT / "guiai-lab" / "guiai" / "gem" / "zoe_gem_os" / "zoe_os_runtime.py",
        REPO_ROOT / "guiai-lab" / "guiai" / "gem" / "gemos_view.py",
        REPO_ROOT / "guiai-lab" / "guiai" / "gem" / "operating_environment.py",
        *(sorted((REPO_ROOT / "tests" / "e2e_zoe_gem_os_v2").glob("*.py"))),
    ]
    for path in targets:
        assert path.is_file(), f"Expected v2 target missing: {path}"
        assert_no_em_dashes(path.read_text(encoding="utf-8"), str(path))


def test_t1_f8_loopback_ssrf_guard_allows_local_hosts() -> None:
    from guiai.gem.zoe_gem_os.zoe_phone_codex_sync import assert_loopback_url

    for url in ("http://127.0.0.1:8774", "http://localhost:8774", "http://[::1]:8774"):
        assert assert_loopback_url(url) == url


def test_t1_f8_sealed_orbit_and_presentations_checksums_intact() -> None:
    orbit_n, orbit_fail = verify_sha256sums_manifest(ORBIT_SUMS_PATH, REPO_ROOT)
    pres_n, pres_fail = verify_sha256sums_manifest(PRES_SUMS_PATH, PRES_SUMS_PATH.parent)
    assert orbit_n == 47 and not orbit_fail, orbit_fail
    assert pres_n == 159 and not pres_fail, pres_fail


def test_t1_f8_runtime_boot_sync_isolated_state_and_flags(tmp_path: Path) -> None:
    from guiai.gem.zoe_gem_os import zoe_os_runtime

    state_dir = tmp_path / "boot_state"
    boot_json = tmp_path / "run" / "boot.json"
    rep = zoe_os_runtime.run_boot_sync(state_dir, boot_json)
    assert rep["boot_count"] == 1
    assert rep["chain_intact"] is True
    assert boot_json.is_file()
    assert (state_dir / "boot_chain.jsonl").is_file()
    assert_v2_constitutional_invariants(rep)
