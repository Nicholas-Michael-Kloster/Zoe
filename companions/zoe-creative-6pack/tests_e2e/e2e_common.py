"""Shared opaque-box E2E test registry, runner context, and binary/format validators."""

from __future__ import annotations

import ast
from collections import Counter
from dataclasses import dataclass, field
import hashlib
import importlib
import json
import math
import os
from pathlib import Path
import re
import shutil
import struct
import sys
import tempfile
import time
import traceback
from typing import Any, Callable, Iterable, Sequence
import zlib

VALID_TIERS = frozenset({1, 2, 3, 4})
VALID_FEATURES = frozenset(f"E{i}" for i in range(1, 17))
DEFAULT_TEST_MODULES = (
    "test_e2e_hygiene",
    "test_e2e_python_engines",
    "test_e2e_cad_stl",
    "test_e2e_browser",
)

EPISTEMIC_EXPECTED: dict[str, Any] = {
    "executed": False,
    "sentience_claimed": False,
    "cure_claim": False,
    "tokens_used": 0,
}

DREAM_EXPECTED: dict[str, Any] = {
    **EPISTEMIC_EXPECTED,
    "lane": "dream_proposal",
    "belief_updated": False,
}

CANONICAL_SISTER_COORDS: dict[str, tuple[int, int]] = {
    "zoe": (0, 0),
    "gemma": (0, -1),
    "tosi": (1, -1),
    "mono": (2, -1),
    "tetra": (1, 0),
    "eliza": (0, 1),
    "sage": (-1, 1),
    "flora": (-2, 1),
    "lumen": (-1, 0),
}

CANONICAL_SISTER_ORDER: tuple[str, ...] = (
    "zoe",
    "gemma",
    "tosi",
    "mono",
    "tetra",
    "eliza",
    "sage",
    "flora",
    "lumen",
)

HOME_LEAK_RE = re.compile(r"/" + r"home/[a-zA-Z0-9_.-]+")
SHA256_HEX_RE = re.compile(r"[0-9a-f]{64}")

_REGISTRY: dict[str, "TestCaseSpec"] = {}
_LOADED_TARGET_ROOT: Path | None = None
_LOADED_TARGET_MODS: set[str] = set()
_SELF_TESTS_E2E_DIR = Path(__file__).resolve().parent


def _is_self_test_module(name: str, mod_obj: Any) -> bool:
    if name == "tests_e2e" or name.startswith("tests_e2e."):
        return True
    mod_file = getattr(mod_obj, "__file__", None)
    if mod_file:
        try:
            if Path(mod_file).resolve().is_relative_to(_SELF_TESTS_E2E_DIR):
                return True
        except OSError:
            pass
    return False


def _module_belongs_to_root(mod_obj: Any, root: Path) -> bool:
    mod_file = getattr(mod_obj, "__file__", None)
    if mod_file:
        try:
            if Path(mod_file).resolve().is_relative_to(root):
                return True
        except OSError:
            pass
    mod_path = getattr(mod_obj, "__path__", None)
    if mod_path:
        for entry in mod_path:
            try:
                if Path(entry).resolve().is_relative_to(root):
                    return True
            except OSError:
                continue
    return False


@dataclass(frozen=True)
class TestCaseSpec:
    """Metadata and callable for a single registered E2E test case."""

    id: str
    tier: int
    feature: str
    name: str
    fn: Callable[["RunContext"], None]
    module: str = ""


