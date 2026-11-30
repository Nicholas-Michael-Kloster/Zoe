"""Tier 2: Boundary, Corner & Negative-Error E2E Tests (48 tests across F1-F8)."""
from __future__ import annotations

import json
import math
from pathlib import Path

import pytest

from .conftest import (
    ORBIT_SUMS_PATH,
    PRES_SUMS_PATH,
    REPO_ROOT,
    SUITE_REPORT_PATH,
    assert_no_em_dashes,
    assert_v2_constitutional_invariants,
    dispatch_shell_sequence,
    import_m2_verifier,
    parse_json_stdout,
    run_gemos_cli,
    run_suite_verifier,
    sha256_file_streaming,
    verify_sha256sums_manifest,
)

pytestmark = pytest.mark.tier2


def _hex_to_rgb(hex_color: str) -> tuple[int, int, int]:
    h = hex_color.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


def _relative_luminance(rgb: tuple[int, int, int]) -> float:
    def _chan(c: int) -> float:
        s = c / 255.0
        return s / 12.92 if s <= 0.03928 else ((s + 0.055) / 1.055) ** 2.4

    r, g, b = rgb
    return 0.2126 * _chan(r) + 0.7152 * _chan(g) + 0.0722 * _chan(b)


def _contrast_ratio(fg_hex: str, bg_hex: str) -> float:
    l1 = _relative_luminance(_hex_to_rgb(fg_hex))
    l2 = _relative_luminance(_hex_to_rgb(bg_hex))
    hi, lo = max(l1, l2), min(l1, l2)
    return (hi + 0.05) / (lo + 0.05)


# ---------------------------------------------------------------------------
# Feature Area F1: OS Unification v2 Boundaries & Negative Cases
# ---------------------------------------------------------------------------


@pytest.mark.m1_hardening
def test_t2_f1_unified_os_document_unknown_layer_raises_value_error() -> None:
    from guiai.gem.zoe_gem_os import unified_os_document

    with pytest.raises(ValueError):
        unified_os_document("nonexistent-layer", REPO_ROOT)


def test_t2_f1_manifest_missing_or_corrupt_json_errors(tmp_path: Path) -> None:
    from guiai.gem.zoe_gem_os import load_os_unification_manifest

    missing_repo = tmp_path / "empty_repo"
    missing_repo.mkdir()
    with pytest.raises(FileNotFoundError):
        load_os_unification_manifest(missing_repo)

    corrupt_repo = tmp_path / "corrupt_repo"
    (corrupt_repo / "config").mkdir(parents=True)
    (corrupt_repo / "config" / "zoe-os-unification.json").write_text("{bad json", encoding="utf-8")
    with pytest.raises(json.JSONDecodeError):
        load_os_unification_manifest(corrupt_repo)


def test_t2_f1_spotlight_empty_whitespace_and_limit_bounds() -> None:
    from guiai.gem.zoe_gem_os import spotlight_route

    for q in ("", "   \t\n  "):
        res = spotlight_route(q, REPO_ROOT)
        assert res["match_count"] == 0
        assert res["matches"] == []
        assert_v2_constitutional_invariants(res, require_offline_keys=True)

    lim0 = spotlight_route("crypto", REPO_ROOT, limit=0)
    assert lim0["match_count"] <= 1

    lim100 = spotlight_route("zoe", REPO_ROOT, limit=100)
    assert lim100["match_count"] <= 55


def test_t2_f1_filtering_nonexistent_suite_sister_kind_returns_empty() -> None:
    from guiai.gem.zoe_gem_os import list_unified_components

    assert list_unified_components(REPO_ROOT, suite=99) == []
    assert list_unified_components(REPO_ROOT, sister="nonexistent_sister") == []
    assert list_unified_components(REPO_ROOT, kind="xyz") == []


def test_t2_f1_ablation_report_detects_orphan_and_missing_dir(tmp_path: Path) -> None:
    from guiai.gem.zoe_gem_os import ablation_distillation_report, verify_unified_os

    real_manifest = json.loads(
        (REPO_ROOT / "config" / "zoe-os-unification.json").read_text(encoding="utf-8")
    )
    fake_repo = tmp_path / "orphan_repo"
    (fake_repo / "config").mkdir(parents=True)
    (fake_repo / "components" / "orphan-dir").mkdir(parents=True)
    for comp in real_manifest["components"]:
        src = str(comp["source_path"])
        if src.startswith("components/"):
            (fake_repo / src).mkdir(parents=True, exist_ok=True)
    for folded in real_manifest["folded_components"]:
        (fake_repo / str(folded["source_path"])).mkdir(parents=True, exist_ok=True)
    # Remove one component directory to test missing_from_disk detection too
    first_comp_dir = next(
        fake_repo / str(c["source_path"])
        for c in real_manifest["components"]
        if str(c["source_path"]).startswith("components/")
    )
    first_comp_dir.rmdir()
    (fake_repo / "config" / "zoe-os-unification.json").write_text(
        json.dumps(real_manifest),
        encoding="utf-8",
    )

    ab = ablation_distillation_report(fake_repo)
    assert ab["ok"] is False
    assert ab["orphan_count"] == 1
    assert ab["orphans"] == ["orphan-dir"]
    assert first_comp_dir.name in ab["missing_from_disk"]

    ver = verify_unified_os(fake_repo, include_airlock=False)
    assert ver["ok"] is False


