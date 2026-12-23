#!/usr/bin/env python3
"""Build portable Zoe Desktop release packages for Linux, Windows, and Apple macOS.

Packages the Unified All-in-One Zoe Program (Talk-first 9 Sisters + Clara + local
stack supervisor + public Dorothy 3D Brain Observatory assets; zero private books,
zero local user paths) into reproducible archives with SHA-256 checksums:
  - zoe-desktop-v1.0.0-linux.tar.gz
  - zoe-desktop-v1.0.0-windows-x64.zip
  - zoe-desktop-v1.0.0-macos.zip
"""

from __future__ import annotations

import hashlib
import os
import shutil
import stat
import tarfile
import tempfile
import zipfile
from pathlib import Path

VERSION = "v1.1.0"


def repo_root() -> Path:
    return Path(__file__).resolve().parent.parent


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(131072), b""):
            h.update(chunk)
    return h.hexdigest()


def copy_public_observatory(root: Path, dest_obs: Path) -> None:
    """Copy the verified public mobile/desktop Dorothy 3D Brain Observatory bundle."""
    src_obs = root / "mobile" / "android" / "app" / "src" / "main" / "assets" / "dorothy_brain_observatory"
    if not (src_obs / "index.html").is_file():
        raise FileNotFoundError(f"Missing public observatory bundle at {src_obs}")
    shutil.copytree(src_obs, dest_obs)
    # Use the latest desktop/web zoe_neuro_qa.js (includes ?tab=/?q= and <- Home navigation)
    shutil.copy2(
        root / "dorothy-brain-observatory" / "assets" / "zoe_neuro_qa.js",
        dest_obs / "assets" / "zoe_neuro_qa.js",
    )


def add_dir_to_zip(zf: zipfile.ZipFile, src_dir: Path, prefix: str) -> None:
    for item in sorted(src_dir.rglob("*")):
        rel = item.relative_to(src_dir).as_posix()
        arc = f"{prefix}/{rel}"
        if item.is_dir():
            continue
        zi = zipfile.ZipInfo(arc)
        zi.compress_type = zipfile.ZIP_DEFLATED
        mode = item.stat().st_mode
        zi.external_attr = (mode & 0xFFFF) << 16
        with item.open("rb") as fh:
            zf.writestr(zi, fh.read())


def _copy_shared_desktop_modules(root: Path, dest_dir: Path, *, include_linux_libs: bool = False) -> None:
    """Copy unified desktop runtime modules, SHA-256 calibration table, and optional Linux FFI libs."""
    for mod in (
        "zoe_desktop.py",
        "zoe_stack_supervisor.py",
        "zoe_equation_core.py",
        "zoe_model_router.py",
        "zoe_unified_brain.py",
        "zoe_gap_bridges.py",
        "zoe_ecosystem_bridges.py",
        "zoe_fuzzy_trace_v26.py",
        "zoe_whitebox_control_signal.py",
        "zoe_nuclide_bridge.py",
        "zoe_protective_proxy_bridge.py",
        "zoe_inverse_spine_v1.py",
        "zoe_nielson_analysis_v1.py",
        "zoe_zuse_complexity_v1.py",
        "zoe_hromkovic_cc_v1.py",
        "zoe_cosnard_dist_v1.py",
        "zoe_leighton_par_v1.py",
        "zoe_crc_prob_method_v1.py",
        "zoe_crc_membrane_otis_v1.py",
        "desktop_home.html",
    ):
        src_mod = root / "desktop" / mod
        if src_mod.is_file():
            shutil.copy2(src_mod, dest_dir / mod)

    nuclide_src = root / "assets" / "branding" / "nuclide"
    if nuclide_src.is_dir():
        shutil.copytree(nuclide_src, dest_dir / "branding" / "nuclide", dirs_exist_ok=True)

    cal_src = root / "components" / "Zoe-Autonomy" / "src" / "zoe_autonomy" / "shims" / "metacog_calibration.v1.json"
    if cal_src.is_file():
        shutil.copy2(cal_src, dest_dir / "metacog_calibration.v1.json")

    if include_linux_libs:
        for lib_name, cands in (
            (
                "libzoe_edge.so",
                (
                    root / "edge_core" / "c" / "libzoe_edge.so",
                    Path.home() / ".local" / "lib" / "libzoe_edge.so",
                ),
            ),
            (
                "libzoe_edge_core.so",
                (
                    root / "edge_core" / "rust" / "target" / "release" / "libzoe_edge_core.so",
                    Path.home() / ".local" / "lib" / "libzoe_edge_core.so",
                ),
            ),
        ):
            for cand in cands:
                if cand.is_file():
                    shutil.copy2(cand, dest_dir / lib_name)
                    break


