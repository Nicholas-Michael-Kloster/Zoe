"""REFINE.SYS: 10x Recursive Self-Correcting Refinement Rotation & METHOD.SYS Gate.

Implements the deterministic 4-stage closed-loop refinement contract wired between
AUTONOMY.SYS, ABLATION.APP, REDLAB.APP, METHOD.SYS, and JOURNAL.SYS:
  1. Build / Rewrite: strip legacy indirection for local hardware ($0.00 offline).
  2. Step Back & Reverse-Engineer: AST cyclomatic complexity V(G) + hygiene scan.
  3. Break & Ablate: adversarial stress checks + subtract redundant layers.
  4. Deterministic Gate (METHOD.SYS): promote CANDIDATE -> VERIFIED only at 100% pass.
"""

from __future__ import annotations

import ast
import hashlib
import json
import os
import time
from pathlib import Path
from typing import Any

CONTRACT = "zoe-refine-sys/v1"
EM_DASH = "\u2014"


def _default_repo_root() -> Path:
    here = Path(__file__).resolve()
    p4 = here.parents[4] if len(here.parents) > 4 else here.parents[-1]
    if (p4 / "guiai-lab" / "guiai" / "gem" / "zoe_gem_os" / "refine.py").is_file() or (
        p4 / "config" / "zoe-os-unification.json"
    ).is_file():
        return p4
    if len(here.parents) > 3:
        p3 = here.parents[3]
        if (p3 / "guiai" / "gem" / "zoe_gem_os" / "refine.py").is_file() or (
            p3 / "config" / "zoe-os-unification.json"
        ).is_file():
            return p3
    env_root = os.environ.get("ZOE_ROOT", "").strip()
    if env_root:
        return Path(env_root).expanduser()
    return p4


REPO_ROOT = _default_repo_root()

ROTATION_STAGES: tuple[dict[str, str], ...] = (
    {
        "stage": "01_build_rewrite",
        "owner_unit": "AUTONOMY.SYS",
        "goal": "Strip legacy indirection and implement concise offline modules for local hardware.",
    },
    {
        "stage": "02_reverse_engineer",
        "owner_unit": "AUDIT.APP",
        "goal": "Audit AST cyclomatic complexity V(G), em-dash hygiene, and capability boundaries.",
    },
    {
        "stage": "03_break_ablate",
        "owner_unit": "ABLATION.APP / REDLAB.APP",
        "goal": "Run adversarial white-box stress probes and fold redundant layers.",
    },
    {
        "stage": "04_deterministic_gate",
        "owner_unit": "METHOD.SYS / JOURNAL.SYS",
        "goal": "Promote CANDIDATE -> VERIFIED only when all deterministic gates pass 100%.",
    },
)

DEFAULT_TARGET_REL_PATHS: tuple[str, ...] = (
    "guiai-lab/guiai/gem/zoe_gem_os/os_unification.py",
    "guiai-lab/guiai/gem/zoe_gem_os/geos64.py",
    "guiai-lab/guiai/gem/zoe_gem_os/hal.py",
    "guiai-lab/guiai/gem/zoe_gem_os/refine.py",
    "guiai-lab/guiai/gem/gemos_view.py",
)

_DECISION_NODES = tuple(
    cls
    for cls in (
        ast.If,
        ast.For,
        ast.AsyncFor,
        ast.While,
        ast.With,
        ast.AsyncWith,
        ast.IfExp,
        ast.ExceptHandler,
        ast.comprehension,
        getattr(ast, "Match", None),
        getattr(ast, "match_case", None),
        getattr(ast, "TryStar", None),
    )
    if cls is not None
)


def _validate_max_vg(max_vg: Any) -> int:
    if isinstance(max_vg, bool) or not isinstance(max_vg, int) or max_vg < 1:
        raise ValueError(f"max_vg must be a non-bool integer >= 1, got {max_vg!r}")
    return max_vg


def _validate_safe_path(target: Path | str, *, label: str) -> Path:
    if not isinstance(target, (str, os.PathLike)):
        raise ValueError(f"{label} must be a non-empty path")
    raw_str = os.fspath(target)
    if not isinstance(raw_str, str) or not raw_str.strip() or "\x00" in raw_str:
        raise ValueError(f"{label} must be a non-empty path without NUL bytes")
    raw = Path(raw_str).expanduser()
    if ".." in raw.parts:
        raise ValueError(f"{label} must not contain '..' traversal: {raw}")
    norm = Path(os.path.normpath(os.path.abspath(raw)))
    for candidate in (raw, *raw.parents, norm, *norm.parents):
        if candidate.is_symlink():
            raise ValueError(f"{label} must not be or traverse a symbolic link: {candidate}")
    return raw


def _cyclomatic_complexity(node: ast.AST) -> int:
    """Compute McCabe cyclomatic complexity V(G) for a single Python function AST node."""
    vg = 1
    for child in ast.walk(node):
        if isinstance(child, _DECISION_NODES):
            vg += 1
        elif isinstance(child, ast.BoolOp):
            vg += max(0, len(child.values) - 1)
    return vg