@pytest.mark.m1_hardening
def test_t2_f1_symlink_manifest_rejected(tmp_path: Path) -> None:
    from guiai.gem.zoe_gem_os import load_os_unification_manifest

    sym_repo = tmp_path / "sym_repo"
    (sym_repo / "config").mkdir(parents=True)
    target = tmp_path / "outside_manifest.json"
    target.write_text(
        (REPO_ROOT / "config" / "zoe-os-unification.json").read_text(encoding="utf-8"),
        encoding="utf-8",
    )
    (sym_repo / "config" / "zoe-os-unification.json").symlink_to(target)
    with pytest.raises(ValueError):
        load_os_unification_manifest(sym_repo)


# ---------------------------------------------------------------------------
# Feature Area F2: HAL.SYS Boundaries & Negative Cases
# ---------------------------------------------------------------------------


def test_t2_f2_resolve_silicon_tier_invalid_empty_and_whitespace() -> None:
    from guiai.gem.zoe_gem_os import resolve_silicon_tier

    for bad in ("", "   ", "T6", "quantum_toaster"):
        with pytest.raises(ValueError):
            resolve_silicon_tier(bad)


@pytest.mark.m1_hardening
def test_t2_f2_classify_host_non_dict_and_none_handled_safely() -> None:
    from guiai.gem.zoe_gem_os import classify_host_silicon_tier

    for bad in (None, "invalid_string", 12345, []):
        res = classify_host_silicon_tier(bad)  # type: ignore[arg-type]
        assert isinstance(res, dict)
        assert res["resolved_tier"]["tier"] in {"T0", "T1", "T2", "T3", "T4", "T5"}
        assert res["auto_flash_allowed"] is False


@pytest.mark.m1_hardening
def test_t2_f2_classify_host_bad_ram_types_bool_nan_negative() -> None:
    from guiai.gem.zoe_gem_os import classify_host_silicon_tier

    for bad_ram in ("not_int", True, float("nan"), -512, None):
        res = classify_host_silicon_tier({
            "profile": "LAPTOP_BARE_METAL",
            "probe": {"memory": {"ram_total_mb": bad_ram}},
        })
        assert isinstance(res, dict)
        assert isinstance(res["ram_total_mb"], int) and res["ram_total_mb"] >= 0
        assert res["resolved_tier"]["tier"] == "T4"
        assert res["auto_flash_allowed"] is False


def test_t2_f2_ram_boundary_65535_vs_65536_t4_to_t5() -> None:
    from guiai.gem.zoe_gem_os import classify_host_silicon_tier

    below = classify_host_silicon_tier({
        "profile": "LAPTOP_BARE_METAL",
        "probe": {"memory": {"ram_total_mb": 65535}},
    })
    at_thresh = classify_host_silicon_tier({
        "profile": "LAPTOP_BARE_METAL",
        "probe": {"memory": {"ram_total_mb": 65536}},
    })
    assert below["resolved_tier"]["tier"] == "T4"
    assert at_thresh["resolved_tier"]["tier"] == "T5"


@pytest.mark.m1_hardening
def test_t2_f2_t0_and_t1_classification_hints() -> None:
    from guiai.gem.zoe_gem_os import classify_host_silicon_tier

    t0 = classify_host_silicon_tier({
        "profile": "RETRO_C64",
        "probe": {"memory": {"ram_total_mb": 0.0625}},
    })
    t1 = classify_host_silicon_tier({
        "profile": "ATARI_ST",
        "probe": {"memory": {"ram_total_mb": 2}},
    })
    assert t0["resolved_tier"]["tier"] == "T0"
    assert t0["resolved_tier"]["stem_tier_cap"] == "gear1_symbolic"
    assert t0["auto_flash_allowed"] is False

    assert t1["resolved_tier"]["tier"] == "T1"
    assert t1["resolved_tier"]["stem_tier_cap"] == "gear1_eliza"
    assert t1["auto_flash_allowed"] is False


