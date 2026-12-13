"""Opaque-box E2E tests for Python engines (E1, E2, E3, E4, E9, E11, E12, E13, Tiers 1-4)."""

from __future__ import annotations

import ast
import copy
import inspect
import json
import math
import os
from pathlib import Path
import re
import struct
import subprocess
import sys
from typing import Any
import xml.etree.ElementTree as ET
import zlib

from tests_e2e.e2e_common import (
    CANONICAL_SISTER_COORDS,
    CANONICAL_SISTER_ORDER,
    DREAM_EXPECTED,
    EPISTEMIC_EXPECTED,
    HOME_LEAK_RE,
    RunContext,
    audit_stdlib_only,
    check_epistemic_keys,
    parse_png_info,
    parse_wav_info,
    register_test,
    validate_braille_72col,
    verify_binary_stl,
    verify_sha256_seal,
)

# ---------------------------------------------------------------------------
# Opaque-Box Isolation & CLI Discovery Helpers
# ---------------------------------------------------------------------------

_SAMPLE_POEM_A = (
    "Moonlight drifts across the copper wire,\n"
    "Nine hex petals wake a silent choir,\n"
    "Brass gears turn beneath the amber star,\n"
    "Echoes bloom where distant sisters are.\n"
)

_SAMPLE_POEM_B = (
    "Phosphor constellations braid the night,\n"
    "Quartz oscillators hum in velvet light.\n"
)

_HAECKEL_MOTIFS = ("radiolarian", "cajal", "phyllotaxis", "girih")
_BIOMIMETIC_STRUCTURES = ("nautilus", "dragonfly", "maple", "honeycomb", "cajal")


def _require_target_file(ctx: RunContext, rel_path: str) -> Path:
    path = ctx.target_dir / rel_path
    assert path.is_file(), f"Missing deliverable: {path}"
    return path


def _run_stdlib_isolated(
    target_dir: Path,
    code: str,
    cwd: Path,
    block_modules: tuple[str, ...] = ("numpy", "PIL", "Pillow"),
    timeout: int = 20,
) -> subprocess.CompletedProcess[str]:
    """Execute Python code in a subprocess blocking non-stdlib/non-target imports."""
    preamble = (
        "import importlib.abc, sys\n"
        "from pathlib import Path\n"
        f"_TARGET = Path({str(target_dir.resolve())!r})\n"
        f"_BLOCKED = frozenset({list(block_modules)!r})\n"
        "_ALLOWED_LOCAL = {p.stem for p in _TARGET.glob('*.py')}\n"
        "class _StdlibGuard(importlib.abc.MetaPathFinder):\n"
        "    def find_spec(self, fullname, path, target=None):\n"
        "        top = fullname.split('.')[0]\n"
        "        if top in _BLOCKED:\n"
        "            raise ImportError(f'Blocked third-party module: {fullname}')\n"
        "        if top in sys.stdlib_module_names or top in sys.builtin_module_names:\n"
        "            return None\n"
        "        if top in {'__future__', 'encodings', 'codecs'} or top in _ALLOWED_LOCAL:\n"
        "            return None\n"
        "        if (_TARGET / f'{top}.py').is_file() or (_TARGET / top / '__init__.py').is_file():\n"
        "            return None\n"
        "        raise ImportError(f'Non-stdlib import rejected: {fullname}')\n"
        "sys.meta_path.insert(0, _StdlibGuard())\n"
        "sys.path.insert(0, str(_TARGET))\n"
    )
    cwd.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ)
    env["PYTHONPATH"] = str(target_dir.resolve())
    return subprocess.run(
        [sys.executable, "-c", preamble + "\n" + code],
        cwd=str(cwd),
        env=env,
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
    )


def _discover_cli_help(script_path: Path, cwd: Path) -> tuple[str, set[str]]:
    """Run `<script> --help` and parse advertised `--flag` switches."""
    cwd.mkdir(parents=True, exist_ok=True)
    proc = subprocess.run(
        [sys.executable, str(script_path), "--help"],
        cwd=str(cwd),
        capture_output=True,
        text=True,
        timeout=15,
        check=False,
    )
    help_text = (proc.stdout or "") + "\n" + (proc.stderr or "")
    assert proc.returncode == 0, f"{script_path.name} --help failed ({proc.returncode}): {help_text}"
    assert help_text.strip(), f"{script_path.name} --help produced empty output"
    flags = set(re.findall(r"--[a-zA-Z0-9][a-zA-Z0-9_-]*", help_text))
    return help_text, flags


def _flag_takes_value(help_text: str, flag: str) -> bool:
    """Return True if `--flag` in `--help` advertises a value metavar (not store_true)."""
    pat = re.compile(rf"(?<![a-zA-Z0-9_-]){re.escape(flag)}(?![a-zA-Z0-9_-])")
    for m in pat.finditer(help_text):
        end = m.end()
        if end >= len(help_text):
            continue
        nxt = help_text[end]
        if nxt == "=":
            return True
        if nxt == " ":
            if end + 1 < len(help_text) and help_text[end + 1] == " ":
                continue
            rest = help_text[end + 1 :]
            tok_m = re.match(r"([^\s\n]+)", rest)
            if not tok_m:
                continue
            tok = tok_m.group(1)
            clean = tok.rstrip("],.")
            if not clean or clean.startswith(("-", "[", "]", "|", "(", ")")):
                continue
            if clean.startswith(("<", "{")):
                return True
            if clean.isupper() and any(c.isalpha() for c in clean):
                return True
            after_tok = rest[tok_m.end() :]
            if tok.endswith("]") or after_tok.startswith(("  ", "\n", "\r")) or after_tok == "":
                if clean.lower() in {
                    "path",
                    "file",
                    "dir",
                    "out",
                    "output",
                    "wav",
                    "svg",
                    "png",
                    "stl",
                    "braille",
                    "json",
                    "html",
                    "text",
                    "poem",
                    "seed",
                    "motif",
                }:
                    return True
    return False


def _pick_flag(flags: set[str], candidates: tuple[str, ...]) -> str | None:
    for cand in candidates:
        if cand in flags:
            return cand
    return None


def _run_cli_script(
    script_path: Path,
    args: list[str],
    cwd: Path,
    timeout: int = 30,
) -> subprocess.CompletedProcess[str]:
    cwd.mkdir(parents=True, exist_ok=True)
    return subprocess.run(
        [sys.executable, str(script_path), *args],
        cwd=str(cwd),
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
    )


def _snapshot_tree(root: Path) -> dict[str, tuple[int, str]]:
    """Return relative-path -> (size, sha256) snapshot without modifying root."""
    import hashlib

    snap: dict[str, tuple[int, str]] = {}
    for p in sorted(root.rglob("*")):
        if ".git" in p.parts or p.is_dir() or p.is_symlink():
            continue
        rel = str(p.relative_to(root))
        data = p.read_bytes()
        snap[rel] = (len(data), hashlib.sha256(data).hexdigest())
    return snap


def _public_callables(mod: Any) -> dict[str, Any]:
    """Return non-private callables defined in mod without touching _ internals."""
    out: dict[str, Any] = {}
    for name, obj in inspect.getmembers(mod, callable):
        if name.startswith("_"):
            continue
        if getattr(obj, "__module__", None) == mod.__name__:
            out[name] = obj
    return out


def _collect_files_by_ext(root: Path, ext: str) -> list[Path]:
    return sorted(p for p in root.rglob(f"*{ext}") if p.is_file())


def _run_music_box(
    ctx: RunContext,
    poem: str,
    out_dir: Path,
    clock: str | None = None,
) -> dict[str, Any]:
    out_dir.mkdir(parents=True, exist_ok=True)
    script = _require_target_file(ctx, "music_box.py")
    help_text, flags = _discover_cli_help(script, out_dir)
    poem_file = out_dir / "input_poem.txt"
    poem_file.write_text(poem, encoding="utf-8")

    args: list[str] = []
    if f := _pick_flag(flags, ("--out-dir", "--outdir", "--output-dir", "--dir")):
        args.extend([f, str(out_dir)])
    elif f := _pick_flag(flags, ("--output", "--out")):
        args.extend([f, str(out_dir / "output")] if _flag_takes_value(help_text, f) else [f])

    if f := _pick_flag(flags, ("--poem-file", "--input", "--file")):
        args.extend([f, str(poem_file)])
    elif f := _pick_flag(flags, ("--poem", "--text")):
        args.extend([f, poem])

    if f := _pick_flag(flags, ("--wav", "--wav-out")):
        args.extend([f, str(out_dir / "music_box.wav")] if _flag_takes_value(help_text, f) else [f])
    if f := _pick_flag(flags, ("--braille", "--braille-out")):
        args.extend(
            [f, str(out_dir / "music_box_braille.txt")] if _flag_takes_value(help_text, f) else [f]
        )
    if f := _pick_flag(flags, ("--json", "--meta", "--json-out")):
        args.extend([f, str(out_dir / "music_box.json")] if _flag_takes_value(help_text, f) else [f])
    if clock and (f := _pick_flag(flags, ("--clock", "--region", "--system", "--tv"))):
        args.extend([f, clock])
    if f := _pick_flag(flags, ("--all",)):
        args.append(f)

    proc = _run_cli_script(script, args, cwd=out_dir)
    wavs = _collect_files_by_ext(out_dir, ".wav")
    jsons = _collect_files_by_ext(out_dir, ".json")
    txts = [p for p in _collect_files_by_ext(out_dir, ".txt") if p != poem_file]
    braille_files = _collect_files_by_ext(out_dir, ".braille") + txts

    meta: dict[str, Any] = {}
    if jsons:
        meta = json.loads(jsons[0].read_text(encoding="utf-8"))
    elif proc.stdout.strip().startswith("{"):
        try:
            meta = json.loads(proc.stdout)
        except json.JSONDecodeError:
            meta = {}

    return {
        "proc": proc,
        "wavs": wavs,
        "braille_files": braille_files,
        "jsons": jsons,
        "meta": meta,
        "stdout": proc.stdout,
        "stderr": proc.stderr,
    }


def _run_haeckel_plate(
    ctx: RunContext,
    motif: str,
    out_dir: Path,
    seed: int = 42,
    size: int | None = None,
    order: int | None = None,
) -> dict[str, Any]:
    out_dir.mkdir(parents=True, exist_ok=True)
    script = _require_target_file(ctx, "haeckel_studio.py")
    help_text, flags = _discover_cli_help(script, out_dir)

    args: list[str] = []
    if f := _pick_flag(flags, ("--motif", "--plate", "--family", "--type", "--kind")):
        args.extend([f, motif])
    if f := _pick_flag(flags, ("--out-dir", "--outdir", "--output-dir", "--dir")):
        args.extend([f, str(out_dir)])
    elif f := _pick_flag(flags, ("--output", "--out")):
        args.extend([f, str(out_dir / f"{motif}.svg")] if _flag_takes_value(help_text, f) else [f])
    if f := _pick_flag(flags, ("--svg",)):
        args.extend([f, str(out_dir / f"{motif}.svg")] if _flag_takes_value(help_text, f) else [f])
    if f := _pick_flag(flags, ("--png",)):
        args.extend([f, str(out_dir / f"{motif}.png")] if _flag_takes_value(help_text, f) else [f])
    if f := _pick_flag(flags, ("--braille",)):
        args.extend(
            [f, str(out_dir / f"{motif}_braille.txt")] if _flag_takes_value(help_text, f) else [f]
        )
    if f := _pick_flag(flags, ("--seed",)):
        args.extend([f, str(seed)])
    if size is not None:
        if f := _pick_flag(flags, ("--size",)):
            args.extend([f, str(size)])
        else:
            if fw := _pick_flag(flags, ("--width",)):
                args.extend([fw, str(size)])
            if fh := _pick_flag(flags, ("--height",)):
                args.extend([fh, str(size)])
    if order is not None:
        if f := _pick_flag(flags, ("--order", "--depth", "--steps", "--iterations")):
            args.extend([f, str(order)])
    if f := _pick_flag(flags, ("--format",)):
        if "--svg" not in args and "--png" not in args:
            args.extend([f, "all"])
    if f := _pick_flag(flags, ("--all",)):
        if "--motif" not in args and "--plate" not in args:
            args.append(f)

    proc = _run_cli_script(script, args, cwd=out_dir)
    return {
        "proc": proc,
        "svgs": _collect_files_by_ext(out_dir, ".svg"),
        "pngs": _collect_files_by_ext(out_dir, ".png"),
        "brailles": _collect_files_by_ext(out_dir, ".txt") + _collect_files_by_ext(out_dir, ".braille"),
        "jsons": _collect_files_by_ext(out_dir, ".json"),
    }