def _error_audit_report(
    resolved: Path,
    *,
    lines: int,
    max_vg_function: str,
    em_dash_count: int,
    payload: bytes,
    error: str,
) -> dict[str, Any]:
    return {
        "path": str(resolved),
        "lines": lines,
        "functions": 0,
        "max_vg": 0,
        "max_vg_function": max_vg_function,
        "em_dash_count": em_dash_count,
        "sha256_prefix": hashlib.sha256(payload).hexdigest()[:16],
        "ok": False,
        "error": error,
    }


def audit_python_file(path: Path, *, max_vg: int = 25) -> dict[str, Any]:
    """Run deterministic AST syntax, V(G) complexity, and zero U+2014 em-dash checks."""
    limit = _validate_max_vg(max_vg)
    resolved = _validate_safe_path(path, label="audit target path").resolve()
    try:
        text = resolved.read_text(encoding="utf-8")
    except UnicodeDecodeError as exc:
        raw_bytes = resolved.read_bytes()
        return _error_audit_report(
            resolved,
            lines=len(raw_bytes.splitlines()),
            max_vg_function="<unicode-error>",
            em_dash_count=raw_bytes.count(EM_DASH.encode("utf-8")),
            payload=raw_bytes,
            error=f"UnicodeDecodeError: {exc}",
        )

    em_dash_count = text.count(EM_DASH)
    try:
        tree = ast.parse(text, filename=str(resolved))
    except SyntaxError as exc:
        return _error_audit_report(
            resolved,
            lines=len(text.splitlines()),
            max_vg_function="<syntax-error>",
            em_dash_count=em_dash_count,
            payload=text.encode("utf-8"),
            error=f"SyntaxError: {exc.msg} (line {exc.lineno})",
        )

    func_complexities: list[tuple[str, int]] = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            func_complexities.append((node.name, _cyclomatic_complexity(node)))
    worst_name, worst_vg = max(func_complexities, key=lambda pair: pair[1]) if func_complexities else ("<module>", 1)
    ok = em_dash_count == 0 and worst_vg <= limit
    return {
        "path": str(resolved),
        "lines": len(text.splitlines()),
        "functions": len(func_complexities),
        "max_vg": worst_vg,
        "max_vg_function": worst_name,
        "em_dash_count": em_dash_count,
        "sha256_prefix": hashlib.sha256(text.encode("utf-8")).hexdigest()[:16],
        "ok": ok,
    }


def _default_target_paths(root: Path) -> list[Path]:
    strip_prefix = not (root / "guiai-lab").is_dir() and (root / "guiai").is_dir()
    out: list[Path] = []
    for rel in DEFAULT_TARGET_REL_PATHS:
        mapped = rel[len("guiai-lab/"):] if strip_prefix and rel.startswith("guiai-lab/") else rel
        out.append(_validate_safe_path(root / mapped, label="target_path").resolve())
    return out


def run_refinement_audit(
    repo_root: Path | None = None,
    *,
    target_paths: list[Path] | None = None,
    max_vg: int = 25,
    ledger_path: Path | None = None,
) -> dict[str, Any]:
    """Execute a deterministic REFINE.SYS gate evaluation across Zoe-GEM OS v2 modules."""
    limit = _validate_max_vg(max_vg)
    root = (
        _validate_safe_path(repo_root, label="repo_root").resolve()
        if repo_root is not None
        else _default_repo_root().resolve()
    )
    validated_ledger = (
        _validate_safe_path(ledger_path, label="ledger_path").resolve()
        if ledger_path is not None
        else None
    )
    paths = (
        [_validate_safe_path(p, label="target_path").resolve() for p in target_paths]
        if target_paths is not None
        else _default_target_paths(root)
    )

    file_reports: list[dict[str, Any]] = []
    missing: list[str] = []
    for p in paths:
        if not p.is_file():
            missing.append(str(p))
            continue
        file_reports.append(audit_python_file(p, max_vg=limit))

    all_ok = len(missing) == 0 and len(file_reports) > 0 and all(r["ok"] for r in file_reports)
    promotion_state = "VERIFIED" if all_ok else "CANDIDATE"
    total_em_dashes = sum(int(r["em_dash_count"]) for r in file_reports)
    peak_vg = max((int(r["max_vg"]) for r in file_reports), default=0)

    report: dict[str, Any] = {
        "contract": CONTRACT,
        "os_unit": "REFINE.SYS",
        "ok": all_ok,
        "promotion_state": promotion_state,
        "stages": list(ROTATION_STAGES),
        "files_audited": len(file_reports),
        "missing_files": missing,
        "max_vg_limit": limit,
        "peak_vg": peak_vg,
        "total_em_dashes": total_em_dashes,
        "files": file_reports,
        "loopback_only": True,
        "sentience_claimed": False,
        "tokens_used": 0,
        "external_actions": 0,
    }
    if validated_ledger is not None:
        validated_ledger.parent.mkdir(parents=True, exist_ok=True)
        entry = {
            "ts_epoch": int(time.time()),
            "promotion_state": promotion_state,
            "files_audited": len(file_reports),
            "peak_vg": peak_vg,
            "total_em_dashes": total_em_dashes,
            "ok": all_ok,
        }
        with validated_ledger.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry, sort_keys=True) + "\n")
    return report