def test_t2_f2_case_insensitive_and_padded_aliases() -> None:
    from guiai.gem.zoe_gem_os import resolve_silicon_tier

    assert resolve_silicon_tier("  C64 ")["tier"] == "T0"
    assert resolve_silicon_tier("aTaRi")["tier"] == "T1"
    assert resolve_silicon_tier("rV32")["tier"] == "T2"
    assert resolve_silicon_tier("bEoWuLf")["tier"] == "T5"


# ---------------------------------------------------------------------------
# Feature Area F3: REFINE.SYS Boundaries & Negative Cases
# ---------------------------------------------------------------------------


@pytest.mark.m1_hardening
def test_t2_f3_max_vg_boundary_zero_negative_and_bool_rejected() -> None:
    from guiai.gem.zoe_gem_os import run_refinement_audit

    for bad_vg in (0, -1, True):
        with pytest.raises(ValueError):
            run_refinement_audit(REPO_ROOT, max_vg=bad_vg)


def test_t2_f3_max_vg_exact_threshold_pass_vs_fail(tmp_path: Path) -> None:
    from guiai.gem.zoe_gem_os import audit_python_file

    target = tmp_path / "vg4.py"
    target.write_text(
        "def branchy(x: int) -> int:\n"
        "    if x == 1:\n"
        "        return 10\n"
        "    if x == 2:\n"
        "        return 20\n"
        "    if x == 3:\n"
        "        return 30\n"
        "    return 0\n",
        encoding="utf-8",
    )
    pass_rep = audit_python_file(target, max_vg=4)
    fail_rep = audit_python_file(target, max_vg=3)
    assert pass_rep["max_vg"] == 4
    assert pass_rep["ok"] is True
    assert fail_rep["ok"] is False


@pytest.mark.m1_hardening
def test_t2_f3_syntax_error_and_unicode_decode_error_structured_fail(tmp_path: Path) -> None:
    from guiai.gem.zoe_gem_os import audit_python_file, run_refinement_audit

    bad_syn = tmp_path / "bad_syntax.py"
    bad_syn.write_text("def broken(:\n    pass\n", encoding="utf-8")
    syn_rep = audit_python_file(bad_syn)
    assert syn_rep["ok"] is False

    bad_utf8 = tmp_path / "bad_utf8.py"
    bad_utf8.write_bytes(b"\xff\xfe\xfa\x00def f(): pass\n")
    utf_rep = audit_python_file(bad_utf8)
    assert utf_rep["ok"] is False

    run_rep = run_refinement_audit(tmp_path, target_paths=[bad_syn, bad_utf8])
    assert run_rep["ok"] is False
    assert run_rep["promotion_state"] == "CANDIDATE"


def test_t2_f3_em_dash_detection_demotes_to_candidate(tmp_path: Path) -> None:
    from guiai.gem.zoe_gem_os import run_refinement_audit

    bad_em = tmp_path / "has_em_dash.py"
    bad_em.write_text("# comment with \u2014 em dash\ndef f() -> int:\n    return 1\n", encoding="utf-8")
    rep = run_refinement_audit(tmp_path, target_paths=[bad_em])
    assert rep["ok"] is False
    assert rep["promotion_state"] == "CANDIDATE"
    assert rep["total_em_dashes"] == 1


@pytest.mark.m1_hardening
def test_t2_f3_match_case_and_trystar_counted_in_vg(tmp_path: Path) -> None:
    from guiai.gem.zoe_gem_os import audit_python_file

    target = tmp_path / "py311_nodes.py"
    target.write_text(
        "def handle(val: object) -> int:\n"
        "    try:\n"
        "        match val:\n"
        "            case 1:\n"
        "                return 1\n"
        "            case 2:\n"
        "                return 2\n"
        "            case 3:\n"
        "                return 3\n"
        "            case _:\n"
        "                return 4\n"
        "    except* ValueError:\n"
        "        return -1\n"
        "    except* TypeError:\n"
        "        return -2\n",
        encoding="utf-8",
    )
    rep = audit_python_file(target, max_vg=25)
    assert rep["ok"] is True
    assert rep["max_vg"] >= 7


@pytest.mark.m1_hardening
def test_t2_f3_missing_file_and_symlink_traversal_rejected(tmp_path: Path) -> None:
    from guiai.gem.zoe_gem_os import run_refinement_audit

    missing = tmp_path / "does_not_exist.py"
    miss_rep = run_refinement_audit(tmp_path, target_paths=[missing])
    assert miss_rep["ok"] is False
    assert miss_rep["promotion_state"] == "CANDIDATE"
    assert str(missing.resolve()) in miss_rep["missing_files"]

    real_file = tmp_path / "real.py"
    real_file.write_text("def ok() -> int:\n    return 1\n", encoding="utf-8")
    sym_file = tmp_path / "sym.py"
    sym_file.symlink_to(real_file)
    with pytest.raises(ValueError):
        run_refinement_audit(tmp_path, target_paths=[sym_file])