@dataclass
class RunContext:
    """Isolated runtime context passed to every E2E test function."""

    target_dir: Path
    ref_cad_dir: Path
    node_bin: Path
    playwright_dir: Path
    chrome_bin: Path
    scratch_dir: Path
    _sub_counter: int = field(default=0, repr=False, compare=False)

    @classmethod
    def from_target(
        cls,
        target_dir: Path | str,
        scratch_dir: Path | str | None = None,
    ) -> "RunContext":
        """Build a RunContext resolving external toolchains via env vars and Path.home()."""
        home = Path.home()
        resolved_target = Path(target_dir).resolve()

        ref_env = os.environ.get("ZOE_REF_CAD_DIR")
        ref_cad_dir = (
            Path(ref_env)
            if ref_env
            else (home / "zoe-frontier-os" / "hardware" / "cad" / "stl")
        )

        default_node = home / ".nvm" / "versions" / "node" / "v24.16.0" / "bin" / "node"
        node_env = os.environ.get("NODE_BIN")
        if node_env:
            node_bin = Path(node_env)
        elif default_node.exists():
            node_bin = default_node
        else:
            which_node = shutil.which("node")
            node_bin = Path(which_node) if which_node else default_node

        pw_env = os.environ.get("PLAYWRIGHT_DIR")
        playwright_dir = (
            Path(pw_env)
            if pw_env
            else (home / ".agents" / "skills" / "playwright-skill" / "node_modules" / "playwright")
        )

        chrome_env = os.environ.get("CHROME_BIN")
        if chrome_env:
            chrome_bin = Path(chrome_env)
        else:
            which_chrome = shutil.which("google-chrome")
            chrome_bin = Path(which_chrome) if which_chrome else Path("/usr/bin/google-chrome")

        if scratch_dir is not None:
            resolved_scratch = Path(scratch_dir).resolve()
            resolved_scratch.mkdir(parents=True, exist_ok=True)
        else:
            resolved_scratch = Path(tempfile.mkdtemp(prefix="zoe_e2e_")).resolve()

        return cls(
            target_dir=resolved_target,
            ref_cad_dir=ref_cad_dir,
            node_bin=node_bin,
            playwright_dir=playwright_dir,
            chrome_bin=chrome_bin,
            scratch_dir=resolved_scratch,
        )

    def make_scratch_subdir(self, prefix: str = "case_") -> Path:
        """Create and return an isolated subdirectory inside scratch_dir."""
        self._sub_counter += 1
        safe = re.sub(r"[^a-zA-Z0-9_.-]+", "_", prefix).strip("_") or "case"
        sub = self.scratch_dir / f"{safe}_{self._sub_counter:04d}"
        sub.mkdir(parents=True, exist_ok=True)
        return sub

    def import_target_module(self, mod_name: str, isolate: bool = True) -> Any:
        """Import a Python module from target_dir with strict sys.modules isolation."""
        global _LOADED_TARGET_ROOT, _LOADED_TARGET_MODS

        target_resolved = self.target_dir.resolve()
        mod_file = target_resolved / f"{mod_name}.py"
        if not mod_file.is_file():
            raise AssertionError(f"Missing target Python deliverable: {mod_file}")

        if isolate:
            if _LOADED_TARGET_ROOT is not None and _LOADED_TARGET_ROOT != target_resolved:
                for old_name in list(_LOADED_TARGET_MODS):
                    existing = sys.modules.get(old_name)
                    if existing is None or not _is_self_test_module(old_name, existing):
                        sys.modules.pop(old_name, None)
                for name, existing in list(sys.modules.items()):
                    if existing is not None and not _is_self_test_module(name, existing):
                        if _module_belongs_to_root(existing, _LOADED_TARGET_ROOT):
                            sys.modules.pop(name, None)
                _LOADED_TARGET_MODS.clear()

            target_stems = {p.stem for p in target_resolved.glob("*.py")}
            target_pkgs = {
                p.name
                for p in target_resolved.iterdir()
                if p.is_dir() and p.name != "tests_e2e" and (p / "__init__.py").is_file()
            }
            roots_to_check = {mod_name} | target_stems | target_pkgs
            for name, existing in list(sys.modules.items()):
                if existing is None or _is_self_test_module(name, existing):
                    continue
                top = name.split(".", 1)[0]
                if top in roots_to_check and not _module_belongs_to_root(existing, target_resolved):
                    sys.modules.pop(name, None)

        before_mods = set(sys.modules.keys())
        old_sys_path = list(sys.path)
        target_str = str(target_resolved)
        sys.path[:] = [target_str] + [p for p in old_sys_path if p != target_str]
        try:
            if isolate:
                importlib.invalidate_caches()
            mod = importlib.import_module(mod_name)
            loaded_file = getattr(mod, "__file__", None)
            if loaded_file is None or not Path(loaded_file).resolve().is_relative_to(target_resolved):
                sys.modules.pop(mod_name, None)
                mod = importlib.import_module(mod_name)
                loaded_file = getattr(mod, "__file__", None)
            if loaded_file is None or not Path(loaded_file).resolve().is_relative_to(target_resolved):
                raise AssertionError(
                    f"Module {mod_name!r} resolved to {loaded_file!r}, outside target {target_resolved}"
                )
            _LOADED_TARGET_ROOT = target_resolved
            _LOADED_TARGET_MODS.add(mod_name)
            for new_name in set(sys.modules.keys()) - before_mods:
                new_mod = sys.modules.get(new_name)
                if new_mod is not None and not _is_self_test_module(new_name, new_mod):
                    if _module_belongs_to_root(new_mod, target_resolved):
                        _LOADED_TARGET_MODS.add(new_name)
            return mod
        finally:
            sys.path[:] = old_sys_path