def _copy_desktop_icon(root: Path, dest_icon: Path) -> None:
    """Copy the Nuclide squircle icon with fallback to zoe-gem.png."""
    nuclide_icon = root / "assets" / "branding" / "nuclide" / "tile-dark-caustic-mineral-squircle.png"
    src_icon = nuclide_icon if nuclide_icon.is_file() else (root / "assets" / "branding" / "zoe-gem.png")
    shutil.copy2(src_icon, dest_icon)


def build_linux_package(root: Path, staging: Path, out_dir: Path) -> Path:
    pkg = staging / "ZoeDesktop-Linux"
    pkg.mkdir(parents=True)
    copy_public_observatory(root, pkg / "dorothy_brain_observatory")
    _copy_shared_desktop_modules(root, pkg, include_linux_libs=True)
    shutil.copy2(root / "desktop" / "README.md", pkg / "README.md")
    _copy_desktop_icon(root, pkg / "icon.png")
    shutil.copy2(root / "desktop" / "linux" / "zoe-desktop", pkg / "zoe-desktop")
    shutil.copy2(root / "desktop" / "linux" / "install-desktop-shortcut.sh", pkg / "install-desktop-shortcut.sh")
    for script in (pkg / "zoe-desktop", pkg / "install-desktop-shortcut.sh", pkg / "zoe_desktop.py"):
        script.chmod(script.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)

    archive = out_dir / f"zoe-desktop-{VERSION}-linux.tar.gz"
    with tarfile.open(archive, "w:gz") as tf:
        tf.add(pkg, arcname="ZoeDesktop")
    return archive


def build_windows_package(root: Path, staging: Path, out_dir: Path) -> Path:
    pkg = staging / "ZoeDesktop-Windows"
    pkg.mkdir(parents=True)
    copy_public_observatory(root, pkg / "dorothy_brain_observatory")
    _copy_shared_desktop_modules(root, pkg, include_linux_libs=False)
    shutil.copy2(root / "desktop" / "README.md", pkg / "README.md")
    _copy_desktop_icon(root, pkg / "icon.png")
    shutil.copy2(root / "desktop" / "windows" / "Launch Zoe.bat", pkg / "Launch Zoe.bat")
    shutil.copy2(root / "desktop" / "windows" / "ZoeDesktop.ps1", pkg / "ZoeDesktop.ps1")

    win_trinity = root / "mobile" / "dist" / "windows" / "ZoeTrinity.exe"
    if win_trinity.is_file():
        shutil.copy2(win_trinity, pkg / "ZoeTrinity.exe")

    archive = out_dir / f"zoe-desktop-{VERSION}-windows-x64.zip"
    with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        add_dir_to_zip(zf, pkg, "ZoeDesktop")
    return archive


def build_macos_package(root: Path, staging: Path, out_dir: Path) -> Path:
    pkg = staging / "ZoeDesktop-macOS"
    app = pkg / "Zoe.app"
    macos_dir = app / "Contents" / "MacOS"
    res_desk = app / "Contents" / "Resources" / "desktop"
    res_obs = app / "Contents" / "Resources" / "dorothy_brain_observatory"
    macos_dir.mkdir(parents=True)
    res_desk.mkdir(parents=True)

    shutil.copy2(root / "desktop" / "macos" / "Info.plist", app / "Contents" / "Info.plist")
    launcher = macos_dir / "Zoe"
    shutil.copy2(root / "desktop" / "macos" / "launch_macos.sh", launcher)
    launcher.chmod(launcher.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)

    _copy_shared_desktop_modules(root, res_desk, include_linux_libs=False)
    _copy_desktop_icon(root, res_desk / "icon.png")
    shutil.copy2(root / "desktop" / "macos" / "ZoeMacApp.swift", pkg / "ZoeMacApp.swift")
    shutil.copy2(root / "desktop" / "README.md", pkg / "README.md")
    copy_public_observatory(root, res_obs)

    archive = out_dir / f"zoe-desktop-{VERSION}-macos.zip"
    with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        add_dir_to_zip(zf, pkg, "ZoeDesktop-macOS")
    return archive


def main() -> int:
    root = repo_root()
    out_dir = Path(os.environ.get("ZOE_DESKTOP_OUT", "/tmp/zoe-desktop-dist"))
    out_dir.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="zoe-desk-stage-") as tmp:
        staging = Path(tmp)
        artifacts = [
            build_linux_package(root, staging, out_dir),
            build_windows_package(root, staging, out_dir),
            build_macos_package(root, staging, out_dir),
        ]

    sums_path = out_dir / f"zoe-desktop-{VERSION}-SHA256SUMS.txt"
    lines = []
    for art in artifacts:
        digest = sha256_file(art)
        mb = art.stat().st_size / (1024 * 1024)
        lines.append(f"{digest}  {art.name}")
        print(f"Built {art.name} ({mb:.2f} MB) SHA-256={digest}")
    sums_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Wrote checksums: {sums_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