# ---------------------------------------------------------------------------
# Feature Area F4: GEOS64.SYS Boundaries & Negative Cases
# ---------------------------------------------------------------------------


@pytest.mark.m2_geos64
def test_t2_f4_d64_capacity_file_limit_and_ascii_bounds() -> None:
    from guiai.gem.zoe_gem_os.geos64 import build_d64_image

    too_many = [(f"F{i}", 0x82, b"ABCD") for i in range(9)]
    with pytest.raises(ValueError):
        build_d64_image(too_many)

    too_big = [("BIGFILE", 0x82, b"X" * (665 * 254))]
    with pytest.raises(ValueError):
        build_d64_image(too_big)

    non_ascii = [("ZOE\u00e9", 0x82, b"ABCD")]
    with pytest.raises(ValueError):
        build_d64_image(non_ascii)


@pytest.mark.m2_geos64
def test_t2_f4_framebuffer_clipping_and_to_png_scale_guard(tmp_path: Path) -> None:
    from guiai.gem.zoe_gem_os.geos64 import VicIIFramebuffer

    fb = VicIIFramebuffer()
    fb.plot(-1, -1)
    fb.plot(320, 200)
    fb.set_cell_color(40, 25, 1, 2)
    fb.fill_rect(-5, -5, 350, 220, on=True)
    fb.draw_line(-10, 100, 330, 100, on=True)

    for bad_scale in (0, -2):
        with pytest.raises(ValueError):
            fb.to_png(tmp_path / "bad_scale.png", scale=bad_scale)

    target = tmp_path / "real_target.png"
    sym_out = tmp_path / "sym_out.png"
    sym_out.symlink_to(target)
    with pytest.raises(ValueError):
        fb.to_png(sym_out, scale=2)


@pytest.mark.m2_geos64
def test_t2_f4_verify_d64_rejects_wrong_size_bad_bam_and_cycle(tmp_path: Path) -> None:
    from guiai.gem.zoe_gem_os import build_geos_gem_bundle

    verify_d64_image = import_m2_verifier("verify_d64_image")
    bundle = build_geos_gem_bundle(tmp_path / "d64_neg", write_preview=False)
    valid = bytearray(Path(bundle["artifacts"]["d64"]["path"]).read_bytes())

    with pytest.raises(ValueError):
        verify_d64_image(bytes(valid[:-1]))

    bad_bam = bytearray(valid)
    bam_off = 357 * 256  # Track 18 Sector 0 offset
    bad_bam[bam_off + 4] = 99
    with pytest.raises(ValueError):
        verify_d64_image(bytes(bad_bam))

    bad_sig = bytearray(valid)
    bad_sig[bam_off + 0xAD] = ord("X")
    with pytest.raises(ValueError):
        verify_d64_image(bytes(bad_sig))

    # Introduce sector-chain cycle on ZOE-GEM entry (first data sector points back to itself)
    bad_cycle = bytearray(valid)
    dir_off = 358 * 256  # Track 18 Sector 1
    t0, s0 = bad_cycle[dir_off + 3], bad_cycle[dir_off + 4]
    # Track 1..17 have 21 sectors each; compute offset directly for t0 < 18
    sec_off = ((t0 - 1) * 21 + s0) * 256
    bad_cycle[sec_off] = t0
    bad_cycle[sec_off + 1] = s0
    with pytest.raises(ValueError):
        verify_d64_image(bytes(bad_cycle))


@pytest.mark.m2_geos64
def test_t2_f4_verify_cvt_rejects_wrong_size_and_bad_gstring(tmp_path: Path) -> None:
    from guiai.gem.zoe_gem_os import build_geos_gem_bundle

    verify_geos_cvt = import_m2_verifier("verify_geos_cvt")
    bundle = build_geos_gem_bundle(tmp_path / "cvt_neg", write_preview=False)
    valid = bytearray(Path(bundle["artifacts"]["cvt"]["path"]).read_bytes())

    with pytest.raises(ValueError):
        verify_geos_cvt(bytes(valid[:-1]))

    bad_magic = bytearray(valid)
    bad_magic[30] = ord("X")
    with pytest.raises(ValueError):
        verify_geos_cvt(bytes(bad_magic))

    bad_op = bytearray(valid)
    bad_op[762] = 0xFE  # Invalid GraphicsString opcode in record 0
    with pytest.raises(ValueError):
        verify_geos_cvt(bytes(bad_op))