def register_test(
    tier: int,
    feature: str,
    name: str | None = None,
) -> Callable[[Callable[[RunContext], None]], Callable[[RunContext], None]]:
    """Decorator registering an E2E test case into the global registry."""
    if tier not in VALID_TIERS:
        raise ValueError(f"Invalid tier {tier!r}; expected one of {sorted(VALID_TIERS)}")
    if feature not in VALID_FEATURES:
        raise ValueError(f"Invalid feature {feature!r}; expected E1..E16")

    def decorator(fn: Callable[[RunContext], None]) -> Callable[[RunContext], None]:
        test_id = f"T{tier}_{feature}_{fn.__name__}"
        existing = _REGISTRY.get(test_id)
        if existing is not None and existing.fn is not fn:
            raise ValueError(f"Duplicate test ID registered: {test_id}")
        _REGISTRY[test_id] = TestCaseSpec(
            id=test_id,
            tier=tier,
            feature=feature,
            name=name or fn.__name__,
            fn=fn,
            module=fn.__module__,
        )
        return fn

    return decorator


def discover_tests(modules: Sequence[str] | None = None) -> list[TestCaseSpec]:
    """Import available test_e2e_* modules and return sorted registered specs."""
    pkg_dir = Path(__file__).resolve().parent
    repo_root = str(pkg_dir.parent)
    if sys.path[:1] != [repo_root]:
        sys.path[:] = [repo_root] + [p for p in sys.path if p != repo_root]

    for mod in modules or DEFAULT_TEST_MODULES:
        short = mod.removeprefix("tests_e2e.")
        full = f"tests_e2e.{short}"
        if not (pkg_dir / f"{short}.py").is_file():
            continue
        importlib.import_module(full)

    return sorted(_REGISTRY.values(), key=lambda s: (s.tier, int(s.feature[1:]), s.id))


