"""Black-box unit and integration tests for Zoe-GEM OS v2 framebuffer, runtime, and builder closure."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
from typing import Any

from PIL import Image, ImageStat
import pytest

from guiai.gem import code_elegance_analyzer
from guiai.gem.zoe_gem_os import builder, os_runtime_bus, os_unification, refine, zoe_os_runtime

REPO_ROOT = Path(__file__).resolve().parents[2]
FB_C_PATH = REPO_ROOT / "guiai-lab" / "guiai" / "gem" / "zoe_gem_os" / "zoe_gem_fb.c"

_ORIGINAL_12_CLOSURE = (
    "__init__.py",
    "artline.py",
    "field.py",
    "geometry.py",
    "lume_header.py",
    "model.py",
    "render.py",
    "runner.py",
    "vdi.py",
    "volume.py",
    "zoe_atari_gem_rsc.py",
    "zoe_sisters.py",
)
_THEMES_10 = ("classic", "gemma", "atari", "mono", "cyan", "p31", "sage", "flora", "lumen", "beos")
_V2_MODALS = ("hal", "refine", "geos64", "tier2", "safe", "council", "observatory")
_GUARDRAIL_BANNER = (
    "ADVISORY ONLY * clinical=F * sentience=F * l5_agi=F * clone=F * flight=F * auto_flash=F * cure=F * $0.00"
)


@pytest.fixture(scope="module")
def compiled_fb_bin(tmp_path_factory: pytest.TempPathFactory) -> Path:
    build_dir = tmp_path_factory.mktemp("zoe_fb_host_bin")
    out_bin = build_dir / "zoe_gem_fb"
    proc = subprocess.run(
        ["gcc", "-O2", "-Wall", "-Wextra", "-Werror", str(FB_C_PATH), "-lm", "-o", str(out_bin)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, f"gcc failed:\n{proc.stderr}"
    assert proc.stderr.strip() == "", f"Unexpected compiler warnings:\n{proc.stderr}"
    return out_bin


def _render_ppm(
    fb_bin: Path,
    ppm_path: Path,
    args: list[str],
    state_path: Path | None = None,
) -> tuple[bytes, tuple[int, int]]:
    cmd = [str(fb_bin), *args, "--dump-ppm", str(ppm_path)]
    if state_path is not None:
        cmd.extend(["--state", str(state_path)])
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False, timeout=20)
    assert proc.returncode == 0, f"fb exit={proc.returncode}: {proc.stderr}"
    assert ppm_path.is_file() and ppm_path.stat().st_size > 1024
    raw = ppm_path.read_bytes()
    header_end = raw.find(b"\n255\n")
    assert raw.startswith(b"P6\n") and header_end > 0
    dims = raw[3:header_end].decode("ascii").split()
    assert len(dims) == 2
    w, h = int(dims[0]), int(dims[1])
    assert len(raw) - (header_end + 5) == w * h * 3
    with Image.open(ppm_path) as im:
        rgb = im.convert("RGB")
        assert rgb.size == (w, h)
        stat = ImageStat.Stat(rgb)
        assert max(stat.stddev) >= 5.0
        colors = rgb.getcolors(maxcolors=65536)
        assert colors is None or len(colors) >= 4
    return hashlib.sha256(raw).digest(), (w, h)


def _write_synth_hw(base: Path) -> tuple[Path, Path, Path]:
    proc_root, sys_root, dev_root = base / "proc", base / "sys", base / "dev"
    (proc_root).mkdir(parents=True, exist_ok=True)
    (dev_root / "input").mkdir(parents=True, exist_ok=True)
    (sys_root / "class" / "graphics" / "fb0").mkdir(parents=True, exist_ok=True)
    (sys_root / "class" / "net" / "eth0").mkdir(parents=True, exist_ok=True)
    (proc_root / "cpuinfo").write_text(
        "processor\t: 0\nmodel name\t: Zoe Test CPU\nflags\t\t: hypervisor\n",
        encoding="utf-8",
    )
    (proc_root / "meminfo").write_text(
        "MemTotal:        2097152 kB\nMemAvailable:    1572864 kB\n",
        encoding="utf-8",
    )
    (proc_root / "cmdline").write_text("console=ttyS0 zoe.node=1 zoe.theme=gem\n", encoding="utf-8")
    (sys_root / "class" / "graphics" / "fb0" / "virtual_size").write_text("1024,768\n", encoding="utf-8")
    (sys_root / "class" / "graphics" / "fb0" / "bits_per_pixel").write_text("32\n", encoding="utf-8")
    (dev_root / "fb0").write_bytes(b"")
    (sys_root / "class" / "net" / "eth0" / "operstate").write_text("up\n", encoding="utf-8")
    return proc_root, sys_root, dev_root


def test_fb_source_hygiene_markers_hotkeys_and_guardrail() -> None:
    src = FB_C_PATH.read_text(encoding="utf-8")
    assert "\u2014" not in src
    for marker in ("ZOE_OS_FB_OK", "ZOE_OS_READY_FOR_CAPTURE", "ZOE_OS_CANVAS_SAVED"):
        assert marker in src
    for key_tok in ("'v'", "'a'", "'o'", "'d'", "'h'", "'g'", "'q'", "'l'", "'f'", "'e'", "'n'", "'k'"):
        assert key_tok in src
    assert _GUARDRAIL_BANNER in src


def test_fb_dump_ppm_geometries_amber_and_all_themes(compiled_fb_bin: Path, tmp_path: Path) -> None:
    _, size_1024 = _render_ppm(compiled_fb_bin, tmp_path / "desk.ppm", ["--size", "1024x768"])
    assert size_1024 == (1024, 768)
    _, size_800 = _render_ppm(compiled_fb_bin, tmp_path / "svga.ppm", ["--size", "800x600"])
    assert size_800 == (800, 600)
    _, size_port = _render_ppm(compiled_fb_bin, tmp_path / "port.ppm", ["--size", "1024x768", "--portrait"])
    assert size_port == (1024, 768)
    _, size_micro = _render_ppm(compiled_fb_bin, tmp_path / "micro.ppm", ["--size", "320x240"])
    assert size_micro == (320, 240)
    amber_hash, _ = _render_ppm(compiled_fb_bin, tmp_path / "amber.ppm", ["--size", "1024x768", "--amber"])

    theme_hashes = set()
    for name in _THEMES_10:
        h, _ = _render_ppm(compiled_fb_bin, tmp_path / f"th_{name}.ppm", ["--size", "1024x768", "--theme", name])
        theme_hashes.add(h)
    assert len(theme_hashes) == 10
    assert amber_hash not in theme_hashes


def test_fb_dump_ppm_v2_modals_case_insensitive_and_custom_state(compiled_fb_bin: Path, tmp_path: Path) -> None:
    base_hash, _ = _render_ppm(compiled_fb_bin, tmp_path / "base.ppm", ["--size", "1024x768"])
    modal_hashes = {}
    for target in (*_V2_MODALS, "about", "hw", "drawer"):
        h, _ = _render_ppm(compiled_fb_bin, tmp_path / f"m_{target}.ppm", ["--size", "1024x768", "--demo-modal", target])
        assert h != base_hash
        modal_hashes[target] = h
    assert len({modal_hashes["hal"], modal_hashes["refine"], modal_hashes["geos64"], modal_hashes["safe"], modal_hashes["council"]}) == 5

    for mixed in ("HAL", "Geos64", "SAFE", "Observatory"):
        h_mix, _ = _render_ppm(compiled_fb_bin, tmp_path / f"m_{mixed}.ppm", ["--size", "1024x768", "--demo-modal", mixed])
        assert h_mix == modal_hashes[mixed.lower()]

    custom_state = {
        "os_version": "2.0",
        "hal_tier": "T5",
        "hal_silicon_class": "64-Bit Cluster / DAQ",
        "hal_stem_cap": "teamwork",
        "refine_state": "CANDIDATE",
        "geos64_ok": True,
        "unification_units": 40,
        "tier2_apps_count": 6,
        "observatory_families": 38,
        "clara_contract": "zoe-clara-dual-peer/v1",
        "voice_phonemes": 44,
        "hw_lead_sister": "Mono",
        "advisory_only": True,
        "auto_flash_allowed": False,
        "l5_agi_qualified": False,
        "zoe_clone_claimed": False,
        "cure_claim": False,
    }
    st_path = tmp_path / "custom_boot_state.json"
    st_path.write_text(json.dumps(custom_state), encoding="utf-8")
    h_custom, _ = _render_ppm(
        compiled_fb_bin,
        tmp_path / "m_hal_custom.ppm",
        ["--size", "1024x768", "--demo-modal", "hal"],
        state_path=st_path,
    )
    assert h_custom != modal_hashes["hal"]


def test_boot_sync_populates_v2_keys_and_constitutional_flags(tmp_path: Path) -> None:
    proc_root, sys_root, dev_root = _write_synth_hw(tmp_path / "hw")
    state_dir = tmp_path / "zoe_state"
    boot_json = tmp_path / "run" / "zoe-boot-state.json"
    uma_dir = tmp_path / "uma"
    report = zoe_os_runtime.run_boot_sync(
        state_dir,
        boot_json,
        proc_root=proc_root,
        sys_root=sys_root,
        dev_root=dev_root,
        uma_dir=uma_dir,
    )
    assert report["os_version"] == "2.0"
    assert report["hal_tier"] in {"T0", "T1", "T2", "T3", "T4", "T5"}
    assert report["refine_state"] == "VERIFIED"
    assert report["geos64_ok"] is True
    assert report["unification_units"] == 40
    assert report["tier2_apps_count"] == 6
    assert report["observatory_families"] == 38
    assert report["clara_contract"] == "zoe-clara-dual-peer/v1"
    assert report["voice_phonemes"] == 44
    assert report["advisory_only"] is True
    assert report["auto_flash_allowed"] is False
    assert report["l5_agi_qualified"] is False
    assert report["zoe_clone_claimed"] is False
    assert report["cure_claim"] is False

    on_disk = json.loads(boot_json.read_text(encoding="utf-8"))
    assert on_disk["os_version"] == "2.0"
    assert on_disk["unification_units"] == 40


def test_runtime_shell_v2_and_existing_commands(capsys: pytest.CaptureFixture[str], tmp_path: Path) -> None:
    report = {"boot_count": 1, "os_version": "2.0", "hw_profile": "LAPTOP_BARE_METAL"}
    v2_expectations = (
        ("tier2", "6 units"),
        ("safe", "911"),
        ("safe EU", "112"),
        ("council", "9-Sister Hexagonal Council"),
        ("clara", "zoe-clara-dual-peer/v1"),
        ("voice", "phonemes=44"),
        ("observatory", "families=38"),
        ("self-check", "40/40 PASS"),
        ("run SAFE.APP", '"unit_id": "SAFE.APP"'),
    )
    for cmd, expected in v2_expectations:
        assert zoe_os_runtime._dispatch_shell_cmd(cmd, tmp_path, report) is True
        out = capsys.readouterr().out
        assert expected in out, (cmd, out)

    for existing_cmd in ("status", "hw", "hal", "sisters", "suite6", "ablation", "crypto", "geos", "refine", "spotlight theorem13", "drawer", "artline"):
        assert zoe_os_runtime._dispatch_shell_cmd(existing_cmd, tmp_path, report) is True
        capsys.readouterr()
    assert zoe_os_runtime._dispatch_shell_cmd("quit", tmp_path, report) is False


def test_export_acc_sealed_no_git_vs_airlock_requires_git(tmp_path: Path) -> None:
    sealed = tmp_path / "sealed_initramfs"
    sealed.mkdir()
    shutil.copy2(REPO_ROOT / ".github-tos-audit.json", sealed / ".github-tos-audit.json")
    shutil.copytree(REPO_ROOT / "components" / "github-tos-audit", sealed / "components" / "github-tos-audit")

    with pytest.raises(ValueError, match=r"\.git"):
        os_unification.run_export_airlock(sealed)

    res = os_runtime_bus._run_export_acc(sealed, {})
    assert res["ok"] is True
    assert res["mode"] == "initramfs_sealed_no_git"
    assert res["allowlist_entries"] > 0


def test_initramfs_prefix_fallback_for_os_unification_and_refine(tmp_path: Path) -> None:
    root = tmp_path / "usr_lib_zoe"
    (root / "config").mkdir(parents=True)
    shutil.copy2(REPO_ROOT / "config" / "zoe-os-unification.json", root / "config" / "zoe-os-unification.json")
    manifest = json.loads((root / "config" / "zoe-os-unification.json").read_text(encoding="utf-8"))

    for item in manifest["components"]:
        src_rel = str(item["source_path"])
        mapped = src_rel[len("guiai-lab/"):] if src_rel.startswith("guiai-lab/") else src_rel
        dst = root / mapped
        if mapped.endswith(".py"):
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_text("# stub\n", encoding="utf-8")
        else:
            dst.mkdir(parents=True, exist_ok=True)
    for f_item in manifest["folded_components"]:
        (root / f_item["source_path"]).mkdir(parents=True, exist_ok=True)

    gem_dst = root / "guiai" / "gem"
    gem_src = REPO_ROOT / "guiai-lab" / "guiai" / "gem"
    (gem_dst / "zoe_gem_os").mkdir(parents=True, exist_ok=True)
    for rel_py in (
        "gemos_view.py",
        "zoe_gem_os/os_unification.py",
        "zoe_gem_os/geos64.py",
        "zoe_gem_os/hal.py",
        "zoe_gem_os/refine.py",
    ):
        shutil.copy2(gem_src / rel_py, gem_dst / rel_py)

    assert not (root / "guiai-lab").exists()
    comps = os_unification.list_unified_components(root)
    assert len(comps) == 55 and all(c["source_present"] for c in comps)
    uni = os_unification.verify_unified_os(root, include_airlock=False)
    assert uni["ok"] is True
    ref = refine.run_refinement_audit(root)
    assert ref["ok"] is True and ref["promotion_state"] == "VERIFIED"


def test_builder_closure_budget_qemu_ram_and_static_verification(tmp_path: Path) -> None:
    assert len(builder._ZOE_PY_CLOSURE) >= 75
    for orig in _ORIGINAL_12_CLOSURE:
        assert orig in builder._ZOE_PY_CLOSURE
    assert "palette.py" not in builder._ZOE_PY_CLOSURE
    assert not any("palette.py" in m for m in builder._ZOE_PY_CLOSURE)
    assert builder._ROOTFS_MAX_BYTES == 300 * 1024 * 1024

    cmd = builder._build_verify_qemu_cmd(
        tmp_path / "a.iso",
        tmp_path / "s.img",
        tmp_path / "ovmf.fd",
        45111,
        None,
        None,
    )
    mem_val = cmd[cmd.index("-m") + 1]
    assert int(re.sub(r"[^0-9]", "", mem_val)) >= 1280

    res = builder.verify_zoe_gem_os_static(REPO_ROOT, tmp_path / "static_verify")
    assert res["ok"] is True
    assert res["auto_flash_allowed"] is False
    closure = res["closure"]
    assert closure["ok"] is True
    assert closure["sisters_count"] == 9
    assert closure["sisters_isolated_import"] is True
    assert closure["self_check_units"] == 40
    assert closure["observatory_families"] == 38
    assert closure["voice_phonemes"] == 44
    assert closure["clara_contract"] == "zoe-clara-dual-peer/v1"


def test_self_elegance_and_zero_em_dash_hygiene() -> None:
    me = Path(__file__).resolve()
    rep = refine.audit_python_file(me, max_vg=25)
    assert rep["ok"] is True and rep["em_dash_count"] == 0
    el = code_elegance_analyzer.analyze_python_source(me.read_text(encoding="utf-8"), label=me.name)
    assert el["grade"] in {"A", "B"}
    assert el["mi_score"] >= 40.0