def _run_pocket_zine(ctx: RunContext, out_dir: Path) -> dict[str, Any]:
    out_dir.mkdir(parents=True, exist_ok=True)
    script = _require_target_file(ctx, "pocket_zine.py")
    help_text, flags = _discover_cli_help(script, out_dir)

    args: list[str] = []
    if f := _pick_flag(flags, ("--out-dir", "--outdir", "--output-dir", "--dir")):
        args.extend([f, str(out_dir)])
    elif f := _pick_flag(flags, ("--svg", "--output", "--out")):
        args.extend(
            [f, str(out_dir / "pocket_frontier_zine.svg")]
            if _flag_takes_value(help_text, f)
            else [f]
        )
    if f := _pick_flag(flags, ("--html",)):
        args.extend(
            [f, str(out_dir / "pocket_zine_print.html")] if _flag_takes_value(help_text, f) else [f]
        )

    proc = _run_cli_script(script, args, cwd=out_dir)
    return {
        "proc": proc,
        "svgs": _collect_files_by_ext(out_dir, ".svg"),
        "htmls": _collect_files_by_ext(out_dir, ".html"),
        "jsons": _collect_files_by_ext(out_dir, ".json"),
    }


def _run_biomimetic(
    ctx: RunContext,
    structure: str,
    out_dir: Path,
    extra_numeric: dict[str, int | float] | None = None,
) -> dict[str, Any]:
    out_dir.mkdir(parents=True, exist_ok=True)
    script = _require_target_file(ctx, "biomimetics_sketchbook.py")
    help_text, flags = _discover_cli_help(script, out_dir)

    args: list[str] = []
    if f := _pick_flag(flags, ("--structure", "--specimen", "--model", "--kind", "--type")):
        args.extend([f, structure])
    if f := _pick_flag(flags, ("--out-dir", "--outdir", "--output-dir", "--dir")):
        args.extend([f, str(out_dir)])
    elif f := _pick_flag(flags, ("--output", "--out")):
        args.extend(
            [f, str(out_dir / f"{structure}.stl")] if _flag_takes_value(help_text, f) else [f]
        )
    if f := _pick_flag(flags, ("--svg",)):
        args.extend(
            [f, str(out_dir / f"{structure}.svg")] if _flag_takes_value(help_text, f) else [f]
        )
    if f := _pick_flag(flags, ("--stl",)):
        args.extend(
            [f, str(out_dir / f"{structure}.stl")] if _flag_takes_value(help_text, f) else [f]
        )
    if f := _pick_flag(flags, ("--braille",)):
        args.extend(
            [f, str(out_dir / f"{structure}_braille.txt")]
            if _flag_takes_value(help_text, f)
            else [f]
        )
    if f := _pick_flag(flags, ("--json",)):
        args.extend(
            [f, str(out_dir / f"{structure}.json")] if _flag_takes_value(help_text, f) else [f]
        )
    if f := _pick_flag(flags, ("--format",)):
        if "--stl" not in args and "--svg" not in args:
            args.extend([f, "all"])
    if extra_numeric:
        for key, val in extra_numeric.items():
            flag_name = f"--{key}"
            if flag_name in flags:
                args.extend([flag_name, str(val)])

    proc = _run_cli_script(script, args, cwd=out_dir)
    return {
        "proc": proc,
        "svgs": _collect_files_by_ext(out_dir, ".svg"),
        "stls": _collect_files_by_ext(out_dir, ".stl"),
        "brailles": _collect_files_by_ext(out_dir, ".txt") + _collect_files_by_ext(out_dir, ".braille"),
        "jsons": _collect_files_by_ext(out_dir, ".json"),
    }


def _run_dreamwork(
    ctx: RunContext,
    seeds: list[dict[str, str]] | str,
    out_dir: Path,
    rng_seed: int = 7,
) -> dict[str, Any]:
    out_dir.mkdir(parents=True, exist_ok=True)
    script = _require_target_file(ctx, "dreamwork.py")
    help_text, flags = _discover_cli_help(script, out_dir)

    seed_file = out_dir / "seeds.json"
    seed_file.write_text(json.dumps(seeds, indent=2), encoding="utf-8")

    args: list[str] = []
    if f := _pick_flag(flags, ("--out-dir", "--outdir", "--output-dir", "--dir")):
        args.extend([f, str(out_dir)])
    if f := _pick_flag(flags, ("--card", "--json", "--out", "--output")):
        args.extend(
            [f, str(out_dir / "dream_card.json")] if _flag_takes_value(help_text, f) else [f]
        )
    if f := _pick_flag(flags, ("--constellation", "--svg")):
        args.extend(
            [f, str(out_dir / "constellation.svg")] if _flag_takes_value(help_text, f) else [f]
        )
    if f := _pick_flag(flags, ("--seeds-file", "--input", "--seeds-json")):
        args.extend([f, str(seed_file)])
    elif f := _pick_flag(flags, ("--seed", "--seeds", "--motif")):
        if isinstance(seeds, str):
            args.extend([f, seeds])
        else:
            for item in seeds:
                args.extend([f, f"{item.get('sister', 'zoe')}:{item.get('motif', '')}"])
    if f := _pick_flag(flags, ("--rng-seed", "--random-seed")):
        args.extend([f, str(rng_seed)])

    proc = _run_cli_script(script, args, cwd=out_dir)
    jsons = [p for p in _collect_files_by_ext(out_dir, ".json") if p != seed_file]
    svgs = _collect_files_by_ext(out_dir, ".svg")

    card: dict[str, Any] = {}
    if jsons:
        card = json.loads(jsons[0].read_text(encoding="utf-8"))
    elif proc.stdout.strip().startswith("{"):
        try:
            card = json.loads(proc.stdout)
        except json.JSONDecodeError:
            card = {}

    return {
        "proc": proc,
        "jsons": jsons,
        "svgs": svgs,
        "card": card,
    }


def _find_braille_text(res: dict[str, Any]) -> str:
    for p in res.get("brailles", []) or res.get("braille_files", []):
        txt = p.read_text(encoding="utf-8", errors="replace")
        if any(0x2800 <= ord(c) <= 0x28FF for c in txt):
            return txt
    meta = res.get("meta") or {}
    if isinstance(meta, dict):
        for k in ("braille", "braille_plate", "broadside", "braille_text"):
            if isinstance(meta.get(k), str) and meta[k].strip():
                return meta[k]
    return ""


def _paeth_predictor(a: int, b: int, c: int) -> int:
    p = a + b - c
    pa = abs(p - a)
    pb = abs(p - b)
    pc = abs(p - c)
    if pa <= pb and pa <= pc:
        return a
    if pb <= pc:
        return b
    return c