@pytest.mark.m2_geos64
def test_t2_f4_verify_6502_traps_on_illegal_opcode_and_oob_write(tmp_path: Path) -> None:
    from guiai.gem.zoe_gem_os import build_geos_gem_bundle

    verify_c64_prg_6502 = import_m2_verifier("verify_c64_prg_6502")
    bundle = build_geos_gem_bundle(tmp_path / "prg_neg", write_preview=False)
    valid = bytearray(Path(bundle["artifacts"]["prg"]["path"]).read_bytes())

    # Wrong load address ($0802 instead of $0801)
    bad_load = bytearray(valid)
    bad_load[0] = 0x02
    with pytest.raises(ValueError):
        verify_c64_prg_6502(bytes(bad_load))

    # Replace first instruction at $080D (offset 14: 2B load addr + 12B BASIC stub) with disallowed 0xEA (NOP)
    bad_nop = bytearray(valid)
    bad_nop[14] = 0xEA
    with pytest.raises(ValueError):
        verify_c64_prg_6502(bytes(bad_nop))

    # Replace first instruction with illegal 0x02 (KIL)
    bad_kil = bytearray(valid)
    bad_kil[14] = 0x02
    with pytest.raises(ValueError):
        verify_c64_prg_6502(bytes(bad_kil))

    # Unpermitted / out-of-bounds STA $D099 right at entry ($080D)
    bad_oob = bytearray(valid)
    bad_oob[14:19] = bytes([0xA9, 0x01, 0x8D, 0x99, 0xD0])
    with pytest.raises(ValueError):
        verify_c64_prg_6502(bytes(bad_oob))


@pytest.mark.m2_geos64
def test_t2_f4_release_readme_zero_em_dashes_and_safety_warning() -> None:
    readme = REPO_ROOT / "evidence" / "geos64-release" / "README.md"
    assert readme.is_file(), f"Missing release README: {readme}"
    txt = readme.read_text(encoding="utf-8")
    assert_no_em_dashes(txt, str(readme))
    low = txt.lower()
    assert any(tok in low for tok in ("1980", "epoxy", "7805", "5.8v", "power supply"))
    assert any(tok in low for tok in ("sd2iec", "ultimate", "pi1541", "kung fu flash"))


# ---------------------------------------------------------------------------
# Feature Area F5: gemos_view.py CLI Boundaries & Negative Cases
# ---------------------------------------------------------------------------


def test_t2_f5_cli_unknown_action_and_invalid_flag_exit_2(tmp_path: Path) -> None:
    bad_invocations = (
        ["nonexistent_cmd"],
        ["status", "--bogus-flag"],
        ["apps", "--suite", "7"],
        ["apps", "--kind", "dll"],
        ["airlock", "--fail-on", "EXTREME"],
    )
    for argv in bad_invocations:
        proc = run_gemos_cli(argv, tmp_path)
        assert proc.returncode == 2, (argv, proc.returncode, proc.stderr)
        assert "Traceback" not in proc.stderr


def test_t2_f5_cli_hal_bad_tier_exits_2_without_traceback(tmp_path: Path) -> None:
    proc = run_gemos_cli(["hal", "--tier", "invalid_silicon_99"], tmp_path)
    assert proc.returncode == 2
    assert "Traceback" not in proc.stderr
    assert proc.stderr.strip()


@pytest.mark.m1_hardening
def test_t2_f5_cli_themes_bad_scheme_exits_2_without_traceback(tmp_path: Path) -> None:
    proc = run_gemos_cli(["themes", "--scheme", "nonexistent_theme_99"], tmp_path)
    assert proc.returncode == 2
    assert "Traceback" not in proc.stderr
    assert proc.stderr.strip()


@pytest.mark.m1_hardening
def test_t2_f5_cli_realms_bad_realm_and_pixel_bad_device_exit_2(tmp_path: Path) -> None:
    for argv in (
        ["realms", "--realm", "nonexistent_realm_99"],
        ["pixel", "--device", "nonexistent_phone_99"],
    ):
        proc = run_gemos_cli(argv, tmp_path)
        assert proc.returncode == 2, (argv, proc.returncode, proc.stderr)
        assert "Traceback" not in proc.stderr


@pytest.mark.m1_hardening
def test_t2_f5_cli_geos_out_dir_rejects_symlink_and_dotdot(tmp_path: Path) -> None:
    real_dir = tmp_path / "real_dir"
    real_dir.mkdir()
    sym_dir = tmp_path / "sym_dir"
    sym_dir.symlink_to(real_dir)

    p_sym = run_gemos_cli(["geos", "--build-d64", "--out-dir", str(sym_dir)], tmp_path)
    assert p_sym.returncode == 2
    assert "Traceback" not in p_sym.stderr
    assert not any(real_dir.iterdir())

    dotdot = f"{tmp_path / 'a'}/../b"
    p_dd = run_gemos_cli(["geos", "--build-d64", "--out-dir", dotdot], tmp_path)
    assert p_dd.returncode == 2
    assert "Traceback" not in p_dd.stderr


