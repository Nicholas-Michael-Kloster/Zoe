"""Tier 4 E2E workflows for Zoe-GEM OS v2 C framebuffer, runtime shell, and full ISO closure."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess

from PIL import Image, ImageStat
import pytest

from .conftest import (
    REPO_ROOT,
    assert_no_em_dashes,
    assert_v2_constitutional_invariants,
    dispatch_shell_sequence,
)

pytestmark = pytest.mark.tier4

_FB_C_PATH = REPO_ROOT / "guiai-lab" / "guiai" / "gem" / "zoe_gem_os" / "zoe_gem_fb.c"
_THEMES_10 = ("classic", "gemma", "atari", "mono", "cyan", "p31", "sage", "flora", "lumen", "beos")
_V2_MODALS = ("hal", "refine", "geos64", "tier2", "safe", "council", "observatory")


def _compile_fb(out_dir: Path) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    fb_bin = out_dir / "zoe_gem_fb"
    proc = subprocess.run(
        ["gcc", "-O2", "-Wall", "-Wextra", "-Werror", str(_FB_C_PATH), "-lm", "-o", str(fb_bin)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    assert proc.stderr.strip() == ""
    return fb_bin


def _render_and_audit_ppm(fb_bin: Path, ppm_path: Path, args: list[str], state_path: Path) -> bytes:
    proc = subprocess.run(
        [str(fb_bin), *args, "--state", str(state_path), "--dump-ppm", str(ppm_path)],
        capture_output=True,
        text=True,
        check=False,
        timeout=20,
    )
    assert proc.returncode == 0, proc.stderr
    raw = ppm_path.read_bytes()
    assert raw.startswith(b"P6\n")
    with Image.open(ppm_path) as im:
        rgb = im.convert("RGB")
        stat = ImageStat.Stat(rgb)
        assert max(stat.stddev) >= 5.0
        colors = rgb.getcolors(maxcolors=65536)
        assert colors is None or len(colors) >= 4
    return hashlib.sha256(raw).digest()


def _write_synth_sys(base: Path) -> tuple[Path, Path, Path]:
    proc_root, sys_root, dev_root = base / "proc", base / "sys", base / "dev"
    proc_root.mkdir(parents=True, exist_ok=True)
    (dev_root / "input").mkdir(parents=True, exist_ok=True)
    (sys_root / "class" / "graphics" / "fb0").mkdir(parents=True, exist_ok=True)
    (sys_root / "class" / "net" / "eth0").mkdir(parents=True, exist_ok=True)
    (proc_root / "cpuinfo").write_text("processor\t: 0\nmodel name\t: Zoe E2E CPU\n", encoding="utf-8")
    (proc_root / "meminfo").write_text("MemTotal:        2097152 kB\nMemAvailable:    1572864 kB\n", encoding="utf-8")
    (proc_root / "cmdline").write_text("console=ttyS0 zoe.node=1 zoe.theme=gem\n", encoding="utf-8")
    (sys_root / "class" / "graphics" / "fb0" / "virtual_size").write_text("1024,768\n", encoding="utf-8")
    (sys_root / "class" / "graphics" / "fb0" / "bits_per_pixel").write_text("32\n", encoding="utf-8")
    (dev_root / "fb0").write_bytes(b"")
    (sys_root / "class" / "net" / "eth0" / "operstate").write_text("up\n", encoding="utf-8")
    return proc_root, sys_root, dev_root


def test_t4_v2_fb_compile_boot_state_and_visual_renders(tmp_path: Path) -> None:
    from guiai.gem.zoe_gem_os import zoe_os_runtime

    src = _FB_C_PATH.read_text(encoding="utf-8")
    assert_no_em_dashes(src, "zoe_gem_fb.c")
    for marker in ("ZOE_OS_FB_OK", "ZOE_OS_READY_FOR_CAPTURE", "ZOE_OS_CANVAS_SAVED"):
        assert marker in src
    assert "ADVISORY ONLY * clinical=F * sentience=F * l5_agi=F * clone=F * flight=F * auto_flash=F * cure=F * $0.00" in src

    fb_bin = _compile_fb(tmp_path / "fb_build")
    proc_root, sys_root, dev_root = _write_synth_sys(tmp_path / "hw")
    boot_json = tmp_path / "run" / "zoe-boot-state.json"
    boot = zoe_os_runtime.run_boot_sync(
        tmp_path / "zoe_state",
        boot_json,
        proc_root=proc_root,
        sys_root=sys_root,
        dev_root=dev_root,
        uma_dir=tmp_path / "mnt_uma",
    )
    assert boot["os_version"] == "2.0"
    assert boot["unification_units"] == 40
    assert boot["tier2_apps_count"] == 6
    assert boot["observatory_families"] == 38
    assert boot["clara_contract"] == "zoe-clara-dual-peer/v1"
    assert boot["voice_phonemes"] == 44
    assert boot["advisory_only"] is True
    assert_v2_constitutional_invariants(boot)

    ppm_dir = tmp_path / "ppms"
    ppm_dir.mkdir()
    base_h = _render_and_audit_ppm(fb_bin, ppm_dir / "desk.ppm", ["--size", "1024x768"], boot_json)
    _render_and_audit_ppm(fb_bin, ppm_dir / "svga.ppm", ["--size", "800x600"], boot_json)
    _render_and_audit_ppm(fb_bin, ppm_dir / "port.ppm", ["--size", "1024x768", "--portrait"], boot_json)
    _render_and_audit_ppm(fb_bin, ppm_dir / "micro.ppm", ["--size", "320x240"], boot_json)
    _render_and_audit_ppm(fb_bin, ppm_dir / "amber.ppm", ["--size", "1024x768", "--amber"], boot_json)

    theme_hashes = {_render_and_audit_ppm(fb_bin, ppm_dir / f"t_{t}.ppm", ["--theme", t], boot_json) for t in _THEMES_10}
    assert len(theme_hashes) == 10

    for modal in _V2_MODALS:
        mh = _render_and_audit_ppm(fb_bin, ppm_dir / f"m_{modal}.ppm", ["--demo-modal", modal], boot_json)
        assert mh != base_h
    assert _render_and_audit_ppm(fb_bin, ppm_dir / "m_UPPER.ppm", ["--demo-modal", "COUNCIL"], boot_json) != base_h


def test_t4_v2_runtime_two_boot_and_v2_shell_workflow(
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
) -> None:
    from guiai.gem.zoe_gem_os import os_runtime_bus, os_unification, zoe_os_runtime

    proc_root, sys_root, dev_root = _write_synth_sys(tmp_path / "hw2")
    state_dir = tmp_path / "zoe_state"
    boot_json = tmp_path / "run" / "zoe-boot-state.json"
    uma_dir = tmp_path / "mnt_uma"

    b1 = zoe_os_runtime.run_boot_sync(
        state_dir, boot_json, proc_root=proc_root, sys_root=sys_root, dev_root=dev_root, uma_dir=uma_dir
    )
    assert b1["boot_count"] == 1 and b1["os_version"] == "2.0"

    cmds = [
        "tier2",
        "safe",
        "safe EU",
        "council",
        "clara",
        "voice",
        "observatory",
        "self-check",
        "run SAFE.APP",
        "drawer add v2 E2E check",
        "quit",
    ]
    res = dispatch_shell_sequence(cmds, state_dir, b1, capsys)
    assert all(keep is True for _, keep, _ in res[:-1])
    assert res[-1][1] is False
    outputs = {cmd: out for cmd, _, out in res}
    assert "6 units" in outputs["tier2"]
    assert "911" in outputs["safe"]
    assert "112" in outputs["safe EU"]
    assert "zoe-clara-dual-peer/v1" in outputs["clara"]
    assert "phonemes=44" in outputs["voice"]
    assert "families=38" in outputs["observatory"]
    assert "40/40 PASS" in outputs["self-check"]
    assert '"unit_id": "SAFE.APP"' in outputs["run SAFE.APP"]

    b2 = zoe_os_runtime.run_boot_sync(
        state_dir, boot_json, proc_root=proc_root, sys_root=sys_root, dev_root=dev_root, uma_dir=uma_dir
    )
    assert b2["boot_count"] == 2 and b2["restored_from_prior"] is True
    assert b2["drawer_latest"] == "v2 E2E check"

    sealed = tmp_path / "sealed_no_git"
    sealed.mkdir()
    shutil.copy2(REPO_ROOT / ".github-tos-audit.json", sealed / ".github-tos-audit.json")
    shutil.copytree(REPO_ROOT / "components" / "github-tos-audit", sealed / "components" / "github-tos-audit")
    with pytest.raises(ValueError, match=r"\.git"):
        os_unification.run_export_airlock(sealed)
    exp = os_runtime_bus._run_export_acc(sealed, {})
    assert exp["ok"] is True and exp["mode"] == "initramfs_sealed_no_git"


def test_t4_v2_builder_static_closure_rootfs_budget_and_qemu_ram(tmp_path: Path) -> None:
    from guiai.gem.zoe_gem_os import builder, os_runtime_bus, os_unification, refine

    assert len(builder._ZOE_PY_CLOSURE) >= 75
    assert "palette.py" not in builder._ZOE_PY_CLOSURE
    qemu_cmd = builder._build_verify_qemu_cmd(
        tmp_path / "x.iso", tmp_path / "s.img", tmp_path / "ovmf.fd", 45120, None, None
    )
    assert int(re.sub(r"[^0-9]", "", qemu_cmd[qemu_cmd.index("-m") + 1])) >= 1280

    static_res = builder.verify_zoe_gem_os_static(REPO_ROOT, tmp_path / "static_v2")
    assert static_res["ok"] is True
    assert_v2_constitutional_invariants(static_res)
    closure = static_res["closure"]
    assert closure["sisters_count"] == 9
    assert closure["self_check_units"] == 40
    assert closure["observatory_families"] == 38
    assert closure["voice_phonemes"] == 44
    assert closure["clara_contract"] == "zoe-clara-dual-peer/v1"

    rootfs = tmp_path / "budget_rootfs"
    for sub in ("bin", "sbin", "etc", "proc", "sys", "dev", "run", "tmp", "mnt/zoe-state", "usr/bin", "usr/sbin", "usr/lib"):
        (rootfs / sub).mkdir(parents=True, exist_ok=True)
    builder._prepare_rootfs_scripts(rootfs)
    builder._compile_zoe_gem_fb(rootfs)
    builder._bundle_python_and_zoe(rootfs, REPO_ROOT, include_wifi_tools=False)
    total_bytes = builder._measure_rootfs_bytes(rootfs)
    assert 10 * 1024 * 1024 < total_bytes < builder._ROOTFS_MAX_BYTES

    lib_zoe = rootfs / "usr" / "lib" / "zoe"
    assert not (lib_zoe / "guiai" / "gem" / "palette.py").exists()
    assert (lib_zoe / "guiai" / "gem" / "presentation" / "palette.py").is_file()
    assert os_unification.verify_unified_os(lib_zoe, include_airlock=False)["ok"] is True
    assert refine.run_refinement_audit(lib_zoe)["promotion_state"] == "VERIFIED"
    assert os_runtime_bus.run_os_self_check(lib_zoe)["units_passed"] == 40


def test_t4_v2_test_files_elegance_and_em_dash_gate() -> None:
    from guiai.gem import code_elegance_analyzer
    from guiai.gem.zoe_gem_os import refine

    unit_test_file = REPO_ROOT / "guiai-lab" / "tests" / "test_zoe_os_v2_fb_and_builder.py"
    e2e_test_file = Path(__file__).resolve()
    for p in (unit_test_file, e2e_test_file):
        rep = refine.audit_python_file(p, max_vg=25)
        assert rep["ok"] is True and rep["em_dash_count"] == 0, (p.name, rep)
        el = code_elegance_analyzer.analyze_python_source(p.read_text(encoding="utf-8"), label=p.name)
        assert el["grade"] in {"A", "B"}, (p.name, el)
        assert el["mi_score"] >= 40.0, (p.name, el)