def run_selected_tests(
    ctx: RunContext,
    tiers: Iterable[int] | None = None,
    features: Iterable[str] | None = None,
    modules: Sequence[str] | None = None,
) -> dict[str, Any]:
    """Run discovered tests matching optional tier/feature filters and return structured summary."""
    tier_filter = set(tiers) if tiers is not None else None
    feature_filter = set(features) if features is not None else None

    specs = [
        spec
        for spec in discover_tests(modules=modules)
        if (tier_filter is None or spec.tier in tier_filter)
        and (feature_filter is None or spec.feature in feature_filter)
    ]

    t_start = time.perf_counter()
    results: list[dict[str, Any]] = []
    passed = 0
    failed = 0
    errors = 0
    by_tier: dict[str, dict[str, int]] = {}
    by_feature: dict[str, dict[str, int]] = {}

    for spec in specs:
        t0 = time.perf_counter()
        status = "PASS"
        message = ""
        tb_excerpt = ""
        try:
            spec.fn(ctx)
        except AssertionError as exc:
            status = "FAIL"
            message = str(exc) or "AssertionError"
            tb_excerpt = "".join(traceback.format_exception(type(exc), exc, exc.__traceback__)[-8:])
            failed += 1
        except Exception as exc:  # noqa: BLE001
            status = "ERROR"
            message = f"{type(exc).__name__}: {exc}"
            tb_excerpt = "".join(traceback.format_exception(type(exc), exc, exc.__traceback__)[-10:])
            errors += 1
        else:
            passed += 1

        dur = round(time.perf_counter() - t0, 6)
        results.append(
            {
                "id": spec.id,
                "tier": spec.tier,
                "feature": spec.feature,
                "name": spec.name,
                "module": spec.module,
                "status": status,
                "duration_s": dur,
                "message": message,
                "traceback": tb_excerpt,
            }
        )

        tk = str(spec.tier)
        t_bucket = by_tier.setdefault(tk, {"total": 0, "passed": 0, "failed": 0, "errors": 0})
        t_bucket["total"] += 1
        t_bucket[{"PASS": "passed", "FAIL": "failed", "ERROR": "errors"}[status]] += 1

        f_bucket = by_feature.setdefault(
            spec.feature, {"total": 0, "passed": 0, "failed": 0, "errors": 0}
        )
        f_bucket["total"] += 1
        f_bucket[{"PASS": "passed", "FAIL": "failed", "ERROR": "errors"}[status]] += 1

    total = len(results)
    return {
        "target_dir": str(ctx.target_dir),
        "tiers_requested": sorted(tier_filter) if tier_filter is not None else [1, 2, 3, 4],
        "features_requested": sorted(feature_filter) if feature_filter is not None else "ALL",
        "total": total,
        "passed": passed,
        "failed": failed,
        "errors": errors,
        "duration_s": round(time.perf_counter() - t_start, 6),
        "by_tier": by_tier,
        "by_feature": by_feature,
        "results": results,
        "ok": (failed == 0 and errors == 0 and total > 0),
    }