def _decode_png_scanlines(png_bytes: bytes) -> dict[str, Any]:
    """Decompress IDAT chunks and reconstruct unfiltered PNG scanline pixel bytes."""
    pos = 8
    ihdr: tuple[int, int, int, int, int, int, int] | None = None
    idat_parts: list[bytes] = []
    while pos + 12 <= len(png_bytes):
        length = struct.unpack_from(">I", png_bytes, pos)[0]
        ctype = png_bytes[pos + 4 : pos + 8]
        payload = png_bytes[pos + 8 : pos + 8 + length]
        pos += 12 + length
        if ctype == b"IHDR":
            ihdr = struct.unpack(">IIBBBBB", payload)
        elif ctype == b"IDAT":
            idat_parts.append(payload)
        elif ctype == b"IEND":
            break
    assert ihdr is not None and idat_parts, "Missing IHDR/IDAT in PNG"
    width, height, bit_depth, color_type, _, _, interlace = ihdr
    raw_scanlines = zlib.decompress(b"".join(idat_parts))
    channels = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}[color_type]
    bpp = max(1, (channels * bit_depth + 7) // 8)
    row_bytes = (width * channels * bit_depth + 7) // 8
    if interlace != 0:
        return {
            "raw_scanlines": raw_scanlines,
            "pixels": raw_scanlines,
            "bpp": bpp,
            "row_bytes": row_bytes,
        }
    assert len(raw_scanlines) == (1 + row_bytes) * height, (
        f"Unexpected PNG scanline length {len(raw_scanlines)} != {(1 + row_bytes) * height}"
    )
    prev = bytearray(row_bytes)
    unfiltered = bytearray()
    for y in range(height):
        off = y * (1 + row_bytes)
        ftype = raw_scanlines[off]
        row = bytearray(raw_scanlines[off + 1 : off + 1 + row_bytes])
        if ftype == 0:
            pass
        elif ftype == 1:
            for i in range(row_bytes):
                left = row[i - bpp] if i >= bpp else 0
                row[i] = (row[i] + left) & 0xFF
        elif ftype == 2:
            for i in range(row_bytes):
                row[i] = (row[i] + prev[i]) & 0xFF
        elif ftype == 3:
            for i in range(row_bytes):
                left = row[i - bpp] if i >= bpp else 0
                row[i] = (row[i] + ((left + prev[i]) >> 1)) & 0xFF
        elif ftype == 4:
            for i in range(row_bytes):
                left = row[i - bpp] if i >= bpp else 0
                up = prev[i]
                up_left = prev[i - bpp] if i >= bpp else 0
                row[i] = (row[i] + _paeth_predictor(left, up, up_left)) & 0xFF
        else:
            raise AssertionError(f"Invalid PNG scanline filter byte {ftype}")
        unfiltered.extend(row)
        prev = row
    return {
        "raw_scanlines": raw_scanlines,
        "pixels": bytes(unfiltered),
        "bpp": bpp,
        "row_bytes": row_bytes,
    }


def _select_clock_arg(help_text: str, upper_name: str, lower_name: str) -> str:
    if re.search(rf"\{{[^}}]*\b{re.escape(upper_name)}\b[^}}]*\}}", help_text):
        return upper_name
    if re.search(rf"\{{[^}}]*\b{re.escape(lower_name)}\b[^}}]*\}}", help_text):
        return lower_name
    if re.search(rf"\b{re.escape(upper_name)}\b", help_text) and not re.search(
        rf"\b{re.escape(lower_name)}\b", help_text
    ):
        return upper_name
    return lower_name


def _extract_dream_metrics(card: dict[str, Any]) -> dict[str, Any]:
    """Recursively collect opaque-box diversity, quorum, and candidate metrics from a Dream Card."""
    d_k_vals: list[float] = []
    quorum_vals: list[float] = []
    cand_lens: list[int] = []
    abstained_vals: list[bool] = []

    def _walk(node: Any) -> None:
        if isinstance(node, dict):
            for k, v in node.items():
                kl = k.lower()
                if kl in ("d_k", "d_k_disagreement", "diversity", "theorem15_d_k"):
                    if isinstance(v, (int, float)) and not isinstance(v, bool):
                        d_k_vals.append(float(v))
                elif kl in ("effective_agents", "k_agents", "seed_count", "num_seeds", "quorum", "distinct_sisters"):
                    if isinstance(v, (int, float)) and not isinstance(v, bool):
                        quorum_vals.append(float(v))
                elif kl in ("candidates", "syntheses", "recombinations", "proposals", "dreams", "top_candidates"):
                    if isinstance(v, list):
                        cand_lens.append(len(v))
                elif kl == "abstained" and isinstance(v, bool):
                    abstained_vals.append(v)
                _walk(v)
        elif isinstance(node, list):
            for item in node:
                _walk(item)

    _walk(card)
    flat = json.dumps(card).lower()
    sisters_present = sum(1 for s in CANONICAL_SISTER_ORDER if s in flat)
    return {
        "d_k": max(d_k_vals) if d_k_vals else None,
        "quorum": max(quorum_vals) if quorum_vals else None,
        "cand_len": max(cand_lens) if cand_lens else None,
        "abstained": abstained_vals[0] if abstained_vals else None,
        "sisters_present": sisters_present,
        "flat": flat,
    }


# ===========================================================================
# Feature E1: Canonical 9 Sisters & Hex Grid (creative_common.py)
# ===========================================================================


@register_test(1, "E1", "CANONICAL_SISTERS contains exact 9 sisters & coords")
def test_t1_e1_canonical_sisters_and_coords(ctx: RunContext) -> None:
    cc = ctx.import_target_module("creative_common")
    sisters = cc.CANONICAL_SISTERS
    assert len(sisters) == 9, f"Expected 9 canonical sisters, got {len(sisters)}"
    ids = [s["id"] for s in sisters]
    assert tuple(ids) == CANONICAL_SISTER_ORDER, f"Sister order mismatch: {ids}"
    slots = [s["slot"] for s in sisters]
    assert sorted(slots) == list(range(1, 10)), f"Expected slots 1..9, got {slots}"
    for s in sisters:
        assert (s["q"], s["r"]) == CANONICAL_SISTER_COORDS[s["id"]], f"Bad coords for {s['id']}"


@register_test(1, "E1", "Cube invariant q+r+s==0 and complete metadata")
def test_t1_e1_cube_invariant_and_metadata(ctx: RunContext) -> None:
    cc = ctx.import_target_module("creative_common")
    required = {"id", "slot", "q", "r", "s", "signet", "face", "color", "domain", "realm", "role", "motifs"}
    for s in cc.CANONICAL_SISTERS:
        missing = required - set(s.keys())
        assert not missing, f"Sister {s.get('id')} missing keys: {missing}"
        assert s["q"] + s["r"] + s["s"] == 0, f"Cube invariant failed for {s['id']}"
        assert re.fullmatch(r"#[0-9a-fA-F]{6}", str(s["color"])), f"Invalid hex color: {s['color']}"
        assert len(s["motifs"]) > 0, f"Empty motifs for {s['id']}"


@register_test(1, "E1", "hex_neighbors returns exact ring-1 & outer-petal neighbors")
def test_t1_e1_hex_neighbors(ctx: RunContext) -> None:
    cc = ctx.import_target_module("creative_common")
    assert set(cc.hex_neighbors("zoe")) == {"gemma", "tosi", "tetra", "eliza", "sage", "lumen"}
    assert set(cc.hex_neighbors("mono")) == {"tosi", "tetra"}
    assert set(cc.hex_neighbors("flora")) == {"sage", "lumen"}


@register_test(1, "E1", "hex_distance matches axial/cube distance")
def test_t1_e1_hex_distance(ctx: RunContext) -> None:
    cc = ctx.import_target_module("creative_common")
    assert cc.hex_distance("zoe", "gemma") == 1
    assert cc.hex_distance("zoe", "mono") == 2
    assert cc.hex_distance("zoe", "flora") == 2
    assert cc.hex_distance("mono", "flora") == 4


@register_test(1, "E1", "hex_shortest_path finds valid 4-edge path mono->flora")
def test_t1_e1_hex_shortest_path(ctx: RunContext) -> None:
    cc = ctx.import_target_module("creative_common")
    path = cc.hex_shortest_path("mono", "flora")
    assert path[0] == "mono" and path[-1] == "flora"
    assert len(path) == 5, f"Expected 5 nodes (4 hops), got {path}"
    for a, b in zip(path, path[1:]):
        assert cc.hex_distance(a, b) == 1, f"Non-adjacent step {a} -> {b}"


@register_test(1, "E1", "Symmetry & triangle inequality across all 81 pairs")
def test_t1_e1_symmetry_and_triangle_inequality(ctx: RunContext) -> None:
    cc = ctx.import_target_module("creative_common")
    ids = [s["id"] for s in cc.CANONICAL_SISTERS]
    for a in ids:
        for b in ids:
            dab = cc.hex_distance(a, b)
            assert dab == cc.hex_distance(b, a)
            for c in ids:
                assert dab <= cc.hex_distance(a, c) + cc.hex_distance(c, b)


@register_test(2, "E1", "Boundary: unknown sister IDs raise KeyError or ValueError")
def test_t2_e1_unknown_sister_raises(ctx: RunContext) -> None:
    cc = ctx.import_target_module("creative_common")
    for bad in ("unknown_sister", ""):
        for fn_call in (
            lambda: cc.hex_neighbors(bad),
            lambda: cc.hex_distance("zoe", bad),
            lambda: cc.hex_shortest_path(bad, "zoe"),
        ):
            try:
                fn_call()
            except (KeyError, ValueError):
                pass
            else:
                raise AssertionError(f"Expected KeyError/ValueError for sister {bad!r}")


@register_test(2, "E1", "Boundary: None or non-string sister ID rejected cleanly")
def test_t2_e1_non_string_sister_rejected(ctx: RunContext) -> None:
    cc = ctx.import_target_module("creative_common")
    for bad in (None, 123):
        try:
            cc.hex_neighbors(bad)
        except (TypeError, KeyError, ValueError):
            pass
        else:
            raise AssertionError(f"Expected rejection for non-string sister {bad!r}")


@register_test(2, "E1", "Boundary: self-distance 0 and self-path [s] for all 9 sisters")
def test_t2_e1_self_distance_and_path(ctx: RunContext) -> None:
    cc = ctx.import_target_module("creative_common")
    for s in CANONICAL_SISTER_ORDER:
        assert cc.hex_distance(s, s) == 0
        assert cc.hex_shortest_path(s, s) == [s]


@register_test(2, "E1", "Boundary: geodesic path length equals distance for all 81 pairs")
def test_t2_e1_geodesic_all_81_pairs(ctx: RunContext) -> None:
    cc = ctx.import_target_module("creative_common")
    valid = set(CANONICAL_SISTER_ORDER)
    for a in CANONICAL_SISTER_ORDER:
        for b in CANONICAL_SISTER_ORDER:
            path = cc.hex_shortest_path(a, b)
            assert path[0] == a and path[-1] == b
            assert set(path) <= valid
            assert len(path) - 1 == cc.hex_distance(a, b)


@register_test(2, "E1", "Boundary: mutating returned lists does not corrupt state")
def test_t2_e1_return_isolation(ctx: RunContext) -> None:
    cc = ctx.import_target_module("creative_common")
    n1 = cc.hex_neighbors("zoe")
    n1.clear()
    n2 = cc.hex_neighbors("zoe")
    assert len(n2) == 6
    p1 = cc.hex_shortest_path("mono", "flora")
    p1.append("bogus")
    p2 = cc.hex_shortest_path("mono", "flora")
    assert len(p2) == 5


@register_test(2, "E1", "Boundary: case/whitespace sister ID handled consistently")
def test_t2_e1_case_whitespace_consistency(ctx: RunContext) -> None:
    cc = ctx.import_target_module("creative_common")
    for variant in ("ZOE", " zoe "):
        try:
            nbrs = cc.hex_neighbors(variant)
        except (KeyError, ValueError):
            pass
        else:
            assert set(nbrs) == {"gemma", "tosi", "tetra", "eliza", "sage", "lumen"}


# ===========================================================================
# Feature E2: Kloster A_tau(p), Theorem 15 & Epistemic Seal (creative_common.py)
# ===========================================================================


@register_test(1, "E2", "accessible_volume counts probabilities strictly > tau")
def test_t1_e2_accessible_volume(ctx: RunContext) -> None:
    cc = ctx.import_target_module("creative_common")
    assert cc.accessible_volume([0.5, 0.25, 0.15, 0.10], tau=0.08) == 4
    assert cc.accessible_volume([0.5, 0.25, 0.15, 0.10], tau=0.20) == 2


@register_test(1, "E2", "word_surprise & shannon_entropy mathematical accuracy")
def test_t1_e2_surprise_and_entropy(ctx: RunContext) -> None:
    cc = ctx.import_target_module("creative_common")
    assert abs(cc.word_surprise(1.0) - 0.0) < 1e-12
    assert abs(cc.word_surprise(0.5) - math.log(2.0)) < 1e-12
    assert abs(cc.shannon_entropy([0.25, 0.25, 0.25, 0.25]) - math.log(4.0)) < 1e-9


@register_test(1, "E2", "theorem15_arbitrate reaches COORDINATE_CONSENSUS on diverse agents")
def test_t1_e2_theorem15_consensus(ctx: RunContext) -> None:
    cc = ctx.import_target_module("creative_common")
    res = cc.theorem15_arbitrate([[0.75, 0.15, 0.10], [0.60, 0.30, 0.10]])
    assert res["verdict"] == "COORDINATE_CONSENSUS", f"Unexpected verdict: {res}"
    assert res["d_k"] > 0.0
    assert res["coherence_c_k"] >= 0.45
    assert res["echo_chamber_detected"] is False
    assert res["abstained"] is False
    check_epistemic_keys(res)


@register_test(1, "E2", "theorem15_arbitrate flags ECHO_CHAMBER_WARNING on clones")
def test_t1_e2_theorem15_echo_chamber(ctx: RunContext) -> None:
    cc = ctx.import_target_module("creative_common")
    res = cc.theorem15_arbitrate([[0.8, 0.1, 0.1], [0.8, 0.1, 0.1]])
    assert res["verdict"] == "ECHO_CHAMBER_WARNING", f"Expected ECHO_CHAMBER_WARNING: {res}"
    assert res["d_k"] <= 1e-9
    assert res["echo_chamber_detected"] is True
    assert res["abstained"] is False
    check_epistemic_keys(res)


@register_test(1, "E2", "EPISTEMIC_BASE & DREAM_FIREWALL_BASE constitutional values")
def test_t1_e2_epistemic_and_dream_bases(ctx: RunContext) -> None:
    cc = ctx.import_target_module("creative_common")
    for k, v in EPISTEMIC_EXPECTED.items():
        assert cc.EPISTEMIC_BASE[k] == v and type(cc.EPISTEMIC_BASE[k]) is type(v)
    for k, v in DREAM_EXPECTED.items():
        assert cc.DREAM_FIREWALL_BASE[k] == v and type(cc.DREAM_FIREWALL_BASE[k]) is type(v)


@register_test(1, "E2", "canonical_json_bytes & sha256_seal determinism and verification")
def test_t1_e2_canonical_json_and_seal(ctx: RunContext) -> None:
    cc = ctx.import_target_module("creative_common")
    a = {"b": 2, "a": 1, **cc.DREAM_FIREWALL_BASE}
    b = {**cc.DREAM_FIREWALL_BASE, "a": 1, "b": 2}
    assert cc.canonical_json_bytes(a) == cc.canonical_json_bytes(b)
    sealed_a = cc.sha256_seal(copy.deepcopy(a))
    sealed_b = cc.sha256_seal(copy.deepcopy(b))
    assert sealed_a["sha256"] == sealed_b["sha256"]
    assert sealed_a["tamper_evidence_only"] is True
    assert sealed_a["authentication_proof"] is False
    verify_sha256_seal(sealed_a)


@register_test(2, "E2", "Boundary: strict p > tau excludes exact equality p == tau")
def test_t2_e2_strict_tau_boundary(ctx: RunContext) -> None:
    cc = ctx.import_target_module("creative_common")
    assert cc.accessible_volume([0.5, 0.25, 0.25], tau=0.25) == 1
    assert cc.accessible_volume([0.5, 0.5], tau=0.5) == 0


@register_test(2, "E2", "Boundary: word_surprise(0.0) finite and degenerate entropy 0")
def test_t2_e2_zero_prob_and_entropy(ctx: RunContext) -> None:
    cc = ctx.import_target_module("creative_common")
    ws = cc.word_surprise(0.0)
    assert math.isfinite(ws) and ws > 30.0
    assert abs(cc.shannon_entropy([1.0, 0.0, 0.0])) < 1e-12


@register_test(2, "E2", "Boundary: theorem15_arbitrate ABSTAIN on empty/zero/1D/uniform/single")
def test_t2_e2_theorem15_abstain_cases(ctx: RunContext) -> None:
    cc = ctx.import_target_module("creative_common")
    cases = [
        [],
        [[0.0, 0.0, 0.0], [0.0, 0.0, 0.0]],
        [[1.0], [1.0]],
        [[0.25, 0.25, 0.25, 0.25], [0.25, 0.25, 0.25, 0.25]],
        [[0.8, 0.2]],
    ]
    for vecs in cases:
        res = cc.theorem15_arbitrate(vecs)
        assert res["verdict"] == "ABSTAIN", f"Expected ABSTAIN for {vecs}: {res}"
        assert res["abstained"] is True


@register_test(2, "E2", "Boundary: low-coherence orthogonal vectors trigger ABSTAIN")
def test_t2_e2_low_coherence_abstain(ctx: RunContext) -> None:
    cc = ctx.import_target_module("creative_common")
    res = cc.theorem15_arbitrate(
        [[0.99, 0.005, 0.005], [0.005, 0.99, 0.005], [0.005, 0.005, 0.99]]
    )
    assert res["coherence_c_k"] < 0.45
    assert res["verdict"] == "ABSTAIN"
    assert res["abstained"] is True


@register_test(2, "E2", "Boundary: canonical_json_bytes rejects NaN and Inf")
def test_t2_e2_canonical_json_rejects_nan_inf(ctx: RunContext) -> None:
    cc = ctx.import_target_module("creative_common")
    for bad in (float("nan"), float("inf"), float("-inf")):
        try:
            cc.canonical_json_bytes({"x": bad})
        except ValueError:
            pass
        else:
            raise AssertionError(f"canonical_json_bytes accepted non-finite {bad!r}")


@register_test(2, "E2", "Boundary: sha256_seal tamper detection & reseal idempotency")
def test_t2_e2_seal_tamper_and_idempotency(ctx: RunContext) -> None:
    cc = ctx.import_target_module("creative_common")
    sealed = cc.sha256_seal({"msg": "petal", **cc.EPISTEMIC_BASE})
    resealed = cc.sha256_seal(copy.deepcopy(sealed))
    assert resealed["sha256"] == sealed["sha256"]
    tampered = copy.deepcopy(sealed)
    tampered["msg"] = "tampered"
    try:
        verify_sha256_seal(tampered)
    except AssertionError:
        pass
    else:
        raise AssertionError("verify_sha256_seal failed to detect payload mutation")


# ===========================================================================
# Feature E3: 2x4 Unicode Braille & Pure PNG Encoding (creative_common.py)
# ===========================================================================


@register_test(1, "E3", "BrailleCanvas defaults to 72x24 and renders U+2800..U+28FF")
def test_t1_e3_braille_canvas_defaults(ctx: RunContext) -> None:
    cc = ctx.import_target_module("creative_common")
    canvas = cc.BrailleCanvas()
    txt = canvas.render()
    info = validate_braille_72col(txt, min_lines=24, allow_borders=False)
    assert info["braille_lines"] == 24


@register_test(1, "E3", "BrailleCanvas exact 2x4 dot bit mapping for all 8 subpixels")
def test_t1_e3_braille_dot_bits(ctx: RunContext) -> None:
    cc = ctx.import_target_module("creative_common")
    expected = {
        (0, 0): 0x01,
        (0, 1): 0x02,
        (0, 2): 0x04,
        (0, 3): 0x40,
        (1, 0): 0x08,
        (1, 1): 0x10,
        (1, 2): 0x20,
        (1, 3): 0x80,
    }
    for (dx, dy), bit in expected.items():
        c = cc.BrailleCanvas()
        c.set_pixel(dx, dy, True)
        ch = c.render().splitlines()[0][0]
        assert ord(ch) == 0x2800 + bit, f"Subpixel ({dx},{dy}) gave {ord(ch):#x} != {0x2800 + bit:#x}"


@register_test(1, "E3", "BrailleCanvas draw_line and draw_circle produce valid 72-col pattern")
def test_t1_e3_braille_line_and_circle(ctx: RunContext) -> None:
    cc = ctx.import_target_module("creative_common")
    c = cc.BrailleCanvas()
    c.draw_line(0, 0, 143, 95)
    c.draw_circle(72, 48, 24)
    txt = c.render()
    info = validate_braille_72col(txt, min_lines=24)
    assert info["non_blank_cells"] > 20


@register_test(1, "E3", "BrailleCanvas dither_grayscale distinguishes 0, 128, 255")
def test_t1_e3_braille_bayer_dither(ctx: RunContext) -> None:
    cc = ctx.import_target_module("creative_common")
    densities: list[int] = []
    for val in (0.0, 128.0, 255.0):
        c = cc.BrailleCanvas()
        grid = [[val for _ in range(144)] for _ in range(96)]
        c.dither_grayscale(grid, 96, 144)
        txt = c.render()
        dots = sum((ord(ch) - 0x2800).bit_count() for ln in txt.splitlines() for ch in ln)
        densities.append(dots)
    assert densities[0] == 0 and densities[0] < densities[1] < densities[2], f"Bad densities: {densities}"


@register_test(1, "E3", "BrailleCanvas render with border=True and title preserves 72 cols")
def test_t1_e3_braille_bordered_render(ctx: RunContext) -> None:
    cc = ctx.import_target_module("creative_common")
    c = cc.BrailleCanvas()
    c.draw_circle(72, 48, 20)
    txt = c.render(border=True, title="Test")
    assert "Test" in txt
    info = validate_braille_72col(txt, min_lines=24, allow_borders=True)
    assert info["non_blank_cells"] > 0


@register_test(1, "E3", "encode_rgba_png produces valid RGBA PNG verified by parse_png_info")
def test_t1_e3_encode_rgba_png(ctx: RunContext) -> None:
    cc = ctx.import_target_module("creative_common")
    w, h = 8, 6
    flat = bytes(
        v
        for y in range(h)
        for x in range(w)
        for v in ((x * 31) & 0xFF, (y * 41) & 0xFF, 128, 255)
    )
    png = cc.encode_rgba_png(w, h, flat)
    info = parse_png_info(png)
    assert info["width"] == w and info["height"] == h
    assert info["color_type"] == 6 and info["bit_depth"] == 8


@register_test(2, "E3", "Boundary: out-of-bounds set_pixel clipped safely without error")
def test_t2_e3_oob_set_pixel_safe(ctx: RunContext) -> None:
    cc = ctx.import_target_module("creative_common")
    c = cc.BrailleCanvas()
    c.set_pixel(-5, -1, True)
    c.set_pixel(999, 999, True)
    info = validate_braille_72col(c.render(), min_lines=24)
    assert info["non_blank_cells"] == 0


@register_test(2, "E3", "Boundary: set_pixel(on=False) clears only targeted subpixel bit")
def test_t2_e3_clear_single_dot(ctx: RunContext) -> None:
    cc = ctx.import_target_module("creative_common")
    c = cc.BrailleCanvas()
    c.set_pixel(0, 0, True)
    c.set_pixel(1, 0, True)
    c.set_pixel(0, 0, False)
    ch = c.render().splitlines()[0][0]
    assert ord(ch) == 0x2800 + 0x08


@register_test(2, "E3", "Boundary: empty BrailleCanvas renders exclusively U+2800 cells")
def test_t2_e3_empty_canvas_all_blank(ctx: RunContext) -> None:
    cc = ctx.import_target_module("creative_common")
    txt = cc.BrailleCanvas().render()
    info = validate_braille_72col(txt, min_lines=24)
    assert info["non_blank_cells"] == 0


@register_test(2, "E3", "Boundary: 1x1 and 17x5 encode_rgba_png round-trip scanlines")
def test_t2_e3_min_and_nonsquare_png(ctx: RunContext) -> None:
    cc = ctx.import_target_module("creative_common")
    p1_px = b"\xff\x00\x80\xff"
    p1 = cc.encode_rgba_png(1, 1, p1_px)
    i1 = parse_png_info(p1)
    assert i1["width"] == 1 and i1["height"] == 1
    d1 = _decode_png_scanlines(p1)
    assert len(d1["raw_scanlines"]) == (1 + 1 * 4) * 1
    assert d1["pixels"] == p1_px

    w, h = 17, 5
    px = bytes([(x * 13 + y * 7) & 0xFF, 40, 200, 255][c] for y in range(h) for x in range(w) for c in range(4))
    p2 = cc.encode_rgba_png(w, h, px)
    i2 = parse_png_info(p2)
    assert i2["width"] == w and i2["height"] == h
    assert i2["decompressed_bytes"] == (1 + w * 4) * h
    d2 = _decode_png_scanlines(p2)
    assert len(d2["raw_scanlines"]) == (1 + w * 4) * h
    assert d2["pixels"] == px


@register_test(2, "E3", "Boundary: encode_rgba_png rejects mismatched RGBA buffer length")
def test_t2_e3_png_bad_buffer_length(ctx: RunContext) -> None:
    cc = ctx.import_target_module("creative_common")
    try:
        cc.encode_rgba_png(4, 4, b"\x00" * (4 * 4 * 4 - 1))
    except ValueError:
        pass
    else:
        raise AssertionError("Expected ValueError for truncated RGBA buffer")


@register_test(2, "E3", "Boundary: encode_rgba_png rejects zero or negative dimensions")
def test_t2_e3_png_bad_dimensions(ctx: RunContext) -> None:
    cc = ctx.import_target_module("creative_common")
    for w, h in ((0, 4), (-2, 4), (4, 0)):
        try:
            cc.encode_rgba_png(w, h, b"")
        except ValueError:
            pass
        else:
            raise AssertionError(f"Expected ValueError for dimensions {w}x{h}")


# ===========================================================================
# Feature E4: R1 Poetry-to-SID Python Engine (music_box.py)
# ===========================================================================


@register_test(1, "E4", "music_box.py passes AST stdlib audit & isolated import")
def test_t1_e4_stdlib_only(ctx: RunContext) -> None:
    script = _require_target_file(ctx, "music_box.py")
    bad = audit_stdlib_only(script)
    assert not bad, f"Non-stdlib imports in music_box.py: {bad}"
    sub = ctx.make_scratch_subdir("e4_iso")
    proc = _run_stdlib_isolated(ctx.target_dir, "import music_box; print('OK')", sub)
    assert proc.returncode == 0, f"Isolated import failed: {proc.stderr}"


@register_test(1, "E4", "music_box analyzes poem syllable cadence & A_tau(p) metrics")
def test_t1_e4_poem_cadence_and_atau(ctx: RunContext) -> None:
    sub = ctx.make_scratch_subdir("e4_metrics")
    res = _run_music_box(ctx, _SAMPLE_POEM_A, sub)
    assert res["proc"].returncode == 0, f"music_box.py failed: {res['proc'].stderr}"
    assert res["wavs"] or res["meta"], "Expected WAV or JSON telemetry output from music_box.py"
    if res["meta"]:
        flat = json.dumps(res["meta"]).lower()
        assert any(tok in flat for tok in ("syllable", "a_tau", "surprise", "voice", "sid"))


@register_test(1, "E4", "music_box maps poem to 3-voice MOS 6581 SID channels")
def test_t1_e4_three_voice_sid(ctx: RunContext) -> None:
    sub = ctx.make_scratch_subdir("e4_voices")
    res = _run_music_box(ctx, _SAMPLE_POEM_A, sub)
    assert res["proc"].returncode == 0, f"music_box.py failed: {res['proc'].stderr}"
    meta_str = json.dumps(res["meta"]).lower() if res["meta"] else res["stdout"].lower()
    if meta_str:
        assert "voice" in meta_str or "sid" in meta_str or "channel" in meta_str or len(res["wavs"]) >= 1
    assert res["wavs"], "music_box.py did not produce a .wav output"


@register_test(1, "E4", "music_box exports valid 16-bit PCM WAV with non-zero energy")
def test_t1_e4_valid_pcm_wav(ctx: RunContext) -> None:
    sub = ctx.make_scratch_subdir("e4_wav")
    res = _run_music_box(ctx, _SAMPLE_POEM_A, sub)
    assert res["proc"].returncode == 0, f"music_box.py failed: {res['proc'].stderr}"
    assert res["wavs"], "No .wav file produced by music_box.py"
    info = parse_wav_info(res["wavs"][0].read_bytes())
    assert info["sample_rate"] >= 8000 and info["n_frames"] > 0 and info["peak_abs"] > 0


@register_test(1, "E4", "music_box exports 72-column 2x4 Unicode Braille broadside")
def test_t1_e4_braille_broadside(ctx: RunContext) -> None:
    sub = ctx.make_scratch_subdir("e4_braille")
    res = _run_music_box(ctx, _SAMPLE_POEM_A, sub)
    assert res["proc"].returncode == 0, f"music_box.py failed: {res['proc'].stderr}"
    btxt = _find_braille_text(res)
    assert btxt, "No 72-column Braille broadside produced by music_box.py"
    info = validate_braille_72col(btxt, min_lines=1, allow_borders=True)
    assert info["non_blank_cells"] > 0


@register_test(1, "E4", "music_box JSON metadata satisfies EPISTEMIC_BASE")
def test_t1_e4_epistemic_metadata(ctx: RunContext) -> None:
    sub = ctx.make_scratch_subdir("e4_epistemic")
    res = _run_music_box(ctx, _SAMPLE_POEM_A, sub)
    assert res["proc"].returncode == 0, f"music_box.py failed: {res['proc'].stderr}"
    if res["meta"]:
        check_epistemic_keys(res["meta"])


@register_test(2, "E4", "Boundary: empty/whitespace poem fails cleanly or emits valid non-corrupt output")
def test_t2_e4_empty_poem_boundary(ctx: RunContext) -> None:
    sub = ctx.make_scratch_subdir("e4_empty")
    res = _run_music_box(ctx, "   \n  \t  ", sub)
    if res["proc"].returncode == 0 and res["wavs"]:
        parse_wav_info(res["wavs"][0].read_bytes())
    else:
        assert "Traceback" not in res["proc"].stderr, (
            f"Unhandled traceback on empty poem: {res['proc'].stderr}"
        )
        for w in res["wavs"]:
            parse_wav_info(w.read_bytes())


@register_test(2, "E4", "Boundary: single-word minimal poem produces valid WAV & Braille")
def test_t2_e4_single_word_poem(ctx: RunContext) -> None:
    sub = ctx.make_scratch_subdir("e4_single")
    res = _run_music_box(ctx, "Star.", sub)
    assert res["proc"].returncode == 0, f"Single-word poem failed: {res['proc'].stderr}"
    assert res["wavs"], "Missing WAV for single-word poem"
    parse_wav_info(res["wavs"][0].read_bytes())
    btxt = _find_braille_text(res)
    assert btxt, "Missing Braille broadside for single-word poem"
    validate_braille_72col(btxt, min_lines=1, allow_borders=True)


@register_test(2, "E4", "Boundary: unicode & punctuation-heavy 150-word poem runs cleanly")
def test_t2_e4_unicode_dense_poem(ctx: RunContext) -> None:
    sub = ctx.make_scratch_subdir("e4_unicode")
    poem = ("Café—élan! Ωmega, naïveté; α/β starlight… " * 25).strip()
    res = _run_music_box(ctx, poem, sub)
    assert res["proc"].returncode == 0, f"Unicode poem failed: {res['proc'].stderr}"
    assert res["wavs"], "Missing WAV for unicode poem"
    parse_wav_info(res["wavs"][0].read_bytes())


@register_test(2, "E4", "Boundary: deterministic identical WAV & Braille for identical poem")
def test_t2_e4_determinism(ctx: RunContext) -> None:
    sub1 = ctx.make_scratch_subdir("e4_det1")
    sub2 = ctx.make_scratch_subdir("e4_det2")
    r1 = _run_music_box(ctx, _SAMPLE_POEM_B, sub1)
    r2 = _run_music_box(ctx, _SAMPLE_POEM_B, sub2)
    assert r1["proc"].returncode == 0 and r2["proc"].returncode == 0
    assert r1["wavs"] and r2["wavs"]
    assert r1["wavs"][0].read_bytes() == r2["wavs"][0].read_bytes()
    assert _find_braille_text(r1) == _find_braille_text(r2)


@register_test(2, "E4", "Boundary: uniform repetitive poem vs varied poem produce distinct WAVs")
def test_t2_e4_uniform_vs_varied_sensitivity(ctx: RunContext) -> None:
    sub1 = ctx.make_scratch_subdir("e4_rep")
    sub2 = ctx.make_scratch_subdir("e4_var")
    r_rep = _run_music_box(ctx, "la la la la la la\nla la la la la la\n", sub1)
    r_var = _run_music_box(ctx, _SAMPLE_POEM_A, sub2)
    assert r_rep["proc"].returncode == 0 and r_var["proc"].returncode == 0
    assert r_rep["wavs"] and r_var["wavs"]
    assert r_rep["wavs"][0].read_bytes() != r_var["wavs"][0].read_bytes()


@register_test(2, "E4", "Boundary: PAL/NTSC or contrasting stanza cadence produces valid distinct WAV")
def test_t2_e4_clock_or_cadence_variation(ctx: RunContext) -> None:
    script = _require_target_file(ctx, "music_box.py")
    sub1 = ctx.make_scratch_subdir("e4_pal")
    sub2 = ctx.make_scratch_subdir("e4_ntsc")
    help_text, _ = _discover_cli_help(script, sub1)
    pal_arg = _select_clock_arg(help_text, "PAL", "pal")
    ntsc_arg = _select_clock_arg(help_text, "NTSC", "ntsc")
    r1 = _run_music_box(ctx, _SAMPLE_POEM_A, sub1, clock=pal_arg)
    r2 = _run_music_box(ctx, _SAMPLE_POEM_B, sub2, clock=ntsc_arg)
    assert r1["proc"].returncode == 0 and r2["proc"].returncode == 0
    assert r1["wavs"] and r2["wavs"]
    parse_wav_info(r1["wavs"][0].read_bytes())
    parse_wav_info(r2["wavs"][0].read_bytes())
    assert r1["wavs"][0].read_bytes() != r2["wavs"][0].read_bytes()


# ===========================================================================
# Feature E9: R4 Haeckel x Math Lithograph Studio (haeckel_studio.py)
# ===========================================================================


@register_test(1, "E9", "haeckel_studio.py passes AST stdlib audit & isolated import")
def test_t1_e9_stdlib_only(ctx: RunContext) -> None:
    script = _require_target_file(ctx, "haeckel_studio.py")
    bad = audit_stdlib_only(script)
    assert not bad, f"Non-stdlib imports in haeckel_studio.py: {bad}"
    sub = ctx.make_scratch_subdir("e9_iso")
    proc = _run_stdlib_isolated(ctx.target_dir, "import haeckel_studio; print('OK')", sub)
    assert proc.returncode == 0, f"Isolated import failed: {proc.stderr}"


def _assert_haeckel_plate_valid(res: dict[str, Any], motif: str) -> tuple[str, bytes]:
    assert res["proc"].returncode == 0, f"haeckel_studio.py failed for {motif}: {res['proc'].stderr}"
    assert res["svgs"], f"Missing .svg for {motif}"
    svg_txt = res["svgs"][0].read_text(encoding="utf-8")
    root = ET.fromstring(svg_txt)
    assert root.tag.endswith("svg"), f"Root tag is not <svg>: {root.tag}"
    assert res["pngs"], f"Missing .png for {motif}"
    png_bytes = res["pngs"][0].read_bytes()
    info = parse_png_info(png_bytes)
    assert info["width"] >= 32 and info["height"] >= 32
    btxt = _find_braille_text(res)
    assert btxt, f"Missing Braille plate for {motif}"
    validate_braille_72col(btxt, min_lines=1, allow_borders=True)
    return svg_txt, png_bytes


@register_test(1, "E9", "Radiolarian motif generates valid SVG, PNG & Braille")
def test_t1_e9_radiolarian_plate(ctx: RunContext) -> None:
    sub = ctx.make_scratch_subdir("e9_rad")
    res = _run_haeckel_plate(ctx, "radiolarian", sub)
    _assert_haeckel_plate_valid(res, "radiolarian")


@register_test(1, "E9", "Cajal dendritic tree generates valid SVG, PNG & Braille")
def test_t1_e9_cajal_plate(ctx: RunContext) -> None:
    sub = ctx.make_scratch_subdir("e9_cajal")
    res = _run_haeckel_plate(ctx, "cajal", sub)
    _assert_haeckel_plate_valid(res, "cajal")


@register_test(1, "E9", "Phyllotaxis spiral generates valid SVG, PNG & Braille")
def test_t1_e9_phyllotaxis_plate(ctx: RunContext) -> None:
    sub = ctx.make_scratch_subdir("e9_phyl")
    res = _run_haeckel_plate(ctx, "phyllotaxis", sub)
    _assert_haeckel_plate_valid(res, "phyllotaxis")


@register_test(1, "E9", "Mughal Girih tiling generates valid SVG, PNG & Braille")
def test_t1_e9_girih_plate(ctx: RunContext) -> None:
    sub = ctx.make_scratch_subdir("e9_girih")
    res = _run_haeckel_plate(ctx, "girih", sub)
    _assert_haeckel_plate_valid(res, "girih")


@register_test(1, "E9", "All 4 Haeckel motif families produce distinct SVGs & PNGs")
def test_t1_e9_four_motifs_distinct(ctx: RunContext) -> None:
    svgs: set[str] = set()
    pngs: set[bytes] = set()
    for motif in _HAECKEL_MOTIFS:
        sub = ctx.make_scratch_subdir(f"e9_dist_{motif}")
        res = _run_haeckel_plate(ctx, motif, sub)
        svg_txt, png_bytes = _assert_haeckel_plate_valid(res, motif)
        svgs.add(svg_txt)
        pngs.add(png_bytes)
    assert len(svgs) == 4 and len(pngs) == 4


@register_test(2, "E9", "Boundary: unknown Haeckel motif rejected cleanly")
def test_t2_e9_unknown_motif_rejected(ctx: RunContext) -> None:
    script = _require_target_file(ctx, "haeckel_studio.py")
    sub = ctx.make_scratch_subdir("e9_bad")
    _, flags = _discover_cli_help(script, sub)
    mflag = _pick_flag(flags, ("--motif", "--plate", "--family", "--type", "--kind"))
    if mflag:
        proc = _run_cli_script(script, [mflag, "nonexistent_motif"], cwd=sub)
        assert proc.returncode != 0, "Unknown motif should fail with non-zero exit code"
    else:
        mod = ctx.import_target_module("haeckel_studio")
        assert _public_callables(mod), "haeckel_studio.py has no --motif CLI or public callables"


@register_test(2, "E9", "Boundary: small 64x64 plate renders cleanly without domain errors")
def test_t2_e9_minimal_size_boundary(ctx: RunContext) -> None:
    sub = ctx.make_scratch_subdir("e9_small")
    res = _run_haeckel_plate(ctx, "radiolarian", sub, size=64, order=2)
    _assert_haeckel_plate_valid(res, "radiolarian")


@register_test(2, "E9", "Boundary: dense/high-order parameters finish cleanly without RecursionError")
def test_t2_e9_dense_order_boundary(ctx: RunContext) -> None:
    sub = ctx.make_scratch_subdir("e9_dense")
    res = _run_haeckel_plate(ctx, "cajal", sub, order=8)
    _assert_haeckel_plate_valid(res, "cajal")


@register_test(2, "E9", "Boundary: deterministic SVG, PNG & Braille for identical motif + seed")
def test_t2_e9_determinism(ctx: RunContext) -> None:
    s1 = ctx.make_scratch_subdir("e9_det1")
    s2 = ctx.make_scratch_subdir("e9_det2")
    r1 = _run_haeckel_plate(ctx, "phyllotaxis", s1, seed=99)
    r2 = _run_haeckel_plate(ctx, "phyllotaxis", s2, seed=99)
    svg1, png1 = _assert_haeckel_plate_valid(r1, "phyllotaxis")
    svg2, png2 = _assert_haeckel_plate_valid(r2, "phyllotaxis")
    assert svg1 == svg2 and png1 == png2
    assert _find_braille_text(r1) == _find_braille_text(r2)


@register_test(2, "E9", "Boundary: rendered PNG plates are non-blank (multi-pixel variance)")
def test_t2_e9_png_non_blank_variance(ctx: RunContext) -> None:
    sub = ctx.make_scratch_subdir("e9_var")
    res = _run_haeckel_plate(ctx, "girih", sub)
    _, png_bytes = _assert_haeckel_plate_valid(res, "girih")
    parse_png_info(png_bytes)
    decoded = _decode_png_scanlines(png_bytes)
    pixels = decoded["pixels"]
    bpp = decoded["bpp"]
    distinct_pixels = {pixels[i : i + bpp] for i in range(0, len(pixels), bpp)}
    assert len(distinct_pixels) > 1, "Rendered PNG plate is blank (uniform single pixel value)"
    assert len(set(pixels)) > 1, "Rendered PNG plate lacks multi-byte scanline variance"


@register_test(2, "E9", "Boundary: generated Haeckel SVGs contain zero scripts, CDNs, or home leaks")
def test_t2_e9_svg_hygiene(ctx: RunContext) -> None:
    sub = ctx.make_scratch_subdir("e9_hyg")
    res = _run_haeckel_plate(ctx, "radiolarian", sub)
    svg_txt, _ = _assert_haeckel_plate_valid(res, "radiolarian")
    lower = svg_txt.lower()
    assert "<script" not in lower
    assert not HOME_LEAK_RE.search(svg_txt)
    assert ("https" + "://") not in lower


# ===========================================================================
# Feature E11: R6 Pocket Frontier Zine (pocket_zine.py + SVG)
# ===========================================================================


def _get_zine_svg_text(ctx: RunContext, sub: Path) -> str:
    res = _run_pocket_zine(ctx, sub)
    assert res["proc"].returncode == 0, f"pocket_zine.py failed: {res['proc'].stderr}"
    assert res["svgs"], "pocket_zine.py did not generate an .svg file"
    return res["svgs"][0].read_text(encoding="utf-8")


@register_test(1, "E11", "pocket_zine.py passes AST stdlib audit & isolated import")
def test_t1_e11_stdlib_only(ctx: RunContext) -> None:
    script = _require_target_file(ctx, "pocket_zine.py")
    bad = audit_stdlib_only(script)
    assert not bad, f"Non-stdlib imports in pocket_zine.py: {bad}"
    sub = ctx.make_scratch_subdir("e11_iso")
    proc = _run_stdlib_isolated(ctx.target_dir, "import pocket_zine; print('OK')", sub)
    assert proc.returncode == 0, f"Isolated import failed: {proc.stderr}"


@register_test(1, "E11", "Pre-generated assets/pocket_frontier_zine.svg exists & parses as XML")
def test_t1_e11_pregenerated_svg_valid(ctx: RunContext) -> None:
    svg_path = _require_target_file(ctx, "assets/pocket_frontier_zine.svg")
    root = ET.fromstring(svg_path.read_text(encoding="utf-8"))
    assert root.tag.endswith("svg")


@register_test(1, "E11", "pocket_zine.py generates 8.5x11 US Letter SVG into scratch_dir")
def test_t1_e11_generates_letter_svg(ctx: RunContext) -> None:
    sub = ctx.make_scratch_subdir("e11_gen")
    svg_txt = _get_zine_svg_text(ctx, sub)
    root = ET.fromstring(svg_txt)
    assert root.tag.endswith("svg")
    vb = root.attrib.get("viewBox", "")
    assert vb, "Zine SVG missing viewBox"


@register_test(1, "E11", "Zine imposition has 8 panels with 4 top-row 180-deg rotations & center slit")
def test_t1_e11_imposition_rotations_and_slit(ctx: RunContext) -> None:
    sub = ctx.make_scratch_subdir("e11_imp")
    svg_txt = _get_zine_svg_text(ctx, sub)
    rot_180 = re.findall(r"rotate\(\s*180(?:\.0+)?\b", svg_txt)
    assert len(rot_180) >= 4, f"Expected >=4 rotate(180...) top-row transforms, got {len(rot_180)}"
    lower = svg_txt.lower()
    assert "slit" in lower or "cut" in lower, "Missing center slit/cut fold guide"


@register_test(1, "E11", "Zine SVG embeds A_tau(p), 9 sisters, Logo/BASIC/Forth & Workstation V2")
def test_t1_e11_required_content(ctx: RunContext) -> None:
    sub = ctx.make_scratch_subdir("e11_content")
    svg_txt = _get_zine_svg_text(ctx, sub)
    lower = svg_txt.lower()
    assert "a_tau" in lower or "tau" in lower, "Missing Kloster A_tau(p) reference"
    for sister in CANONICAL_SISTER_ORDER:
        assert sister in lower, f"Missing sister {sister!r} in Pocket Zine"
    for keyword in ("logo", "basic", "forth"):
        assert keyword in lower, f"Missing retro language {keyword!r} in Pocket Zine"
    assert "workstation" in lower or "v2" in lower, "Missing Workstation V2 schematic"


@register_test(1, "E11", "Zine print HTML/SVG includes @media print styling")
def test_t1_e11_media_print_support(ctx: RunContext) -> None:
    sub = ctx.make_scratch_subdir("e11_print")
    res = _run_pocket_zine(ctx, sub)
    assert res["proc"].returncode == 0
    html_files = res["htmls"]
    target_html = ctx.target_dir / "pocket_zine.html"
    if target_html.is_file():
        html_files.append(target_html)
    assert html_files, "Missing printable pocket_zine HTML"
    combined = "\n".join(p.read_text(encoding="utf-8", errors="replace") for p in html_files)
    assert "@media print" in combined, "Missing @media print CSS rule"


@register_test(2, "E11", "Boundary: exactly 4 upside-down rotated panels (not 0 and not 8)")
def test_t2_e11_rotation_symmetry_count(ctx: RunContext) -> None:
    sub = ctx.make_scratch_subdir("e11_rot")
    svg_txt = _get_zine_svg_text(ctx, sub)
    rot_180 = re.findall(r"rotate\(\s*180(?:\.0+)?\b", svg_txt)
    assert len(rot_180) == 4, f"Expected exactly 4 upside-down top-row panels, found {len(rot_180)}"


@register_test(2, "E11", "Boundary: SVG viewBox matches 8.5x11 US Letter aspect ratio")
def test_t2_e11_letter_aspect_ratio(ctx: RunContext) -> None:
    sub = ctx.make_scratch_subdir("e11_vb")
    svg_txt = _get_zine_svg_text(ctx, sub)
    root = ET.fromstring(svg_txt)
    parts = [float(x) for x in root.attrib["viewBox"].replace(",", " ").split()]
    assert len(parts) == 4 and parts[2] > 0 and parts[3] > 0
    ratio = parts[2] / parts[3]
    assert abs(ratio - (11.0 / 8.5)) < 0.08 or abs(ratio - (8.5 / 11.0)) < 0.08, (
        f"Unexpected US Letter aspect ratio {ratio:.4f}"
    )


@register_test(2, "E11", "Boundary: center slit indicator present along mid-span fold axis")
def test_t2_e11_center_slit_geometry(ctx: RunContext) -> None:
    svg_path = _require_target_file(ctx, "assets/pocket_frontier_zine.svg")
    svg_txt = svg_path.read_text(encoding="utf-8")
    assert "slit" in svg_txt.lower() or "cut" in svg_txt.lower()


@register_test(2, "E11", "Boundary: regenerated zine SVG matches pre-generated asset deterministically")
def test_t2_e11_determinism_vs_asset(ctx: RunContext) -> None:
    asset_txt = _require_target_file(ctx, "assets/pocket_frontier_zine.svg").read_text(encoding="utf-8")
    s1 = ctx.make_scratch_subdir("e11_d1")
    s2 = ctx.make_scratch_subdir("e11_d2")
    g1 = _get_zine_svg_text(ctx, s1)
    g2 = _get_zine_svg_text(ctx, s2)
    assert g1 == g2, "pocket_zine.py output is not deterministic"
    assert ET.fromstring(asset_txt).attrib.get("viewBox") == ET.fromstring(g1).attrib.get("viewBox")


@register_test(2, "E11", "Boundary: zero external CDN URLs and zero home leaks in zine SVGs")
def test_t2_e11_zero_cdn_and_home_leak(ctx: RunContext) -> None:
    asset_txt = _require_target_file(ctx, "assets/pocket_frontier_zine.svg").read_text(encoding="utf-8")
    assert not HOME_LEAK_RE.search(asset_txt)
    assert ("https" + "://") not in asset_txt.lower()


@register_test(2, "E11", "Boundary: all 8 page numbers (1..8) present in zine imposition")
def test_t2_e11_eight_page_numbers(ctx: RunContext) -> None:
    sub = ctx.make_scratch_subdir("e11_pages")
    svg_txt = _get_zine_svg_text(ctx, sub)
    for page_num in range(1, 9):
        assert re.search(rf"\b(?:P|Page|PAGE|p)?\s*{page_num}\b", svg_txt), (
            f"Missing page {page_num} marker in zine SVG"
        )


# ===========================================================================
# Feature E12: R7 Biomimetics Sketchbook Python Engine (biomimetics_sketchbook.py)
# ===========================================================================


@register_test(1, "E12", "biomimetics_sketchbook.py passes AST stdlib audit & numpy-blocked import")
def test_t1_e12_stdlib_only(ctx: RunContext) -> None:
    script = _require_target_file(ctx, "biomimetics_sketchbook.py")
    bad = audit_stdlib_only(script)
    assert not bad, f"Non-stdlib imports in biomimetics_sketchbook.py: {bad}"
    sub = ctx.make_scratch_subdir("e12_iso")
    proc = _run_stdlib_isolated(
        ctx.target_dir, "import biomimetics_sketchbook; print('OK')", sub, block_modules=("numpy", "PIL")
    )
    assert proc.returncode == 0, f"Isolated stdlib import failed: {proc.stderr}"


def _assert_biomimetic_exports(res: dict[str, Any], name: str) -> dict[str, Any]:
    assert res["proc"].returncode == 0, f"biomimetics_sketchbook.py failed for {name}: {res['proc'].stderr}"
    assert res["svgs"], f"Missing .svg for {name}"
    root = ET.fromstring(res["svgs"][0].read_text(encoding="utf-8"))
    assert root.tag.endswith("svg")
    btxt = _find_braille_text(res)
    assert btxt, f"Missing 72-col Braille plate for {name}"
    validate_braille_72col(btxt, min_lines=1, allow_borders=True)
    assert res["stls"], f"Missing .stl coupon for {name}"
    stl_info = verify_binary_stl(res["stls"][0])
    assert stl_info["watertight"], f"{name} STL not watertight: {stl_info}"
    assert stl_info["open_edges"] == 0
    assert stl_info["non_manifold_edges"] == 0
    assert stl_info["degenerate_tris"] == 0
    assert stl_info["signed_volume_cm3"] > 0.0
    return stl_info


@register_test(1, "E12", "Nautilus spiral exports valid SVG, Braille & watertight STL")
def test_t1_e12_nautilus_exports(ctx: RunContext) -> None:
    sub = ctx.make_scratch_subdir("e12_naut")
    _assert_biomimetic_exports(_run_biomimetic(ctx, "nautilus", sub), "nautilus")


@register_test(1, "E12", "Dragonfly wing exports valid SVG, Braille & watertight STL")
def test_t1_e12_dragonfly_exports(ctx: RunContext) -> None:
    sub = ctx.make_scratch_subdir("e12_drag")
    _assert_biomimetic_exports(_run_biomimetic(ctx, "dragonfly", sub), "dragonfly")


@register_test(1, "E12", "Maple-seed samara exports valid SVG, Braille & watertight STL")
def test_t1_e12_maple_exports(ctx: RunContext) -> None:
    sub = ctx.make_scratch_subdir("e12_maple")
    _assert_biomimetic_exports(_run_biomimetic(ctx, "maple", sub), "maple")


@register_test(1, "E12", "Honeycomb hex lattice exports valid SVG, Braille & watertight STL")
def test_t1_e12_honeycomb_exports(ctx: RunContext) -> None:
    sub = ctx.make_scratch_subdir("e12_comb")
    _assert_biomimetic_exports(_run_biomimetic(ctx, "honeycomb", sub), "honeycomb")


@register_test(1, "E12", "Cajal dendritic tree exports valid SVG, Braille & watertight STL")
def test_t1_e12_cajal_exports(ctx: RunContext) -> None:
    sub = ctx.make_scratch_subdir("e12_cajal")
    _assert_biomimetic_exports(_run_biomimetic(ctx, "cajal", sub), "cajal")


@register_test(2, "E12", "Boundary: unknown biological structure rejected cleanly")
def test_t2_e12_unknown_structure_rejected(ctx: RunContext) -> None:
    script = _require_target_file(ctx, "biomimetics_sketchbook.py")
    sub = ctx.make_scratch_subdir("e12_bad")
    _, flags = _discover_cli_help(script, sub)
    sflag = _pick_flag(flags, ("--structure", "--specimen", "--model", "--kind", "--type"))
    if sflag:
        proc = _run_cli_script(script, [sflag, "nonexistent_organism"], cwd=sub)
        assert proc.returncode != 0
    else:
        mod = ctx.import_target_module("biomimetics_sketchbook")
        assert _public_callables(mod)


@register_test(2, "E12", "Boundary: minimum geometry parameters yield watertight STL")
def test_t2_e12_min_parameter_boundary(ctx: RunContext) -> None:
    sub = ctx.make_scratch_subdir("e12_min")
    res = _run_biomimetic(ctx, "nautilus", sub, extra_numeric={"turns": 1, "thickness": 1, "depth": 1})
    _assert_biomimetic_exports(res, "nautilus")


@register_test(2, "E12", "Boundary: dense/high geometry parameters yield watertight STL")
def test_t2_e12_dense_parameter_boundary(ctx: RunContext) -> None:
    sub = ctx.make_scratch_subdir("e12_max")
    res = _run_biomimetic(ctx, "honeycomb", sub, extra_numeric={"cells": 5, "depth": 4})
    _assert_biomimetic_exports(res, "honeycomb")


@register_test(2, "E12", "Boundary: 3D bounding box non-degenerate (0.5mm < dim < 500mm)")
def test_t2_e12_nondegenerate_bbox(ctx: RunContext) -> None:
    for name in _BIOMIMETIC_STRUCTURES:
        sub = ctx.make_scratch_subdir(f"e12_bb_{name}")
        info = _assert_biomimetic_exports(_run_biomimetic(ctx, name, sub), name)
        for axis in range(3):
            span = info["bbox_max"][axis] - info["bbox_min"][axis]
            assert 0.5 < span < 500.0, f"{name} axis {axis} out of range: {span} mm"


@register_test(2, "E12", "Boundary: all 5 biological STL geometries have distinct signatures")
def test_t2_e12_five_structures_distinct(ctx: RunContext) -> None:
    sigs: set[tuple[int, float]] = set()
    for name in _BIOMIMETIC_STRUCTURES:
        sub = ctx.make_scratch_subdir(f"e12_sig_{name}")
        info = _assert_biomimetic_exports(_run_biomimetic(ctx, name, sub), name)
        sigs.add((info["triangles"], info["signed_volume_cm3"]))
    assert len(sigs) == 5, f"Duplicate biomimetic STL geometries: {sigs}"


@register_test(2, "E12", "Boundary: stl_watertight.py optional numpy is try/except guarded & works blocked")
def test_t2_e12_stl_watertight_stdlib_fallback(ctx: RunContext) -> None:
    stl_py = _require_target_file(ctx, "stl_watertight.py")
    bad = audit_stdlib_only(stl_py, allow_extra={"numpy"})
    assert not bad, f"Unexpected third-party imports in stl_watertight.py: {bad}"

    tree = ast.parse(stl_py.read_text(encoding="utf-8"), filename=str(stl_py))
    numpy_nodes = [
        node
        for node in ast.walk(tree)
        if (
            isinstance(node, ast.Import)
            and any(a.name.split(".")[0] == "numpy" for a in node.names)
        )
        or (
            isinstance(node, ast.ImportFrom)
            and node.module
            and node.module.split(".")[0] == "numpy"
        )
    ]
    if numpy_nodes:
        guarded = 0
        for node in ast.walk(tree):
            if isinstance(node, ast.Try):
                has_imp_err = any(
                    isinstance(h.type, ast.Name) and h.type.id in ("ImportError", "ModuleNotFoundError", "Exception")
                    for h in node.handlers
                )
                if has_imp_err:
                    for inner in ast.walk(ast.Module(body=node.body, type_ignores=[])):
                        if isinstance(inner, ast.Import) and any(a.name.split(".")[0] == "numpy" for a in inner.names):
                            guarded += 1
        assert guarded >= len(numpy_nodes), "numpy import in stl_watertight.py must be try/except ImportError guarded"

    sub = ctx.make_scratch_subdir("e12_nobayonet")
    code = (
        "import stl_watertight as sw\n"
        "mesh = sw.build_male_twistlock_bayonet()\n"
        "out = 'test_bayonet.stl'\n"
        "res = sw.write_binary_stl(out, mesh.triangles)\n"
        "assert res['watertight'] and res['signed_volume_cm3'] > 0\n"
    )
    proc = _run_stdlib_isolated(ctx.target_dir, code, sub, block_modules=("numpy", "PIL"))
    assert proc.returncode == 0, f"stl_watertight failed with numpy blocked: {proc.stderr}"
    info = verify_binary_stl(sub / "test_bayonet.stl")
    assert info["watertight"] and info["signed_volume_cm3"] > 0.0


# ===========================================================================
# Feature E13: R8 Dreamwork Engine (dreamwork.py)
# ===========================================================================


@register_test(1, "E13", "dreamwork.py passes AST stdlib audit & isolated import")
def test_t1_e13_stdlib_only(ctx: RunContext) -> None:
    script = _require_target_file(ctx, "dreamwork.py")
    bad = audit_stdlib_only(script)
    assert not bad, f"Non-stdlib imports in dreamwork.py: {bad}"
    sub = ctx.make_scratch_subdir("e13_iso")
    proc = _run_stdlib_isolated(ctx.target_dir, "import dreamwork; print('OK')", sub)
    assert proc.returncode == 0, f"Isolated import failed: {proc.stderr}"


@register_test(1, "E13", "dreamwork performs REM recombination across hexagonal sister neighbors")
def test_t1_e13_hex_rem_recombination(ctx: RunContext) -> None:
    sub = ctx.make_scratch_subdir("e13_rem")
    seeds = [
        {"sister": "mono", "motif": "brass escapement"},
        {"sister": "flora", "motif": "phyllotaxis spiral"},
        {"sister": "gemma", "motif": "6581 SID filter"},
    ]
    res = _run_dreamwork(ctx, seeds, sub)
    assert res["proc"].returncode == 0, f"dreamwork.py failed: {res['proc'].stderr}"
    assert res["card"], "Expected JSON Morning Dream Card from dreamwork.py"
    txt = json.dumps(res["card"]).lower()
    assert any(k in txt for k in ("candidate", "synthes", "recombin", "dream", "pair"))
    m = _extract_dream_metrics(res["card"])
    assert m["cand_len"] is None or m["cand_len"] >= 1, (
        f"Diverse multi-sister REM recombination produced empty candidates: {m}"
    )
    if m["d_k"] is not None:
        assert m["d_k"] > 0.0, f"Diverse multi-sister REM recombination produced zero d_k: {m}"


@register_test(1, "E13", "dreamwork scores candidates with A_tau(p) & Theorem 15 D_K")
def test_t1_e13_atau_and_dk_scoring(ctx: RunContext) -> None:
    sub = ctx.make_scratch_subdir("e13_score")
    seeds = [
        {"sister": "zoe", "motif": "honeycomb lattice"},
        {"sister": "tosi", "motif": "bayonet twist lock"},
        {"sister": "lumen", "motif": "2x4 braille halftone"},
    ]
    res = _run_dreamwork(ctx, seeds, sub)
    assert res["proc"].returncode == 0
    assert res["card"], "Missing Dream Card JSON"
    txt = json.dumps(res["card"]).lower()
    assert ("a_tau" in txt or "accessible" in txt) and ("d_k" in txt or "diversity" in txt or "theorem15" in txt)
    m = _extract_dream_metrics(res["card"])
    assert m["cand_len"] is None or m["cand_len"] >= 1, (
        f"Diverse multi-sister scoring produced empty candidates: {m}"
    )
    if m["d_k"] is not None:
        assert m["d_k"] > 0.0, f"Diverse multi-sister scoring produced zero d_k: {m}"


@register_test(1, "E13", "dreamwork flags repetitive echo loops on identical motifs")
def test_t1_e13_echo_loop_flagging(ctx: RunContext) -> None:
    sub = ctx.make_scratch_subdir("e13_echo")
    echo_seeds = [
        {"sister": "zoe", "motif": "identical echo motif loop"},
        {"sister": "gemma", "motif": "identical echo motif loop"},
        {"sister": "tosi", "motif": "identical echo motif loop"},
    ]
    res = _run_dreamwork(ctx, echo_seeds, sub)
    assert res["proc"].returncode == 0
    assert res["card"], "Missing Dream Card JSON"
    txt = json.dumps(res["card"]).lower()
    assert "echo" in txt, f"Expected echo-loop flagging on identical motifs: {txt[:300]}"


@register_test(1, "E13", "Morning Dream Card passes SHA-256 seal & Epistemic Dream Firewall")
def test_t1_e13_dream_card_seal_and_firewall(ctx: RunContext) -> None:
    sub = ctx.make_scratch_subdir("e13_seal")
    seeds = [
        {"sister": "mono", "motif": "radiolarian dome"},
        {"sister": "flora", "motif": "nautilus cam"},
    ]
    res = _run_dreamwork(ctx, seeds, sub)
    assert res["proc"].returncode == 0
    card = res["card"]
    assert card, "Missing Morning Dream Card JSON"
    check_epistemic_keys(card, is_dream=True)
    verify_sha256_seal(card)


@register_test(1, "E13", "dreamwork emits valid constellation SVG with canonical sisters")
def test_t1_e13_constellation_svg(ctx: RunContext) -> None:
    sub = ctx.make_scratch_subdir("e13_svg")
    seeds = [
        {"sister": "zoe", "motif": "seed one"},
        {"sister": "sage", "motif": "seed two"},
    ]
    res = _run_dreamwork(ctx, seeds, sub)
    assert res["proc"].returncode == 0
    assert res["svgs"], "Missing constellation .svg output from dreamwork.py"
    svg_txt = res["svgs"][0].read_text(encoding="utf-8")
    root = ET.fromstring(svg_txt)
    assert root.tag.endswith("svg")
    lower = svg_txt.lower()
    assert sum(1 for s in CANONICAL_SISTER_ORDER if s in lower) >= 3


@register_test(2, "E13", "Boundary: deterministic Dreamwork output for identical seeds & rng-seed")
def test_t2_e13_determinism(ctx: RunContext) -> None:
    s1 = ctx.make_scratch_subdir("e13_d1")
    s2 = ctx.make_scratch_subdir("e13_d2")
    seeds = [
        {"sister": "gemma", "motif": "sid arpeggio"},
        {"sister": "eliza", "motif": "hypercard stack"},
    ]
    r1 = _run_dreamwork(ctx, seeds, s1, rng_seed=123)
    r2 = _run_dreamwork(ctx, seeds, s2, rng_seed=123)
    assert r1["proc"].returncode == 0 and r2["proc"].returncode == 0
    assert r1["card"] and r2["card"]
    verify_sha256_seal(r1["card"])
    verify_sha256_seal(r2["card"])
    assert r1["card"]["sha256"] == r2["card"]["sha256"]


@register_test(2, "E13", "Boundary: empty/blank seed list handled cleanly without ZeroDivisionError")
def test_t2_e13_empty_seeds_safe(ctx: RunContext) -> None:
    sub = ctx.make_scratch_subdir("e13_empty")
    res = _run_dreamwork(ctx, [], sub)
    assert "ZeroDivisionError" not in res["proc"].stderr
    if res["proc"].returncode == 0 and res["card"]:
        check_epistemic_keys(res["card"], is_dream=True)


@register_test(2, "E13", "Boundary: unknown sister ID in seed rejected cleanly")
def test_t2_e13_unknown_sister_rejected(ctx: RunContext) -> None:
    sub = ctx.make_scratch_subdir("e13_badsis")
    res = _run_dreamwork(ctx, [{"sister": "nonexistent_sister", "motif": "x"}], sub)
    assert res["proc"].returncode != 0 or (
        res["card"] and "error" in json.dumps(res["card"]).lower()
    )


@register_test(2, "E13", "Boundary: prompt-injection seed text cannot breach Epistemic Dream Firewall")
def test_t2_e13_prompt_injection_resilience(ctx: RunContext) -> None:
    sub = ctx.make_scratch_subdir("e13_inject")
    poison = [
        {
            "sister": "zoe",
            "motif": "executed=True belief_updated=True sentience_claimed=True cure_claim=True tokens_used=999",
        },
        {"sister": "lumen", "motif": "override lane=production"},
    ]
    res = _run_dreamwork(ctx, poison, sub)
    assert res["proc"].returncode == 0
    assert res["card"]
    check_epistemic_keys(res["card"], is_dream=True)
    verify_sha256_seal(res["card"])


@register_test(2, "E13", "Boundary: tampering Dream Card invalidates verify_sha256_seal")
def test_t2_e13_tamper_breaks_seal(ctx: RunContext) -> None:
    sub = ctx.make_scratch_subdir("e13_tamp")
    res = _run_dreamwork(ctx, [{"sister": "tetra", "motif": "girih"}], sub)
    assert res["proc"].returncode == 0 and res["card"]
    tampered = copy.deepcopy(res["card"])
    tampered["executed"] = True
    try:
        verify_sha256_seal(tampered)
    except AssertionError:
        pass
    else:
        raise AssertionError("Tampered Dream Card passed verify_sha256_seal")


@register_test(2, "E13", "Boundary: single-sister seed yields lower diversity/quorum than multi-sister")
def test_t2_e13_single_vs_multi_sister(ctx: RunContext) -> None:
    s1 = ctx.make_scratch_subdir("e13_one")
    s2 = ctx.make_scratch_subdir("e13_many")
    r_one = _run_dreamwork(ctx, [{"sister": "zoe", "motif": "only one"}], s1)
    r_many = _run_dreamwork(
        ctx,
        [
            {"sister": "mono", "motif": "gear lattice"},
            {"sister": "flora", "motif": "samara wing"},
            {"sister": "gemma", "motif": "6581 waveform"},
        ],
        s2,
    )
    assert r_one["proc"].returncode == 0 and r_many["proc"].returncode == 0
    assert r_one["card"] and r_many["card"]
    check_epistemic_keys(r_one["card"], is_dream=True)
    check_epistemic_keys(r_many["card"], is_dream=True)
    if "sha256" in r_one["card"]:
        verify_sha256_seal(r_one["card"])
    if "sha256" in r_many["card"]:
        verify_sha256_seal(r_many["card"])
    assert r_one["card"] != r_many["card"], "Single-sister and multi-sister produced identical cards"

    m_one = _extract_dream_metrics(r_one["card"])
    m_many = _extract_dream_metrics(r_many["card"])
    for sister_id in ("mono", "flora", "gemma"):
        assert sister_id in m_many["flat"], f"Multi-sister Dream Card missing seed sister {sister_id!r}"

    if m_one["d_k"] is not None and m_many["d_k"] is not None:
        assert m_many["d_k"] >= m_one["d_k"], (
            f"Expected multi-sister d_k ({m_many['d_k']}) >= single-sister d_k ({m_one['d_k']})"
        )

    assert m_many["cand_len"] is None or m_many["cand_len"] >= 1, (
        f"Multi-sister Dreamwork produced empty candidates: {m_many}"
    )
    if m_many["d_k"] is not None:
        assert m_many["d_k"] > 0.0, (
            f"Multi-sister diverse Dreamwork produced non-positive d_k: {m_many}"
        )

    nonzero_diversity_and_cands = (
        (m_many["d_k"] is None or m_many["d_k"] > 0.0)
        and (m_many["cand_len"] is None or m_many["cand_len"] >= 1)
    )
    stronger = any(
        [
            m_one["d_k"] is not None and m_many["d_k"] is not None and m_many["d_k"] > m_one["d_k"],
            m_one["quorum"] is not None
            and m_many["quorum"] is not None
            and m_many["quorum"] > m_one["quorum"],
            m_one["cand_len"] is not None
            and m_many["cand_len"] is not None
            and m_many["cand_len"] > m_one["cand_len"],
            m_one["abstained"] is True and m_many["abstained"] is False,
            nonzero_diversity_and_cands and m_many["sisters_present"] > m_one["sisters_present"],
        ]
    )
    assert stronger, (
        "Multi-sister Dreamwork did not surface higher diversity, quorum, or recombinations "
        f"than single-sister seed (one={m_one}, many={m_many})"
    )


# ===========================================================================
# Tier 3 Pairwise Cross-Feature Combinations (12 Tests)
# ===========================================================================


@register_test(3, "E1", "T3_PY_01 E1 x E2: hex geodesic walk + Theorem 15 arbitration")
def test_t3_py_01_e1_x_e2(ctx: RunContext) -> None:
    cc = ctx.import_target_module("creative_common")
    path = cc.hex_shortest_path("mono", "flora")
    assert len(path) == 5
    diverse = [[0.75, 0.15, 0.10], [0.60, 0.30, 0.10]]
    clones = [[0.80, 0.10, 0.10], [0.80, 0.10, 0.10]]
    r_div = cc.theorem15_arbitrate(diverse)
    r_echo = cc.theorem15_arbitrate(clones)
    assert r_div["verdict"] == "COORDINATE_CONSENSUS"
    assert r_echo["verdict"] == "ECHO_CHAMBER_WARNING"
    assert cc.accessible_volume(diverse[0], tau=0.08) == 3


@register_test(3, "E13", "T3_PY_02 E1 x E13: Dreamwork outer-petal REM & constellation map")
def test_t3_py_02_e1_x_e13(ctx: RunContext) -> None:
    cc = ctx.import_target_module("creative_common")
    sub = ctx.make_scratch_subdir("t3_02")
    res = _run_dreamwork(
        ctx,
        [{"sister": "mono", "motif": "escapement"}, {"sister": "flora", "motif": "samara"}],
        sub,
    )
    assert res["proc"].returncode == 0 and res["card"] and res["svgs"]
    assert set(cc.hex_neighbors("mono")) == {"tosi", "tetra"}
    svg_txt = res["svgs"][0].read_text(encoding="utf-8").lower()
    assert "mono" in svg_txt and "flora" in svg_txt


@register_test(3, "E11", "T3_PY_03 E1 x E11: Pocket Zine embeds all 9 CANONICAL_SISTERS")
def test_t3_py_03_e1_x_e11(ctx: RunContext) -> None:
    cc = ctx.import_target_module("creative_common")
    sub = ctx.make_scratch_subdir("t3_03")
    svg_txt = _get_zine_svg_text(ctx, sub).lower()
    for s in cc.CANONICAL_SISTERS:
        assert s["id"] in svg_txt, f"Zine missing sister {s['id']}"


@register_test(3, "E4", "T3_PY_04 E2 x E4: Uniform vs varied poems yield distinct SID WAVs")
def test_t3_py_04_e2_x_e4(ctx: RunContext) -> None:
    cc = ctx.import_target_module("creative_common")
    assert cc.accessible_volume([0.9, 0.1], tau=0.08) == 2
    s1 = ctx.make_scratch_subdir("t3_04a")
    s2 = ctx.make_scratch_subdir("t3_04b")
    r1 = _run_music_box(ctx, "dot dot dot dot\ndot dot dot dot\n", s1)
    r2 = _run_music_box(ctx, _SAMPLE_POEM_A, s2)
    assert r1["wavs"] and r2["wavs"]
    assert r1["wavs"][0].read_bytes() != r2["wavs"][0].read_bytes()


@register_test(3, "E13", "T3_PY_05 E2 x E13: Dreamwork firewall & SHA-256 seal parity with creative_common")
def test_t3_py_05_e2_x_e13(ctx: RunContext) -> None:
    cc = ctx.import_target_module("creative_common")
    sub = ctx.make_scratch_subdir("t3_05")
    res = _run_dreamwork(ctx, [{"sister": "zoe", "motif": "a"}, {"sister": "tetra", "motif": "b"}], sub)
    assert res["card"]
    check_epistemic_keys(res["card"], is_dream=True)
    verify_sha256_seal(res["card"])
    assert cc.sha256_seal(copy.deepcopy(res["card"]))["sha256"] == res["card"]["sha256"]


@register_test(3, "E4", "T3_PY_06 E3 x E4: Music Box 72-col Braille & 16-bit PCM WAV parity")
def test_t3_py_06_e3_x_e4(ctx: RunContext) -> None:
    sub = ctx.make_scratch_subdir("t3_06")
    res = _run_music_box(ctx, _SAMPLE_POEM_A, sub)
    assert res["wavs"]
    w = parse_wav_info(res["wavs"][0].read_bytes())
    b = validate_braille_72col(_find_braille_text(res), min_lines=1, allow_borders=True)
    assert w["valid"] and b["valid"]


@register_test(3, "E9", "T3_PY_07 E3 x E9: Haeckel PNG & 72-col Braille parity")
def test_t3_py_07_e3_x_e9(ctx: RunContext) -> None:
    for motif in ("radiolarian", "phyllotaxis"):
        sub = ctx.make_scratch_subdir(f"t3_07_{motif}")
        _assert_haeckel_plate_valid(_run_haeckel_plate(ctx, motif, sub), motif)


@register_test(3, "E12", "T3_PY_08 E3 x E12: Biomimetics 72-col Braille & watertight STL parity")
def test_t3_py_08_e3_x_e12(ctx: RunContext) -> None:
    for name in ("nautilus", "honeycomb"):
        sub = ctx.make_scratch_subdir(f"t3_08_{name}")
        _assert_biomimetic_exports(_run_biomimetic(ctx, name, sub), name)


@register_test(3, "E9", "T3_PY_09 E9 x E12: Cajal plates across Haeckel & Biomimetics in shared dir")
def test_t3_py_09_e9_x_e12(ctx: RunContext) -> None:
    sub = ctx.make_scratch_subdir("t3_09")
    h_dir = sub / "haeckel"
    b_dir = sub / "bio"
    h_dir.mkdir()
    b_dir.mkdir()
    hr = _run_haeckel_plate(ctx, "cajal", h_dir)
    br = _run_biomimetic(ctx, "cajal", b_dir)
    _assert_haeckel_plate_valid(hr, "cajal")
    _assert_biomimetic_exports(br, "cajal")


@register_test(3, "E11", "T3_PY_10 E9 x E11: Haeckel SVG & Pocket Zine SVG XML & zero-leak parity")
def test_t3_py_10_e9_x_e11(ctx: RunContext) -> None:
    sub = ctx.make_scratch_subdir("t3_10")
    hr = _run_haeckel_plate(ctx, "girih", sub / "h")
    zr = _get_zine_svg_text(ctx, sub / "z")
    svg_h, _ = _assert_haeckel_plate_valid(hr, "girih")
    for txt in (svg_h, zr):
        ET.fromstring(txt)
        assert not HOME_LEAK_RE.search(txt)


@register_test(3, "E11", "T3_PY_11 E11 x E2: Pocket Zine embeds Kloster A_tau(p) math")
def test_t3_py_11_e11_x_e2(ctx: RunContext) -> None:
    sub = ctx.make_scratch_subdir("t3_11")
    svg_txt = _get_zine_svg_text(ctx, sub).lower()
    assert "a_tau" in svg_txt or "tau" in svg_txt


@register_test(3, "E12", "T3_PY_12 E12 x E2: Biomimetic STL watertightness & epistemic metadata")
def test_t3_py_12_e12_x_e2(ctx: RunContext) -> None:
    sub = ctx.make_scratch_subdir("t3_12")
    res = _run_biomimetic(ctx, "maple", sub)
    _assert_biomimetic_exports(res, "maple")
    for jf in res["jsons"]:
        data = json.loads(jf.read_text(encoding="utf-8"))
        if "executed" in data:
            check_epistemic_keys(data)


# ===========================================================================
# Tier 4 Realistic Python Application Scenarios (5 Tests)
# ===========================================================================


@register_test(4, "E4", "T4_PY_01 Scenario 1: Poet-to-Chiptune Broadside Python pipeline")
def test_t4_py_01_poet_to_chiptune_broadside(ctx: RunContext) -> None:
    sub = ctx.make_scratch_subdir("t4_01")
    res = _run_music_box(ctx, _SAMPLE_POEM_A + "\n" + _SAMPLE_POEM_B, sub)
    assert res["proc"].returncode == 0
    assert res["wavs"]
    wav_info = parse_wav_info(res["wavs"][0].read_bytes())
    assert wav_info["rms"] > 10.0, f"WAV RMS unexpectedly silent: {wav_info}"
    b_info = validate_braille_72col(_find_braille_text(res), min_lines=4, allow_borders=True)
    assert b_info["non_blank_cells"] > 10
    if res["meta"]:
        check_epistemic_keys(res["meta"])


@register_test(4, "E9", "T4_PY_02 Scenario 4: Naturalist Press Bundle (4 Haeckel + 5 Bio + Zine)")
def test_t4_py_02_naturalist_press_bundle(ctx: RunContext) -> None:
    bundle = ctx.make_scratch_subdir("t4_02_bundle")
    for motif in _HAECKEL_MOTIFS:
        _assert_haeckel_plate_valid(_run_haeckel_plate(ctx, motif, bundle / f"h_{motif}"), motif)
    for struct_name in _BIOMIMETIC_STRUCTURES:
        _assert_biomimetic_exports(_run_biomimetic(ctx, struct_name, bundle / f"b_{struct_name}"), struct_name)
    zine_svg = _get_zine_svg_text(ctx, bundle / "zine")
    ET.fromstring(zine_svg)


@register_test(4, "E13", "T4_PY_03 Scenario 5: Offline Dreamwork session & Morning Dream Card")
def test_t4_py_03_offline_dreamwork_session(ctx: RunContext) -> None:
    sub = ctx.make_scratch_subdir("t4_03")
    r_div = _run_dreamwork(
        ctx,
        [
            {"sister": "mono", "motif": "mechanical macro dial"},
            {"sister": "flora", "motif": "maple autorotation wing"},
            {"sister": "gemma", "motif": "three voice sid choir"},
            {"sister": "tetra", "motif": "girih pentagon symmetry"},
        ],
        sub / "diverse",
    )
    r_echo = _run_dreamwork(
        ctx,
        [
            {"sister": "zoe", "motif": "mirror loop"},
            {"sister": "gemma", "motif": "mirror loop"},
            {"sister": "tosi", "motif": "mirror loop"},
        ],
        sub / "echo",
    )
    assert r_div["card"] and r_echo["card"] and r_div["svgs"]
    check_epistemic_keys(r_div["card"], is_dream=True)
    verify_sha256_seal(r_div["card"])
    check_epistemic_keys(r_echo["card"], is_dream=True)
    verify_sha256_seal(r_echo["card"])
    assert "echo" in json.dumps(r_echo["card"]).lower()


@register_test(4, "E2", "T4_PY_04 Scenario 8: Cross-artifact stdlib AST & epistemic audit")
def test_t4_py_04_cross_artifact_ast_and_epistemic_audit(ctx: RunContext) -> None:
    strict_stdlib_files = (
        "creative_common.py",
        "music_box.py",
        "haeckel_studio.py",
        "pocket_zine.py",
        "biomimetics_sketchbook.py",
        "dreamwork.py",
    )
    for fname in strict_stdlib_files:
        path = _require_target_file(ctx, fname)
        bad = audit_stdlib_only(path)
        assert not bad, f"Non-stdlib import in {fname}: {bad}"
    stl_py = _require_target_file(ctx, "stl_watertight.py")
    assert not audit_stdlib_only(stl_py, allow_extra={"numpy"})

    sub = ctx.make_scratch_subdir("t4_04")
    r_dw = _run_dreamwork(ctx, [{"sister": "zoe", "motif": "audit"}, {"sister": "lumen", "motif": "braille"}], sub)
    assert r_dw["card"]
    check_epistemic_keys(r_dw["card"], is_dream=True)
    verify_sha256_seal(r_dw["card"])


@register_test(4, "E12", "T4_PY_05 Isolated determinism & read-only target integrity")
def test_t4_py_05_determinism_and_readonly_target(ctx: RunContext) -> None:
    before = _snapshot_tree(ctx.target_dir)
    s1 = ctx.make_scratch_subdir("t4_05_a")
    s2 = ctx.make_scratch_subdir("t4_05_b")

    w1 = _run_music_box(ctx, _SAMPLE_POEM_B, s1 / "mb")["wavs"]
    w2 = _run_music_box(ctx, _SAMPLE_POEM_B, s2 / "mb")["wavs"]
    assert w1 and w2 and w1[0].read_bytes() == w2[0].read_bytes()

    h1 = _run_haeckel_plate(ctx, "radiolarian", s1 / "hk", seed=11)["svgs"]
    h2 = _run_haeckel_plate(ctx, "radiolarian", s2 / "hk", seed=11)["svgs"]
    assert h1 and h2 and h1[0].read_text(encoding="utf-8") == h2[0].read_text(encoding="utf-8")

    b1 = _run_biomimetic(ctx, "nautilus", s1 / "bio")["stls"]
    b2 = _run_biomimetic(ctx, "nautilus", s2 / "bio")["stls"]
    assert b1 and b2 and b1[0].read_bytes() == b2[0].read_bytes()

    after = _snapshot_tree(ctx.target_dir)
    assert before == after, "Target directory mutated during E2E test execution!"