@pytest.mark.m1_hardening
def test_t2_f5_cli_braille_cols_boundary_and_refine_max_vg_zero(tmp_path: Path) -> None:
    p_cols = run_gemos_cli(["braille", "zoe", "--cols", "4"], tmp_path)
    assert p_cols.returncode == 2
    assert "Traceback" not in p_cols.stderr

    p_tpl = run_gemos_cli(["braille", "invalid_tpl"], tmp_path)
    assert p_tpl.returncode == 2
    assert "Traceback" not in p_tpl.stderr

    p_vg0 = run_gemos_cli(["refine", "--max-vg", "0"], tmp_path)
    assert p_vg0.returncode == 2
    assert "Traceback" not in p_vg0.stderr

    p_vg1 = run_gemos_cli(["refine", "--max-vg", "1", "--json"], tmp_path)
    assert p_vg1.returncode == 1
    assert parse_json_stdout(p_vg1)["promotion_state"] == "CANDIDATE"


# ---------------------------------------------------------------------------
# Feature Area F6: zoe_os_runtime.py Interactive Shell Boundaries
# ---------------------------------------------------------------------------


@pytest.mark.m1_hardening
def test_t2_f6_shell_empty_whitespace_and_padded_commands(
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
) -> None:
    state_dir = tmp_path / "zoe_state"
    report = {"boot_count": 1, "hw_profile": "LAPTOP_BARE_METAL"}
    res = dispatch_shell_sequence(["", "   ", "   status   ", "  hal\t", "unknown_xyz_cmd"], state_dir, report, capsys)
    assert all(keep is True for _, keep, _ in res)
    assert '"boot_count": 1' in res[2][2]
    assert "HAL.SYS" in res[3][2]
    assert "Commands:" in res[4][2]


@pytest.mark.m1_hardening
def test_t2_f6_shell_drawer_add_empty_and_whitespace_rejected(
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
) -> None:
    state_dir = tmp_path / "zoe_state"
    report = {"boot_count": 1, "hw_profile": "LAPTOP_BARE_METAL"}
    res = dispatch_shell_sequence(["drawer add    ", "drawer add "], state_dir, report, capsys)
    assert all(keep is True for _, keep, _ in res)
    assert not (state_dir / "nick_drawer.json").exists()


def test_t2_f6_shell_spotlight_empty_and_whitespace_safe(
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
) -> None:
    state_dir = tmp_path / "zoe_state"
    report = {"boot_count": 1, "hw_profile": "LAPTOP_BARE_METAL"}
    res = dispatch_shell_sequence(["spotlight", "spotlight    "], state_dir, report, capsys)
    assert all(keep is True for _, keep, _ in res)
    assert "Usage: spotlight" in res[0][2]
    assert "Usage: spotlight" in res[1][2]


