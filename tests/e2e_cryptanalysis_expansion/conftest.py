"""Opaque-box E2E fixtures, dual-mode pending helpers, offline guards, and R4 scanners."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
import hashlib
import importlib
import inspect
import json
import os
from pathlib import Path
import re
import shutil
import socket
import subprocess
import sys

sys.dont_write_bytecode = True
for _stale_cache in Path(__file__).resolve().parent.rglob("__pycache__"):
    shutil.rmtree(_stale_cache, ignore_errors=True)

from typing import Any, Callable, Iterator, TypeVar
import xml.etree.ElementTree as ET
import zipfile

from PIL import Image, ImageStat
import pytest

T = TypeVar("T")
_MISSING = object()
EM_DASH = "\u2014"


def _find_repo_root() -> Path:
    """Resolve repository root dynamically anchored on docs/CONSTITUTION.md and guiai-lab."""
    here = Path(__file__).resolve()
    for parent in here.parents:
        if (parent / "docs" / "CONSTITUTION.md").is_file() and (parent / "guiai-lab").is_dir():
            return parent
    raise RuntimeError(f"Unable to locate zoe_docs repository root from {here}")


REPO_ROOT: Path = _find_repo_root()
PYTHON_BIN: str = sys.executable

_PYTHONPATH_ENTRIES: tuple[str, ...] = (
    str(REPO_ROOT / "guiai-lab"),
    str(REPO_ROOT / "components" / "Zoe-Autonomy" / "src"),
)
for _entry in reversed(_PYTHONPATH_ENTRIES):
    while _entry in sys.path:
        sys.path.remove(_entry)
    sys.path.insert(0, _entry)

os.environ.setdefault("ZOE_ROOT", str(REPO_ROOT))
os.environ.setdefault("MPLBACKEND", "Agg")
os.environ["PYTHONDONTWRITEBYTECODE"] = "1"

BASE_HEAD_SHA: str = "f94c905f78353f31b9d532cbb8b55ba01a11830f"
EXPECTED_GIT_AUTHOR: str = "Nicholas Michael Kloster <" + "ablation@" + "nuclide-research.com>"

EXPANSION_EVIDENCE_DIR: Path = REPO_ROOT / "evidence" / "kloster-cryptanalysis-expansion"
EXPANSION_FIGURES_DIR: Path = EXPANSION_EVIDENCE_DIR / "figures"
EXPANSION_SLIDES_DIR: Path = EXPANSION_EVIDENCE_DIR / "slide_renders"
BASELINE_EVIDENCE_DIR: Path = REPO_ROOT / "evidence" / "kloster-cryptanalysis"
ORBIT_SUMS_PATH: Path = REPO_ROOT / "evidence" / "renaissance-orbit" / "SHA256SUMS.orbit"
PRES_SUMS_PATH: Path = REPO_ROOT / "research" / "presentations" / "SHA256SUMS.presentations"

PROTECTED_ZOE_HOME: Path = Path.home() / ".zoe"
PROTECTED_MONOREPO_DIR: Path = Path("/media").joinpath("cow" + "boy", "research", "zoe-monorepo")

EXPANSION_PLANNED_PATHS: tuple[str, ...] = (
    "guiai-lab/guiai/gem/kloster_experimental_cipher.py",
    "guiai-lab/guiai/gem/kloster_impossibility_bounds.py",
    "guiai-lab/guiai/gem/kloster_solvers_classical_stream.py",
    "guiai-lab/guiai/gem/kloster_solvers_block_pk_pq.py",
    "guiai-lab/guiai/gem/kloster_unified_observatory.py",
    "scripts/verify_kloster_experimental_cipher.py",
    "scripts/verify_kloster_all_family_solvers.py",
    "scripts/verify_unified_cryptanalysis_observatory.py",
    "scripts/render_cryptanalysis_expansion_visuals.py",
    "scripts/build_cryptanalysis_deck.py",
    "docs/KLOSTER-EXPERIMENTAL-CIPHER-SPEC.md",
    "docs/UNIFIED-CRYPTANALYSIS-TAXONOMY.md",
    "docs/zoe_cryptanalysis_observatory_expansion.pptx",
    "components/Zoe-Autonomy/tests/test_kloster_experimental_cipher.py",
    "components/Zoe-Autonomy/tests/test_kloster_all_family_solvers.py",
    "components/Zoe-Autonomy/tests/test_unified_cryptanalysis_observatory.py",
    "components/Zoe-Autonomy/tests/test_cryptanalysis_presentation_and_r4.py",
)


def allow_pending_mode() -> bool:
    """Return True only when concurrent-development mode ZOE_E2E_ALLOW_PENDING=1 is set."""
    return os.environ.get("ZOE_E2E_ALLOW_PENDING") == "1"


def _module_source_exists(module_path: str) -> bool:
    """Check whether a dotted module path already exists on disk under configured source roots."""
    parts = module_path.split(".")
    rel_py = Path(*parts).with_suffix(".py")
    rel_pkg = Path(*parts, "__init__.py")
    for root in (REPO_ROOT / "guiai-lab", REPO_ROOT / "components" / "Zoe-Autonomy" / "src"):
        if (root / rel_py).is_file() or (root / rel_pkg).is_file():
            return True
    return False


def require_expansion_module(
    module_path: str,
    symbol: str | None = None,
    *,
    milestone: str = "M1",
    req_id: str = "",
) -> Any:
    """Import an expansion module/symbol strictly once on disk, or skip under ZOE_E2E_ALLOW_PENDING=1."""
    tag = f"{milestone}:{req_id}" if req_id else milestone
    exists_on_disk = _module_source_exists(module_path)
    try:
        mod = importlib.import_module(module_path)
    except (ModuleNotFoundError, ImportError) as exc:
        if not exists_on_disk and allow_pending_mode():
            pytest.skip(f"[PENDING:{tag}] {module_path} not yet implemented")
        pytest.fail(f"[PENDING_M5_REQUIRED] Failed to import {module_path} ({tag}): {exc}")
    if symbol is None:
        return mod
    if not hasattr(mod, symbol):
        pytest.fail(f"[PENDING_M5_REQUIRED] Contract symbol {module_path}.{symbol} missing ({tag})")
    return getattr(mod, symbol)


def require_expansion_artifact(
    path: Path | str,
    *,
    milestone: str = "M4",
    req_id: str = "",
) -> Path:
    """Return an existing expansion artifact Path, or skip/fail per ZOE_E2E_ALLOW_PENDING."""
    p = Path(path)
    tag = f"{milestone}:{req_id}" if req_id else milestone
    if not p.exists():
        if allow_pending_mode():
            pytest.skip(f"[PENDING:{tag}] Missing artifact {p}")
        pytest.fail(f"[PENDING_M5_REQUIRED] Missing {milestone} artifact {p} ({tag})")
    return p


def _filter_kwargs(
    fn: Callable[..., Any],
    args: tuple[Any, ...],
    required_keys: Sequence[str],
    candidates: Mapping[str, Any],
) -> tuple[tuple[Any, ...], dict[str, Any]]:
    sig = inspect.signature(fn)
    params = list(sig.parameters.values())
    has_var_pos = any(p.kind == inspect.Parameter.VAR_POSITIONAL for p in params)
    has_var_kw = any(p.kind == inspect.Parameter.VAR_KEYWORD for p in params)
    pos_params = [
        p
        for p in params
        if p.kind in (inspect.Parameter.POSITIONAL_ONLY, inspect.Parameter.POSITIONAL_OR_KEYWORD)
    ]
    effective_args = args if has_var_pos else args[: len(pos_params)]
    bound_names = {p.name for p in pos_params[: len(effective_args)]}
    accepted = {
        p.name
        for p in params
        if p.kind in (inspect.Parameter.POSITIONAL_OR_KEYWORD, inspect.Parameter.KEYWORD_ONLY)
    }
    filtered = {
        k: v
        for k, v in candidates.items()
        if k not in bound_names and (has_var_kw or k in accepted)
    }
    fn_name = getattr(fn, "__qualname__", repr(fn))
    if candidates and not filtered and not has_var_kw and len(effective_args) == 0:
        raise TypeError(f"{fn_name} accepted none of kwargs {sorted(candidates)} (accepted: {sorted(accepted)})")
    if required_keys and not has_var_kw:
        missing = [k for k in required_keys if k not in filtered and k not in bound_names]
        if missing:
            raise TypeError(f"{fn_name} missing required kwargs {missing} (accepted: {sorted(accepted)})")
    return effective_args, filtered


def call_with_supported_kwargs(
    fn: Callable[..., T],
    *args: Any,
    _required_keys: Sequence[str] = (),
    **candidates: Any,
) -> T:
    """Invoke callable passing positional args and supported keyword arguments."""
    effective_args, filtered = _filter_kwargs(fn, args, _required_keys, candidates)
    return fn(*effective_args, **filtered)


def pick(obj: Any, *keys: str, default: Any = _MISSING) -> Any:
    """Return the first matching mapping key or object attribute."""
    for key in keys:
        if isinstance(obj, Mapping) and key in obj:
            return obj[key]
        if hasattr(obj, key):
            return getattr(obj, key)
    if default is not _MISSING:
        return default
    raise KeyError(f"None of {keys!r} found on {type(obj).__name__}")


def resolve_solver_pair(
    mod: Any,
    aliases: Sequence[str],
    *,
    req_id: str = "",
) -> tuple[Callable[..., Any], Callable[..., Any] | None]:
    """Resolve public solve_<target> and optional verify_<target>_negative_control from a module."""
    public_callables = {
        name: getattr(mod, name)
        for name in dir(mod)
        if not name.startswith("_") and callable(getattr(mod, name))
    }
    solver_fn: Callable[..., Any] | None = None
    ctrl_fn: Callable[..., Any] | None = None
    for alias in aliases:
        low = alias.lower()
        for name, fn in public_callables.items():
            nlow = name.lower()
            if nlow == f"solve_{low}" or (nlow.startswith("solve_") and low in nlow):
                solver_fn = fn
                break
        if solver_fn is not None:
            break
    if solver_fn is None:
        pytest.fail(
            f"[PENDING_M5_REQUIRED] No public solve_* function matching {aliases!r} in {mod.__name__} ({req_id})"
        )
    for alias in aliases:
        low = alias.lower()
        for name, fn in public_callables.items():
            nlow = name.lower()
            if nlow.startswith("verify_") and ("control" in nlow or "neg" in nlow) and low in nlow:
                ctrl_fn = fn
                break
        if ctrl_fn is not None:
            break
    return solver_fn, ctrl_fn


def sha256_file_streaming(path: Path, chunk_size: int = 65536) -> str:
    """Compute hex SHA-256 of a file using streaming reads."""
    h = hashlib.sha256()
    with path.open("rb") as fh:
        while True:
            buf = fh.read(chunk_size)
            if not buf:
                break
            h.update(buf)
    return h.hexdigest()


def verify_canonical_evidence_sha256(payload: Mapping[str, Any]) -> str:
    """Verify evidence_sha256 against both standard and compact sort_keys=True JSON forms."""
    actual = payload.get("evidence_sha256")
    assert isinstance(actual, str) and re.fullmatch(r"[0-9a-f]{64}", actual), (
        f"Invalid evidence_sha256 format: {actual!r}"
    )
    no_sha = {k: v for k, v in payload.items() if k != "evidence_sha256"}
    sha_std = hashlib.sha256(json.dumps(no_sha, sort_keys=True).encode("utf-8")).hexdigest()
    sha_compact = hashlib.sha256(
        json.dumps(no_sha, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    assert actual in (sha_std, sha_compact), (
        f"evidence_sha256 mismatch: got {actual}, expected {sha_std} or {sha_compact}"
    )
    return actual


def verify_expansion_constitution(
    payload: Mapping[str, Any],
    *,
    require_experimental_flags: bool = False,
) -> None:
    """Validate mandatory R4 constitutional flags on an expansion report dict."""
    const = payload.get("constitution")
    assert isinstance(const, Mapping), "Missing constitution mapping in evidence report"
    assert const.get("cloud_tokens_used") == 0, f"Unexpected cloud_tokens_used: {const}"
    assert const.get("external_actions") == 0, f"Unexpected external_actions: {const}"
    assert const.get("sentience_claimed") is False, f"sentience_claimed must be False: {const}"
    assert const.get("offline_and_100pct_legal") is True, f"offline_and_100pct_legal must be True: {const}"
    assert const.get("negative_controls_verified") is True, f"negative_controls_verified must be True: {const}"
    assert const.get("theorem13_stopping_integrated") is True, f"theorem13_stopping_integrated must be True: {const}"
    if require_experimental_flags:
        assert const.get("experimental_only") is True, f"experimental_only must be True: {const}"
        assert const.get("production_ready") is False, f"production_ready must be False: {const}"
        assert const.get("independent_peer_review") is False, f"independent_peer_review must be False: {const}"
        assert const.get("unbreakable_claim") is False, f"unbreakable_claim must be False: {const}"


def find_hygiene_violations(text: str, *, strict_file_scheme: bool = False) -> list[str]:
    """Delegate hygiene scanning to guiai.gem.presentation.ledger.find_hygiene_violations."""
    from guiai.gem.presentation import ledger

    return ledger.find_hygiene_violations(text, strict_file_scheme=strict_file_scheme)


def find_em_dash_positions(text: str) -> list[tuple[int, str]]:
    """Return 1-indexed (line_number, snippet) pairs for every line containing U+2014."""
    hits: list[tuple[int, str]] = []
    for idx, line in enumerate(text.splitlines(), start=1):
        if EM_DASH in line:
            hits.append((idx, line.strip()[:120]))
    return hits


def assert_no_em_dashes(text: str, label: str = "content") -> None:
    """Assert zero U+2014 em dashes exist in text."""
    hits = find_em_dash_positions(text)
    assert not hits, f"Found U+2014 em dash in {label}: {hits[:5]}"


def iter_expansion_files(repo_root: Path = REPO_ROOT) -> list[Path]:
    """Collect all existing expansion deliverables, E2E test files, and post-base git additions."""
    seen: set[Path] = set()
    files: list[Path] = []

    def _add(p: Path) -> None:
        rp = p.resolve()
        if rp.is_file() and rp not in seen:
            seen.add(rp)
            files.append(p)

    for rel in (
        *EXPANSION_PLANNED_PATHS,
        "components/Zoe-Autonomy/tests/test_cryptanalysis_tier5_adversarial.py",
    ):
        _add(repo_root / rel)

    e2e_dir = repo_root / "tests" / "e2e_cryptanalysis_expansion"
    if e2e_dir.is_dir():
        for p in sorted(e2e_dir.rglob("*")):
            if p.is_file() and "__pycache__" not in p.parts:
                _add(p)

    if EXPANSION_EVIDENCE_DIR.is_dir():
        for p in sorted(EXPANSION_EVIDENCE_DIR.rglob("*")):
            if p.is_file():
                _add(p)

    return files


def extract_pptx_text_and_notes(pptx_path: Path) -> list[tuple[str, str]]:
    """Extract all slide shape text, table text, speaker notes, and XML text nodes from a .pptx."""
    from pptx import Presentation

    entries: list[tuple[str, str]] = []
    prs = Presentation(str(pptx_path))
    for idx, slide in enumerate(prs.slides, start=1):
        for s_idx, shape in enumerate(slide.shapes, start=1):
            if getattr(shape, "has_text_frame", False):
                txt = shape.text_frame.text
                if txt:
                    entries.append((f"slide_{idx}_shape_{s_idx}", txt))
            if getattr(shape, "has_table", False):
                for r_idx, row in enumerate(shape.table.rows):
                    for c_idx, cell in enumerate(row.cells):
                        if cell.text:
                            entries.append((f"slide_{idx}_table_{s_idx}_r{r_idx}c{c_idx}", cell.text))
        if getattr(slide, "has_notes_slide", False) and slide.notes_slide.notes_text_frame is not None:
            notes = slide.notes_slide.notes_text_frame.text
            if notes:
                entries.append((f"slide_{idx}_notes", notes))

    with zipfile.ZipFile(pptx_path, "r") as zf:
        for name in sorted(zf.namelist()):
            if name.startswith(("ppt/slides/", "ppt/notesSlides/", "ppt/charts/")) and name.endswith(".xml"):
                raw_xml = zf.read(name).decode("utf-8", errors="replace")
                root = ET.fromstring(raw_xml)
                xml_texts = [t.strip() for t in root.itertext() if t and t.strip()]
                if xml_texts:
                    entries.append((f"xml:{name}", "\n".join(xml_texts)))
    return entries


def extract_png_text_metadata(png_path: Path) -> dict[str, str]:
    """Extract string metadata chunks from a PNG image via Pillow."""
    out: dict[str, str] = {}
    with Image.open(png_path) as img:
        for k, v in img.info.items():
            if isinstance(v, str):
                out[str(k)] = v
            elif isinstance(v, bytes):
                out[str(k)] = v.decode("utf-8", errors="replace")
    return out


def scan_new_git_commits(repo_root: Path = REPO_ROOT) -> list[dict[str, str]]:
    """Return commit metadata for all commits created on top of BASE_HEAD_SHA."""
    proc = subprocess.run(
        ["git", "-C", str(repo_root), "log", f"{BASE_HEAD_SHA}..HEAD", "--format=%H%x1f%an <%ae>%x1f%B%x1e"],
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        return []
    commits: list[dict[str, str]] = []
    for rec in proc.stdout.split("\x1e"):
        rec = rec.strip()
        if not rec:
            continue
        parts = rec.split("\x1f", 2)
        if len(parts) == 3:
            commits.append({"sha": parts[0].strip(), "author": parts[1].strip(), "message": parts[2]})
    return commits


def inspect_pptx_layout_and_assets(pptx_path: Path) -> dict[str, Any]:
    """Inspect .pptx archive integrity, slide count, embedded images, bounds, and severe overlaps."""
    from pptx import Presentation
    from pptx.enum.shapes import MSO_SHAPE_TYPE

    with zipfile.ZipFile(pptx_path, "r") as zf:
        bad = zf.testzip()
        assert bad is None, f"Corrupt zip entry in {pptx_path}: {bad}"

    prs = Presentation(str(pptx_path))
    slide_w = int(prs.slide_width)
    slide_h = int(prs.slide_height)
    image_hashes: list[str] = []
    boilerplate_hits: list[str] = []
    out_of_bounds: list[str] = []
    severe_overlaps: list[str] = []

    for idx, slide in enumerate(prs.slides, start=1):
        boxes: list[tuple[str, int, int, int, int, bool]] = []
        for s_idx, shape in enumerate(slide.shapes, start=1):
            left = int(getattr(shape, "left", 0) or 0)
            top = int(getattr(shape, "top", 0) or 0)
            width = int(getattr(shape, "width", 0) or 0)
            height = int(getattr(shape, "height", 0) or 0)
            right = left + width
            bottom = top + height

            if left < -int(0.05 * slide_w) or top < -int(0.05 * slide_h):
                out_of_bounds.append(f"slide {idx} shape {s_idx} negative origin ({left},{top})")
            if right > int(1.03 * slide_w) or bottom > int(1.03 * slide_h):
                out_of_bounds.append(
                    f"slide {idx} shape {s_idx} exceeds slide ({right}>{slide_w}, {bottom}>{slide_h})"
                )

            if shape.shape_type == MSO_SHAPE_TYPE.PICTURE:
                blob = shape.image.blob
                image_hashes.append(hashlib.sha256(blob).hexdigest())

            has_text = bool(getattr(shape, "has_text_frame", False) and shape.text_frame.text.strip())
            if has_text:
                low_txt = shape.text_frame.text.strip().lower()
                if "click to add title" in low_txt or "click to add subtitle" in low_txt:
                    boilerplate_hits.append(f"slide {idx} shape {s_idx}: {low_txt[:60]}")

            # Track visible foreground content shapes (pictures or non-empty text frames smaller than full slide bg)
            is_full_bg = width >= int(0.92 * slide_w) and height >= int(0.92 * slide_h)
            if (shape.shape_type == MSO_SHAPE_TYPE.PICTURE or has_text) and not is_full_bg and width > 0 and height > 0:
                boxes.append((f"s{s_idx}", left, top, right, bottom, shape.shape_type == MSO_SHAPE_TYPE.PICTURE))

        for i in range(len(boxes)):
            n1, l1, t1, r1, b1, p1 = boxes[i]
            area1 = max(1, (r1 - l1) * (b1 - t1))
            for j in range(i + 1, len(boxes)):
                n2, l2, t2, r2, b2, p2 = boxes[j]
                area2 = max(1, (r2 - l2) * (b2 - t2))
                ix = max(0, min(r1, r2) - max(l1, l2))
                iy = max(0, min(b1, b2) - max(t1, t2))
                inter = ix * iy
                if inter <= 0:
                    continue
                min_area = min(area1, area2)
                frac = inter / min_area
                # Flag any substantial content overlap (>35% of the smaller shape area)
                if frac > 0.35:
                    severe_overlaps.append(f"slide {idx} {n1}<->{n2} overlap={frac:.2f}")

    return {
        "slide_count": len(prs.slides),
        "slide_width": slide_w,
        "slide_height": slide_h,
        "image_hashes": image_hashes,
        "boilerplate_hits": boilerplate_hits,
        "out_of_bounds": out_of_bounds,
        "severe_overlaps": severe_overlaps,
    }


def parse_sha256sums(sums_path: Path) -> list[tuple[str, str]]:
    """Parse standard GNU sha256sum lines into (expected_hex, relative_path) tuples."""
    entries: list[tuple[str, str]] = []
    for raw in sums_path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line:
            continue
        digest, rel = line.split(None, 1)
        entries.append((digest.strip(), rel.lstrip("*").strip()))
    return entries


def verify_sha256sums_manifest(sums_path: Path, base_dir: Path) -> tuple[int, list[str]]:
    """Verify every file listed in a SHA256SUMS manifest against base_dir."""
    entries = parse_sha256sums(sums_path)
    failures: list[str] = []
    for expected_hex, rel in entries:
        target = base_dir / rel
        if not target.is_file():
            failures.append(f"MISSING: {rel}")
            continue
        actual_hex = sha256_file_streaming(target)
        if actual_hex != expected_hex:
            failures.append(f"MISMATCH: {rel} got={actual_hex} expected={expected_hex}")
    return len(entries), failures


def snapshot_protected_zoe_home() -> dict[str, tuple[int, int, str | None]]:
    """Capture read-only state of ~/.zoe/* (size, mtime_ns, and sha256 for files <= 4 MiB)."""
    snap: dict[str, tuple[int, int, str | None]] = {}
    if not PROTECTED_ZOE_HOME.exists():
        return snap
    for p in sorted(PROTECTED_ZOE_HOME.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(PROTECTED_ZOE_HOME)
        top_name = rel.parts[0] if rel.parts else ""
        if top_name == "chat" or top_name.startswith(("ablation_", "verified_prime_crux_cache")):
            continue
        st = p.stat()
        digest = sha256_file_streaming(p) if st.st_size <= 4 * 1024 * 1024 else None
        snap[str(rel)] = (st.st_size, st.st_mtime_ns, digest)
    return snap


def snapshot_protected_monorepo() -> dict[str, Any]:
    """Capture read-only HEAD and git status snapshot of protected external zoe-monorepo."""
    if not PROTECTED_MONOREPO_DIR.exists():
        return {"exists": False}
    head = subprocess.check_output(
        ["git", "-C", str(PROTECTED_MONOREPO_DIR), "rev-parse", "HEAD"],
        text=True,
    ).strip()
    status = subprocess.check_output(
        ["git", "-C", str(PROTECTED_MONOREPO_DIR), "status", "--porcelain"],
        text=True,
    )
    return {"exists": True, "head": head, "status": status}


def discover_expansion_evidence_jsons() -> list[Path]:
    """Return sorted JSON reports under evidence/kloster-cryptanalysis-expansion/."""
    if not EXPANSION_EVIDENCE_DIR.is_dir():
        return []
    return sorted(p for p in EXPANSION_EVIDENCE_DIR.glob("*.json") if p.is_file())


def discover_figure_pngs() -> list[Path]:
    """Return sorted PNG figures under evidence/kloster-cryptanalysis-expansion/figures/."""
    if not EXPANSION_FIGURES_DIR.is_dir():
        return []
    return sorted(p for p in EXPANSION_FIGURES_DIR.glob("*.png") if p.is_file())


def discover_slide_render_pngs() -> list[Path]:
    """Return sorted slide render PNGs under evidence/kloster-cryptanalysis-expansion/slide_renders/."""
    if not EXPANSION_SLIDES_DIR.is_dir():
        return []
    return sorted(p for p in EXPANSION_SLIDES_DIR.glob("slide_*.png") if p.is_file())


def make_isolated_workspace(tmp_path: Path) -> tuple[Path, dict[str, str]]:
    """Build an isolated mirror workspace in tmp_path so scripts never mutate zoe_docs."""
    ws = tmp_path / "ws"
    ws.mkdir(parents=True, exist_ok=True)
    for link_name in ("guiai-lab", "components", "research"):
        src = REPO_ROOT / link_name
        dst = ws / link_name
        if src.exists() and not dst.exists():
            dst.symlink_to(src)

    docs_dir = ws / "docs"
    docs_dir.mkdir(parents=True, exist_ok=True)
    if (REPO_ROOT / "docs").is_dir():
        for item in (REPO_ROOT / "docs").iterdir():
            dst_item = docs_dir / item.name
            if item.is_file() and not dst_item.exists():
                shutil.copy2(item, dst_item)

    ev_dir = ws / "evidence"
    ev_dir.mkdir(parents=True, exist_ok=True)
    if BASELINE_EVIDENCE_DIR.is_dir():
        (ev_dir / "kloster-cryptanalysis").symlink_to(BASELINE_EVIDENCE_DIR)
    if (REPO_ROOT / "evidence" / "renaissance-orbit").is_dir():
        (ev_dir / "renaissance-orbit").symlink_to(REPO_ROOT / "evidence" / "renaissance-orbit")
    exp_out = ev_dir / "kloster-cryptanalysis-expansion"
    exp_out.mkdir(parents=True, exist_ok=True)
    if EXPANSION_EVIDENCE_DIR.is_dir():
        shutil.copytree(EXPANSION_EVIDENCE_DIR, exp_out, dirs_exist_ok=True)

    (ws / "scripts").mkdir(parents=True, exist_ok=True)

    home_dir = tmp_path / "home"
    home_dir.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    existing_pp = [p for p in env.get("PYTHONPATH", "").split(os.pathsep) if p and p not in _PYTHONPATH_ENTRIES]
    env["PYTHONPATH"] = os.pathsep.join([*_PYTHONPATH_ENTRIES, *existing_pp])
    env["ZOE_ROOT"] = str(ws)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["MPLBACKEND"] = "Agg"
    env["HOME"] = str(home_dir)
    env["USERPROFILE"] = str(home_dir)
    env["XDG_CONFIG_HOME"] = str(home_dir / ".config")
    env["XDG_CACHE_HOME"] = str(home_dir / ".cache")
    env["XDG_DATA_HOME"] = str(home_dir / ".local" / "share")
    env["ZOE_STATE_DIR"] = str(home_dir / ".zoe")
    env["http_proxy"] = "http://127.0.0.1:9"
    env["https_proxy"] = "http://127.0.0.1:9"
    env["HTTP_PROXY"] = "http://127.0.0.1:9"
    env["HTTPS_PROXY"] = "http://127.0.0.1:9"
    return ws, env


def run_isolated_script(
    script_rel: str,
    tmp_path: Path,
    args: Sequence[str] = (),
    *,
    milestone: str = "M1",
    req_id: str = "",
    timeout: int = 180,
    clear_targets: Sequence[str] = (),
) -> tuple[subprocess.CompletedProcess[str], Path]:
    """Copy a script into an isolated tmp workspace and run it without mutating zoe_docs."""
    src_script = require_expansion_artifact(REPO_ROOT / script_rel, milestone=milestone, req_id=req_id)
    ws, env = make_isolated_workspace(tmp_path)
    for pattern in clear_targets:
        if any(ch in pattern for ch in "*?[]"):
            for match in ws.glob(pattern):
                if match.is_dir():
                    shutil.rmtree(match, ignore_errors=True)
                elif match.exists():
                    match.unlink()
        else:
            target = ws / pattern
            if target.is_dir():
                shutil.rmtree(target, ignore_errors=True)
            elif target.exists():
                target.unlink()
    dst_script = ws / script_rel
    dst_script.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src_script, dst_script)
    proc = subprocess.run(
        [PYTHON_BIN, str(dst_script), *args],
        cwd=str(ws),
        env=env,
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
    )
    return proc, ws


def _is_loopback_address(address: Any) -> bool:
    if isinstance(address, tuple) and address:
        host = str(address[0]).strip().lower()
        return host in {"127.0.0.1", "::1", "localhost"}
    return False


def assert_no_protected_path_references() -> None:
    """Verify no expansion module or script references protected ~/.zoe or external zoe-monorepo paths."""
    mono_token = "zoe" + "-monorepo"
    for p in iter_expansion_files(REPO_ROOT):
        if p.suffix.lower() != ".py":
            continue
        if "e2e_cryptanalysis_expansion" in p.parts:
            continue
        txt = p.read_text(encoding="utf-8")
        assert mono_token not in txt, f"Forbidden reference to external monorepo in {p}"


@pytest.fixture(scope="package", autouse=True)
def offline_and_protected_state_guard() -> Iterator[None]:
    """Enforce zero outbound sockets, zero writes to protected paths, and intact seals across the package."""
    import builtins

    for stale_cache in Path(__file__).resolve().parent.rglob("__pycache__"):
        shutil.rmtree(stale_cache, ignore_errors=True)

    zoe_before = snapshot_protected_zoe_home()
    assert_no_protected_path_references()
    orbit_count_before, orbit_fail_before = verify_sha256sums_manifest(ORBIT_SUMS_PATH, REPO_ROOT)
    pres_count_before, pres_fail_before = verify_sha256sums_manifest(PRES_SUMS_PATH, PRES_SUMS_PATH.parent)
    assert orbit_count_before == 47 and not orbit_fail_before, f"Pre-run orbit seal failure: {orbit_fail_before}"
    assert pres_count_before == 159 and not pres_fail_before, f"Pre-run presentation seal failure: {pres_fail_before}"

    orig_connect = socket.socket.connect
    orig_connect_ex = socket.socket.connect_ex
    orig_open = builtins.open

    def guarded_connect(self: socket.socket, address: Any) -> Any:
        if self.family in (socket.AF_INET, socket.AF_INET6) and not _is_loopback_address(address):
            raise RuntimeError(f"[OFFLINE_GUARD] Outbound network socket blocked: {address!r}")
        return orig_connect(self, address)

    def guarded_connect_ex(self: socket.socket, address: Any) -> Any:
        if self.family in (socket.AF_INET, socket.AF_INET6) and not _is_loopback_address(address):
            raise RuntimeError(f"[OFFLINE_GUARD] Outbound network socket blocked: {address!r}")
        return orig_connect_ex(self, address)

    def guarded_open(file: Any, mode: str = "r", *args: Any, **kwargs: Any) -> Any:
        if any(m in str(mode) for m in ("w", "a", "x", "+")) and isinstance(file, (str, os.PathLike)):
            resolved = Path(os.fspath(file)).resolve()
            for protected in (PROTECTED_ZOE_HOME.resolve(), PROTECTED_MONOREPO_DIR.resolve()):
                if resolved == protected or protected in resolved.parents:
                    raise PermissionError(f"[PROTECTED_PATH_GUARD] Write blocked to {resolved}")
        return orig_open(file, mode, *args, **kwargs)

    socket.socket.connect = guarded_connect  # type: ignore[method-assign]
    socket.socket.connect_ex = guarded_connect_ex  # type: ignore[method-assign]
    builtins.open = guarded_open  # type: ignore[assignment]
    try:
        yield
    finally:
        socket.socket.connect = orig_connect  # type: ignore[method-assign]
        socket.socket.connect_ex = orig_connect_ex  # type: ignore[method-assign]
        builtins.open = orig_open  # type: ignore[assignment]

        zoe_after = snapshot_protected_zoe_home()
        assert zoe_after == zoe_before, "Protected ~/.zoe/* state was mutated during E2E session!"
        assert_no_protected_path_references()

        orbit_count_after, orbit_fail_after = verify_sha256sums_manifest(ORBIT_SUMS_PATH, REPO_ROOT)
        pres_count_after, pres_fail_after = verify_sha256sums_manifest(PRES_SUMS_PATH, PRES_SUMS_PATH.parent)
        assert orbit_count_after == 47 and not orbit_fail_after, f"Orbit seal broken: {orbit_fail_after}"
        assert pres_count_after == 159 and not pres_fail_after, f"Presentations seal broken: {pres_fail_after}"


@pytest.fixture(scope="session")
def ring1_2_suites_cache() -> dict[str, dict[str, Any]]:
    """Run Ring 1-2 offline suites (C1-C22) once per session in-memory with zero disk writes."""
    from guiai.gem import (
        kloster_bio_crypto_circle,
        kloster_cryptanalysis_modern,
        kloster_nsa_cnsa2_and_advanced,
        kloster_scrna_encrypted_pains,
    )

    return {
        "kloster-cryptanalysis-report.json": kloster_cryptanalysis_modern.run_kloster_cryptanalysis_gauntlet(REPO_ROOT),
        "nsa-research-puzzle-pack-report.json": kloster_nsa_cnsa2_and_advanced.run_nsa_research_puzzle_pack(REPO_ROOT),
        "bio-crypto-circle-report.json": kloster_bio_crypto_circle.run_bio_crypto_circle_suite(),
        "cnsa2-scrna-ring2-report.json": kloster_scrna_encrypted_pains.run_cnsa2_and_scrna_ring2_suite(),
    }


@pytest.fixture(scope="session")
def ring3_4_suites_cache() -> dict[str, dict[str, Any]]:
    """Run Ring 3-4 offline suites (C23-C33) once per session in-memory with zero disk writes."""
    from guiai.gem import (
        kloster_botanical_atlas_36,
        kloster_nsa_ring3_skipjack_venona,
        kloster_nsa_ring4_sha1_clipper,
        kloster_pharmacophore_spatial_c28,
    )

    return {
        "nsa-ring3-deep-crypto-report.json": kloster_nsa_ring3_skipjack_venona.run_nsa_ring3_deep_crypto_suite(
            REPO_ROOT
        ),
        "botanical-atlas-c27-report.json": kloster_botanical_atlas_36.run_botanical_atlas_c27_suite(),
        "pharmacophore-spatial-c28-report.json": kloster_pharmacophore_spatial_c28.run_pharmacophore_spatial_c28_suite(),
        "nsa-ring4-crack-arsenal-report.json": kloster_nsa_ring4_sha1_clipper.run_nsa_ring4_crack_arsenal(),
    }


def verify_png_plate_stats(png_path: Path, *, min_width: int = 1000, min_height: int = 600) -> dict[str, Any]:
    """Validate a PNG plate via Pillow for non-zero size, resolution, variance, and dark background."""
    assert png_path.is_file() and png_path.stat().st_size > 20_000, (
        f"PNG missing or too small ({png_path.stat().st_size if png_path.exists() else 0} bytes): {png_path}"
    )
    with Image.open(png_path) as img:
        img.verify()
    with Image.open(png_path) as img:
        width, height = img.size
        assert width >= min_width and height >= min_height, (
            f"PNG resolution {(width, height)} below minimum {(min_width, min_height)}: {png_path}"
        )
        rgb = img.convert("RGB")
        stat = ImageStat.Stat(rgb)
        max_std = max(stat.stddev)
        assert max_std > 10.0, f"PNG appears blank/low-variance (max_std={max_std:.2f}): {png_path}"
        mean_luma = sum(stat.mean) / 3.0
    return {"width": width, "height": height, "max_std": max_std, "mean_luma": mean_luma}
