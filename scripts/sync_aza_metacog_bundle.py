#!/usr/bin/env python3
"""Nuclide Research - Multi-Arch AZA Metacognition Bundler & Drift Guard (G-01, G-14).

Single-source synchronization, multi-arch C99 (`x86_64` + `aarch64`) compilation,
SHA-256 manifest sealing, and cross-language golden-vector drift verification
across `Zoe-Autonomy`, `aza-terminal/aza_core`, C99 `libzoe_edge.<arch>.so`,
Rust `libzoe_edge_core.so`, and optional `/home/cowboy/Downloads/kloster_calculus.py`.

Constitutional Invariants:
    measurement != evidence != belief update != action
    operational_metacognition_verified=True
    advisory_only=True | clinical_action_authorized=False | cure_claim=False
    wet_lab_validation_required=True | sentience_claimed=False
    zoe_clone_claimed=False | l5_agi_qualified=False
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
SRC_PKG = REPO_ROOT / "components" / "Zoe-Autonomy" / "src" / "zoe_autonomy"
EDGE_C_DIR = REPO_ROOT / "edge_core" / "c"
TINY_ZOE_FALLBACK = REPO_ROOT / "mobile" / "card" / "host" / "zoe_cell.py"

CORE_MODULES = (
    "kloster_calculus.py",
    "multihorizon.py",
    "tiktok_cognitive_funnel.py",
    "fok_jol_harness.py",
    "multimodal_live.py",
    "multimodal_safety.py",
)

SHIM_MODULES = (
    "__init__.py",
    "edge_ffi.py",
    "lightweight_infer.py",
    "logprob_adapter.py",
    "model_router.py",
    "kevlar_tool_gate.py",
)

NATIVE_FILES = (
    "zoe_edge_core.c",
    "zoe_edge_core.h",
)

CONSTITUTIONAL_INVARIANTS = {
    "operational_metacognition_verified": True,
    "advisory_only": True,
    "clinical_action_authorized": False,
    "cure_claim": False,
    "wet_lab_validation_required": True,
    "sentience_claimed": False,
    "zoe_clone_claimed": False,
    "l5_agi_qualified": False,
}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def default_aza_root() -> Path:
    droid = Path("/home/droid/aza-terminal")
    if (droid / "aza_core").is_dir():
        return droid
    return Path("/home/cowboy/zoe-aza/aza-terminal")


def elf_machine(path: Path) -> str:
    """Pure-stdlib ELF64 e_machine inspector (zero external `file`/`readelf` dependency)."""
    if not path.is_file():
        return "missing"
    data = path.read_bytes()[:24]
    if len(data) < 20 or data[:4] != b"\x7fELF":
        return "not_elf"
    e_machine = int.from_bytes(data[18:20], "little")
    return {
        62: "x86_64",
        183: "aarch64",
        40: "arm",
        243: "riscv64",
    }.get(e_machine, f"elf_machine_{e_machine}")


def _compile_c99_so(compiler: str, src_c: Path, dst_so: Path) -> tuple[bool, str]:
    exe = shutil.which(compiler)
    if not exe:
        return False, f"compiler not found: {compiler}"
    cmd = [
        exe,
        "-O3",
        "-std=c99",
        "-Wall",
        "-Wextra",
        "-Werror",
        "-fPIC",
        "-shared",
        str(src_c),
        "-lm",
        "-o",
        str(dst_so),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        return False, f"{compiler} failed ({proc.returncode}): {proc.stderr.strip()}"
    return True, f"built {dst_so.name} ({elf_machine(dst_so)})"


def sync_bundle(aza_root: Path, *, build_native: bool = True) -> dict[str, Any]:
    dst_core = aza_root / "aza_core"
    dst_shims = dst_core / "shims"
    dst_weights = dst_core / "weights"
    dst_native = dst_core / "native_src"
    for d in (dst_core, dst_shims, dst_weights, dst_native):
        d.mkdir(parents=True, exist_ok=True)

    manifest_entries: list[tuple[str, str]] = []

    def record(rel: str) -> None:
        manifest_entries.append((sha256_file(dst_core / rel), rel))

    for mod in CORE_MODULES:
        src = SRC_PKG / mod
        if not src.is_file():
            raise FileNotFoundError(f"missing core module: {src}")
        shutil.copy2(src, dst_core / mod)
        record(mod)

    for shim in SHIM_MODULES:
        src = SRC_PKG / "shims" / shim
        if not src.is_file():
            raise FileNotFoundError(f"missing shim module: {src}")
        shutil.copy2(src, dst_shims / shim)
        record(f"shims/{shim}")

    tiny_src = SRC_PKG / "shims" / "tiny_zoe_cell.py"
    if tiny_src.is_file():
        shutil.copy2(tiny_src, dst_shims / "tiny_zoe_cell.py")
        record("shims/tiny_zoe_cell.py")
    elif TINY_ZOE_FALLBACK.is_file():
        shutil.copy2(TINY_ZOE_FALLBACK, dst_shims / "tiny_zoe_cell.py")
        record("shims/tiny_zoe_cell.py")

    weight_src = SRC_PKG / "shims" / "metacog_calibration.v1.json"
    if not weight_src.is_file():
        raise FileNotFoundError(f"missing calibration weights: {weight_src}")
    shutil.copy2(weight_src, dst_weights / "metacog_calibration.v1.json")
    record("weights/metacog_calibration.v1.json")

    for nf in NATIVE_FILES:
        src = EDGE_C_DIR / nf
        if not src.is_file():
            raise FileNotFoundError(f"missing native file: {src}")
        shutil.copy2(src, dst_native / nf)
        record(f"native_src/{nf}")

    host_arch = platform.machine().lower()
    if host_arch == "arm64":
        host_arch = "aarch64"
    elif host_arch == "amd64":
        host_arch = "x86_64"

    native_notes: list[str] = []
    arches_built: list[str] = []
    cache_dir = Path.home() / ".cache" / "zoe_edge"
    cache_dir.mkdir(parents=True, exist_ok=True)

    if build_native:
        c_src = dst_native / "zoe_edge_core.c"
        # Host arch build (x86_64 or aarch64)
        host_so = dst_core / f"libzoe_edge.{host_arch}.so"
        ok_host, msg_host = _compile_c99_so("gcc", c_src, host_so)
        native_notes.append(msg_host)
        if ok_host:
            arches_built.append(host_arch)
            shutil.copy2(host_so, dst_core / "libzoe_edge.so")
            shutil.copy2(host_so, cache_dir / f"libzoe_edge.{host_arch}.so")
            shutil.copy2(host_so, cache_dir / "libzoe_edge.so")
            record(f"libzoe_edge.{host_arch}.so")
            record("libzoe_edge.so")

        # Cross-arch build for Pixel 7 AVF (aarch64) when on x86_64
        if host_arch != "aarch64":
            arm_so = dst_core / "libzoe_edge.aarch64.so"
            ok_arm, msg_arm = _compile_c99_so("aarch64-linux-gnu-gcc", c_src, arm_so)
            native_notes.append(msg_arm)
            if ok_arm:
                arches_built.append("aarch64")
                shutil.copy2(arm_so, cache_dir / "libzoe_edge.aarch64.so")
                record("libzoe_edge.aarch64.so")

        if arches_built:
            (dst_core / "libzoe_edge.arch").write_text(
                ",".join(arches_built) + "\n", encoding="utf-8"
            )
            record("libzoe_edge.arch")

    manifest_entries.sort(key=lambda item: item[1])
    manifest_path = dst_core / "metacog_bundle_manifest.sha256"
    manifest_path.write_text(
        "".join(f"{digest}  {rel}\n" for digest, rel in manifest_entries),
        encoding="utf-8",
    )

    return {
        "ok": True,
        "aza_core": str(dst_core),
        "manifest": str(manifest_path),
        "entries": len(manifest_entries),
        "arches_built": arches_built,
        "native_notes": native_notes,
        "constitutional": dict(CONSTITUTIONAL_INVARIANTS),
    }


def _load_module_from_path(name: str, path: Path) -> Any:
    spec = importlib.util.spec_from_file_location(name, str(path))
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load module spec from {path}")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def verify_bundle(
    aza_root: Path,
    *,
    downloads_path: Path | None = None,
    rust_lib_path: Path | None = None,
) -> dict[str, Any]:
    dst_core = aza_root / "aza_core"
    issues: list[str] = []
    checks: dict[str, Any] = {}

    # 1. File-for-file byte parity between Zoe-Autonomy and aza_core
    parity_files: list[tuple[Path, Path]] = []
    for mod in CORE_MODULES:
        parity_files.append((SRC_PKG / mod, dst_core / mod))
    for shim in SHIM_MODULES:
        parity_files.append((SRC_PKG / "shims" / shim, dst_core / "shims" / shim))
    if (SRC_PKG / "shims" / "tiny_zoe_cell.py").is_file():
        parity_files.append(
            (SRC_PKG / "shims" / "tiny_zoe_cell.py", dst_core / "shims" / "tiny_zoe_cell.py")
        )
    parity_files.append(
        (
            SRC_PKG / "shims" / "metacog_calibration.v1.json",
            dst_core / "weights" / "metacog_calibration.v1.json",
        )
    )
    for nf in NATIVE_FILES:
        parity_files.append((EDGE_C_DIR / nf, dst_core / "native_src" / nf))

    file_mismatches: list[str] = []
    for src, dst in parity_files:
        if not src.is_file() or not dst.is_file():
            file_mismatches.append(f"missing: {src} vs {dst}")
        elif sha256_file(src) != sha256_file(dst):
            file_mismatches.append(f"sha256 mismatch: {src.name} != {dst}")
    checks["file_parity_count"] = len(parity_files)
    checks["file_mismatches"] = file_mismatches
    if file_mismatches:
        issues.extend(file_mismatches)

    # 2. Verify metacog_bundle_manifest.sha256
    manifest_path = dst_core / "metacog_bundle_manifest.sha256"
    manifest_ok = 0
    manifest_bad: list[str] = []
    if not manifest_path.is_file():
        issues.append(f"missing manifest: {manifest_path}")
    else:
        for raw_line in manifest_path.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line:
                continue
            parts = line.split(None, 1)
            if len(parts) != 2:
                manifest_bad.append(f"malformed manifest line: {line}")
                continue
            expected, rel = parts
            target = dst_core / rel
            if not target.is_file():
                manifest_bad.append(f"manifest missing target: {rel}")
            elif sha256_file(target) != expected:
                manifest_bad.append(f"manifest digest mismatch: {rel}")
            else:
                manifest_ok += 1
    checks["manifest_ok"] = manifest_ok
    checks["manifest_bad"] = manifest_bad
    issues.extend(manifest_bad)

    # 3. Verify ELF architectures of bundled shared libraries
    elf_report: dict[str, str] = {}
    for so_name in ("libzoe_edge.x86_64.so", "libzoe_edge.aarch64.so", "libzoe_edge.so"):
        so_path = dst_core / so_name
        if so_path.is_file():
            elf_report[so_name] = elf_machine(so_path)
    checks["elf_libraries"] = elf_report
    if "libzoe_edge.x86_64.so" in elf_report and elf_report["libzoe_edge.x86_64.so"] != "x86_64":
        issues.append(f"libzoe_edge.x86_64.so has wrong ELF arch: {elf_report['libzoe_edge.x86_64.so']}")
    if "libzoe_edge.aarch64.so" in elf_report and elf_report["libzoe_edge.aarch64.so"] != "aarch64":
        issues.append(f"libzoe_edge.aarch64.so has wrong ELF arch: {elf_report['libzoe_edge.aarch64.so']}")

    # 4. Golden cross-language mathematical parity (Python stdlib <-> C99 <-> Rust)
    src_parent = str(REPO_ROOT / "components" / "Zoe-Autonomy" / "src")
    if src_parent not in sys.path:
        sys.path.insert(0, src_parent)
    from zoe_autonomy import kloster_calculus as kc  # type: ignore
    from zoe_autonomy.shims.edge_ffi import EdgeFFIBridge  # type: ignore

    q_std = [2.5, 2.2, 1.4, 0.5, -1.0, -3.5]
    q_peak = [100.0, 0.0, 0.0]
    p_vec = [0.42, 0.25, 0.14, 0.09, 0.06, 0.04]

    py_std = kc.solve_bandpass_kkt(q_std, alpha=1.5, lam=0.8, tau_max=0.35)
    py_peak = kc.solve_bandpass_kkt(q_peak, alpha=2.0, lam=1.0, tau_max=1.0)
    py_gam_eq = kc.gam1_safety_score(
        q_knee=0.9, q_ankle=0.9, q_hip=0.9, q_arm=0.9,
        success=1.0, duration_s=4.0, t_ref_s=5.0, comfort_fatigue_pain=0.8,
        mtc_m=0.03, torque_nm=60.0, torque_limit_nm=60.0,
    )
    py_gam_neg = kc.gam1_safety_score(
        q_knee=0.9, q_ankle=0.9, q_hip=0.9, q_arm=0.9,
        success=1.0, duration_s=4.0, t_ref_s=5.0, comfort_fatigue_pain=0.8,
        mtc_m=0.03, torque_nm=-80.0, torque_limit_nm=60.0,
    )

    if py_peak["kkt_residual"] > 1e-12:
        issues.append(f"Python tau_max=1.0 KKT residual too large: {py_peak['kkt_residual']}")
    if abs(py_gam_eq["g_safety"] - 0.80) > 1e-15 or abs(py_gam_neg["g_safety"] - 0.80) > 1e-15:
        issues.append("Python GAM-1 torque boundary mismatch (60.0 / -80.0)")

    # C99 parity
    host_arch = platform.machine().lower()
    c_lib = dst_core / f"libzoe_edge.{host_arch}.so"
    if not c_lib.is_file():
        c_lib = dst_core / "libzoe_edge.so"
    c_bridge = EdgeFFIBridge(lib_path=c_lib if c_lib.is_file() else None)
    c_std = c_bridge.solve_bandpass_kkt(q_std, alpha=1.5, lam=0.8, tau_max=0.35)
    c_peak = c_bridge.solve_bandpass_kkt(q_peak, alpha=2.0, lam=1.0, tau_max=1.0)
    c_gam_neg = c_bridge.gam1_safety_score(
        q_knee=0.9, q_ankle=0.9, q_hip=0.9, q_arm=0.9,
        success=1.0, duration_s=4.0, t_ref_s=5.0, comfort_fatigue_pain=0.8,
        mtc_m=0.03, torque_nm=-80.0, torque_limit_nm=60.0,
    )
    c_kkt_err = max(abs(a - b) for a, b in zip(py_std["p_star"], c_std["p_star"]))
    c_knot_err = max(
        abs(kc.kloster_functional_knot(p_vec, lid, family="edge") - c_bridge.kloster_knot(p_vec, lid))
        for lid in range(5)
    )
    checks["c99_ffi_mode"] = c_bridge.ffi_mode
    checks["c99_kkt_max_err"] = c_kkt_err
    checks["c99_knot_max_err"] = c_knot_err
    if c_kkt_err > 1e-12 or c_knot_err > 1e-12 or c_peak["kkt_residual"] > 1e-12:
        issues.append(f"C99 parity drift: kkt={c_kkt_err}, knot={c_knot_err}, peak_res={c_peak['kkt_residual']}")
    if abs(c_gam_neg["g_safety"] - 0.80) > 1e-15:
        issues.append(f"C99 GAM-1 reverse torque mismatch: {c_gam_neg['g_safety']}")

    # Optional Rust cdylib parity
    rust_candidates = []
    if rust_lib_path is not None:
        rust_candidates.append(rust_lib_path)
    rust_candidates.extend(
        [
            Path("/tmp/zoe_rust_ws/release/libzoe_edge_core.so"),
            REPO_ROOT / "edge_core" / "rust" / "target" / "release" / "libzoe_edge_core.so",
        ]
    )
    rust_so = next((p for p in rust_candidates if p.is_file()), None)
    if rust_so is not None:
        r_bridge = EdgeFFIBridge(lib_path=rust_so)
        r_std = r_bridge.solve_bandpass_kkt(q_std, alpha=1.5, lam=0.8, tau_max=0.35)
        r_peak = r_bridge.solve_bandpass_kkt(q_peak, alpha=2.0, lam=1.0, tau_max=1.0)
        r_gam_neg = r_bridge.gam1_safety_score(
            q_knee=0.9, q_ankle=0.9, q_hip=0.9, q_arm=0.9,
            success=1.0, duration_s=4.0, t_ref_s=5.0, comfort_fatigue_pain=0.8,
            mtc_m=0.03, torque_nm=-80.0, torque_limit_nm=60.0,
        )
        r_kkt_err = max(abs(a - b) for a, b in zip(py_std["p_star"], r_std["p_star"]))
        checks["rust_ffi_mode"] = r_bridge.ffi_mode
        checks["rust_kkt_max_err"] = r_kkt_err
        if r_bridge.ffi_mode != "rust_ctypes" or r_kkt_err > 1e-12 or r_peak["kkt_residual"] > 1e-12:
            issues.append(f"Rust parity drift: mode={r_bridge.ffi_mode}, err={r_kkt_err}")
        if abs(r_gam_neg["g_safety"] - 0.80) > 1e-15:
            issues.append(f"Rust GAM-1 reverse torque mismatch: {r_gam_neg['g_safety']}")

    # Optional Downloads/kloster_calculus.py golden vector audit
    dl_path = downloads_path or Path("/home/cowboy/Downloads/kloster_calculus.py")
    if dl_path.is_file():
        try:
            dl_mod = _load_module_from_path("_zoe_downloads_kloster_audit", dl_path)
            dl_p, _dl_mu, _dl_res = dl_mod.solve_bandpass_kkt(q_std, alpha=1.5, lam=0.8, tau_max=0.35)
            dl_err = max(abs(float(a) - float(b)) for a, b in zip(py_std["p_star"], dl_p))
            checks["downloads_kkt_max_err"] = dl_err
            if dl_err > 1e-12:
                issues.append(f"Downloads kloster_calculus KKT drift: {dl_err}")
            # Verify documented momentum delta helper matches Downloads (A_t, A_tm1) sign
            if kc.accessible_momentum_delta(9, 12) != dl_mod.accessible_momentum(9, 12):
                issues.append("accessible_momentum_delta sign drift vs Downloads")
        except Exception as exc:
            checks["downloads_audit_skipped"] = str(exc)

    return {
        "ok": len(issues) == 0,
        "aza_core": str(dst_core),
        "checks": checks,
        "issues": issues,
        "constitutional": dict(CONSTITUTIONAL_INVARIANTS),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Multi-arch AZA metacognition bundler and three-way kloster_calculus drift guard (G-01, G-14)."
    )
    parser.add_argument("--aza-root", type=Path, default=default_aza_root())
    parser.add_argument("--sync", action="store_true", help="Sync files, build x86_64+aarch64 libs, and seal manifest")
    parser.add_argument("--verify", action="store_true", help="Verify byte parity, manifest, ELF arches, and golden vectors")
    parser.add_argument("--no-native", action="store_true", help="Skip native C99 compilation during --sync")
    parser.add_argument("--downloads-path", type=Path, default=None)
    parser.add_argument("--rust-lib", type=Path, default=None)
    parser.add_argument("--json", action="store_true", dest="as_json")
    args = parser.parse_args(argv)

    if not args.sync and not args.verify:
        args.verify = True

    result: dict[str, Any] = {}
    if args.sync:
        result["sync"] = sync_bundle(args.aza_root, build_native=not args.no_native)
    if args.verify:
        result["verify"] = verify_bundle(
            args.aza_root,
            downloads_path=args.downloads_path,
            rust_lib_path=args.rust_lib,
        )

    ok = all(section.get("ok", False) for section in result.values())
    result["ok"] = ok

    if args.as_json:
        print(json.dumps(result, indent=2, sort_keys=True))
    else:
        status = "PASS" if ok else "FAIL"
        print(f"[sync_aza_metacog_bundle] {status} | aza_root={args.aza_root}")
        if "sync" in result:
            s = result["sync"]
            print(f"  sync: {s['entries']} entries | arches={s['arches_built']}")
        if "verify" in result:
            v = result["verify"]
            c = v["checks"]
            print(
                f"  verify: parity={c.get('file_parity_count')} manifest_ok={c.get('manifest_ok')} "
                f"c99={c.get('c99_ffi_mode')} elf={c.get('elf_libraries')}"
            )
            for issue in v["issues"]:
                print(f"  ISSUE: {issue}", file=sys.stderr)

    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