@pytest.mark.m1_hardening
def test_t2_f6_shell_wifi_usage_and_flag_injection_blocked(
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import subprocess
    from guiai.gem.zoe_gem_os import zoe_os_runtime

    called: list[object] = []

    def fail_if_called(*args: object, **kwargs: object) -> int:
        called.append(args)
        raise AssertionError("subprocess.call should not be invoked for blocked wifi arguments")

    monkeypatch.setattr(subprocess, "call", fail_if_called)
    state_dir = tmp_path / "zoe_state"
    report = {"boot_count": 1, "hw_profile": "LAPTOP_BARE_METAL"}
    assert zoe_os_runtime._dispatch_shell_cmd("wifi only_ssid", state_dir, report) is True
    assert "Usage: wifi" in capsys.readouterr().out
    assert zoe_os_runtime._dispatch_shell_cmd("wifi -evil_flag secret_psk", state_dir, report) is True
    assert "Rejected wifi argument" in capsys.readouterr().out
    assert called == []


@pytest.mark.m1_hardening
def test_t2_f6_shell_missing_external_binaries_do_not_crash(
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
) -> None:
    state_dir = tmp_path / "zoe_state"
    report = {"boot_count": 1, "hw_profile": "LAPTOP_BARE_METAL"}
    res = dispatch_shell_sequence(["fb"], state_dir, report, capsys)
    assert res[0][1] is True
    assert "unavailable" in res[0][2].lower()


def test_t2_f6_observe_hardware_empty_synthetic_roots_degrades_cleanly(tmp_path: Path) -> None:
    from guiai.gem.zoe_gem_os import zoe_os_runtime

    ep, es, ed = tmp_path / "ep", tmp_path / "es", tmp_path / "ed"
    ep.mkdir()
    es.mkdir()
    ed.mkdir()
    obs = zoe_os_runtime.observe_hardware(
        state_dir=tmp_path / "st",
        proc_root=ep,
        sys_root=es,
        dev_root=ed,
    )
    assert obs["profile"] == "HEADLESS_SAFE_FALLBACK"
    assert obs["safety_overall"] in {"UNSUPPORTED", "DEGRADED"}
    assert_v2_constitutional_invariants(obs)


# ---------------------------------------------------------------------------
# Feature Area F7: 7 GEM Spatial IR Layers & PNG Rendering Boundaries
# ---------------------------------------------------------------------------


def test_t2_f7_open_unknown_layer_raises_value_error() -> None:
    from guiai.gem.operating_environment import GemOperatingEnvironment

    env = GemOperatingEnvironment(zoe_root=REPO_ROOT)
    with pytest.raises(ValueError):
        env.open("nonexistent-layer")
    with pytest.raises(ValueError):
        env.resolve("")


@pytest.mark.m1_hardening
def test_t2_f7_export_rejects_symlink_dotdot_and_empty_paths(tmp_path: Path) -> None:
    from guiai.gem.operating_environment import GemOperatingEnvironment

    env = GemOperatingEnvironment(zoe_root=REPO_ROOT)
    real_target = tmp_path / "real.png"
    sym_target = tmp_path / "sym.png"
    sym_target.symlink_to(real_target)

    real_dir = tmp_path / "real_dir"
    real_dir.mkdir()
    sym_dir = tmp_path / "sym_dir"
    sym_dir.symlink_to(real_dir)

    for bad in (
        sym_target,
        sym_dir / "out.png",
        Path(f"{tmp_path / 'sub'}/../escape.png"),
        "",
        "   ",
    ):
        with pytest.raises(ValueError):
            env.export("unified-os", bad)
    assert not real_target.exists()


def test_t2_f7_export_no_overwrite_raises_file_exists(tmp_path: Path) -> None:
    from guiai.gem.operating_environment import GemOperatingEnvironment

    env = GemOperatingEnvironment(zoe_root=REPO_ROOT)
    out = tmp_path / "once.png"
    env.export("unified-os", out)
    orig_bytes = out.read_bytes()
    with pytest.raises(FileExistsError):
        env.export("unified-os", out)
    assert out.read_bytes() == orig_bytes


def test_t2_f7_export_unsupported_extension_raises_value_error(tmp_path: Path) -> None:
    from guiai.gem.operating_environment import GemOperatingEnvironment

    env = GemOperatingEnvironment(zoe_root=REPO_ROOT)
    for bad in (tmp_path / "out.exe", tmp_path / "out.txt"):
        with pytest.raises(ValueError):
            env.export("unified-os", bad)


def test_t2_f7_write_png_invalid_width_bounds(tmp_path: Path) -> None:
    from guiai.gem.render import write_png
    from guiai.gem.zoe_gem_os import unified_os_document

    scene, _ = unified_os_document("unified-os", REPO_ROOT)
    for bad_w in (0, -10, True, 16385):
        with pytest.raises(ValueError):
            write_png(scene, tmp_path / "invalid.png", width=bad_w)


@pytest.mark.m1_hardening
def test_t2_f7_suite6_and_unified_os_png_contrast_and_non_truncation(tmp_path: Path) -> None:
    from guiai.gem.operating_environment import GemOperatingEnvironment
    from guiai.gem.zoe_gem_os import unified_os_document

    overview_scene, _ = unified_os_document("unified-os", REPO_ROOT)
    for obj in overview_scene.objects:
        if obj.get("role") in {"suite_title", "component_row"}:
            txt = str(obj.get("text", ""))
            assert not txt.endswith("..."), f"Unexpected ellipsis truncation in overview: {txt!r}"

    s6_scene, _ = unified_os_document("suite6-cryptophysics", REPO_ROOT)
    by_id = {o["id"]: o for o in s6_scene.objects}
    for idx in (52, 53, 54, 55):
        badge_bg = str(by_id[f"comp_badge_{idx}"]["fill"])
        unit_fg = str(by_id[f"comp_unit_{idx}"]["stroke"])
        ratio = _contrast_ratio(unit_fg, badge_bg)
        assert ratio >= 4.5, f"Suite 6 badge contrast too low ({ratio:.2f}:1) for {unit_fg} on {badge_bg}"
        hdr_txt = str(by_id[f"comp_hdr_{idx}"]["text"])
        assert not hdr_txt.endswith("...")

    env = GemOperatingEnvironment(zoe_root=REPO_ROOT)
    out_s6 = tmp_path / "suite6_contrast.png"
    env.export("suite6-cryptophysics", out_s6)
    assert out_s6.is_file() and out_s6.stat().st_size > 5000


# ---------------------------------------------------------------------------
# Feature Area F8: EXPORT.ACC Airlock & Constitutional / Offline Boundaries
# ---------------------------------------------------------------------------


@pytest.mark.m1_hardening
def test_t2_f8_airlock_fail_on_levels_and_invalid_severity() -> None:
    from guiai.gem.zoe_gem_os import run_export_airlock

    for lvl in ("INFO", "MEDIUM", "HIGH", "CRITICAL"):
        res = run_export_airlock(REPO_ROOT, fail_on=lvl)
        assert res["exit_code"] == 0
        assert res["ok"] is True

    with pytest.raises(ValueError):
        run_export_airlock(REPO_ROOT, fail_on="BOGUS")


@pytest.mark.m1_hardening
def test_t2_f8_airlock_non_git_directory_handled_cleanly(tmp_path: Path) -> None:
    from guiai.gem.zoe_gem_os import run_export_airlock

    non_git = tmp_path / "not_a_git_repo"
    non_git.mkdir()
    with pytest.raises(ValueError):
        run_export_airlock(non_git)


def test_t2_f8_loopback_ssrf_guard_rejects_external_metadata_and_file_schemes() -> None:
    from guiai.gem.zoe_gem_os.zoe_phone_codex_sync import assert_loopback_url

    bad_urls = (
        "http://example.com:8774",
        "http://169.254.169.254/latest/meta-data",
        "file:///etc/passwd",
        "ftp://127.0.0.1/data",
        "",
        "http://127.0.0.1.evil.com:8774",
    )
    for bad in bad_urls:
        with pytest.raises(ValueError):
            assert_loopback_url(bad)


def test_t2_f8_uma_unilateral_consent_blocked_and_tamper_detected(tmp_path: Path) -> None:
    from guiai.gem.zoe_gem_os import UmaBridge

    uma = UmaBridge(tmp_path / "uma_dir", shm_path=tmp_path / "uma.shm")
    uma.ensure_initialized()
    payload = tmp_path / "artifact.gem"
    payload.write_text("GEM DATA\n", encoding="utf-8")

    uma.set_consent("nick", True, reason="unilateral")
    with pytest.raises(PermissionError):
        uma.transfer_file("nick", payload)

    uma.set_zoe_consent(True, reason="mutual")
    xfer = uma.transfer_file("nick", payload)
    assert xfer["ok"] is True
    assert uma.verify_audit_chain()["valid"] is True

    audit_path = tmp_path / "uma_dir" / "uma_audit.jsonl"
    tampered = audit_path.read_text(encoding="utf-8").replace("mutual", "forged", 1)
    audit_path.write_text(tampered, encoding="utf-8")
    assert uma.verify_audit_chain()["valid"] is False


def test_t2_f8_constitutional_flags_immutable_under_shell_and_cli_flows(tmp_path: Path) -> None:
    for argv in (
        ["status", "--json"],
        ["hal", "--json"],
        ["refine", "--json"],
        ["geos", "--json"],
        ["airlock", "--json"],
    ):
        proc = run_gemos_cli(argv, tmp_path)
        assert proc.returncode == 0, (argv, proc.stderr)
        data = parse_json_stdout(proc)
        assert_v2_constitutional_invariants(data)


def test_t2_f8_no_repo_mutation_during_e2e_runs(tmp_path: Path) -> None:
    cipher_path = REPO_ROOT / "guiai-lab" / "guiai" / "gem" / "kloster_experimental_cipher.py"
    before_cipher = sha256_file_streaming(cipher_path)
    before_suite_rep = sha256_file_streaming(SUITE_REPORT_PATH) if SUITE_REPORT_PATH.is_file() else None

    for argv in (
        ["status", "--json"],
        ["apps", "--json"],
        ["ablation", "--json"],
        ["hal", "--json"],
        ["refine", "--json"],
        ["geos", "--json"],
        ["spotlight", "cryptanalysis", "--json"],
    ):
        assert run_gemos_cli(argv, tmp_path).returncode == 0

    assert run_suite_verifier(("--no-write", "--json"), tmp_path).returncode == 0

    assert sha256_file_streaming(cipher_path) == before_cipher
    after_suite_rep = sha256_file_streaming(SUITE_REPORT_PATH) if SUITE_REPORT_PATH.is_file() else None
    assert after_suite_rep == before_suite_rep

    orbit_n, orbit_fail = verify_sha256sums_manifest(ORBIT_SUMS_PATH, REPO_ROOT)
    pres_n, pres_fail = verify_sha256sums_manifest(PRES_SUMS_PATH, PRES_SUMS_PATH.parent)
    assert orbit_n == 47 and not orbit_fail
    assert pres_n == 159 and not pres_fail