def parse_png_info(data: bytes | bytearray | memoryview) -> dict[str, Any]:
    """Validate PNG signature, CRC32 chunks, IHDR geometry, zlib IDAT stream, and IEND."""
    if not isinstance(data, (bytes, bytearray, memoryview)):
        raise ValueError("PNG input must be bytes-like")
    raw = bytes(data)
    if len(raw) < 8 or raw[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("Invalid PNG magic signature")

    pos = 8
    chunks: list[str] = []
    idat_parts: list[bytes] = []
    ihdr: tuple[int, int, int, int, int, int, int] | None = None
    saw_iend = False

    while pos < len(raw):
        if pos + 12 > len(raw):
            raise ValueError("Truncated PNG chunk header")
        length = struct.unpack_from(">I", raw, pos)[0]
        ctype_b = raw[pos + 4 : pos + 8]
        if pos + 12 + length > len(raw):
            raise ValueError("Truncated PNG chunk payload")
        payload = raw[pos + 8 : pos + 8 + length]
        crc_actual = struct.unpack_from(">I", raw, pos + 8 + length)[0]
        crc_expected = zlib.crc32(ctype_b + payload) & 0xFFFFFFFF
        if crc_actual != crc_expected:
            raise ValueError(
                f"PNG CRC mismatch in {ctype_b!r}: got {crc_actual:#010x}, expected {crc_expected:#010x}"
            )
        ctype = ctype_b.decode("latin1")
        chunks.append(ctype)
        pos += 12 + length

        if len(chunks) == 1:
            if ctype != "IHDR" or length != 13:
                raise ValueError("First PNG chunk must be 13-byte IHDR")
            ihdr = struct.unpack(">IIBBBBB", payload)
        elif ctype == "IHDR":
            raise ValueError("Duplicate IHDR chunk")

        if ctype == "IDAT":
            idat_parts.append(payload)
        elif ctype == "IEND":
            if length != 0:
                raise ValueError("IEND chunk must have zero length")
            saw_iend = True
            if pos != len(raw):
                raise ValueError("Trailing bytes after IEND chunk")
            break

    if ihdr is None or not saw_iend or not idat_parts:
        raise ValueError("Missing required PNG chunks (IHDR/IDAT/IEND)")

    width, height, bit_depth, color_type, compression, filter_method, interlace = ihdr
    if width <= 0 or height <= 0:
        raise ValueError(f"Invalid PNG dimensions: {width}x{height}")
    if compression != 0 or filter_method != 0 or interlace not in (0, 1):
        raise ValueError("Unsupported PNG compression/filter/interlace parameters")

    valid_depths = {
        0: {1, 2, 4, 8, 16},
        2: {8, 16},
        3: {1, 2, 4, 8},
        4: {8, 16},
        6: {8, 16},
    }
    if color_type not in valid_depths or bit_depth not in valid_depths[color_type]:
        raise ValueError(f"Invalid PNG color_type={color_type}, bit_depth={bit_depth}")

    idat_joined = b"".join(idat_parts)
    try:
        decompressed = zlib.decompress(idat_joined)
    except zlib.error as exc:
        raise ValueError(f"Corrupt PNG IDAT zlib stream: {exc}") from exc

    if interlace == 0 and color_type in (0, 2, 4, 6) and bit_depth in (8, 16):
        channels = {0: 1, 2: 3, 4: 2, 6: 4}[color_type]
        stride = 1 + width * channels * (bit_depth // 8)
        expected_len = stride * height
        if len(decompressed) != expected_len:
            raise ValueError(
                f"Decompressed PNG scanline bytes {len(decompressed)} != expected {expected_len}"
            )
        for row in range(height):
            ftype = decompressed[row * stride]
            if ftype not in (0, 1, 2, 3, 4):
                raise ValueError(f"Invalid PNG scanline filter byte {ftype} at row {row}")

    return {
        "width": width,
        "height": height,
        "bit_depth": bit_depth,
        "color_type": color_type,
        "interlace": interlace,
        "idat_bytes": len(idat_joined),
        "decompressed_bytes": len(decompressed),
        "chunks": chunks,
        "valid": True,
    }


def parse_wav_info(data: bytes | bytearray | memoryview) -> dict[str, Any]:
    """Validate RIFF/WAVE 16-bit PCM WAV structure and return audio metrics."""
    if not isinstance(data, (bytes, bytearray, memoryview)):
        raise ValueError("WAV input must be bytes-like")
    raw = bytes(data)
    if len(raw) < 44 or raw[:4] != b"RIFF" or raw[8:12] != b"WAVE":
        raise ValueError("Invalid RIFF/WAVE header")

    riff_size = struct.unpack_from("<I", raw, 4)[0]
    if riff_size < 36 or riff_size + 8 > len(raw):
        raise ValueError(f"Invalid RIFF chunk size {riff_size} for {len(raw)}-byte buffer")

    limit = riff_size + 8
    pos = 12
    fmt_payload: bytes | None = None
    data_payload: bytes | None = None

    while pos < limit:
        if pos + 8 > limit:
            raise ValueError("Truncated WAV subchunk header")
        cid = raw[pos : pos + 4]
        csize = struct.unpack_from("<I", raw, pos + 4)[0]
        if pos + 8 + csize > limit:
            raise ValueError(f"Truncated WAV subchunk {cid!r}")
        payload = raw[pos + 8 : pos + 8 + csize]
        if cid == b"fmt " and fmt_payload is None:
            fmt_payload = payload
        elif cid == b"data" and data_payload is None:
            data_payload = payload
        pos += 8 + csize + (csize & 1)

    if fmt_payload is None or len(fmt_payload) < 16:
        raise ValueError("Missing or short WAV 'fmt ' chunk")
    if data_payload is None or len(data_payload) == 0:
        raise ValueError("Missing or empty WAV 'data' chunk")

    audio_format, n_channels, sample_rate, byte_rate, block_align, bits_per_sample = (
        struct.unpack_from("<HHIIHH", fmt_payload, 0)
    )
    if audio_format != 1:
        raise ValueError(f"Expected PCM audio_format=1, got {audio_format}")
    if bits_per_sample != 16:
        raise ValueError(f"Expected 16-bit PCM, got {bits_per_sample}")
    if n_channels < 1 or sample_rate < 1:
        raise ValueError(f"Invalid WAV channels={n_channels} or sample_rate={sample_rate}")
    if block_align != n_channels * 2:
        raise ValueError(f"Invalid block_align={block_align} for n_channels={n_channels}")
    if byte_rate != sample_rate * block_align:
        raise ValueError(f"Invalid byte_rate={byte_rate} for sample_rate={sample_rate}")
    if len(data_payload) % block_align != 0:
        raise ValueError("WAV data size is not aligned to frame size")

    n_samples = len(data_payload) // 2
    samples = struct.unpack(f"<{n_samples}h", data_payload)
    peak_abs = max(abs(s) for s in samples)
    rms = math.sqrt(sum(s * s for s in samples) / n_samples)
    n_frames = len(data_payload) // block_align

    return {
        "audio_format": audio_format,
        "n_channels": n_channels,
        "sample_rate": sample_rate,
        "bits_per_sample": bits_per_sample,
        "n_frames": n_frames,
        "duration_s": n_frames / sample_rate,
        "data_bytes": len(data_payload),
        "peak_abs": peak_abs,
        "rms": rms,
        "valid": True,
    }


def _is_braille_line(text: str) -> bool:
    return bool(text) and all(0x2800 <= ord(ch) <= 0x28FF for ch in text)


def validate_braille_72col(
    text: str,
    min_lines: int = 1,
    allow_borders: bool = False,
) -> dict[str, Any]:
    """Validate 72-column 2x4 Unicode Braille (U+2800..U+28FF) grid output."""
    if not isinstance(text, str) or not text.strip():
        raise ValueError("Braille text must be a non-empty string")

    lines = text.rstrip("\r\n").splitlines()
    if not lines:
        raise ValueError("Braille text contains zero lines")

    braille_lines: list[str] = []
    if allow_borders:
        for line in lines:
            stripped = line.strip()
            is_framed = (
                stripped.startswith("\u2502")
                and stripped.endswith("\u2502")
                and len(stripped) >= 2
            )
            candidate = stripped[1:-1] if is_framed else stripped
            if any(0x2800 <= ord(ch) <= 0x28FF for ch in candidate):
                if not _is_braille_line(candidate):
                    raise ValueError(
                        "Non-Braille character found in Braille grid line"
                    )
                if len(candidate) != 72:
                    raise ValueError(f"Expected 72 Braille columns, got {len(candidate)}")
                braille_lines.append(candidate)
    else:
        for line in lines:
            if not _is_braille_line(line):
                raise ValueError("Non-Braille character or empty line found in strict Braille grid")
            if len(line) != 72:
                raise ValueError(f"Expected 72 Braille columns, got {len(line)}")
            braille_lines.append(line)

    if len(braille_lines) < min_lines:
        raise ValueError(
            f"Expected at least {min_lines} Braille lines, found {len(braille_lines)}"
        )

    non_blank_cells = sum(1 for row in braille_lines for ch in row if ord(ch) != 0x2800)
    return {
        "lines": len(lines),
        "braille_lines": len(braille_lines),
        "cols": 72,
        "non_blank_cells": non_blank_cells,
        "valid": True,
    }


def verify_binary_stl(path_or_bytes: Path | str | bytes | bytearray | memoryview) -> dict[str, Any]:
    """Parse a binary STL and compute float32-quantized watertightness & signed volume metrics."""
    if isinstance(path_or_bytes, (str, Path)):
        raw = Path(path_or_bytes).read_bytes()
    elif isinstance(path_or_bytes, (bytes, bytearray, memoryview)):
        raw = bytes(path_or_bytes)
    else:
        raise TypeError("Expected Path, str, or bytes-like object for binary STL")

    if len(raw) < 84:
        raise ValueError(f"Binary STL too short ({len(raw)} bytes < 84)")

    ntri = struct.unpack_from("<I", raw, 80)[0]
    expected_len = 84 + 50 * ntri
    if len(raw) != expected_len:
        raise ValueError(
            f"Binary STL length mismatch: got {len(raw)} bytes, expected {expected_len} for {ntri} tris"
        )

    edge_counts: Counter[tuple[tuple[int, int, int], tuple[int, int, int]]] = Counter()
    degenerate_tris = 0
    vol6 = 0.0
    if ntri == 0:
        bbox_min = [0.0, 0.0, 0.0]
        bbox_max = [0.0, 0.0, 0.0]
    else:
        bbox_min = [math.inf, math.inf, math.inf]
        bbox_max = [-math.inf, -math.inf, -math.inf]

    offset = 84
    for _ in range(ntri):
        vals = struct.unpack_from("<12fH", raw, offset)
        offset += 50
        if not all(math.isfinite(x) for x in vals[:12]):
            raise ValueError("Non-finite float encountered in binary STL")

        v0 = vals[3:6]
        v1 = vals[6:9]
        v2 = vals[9:12]
        for vx, vy, vz in (v0, v1, v2):
            if vx < bbox_min[0]:
                bbox_min[0] = vx
            if vy < bbox_min[1]:
                bbox_min[1] = vy
            if vz < bbox_min[2]:
                bbox_min[2] = vz
            if vx > bbox_max[0]:
                bbox_max[0] = vx
            if vy > bbox_max[1]:
                bbox_max[1] = vy
            if vz > bbox_max[2]:
                bbox_max[2] = vz

        q0 = (round(v0[0] * 1e4), round(v0[1] * 1e4), round(v0[2] * 1e4))
        q1 = (round(v1[0] * 1e4), round(v1[1] * 1e4), round(v1[2] * 1e4))
        q2 = (round(v2[0] * 1e4), round(v2[1] * 1e4), round(v2[2] * 1e4))

        ax, ay, az = v1[0] - v0[0], v1[1] - v0[1], v1[2] - v0[2]
        bx, by, bz = v2[0] - v0[0], v2[1] - v0[1], v2[2] - v0[2]
        cx = ay * bz - az * by
        cy = az * bx - ax * bz
        cz = ax * by - ay * bx
        cross2 = cx * cx + cy * cy + cz * cz
        if q0 == q1 or q1 == q2 or q2 == q0 or cross2 <= 1e-18:
            degenerate_tris += 1

        vol6 += (
            v0[0] * (v1[1] * v2[2] - v1[2] * v2[1])
            - v0[1] * (v1[0] * v2[2] - v1[2] * v2[0])
            + v0[2] * (v1[0] * v2[1] - v1[1] * v2[0])
        )

        for ea, eb in ((q0, q1), (q1, q2), (q2, q0)):
            edge = (ea, eb) if ea <= eb else (eb, ea)
            edge_counts[edge] += 1

    open_edges = sum(1 for c in edge_counts.values() if c == 1)
    non_manifold_edges = sum(1 for c in edge_counts.values() if c > 2)
    signed_volume_cm3 = round(vol6 / 6000.0, 6)
    watertight = (
        ntri >= 4
        and open_edges == 0
        and non_manifold_edges == 0
        and degenerate_tris == 0
    )

    return {
        "triangles": ntri,
        "open_edges": open_edges,
        "non_manifold_edges": non_manifold_edges,
        "degenerate_tris": degenerate_tris,
        "signed_volume_cm3": signed_volume_cm3,
        "bbox_min": [round(v, 6) for v in bbox_min],
        "bbox_max": [round(v, 6) for v in bbox_max],
        "watertight": watertight,
    }


def audit_stdlib_only(
    py_path: Path | str,
    allow_extra: set[str] | frozenset[str] = frozenset(),
    local_modules: set[str] | frozenset[str] | None = None,
) -> list[str]:
    """AST-scan a Python file and return sorted non-stdlib top-level imported modules."""
    target = Path(py_path)
    tree = ast.parse(target.read_text(encoding="utf-8"), filename=str(target))

    if local_modules is None:
        locals_set = {p.stem for p in target.parent.glob("*.py")}
        if (target.parent / "__init__.py").is_file():
            locals_set.add(target.parent.name)
    else:
        locals_set = set(local_modules)

    allowed = set(sys.stdlib_module_names) | {"__future__"} | set(allow_extra) | locals_set
    bad: set[str] = set()

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                top = alias.name.split(".")[0]
                if top not in allowed:
                    bad.add(top)
        elif isinstance(node, ast.ImportFrom):
            if node.level == 0 and node.module:
                top = node.module.split(".")[0]
                if top not in allowed:
                    bad.add(top)

    return sorted(bad)


def check_epistemic_keys(obj: dict[str, Any], is_dream: bool = False) -> None:
    """Assert constitutional epistemic invariants on a metadata dict or Dream Card."""
    assert isinstance(obj, dict), f"Expected dict for epistemic check, got {type(obj).__name__}"
    assert "executed" in obj and obj["executed"] is False, f"executed must be False: {obj.get('executed')!r}"
    assert "sentience_claimed" in obj and obj["sentience_claimed"] is False, (
        f"sentience_claimed must be False: {obj.get('sentience_claimed')!r}"
    )
    assert "cure_claim" in obj and obj["cure_claim"] is False, (
        f"cure_claim must be False: {obj.get('cure_claim')!r}"
    )
    assert "tokens_used" in obj and type(obj["tokens_used"]) is int and obj["tokens_used"] == 0, (
        f"tokens_used must be int 0: {obj.get('tokens_used')!r}"
    )
    if is_dream:
        assert obj.get("lane") == "dream_proposal", f"lane must be 'dream_proposal': {obj.get('lane')!r}"
        assert "belief_updated" in obj and obj["belief_updated"] is False, (
            f"belief_updated must be False: {obj.get('belief_updated')!r}"
        )


def verify_sha256_seal(obj: dict[str, Any]) -> None:
    """Verify SHA-256 tamper-evidence seal over canonical compact JSON excluding 'sha256'."""
    assert isinstance(obj, dict), f"Expected dict for SHA-256 seal check, got {type(obj).__name__}"
    digest = obj.get("sha256")
    assert isinstance(digest, str) and SHA256_HEX_RE.fullmatch(digest), (
        f"Invalid or missing sha256 hex digest: {digest!r}"
    )
    if "tamper_evidence_only" in obj:
        assert obj["tamper_evidence_only"] is True, (
            f"tamper_evidence_only must be True: {obj['tamper_evidence_only']!r}"
        )
    if "authentication_proof" in obj:
        assert obj["authentication_proof"] is False, (
            f"authentication_proof must be False: {obj['authentication_proof']!r}"
        )

    payload = {k: v for k, v in obj.items() if k != "sha256"}
    raw_utf8 = json.dumps(
        payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False
    ).encode("utf-8")
    computed = hashlib.sha256(raw_utf8).hexdigest()
    if computed != digest:
        raw_ascii = json.dumps(
            payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False
        ).encode("utf-8")
        if raw_ascii != raw_utf8 and hashlib.sha256(raw_ascii).hexdigest() == digest:
            return
        raise AssertionError(
            f"SHA-256 seal mismatch: expected {digest}, computed {computed}"
        )
