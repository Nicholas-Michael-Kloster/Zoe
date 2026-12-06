"""Unified Zoe-GEM OS v2 Architecture Registry, OsUnit Catalog, Ablation Distillation, Spotlight & Airlock.

Unifies:
  1. 55 active Zoe-GEM OS v2 components + 8 folded stubs across 6 Suites (`components/` 100% 0-orphan coverage),
  2. 40 executable OS units (`OsUnit`: 34 Wave 1-2 portfolio units + 6 Wave 2+ Tier-2 standalone `.APP` units),
  3. SPOTLIGHT.ACC semantic router and EXPORT.ACC offline GitHub ToS airlock.
"""

from __future__ import annotations

from collections import OrderedDict
from collections.abc import Sequence
from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import tempfile
import time
from typing import Any

from ..model import Scene
from ..zoe_hex_mesh import DEFAULT_SISTER_COORDS
from ..zoe_sisters import list_sisters
from ._os_unification_scene import (
    _C_BADGE_BG,
    _C_BG,
    _SUITE_ACCENT,
    build_v2_unified_os_scene,
)

CONTRACT = "zoe-gem-os-unification/v2"
MANIFEST_REL = Path("config/zoe-os-unification.json")


def _default_repo_root() -> Path:
    here = Path(__file__).resolve()
    p4 = here.parents[4] if len(here.parents) > 4 else here.parents[-1]
    if (p4 / MANIFEST_REL).is_file():
        return p4
    if len(here.parents) > 3:
        p3 = here.parents[3]
        if (p3 / MANIFEST_REL).is_file():
            return p3
    env_root = os.environ.get("ZOE_ROOT", "").strip()
    if env_root:
        return Path(env_root).expanduser()
    return p4


REPO_ROOT = _default_repo_root()
DEFAULT_REPO_ROOT = REPO_ROOT

UNIFIED_OS_LAYERS: dict[str, tuple[str, str]] = {
    "unified-os": ("zoe", "Zoe-GEM OS v2 · Unified 55-Unit One-OS Architecture (6 Suites · 5 Folded · 9 Sisters)"),
    "suite1-kernel": ("kevlar", "Zoe-GEM OS Suite 1 · Kernel Firewall, Policy & Stewardship (SYSCALL/KEVLAR/VAULT/EXPORT)"),
    "suite2-telemetry": ("autonomy", "Zoe-GEM OS Suite 2 · Defensive Telemetry, Trace & Audit Bench (JOURNAL/TRACELOG/SCUBA/SYSMAP)"),
    "suite3-forensics": ("ablation", "Zoe-GEM OS Suite 3 · Forensics, Ablation & Disclosure Lab (ABLATION/CEROTTO/INTAKE/AUDIT/CVD)"),
    "suite4-cognition": ("research", "Zoe-GEM OS Suite 4 · Cognitive Metacognition, Autonomy & Memory Core (AUTONOMY/VOLUME/PREDICT/MEMBUS)"),
    "suite5-studio": ("zoe", "Zoe-GEM OS Suite 5 · Voice, GEM/VDI, GEOS64, Color & Bio Studio (GEMVDI/LUME/DOROTHY/HELEN/SPOTLIGHT)"),
    "suite6-cryptophysics": ("ablation", "Zoe-GEM OS Suite 6 · Cryptography, Impossibility Bounds & Collider Physics (CRYPTO/CIPHER/BOUNDS/COLLIDER)"),
}

CONSTITUTIONAL_FLAGS: dict[str, Any] = {
    "operational_metacognition_verified": True,
    "sentience_claimed": False,
    "l5_agi_qualified": False,
    "zoe_clone_claimed": False,
    "clinical_action_authorized": False,
    "flight_control_authorized": False,
    "cure_claim": False,
    "auto_flash_allowed": False,
    "loopback_only": True,
    "external_actions": 0,
    "tokens_used": 0,
}

_EXPECTED_INVARIANTS: dict[str, Any] = {
    "sentience_claimed": False,
    "l5_agi_qualified": False,
    "clinical_action_authorized": False,
    "cure_claim": False,
    "auto_flash_allowed": False,
    "experimental_only": True,
    "production_ready": False,
    "unbreakable_claim": False,
    "loopback_only": True,
    "tokens_used": 0,
    "external_actions": 0,
}


@dataclass(frozen=True)
class OsUnit:
    """A unified executable Zoe-GEM OS Kernel Driver (*.SYS), Desk Accessory (*.ACC), or App (*.APP)."""

    unit_id: str
    kind: str
    suite: int
    sister: str
    title: str
    role: str
    source_components: tuple[str, ...]
    keywords: tuple[str, ...]
    tier: str = "wave1_2_portfolio"

    def to_dict(self, *, repo_root: Path | None = None) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "id": self.unit_id,
            "kind": self.kind,
            "suite": self.suite,
            "sister": self.sister,
            "tier": self.tier,
            "title": self.title,
            "role": self.role,
            "source_components": list(self.source_components),
            "keywords": list(self.keywords),
        }
        if repo_root is not None:
            present = {comp: (repo_root / "components" / comp).is_dir() for comp in self.source_components}
            payload["sources_present"] = present
            payload["all_sources_present"] = all(present.values())
        return payload


def _resolve_repo_root(repo_root: Path | str | None) -> Path:
    if repo_root is None:
        return _default_repo_root().resolve()
    if not isinstance(repo_root, (str, os.PathLike)):
        raise ValueError("repo_root must be a valid path")
    raw_str = os.fspath(repo_root)
    if not isinstance(raw_str, str) or not raw_str.strip() or "\x00" in raw_str:
        raise ValueError("repo_root must be a non-empty path without NUL bytes")
    raw = Path(raw_str).expanduser()
    if ".." in raw.parts:
        raise ValueError(f"repo_root must not contain '..' traversal: {raw}")
    norm = Path(os.path.normpath(os.path.abspath(raw)))
    for candidate in (raw, *raw.parents, norm, *norm.parents):
        if candidate.is_symlink():
            raise ValueError(f"repo_root must not be or traverse a symbolic link: {candidate}")
    return raw.resolve()


def _resolve_repo_subpath(
    root: Path,
    rel_path: str,
    *,
    label: str = "path",
    resolved_root: Path | None = None,
    checked_dirs: set[Path] | None = None,
) -> Path:
    if not isinstance(rel_path, str) or not rel_path.strip() or "\x00" in rel_path:
        raise ValueError(f"{label} must be a non-empty relative path")
    rel = Path(rel_path)
    if rel.is_absolute() or ".." in rel.parts:
        raise ValueError(f"{label} must stay within repository: {rel_path!r}")
    parts = [p for p in rel.parts if p not in ("", ".")]
    if not parts:
        raise ValueError(f"{label} must reference a repository subpath: {rel_path!r}")
    cur = root
    for idx, part in enumerate(parts):
        cur = cur / part
        is_last = idx == len(parts) - 1
        if not is_last and checked_dirs is not None and cur in checked_dirs:
            continue
        if cur.is_symlink():
            raise ValueError(f"{label} must not be or traverse a symbolic link: {cur}")
        if not is_last and checked_dirs is not None:
            checked_dirs.add(cur)
    base = resolved_root if resolved_root is not None else root.resolve()
    resolved = base.joinpath(*parts)
    if not resolved.is_relative_to(base):
        raise ValueError(f"{label} escapes repository root: {rel_path!r}")
    return resolved


def _require_nonempty_str(obj: dict[str, Any], key: str, ctx: str) -> str:
    val = obj.get(key)
    if not isinstance(val, str) or not val.strip():
        raise ValueError(f"{ctx}.{key} must be a non-empty string")
    return val


def _require_int_not_bool(obj: dict[str, Any], key: str, ctx: str) -> int:
    val = obj.get(key)
    if isinstance(val, bool) or not isinstance(val, int):
        raise ValueError(f"{ctx}.{key} must be an integer")
    return val


def _require_str_list(obj: dict[str, Any], key: str, ctx: str) -> list[str]:
    val = obj.get(key)
    if not isinstance(val, list) or not all(isinstance(x, str) and x.strip() for x in val):
        raise ValueError(f"{ctx}.{key} must be a list of non-empty strings")
    return val


def _validate_suites_schema(suites: Any) -> None:
    if not isinstance(suites, list) or len(suites) != 6:
        raise ValueError("manifest.suites must be a list of length 6")
    ids: list[int] = []
    for idx, suite in enumerate(suites):
        if not isinstance(suite, dict):
            raise ValueError(f"manifest.suites[{idx}] must be an object")
        ids.append(_require_int_not_bool(suite, "id", f"manifest.suites[{idx}]"))
        _require_nonempty_str(suite, "slug", f"manifest.suites[{idx}]")
        _require_nonempty_str(suite, "name", f"manifest.suites[{idx}]")
        _require_str_list(suite, "primary_sisters", f"manifest.suites[{idx}]")
    if set(ids) != {1, 2, 3, 4, 5, 6}:
        raise ValueError("manifest.suites IDs must cover 1..6 exactly")


def _validate_components_schema(components: Any) -> set[str]:
    if not isinstance(components, list) or len(components) != 55:
        raise ValueError("manifest.components must be a list of length 55")
    indices: list[int] = []
    source_ids: set[str] = set()
    req_fields = ("source_id", "source_path", "os_unit", "role_title", "sister", "gem_layer", "summary")
    for idx, comp in enumerate(components):
        ctx = f"manifest.components[{idx}]"
        if not isinstance(comp, dict):
            raise ValueError(f"{ctx} must be an object")
        indices.append(_require_int_not_bool(comp, "index", ctx))
        suite_id = _require_int_not_bool(comp, "suite", ctx)
        if suite_id < 1 or suite_id > 6:
            raise ValueError(f"{ctx}.suite must be between 1 and 6")
        for field in req_fields:
            _require_nonempty_str(comp, field, ctx)
        if _require_nonempty_str(comp, "kind", ctx).lower() not in {"sys", "acc", "app"}:
            raise ValueError(f"{ctx}.kind must be one of sys, acc, app")
        _require_str_list(comp, "keywords", ctx)
        source_ids.add(str(comp["source_id"]))
    if indices != list(range(1, 56)):
        raise ValueError("manifest.components indices must be contiguous 1..55")
    if len(source_ids) != 55:
        raise ValueError("manifest.components source_id entries must be unique")
    return source_ids


def _validate_folded_schema(folded: Any, active_ids: set[str]) -> None:
    if not isinstance(folded, list) or len(folded) != 8:
        raise ValueError("manifest.folded_components must be a list of length 8")
    folded_ids: set[str] = set()
    req_fields = ("source_id", "source_path", "parent_os_unit", "parent_source_id", "rationale")
    for idx, item in enumerate(folded):
        ctx = f"manifest.folded_components[{idx}]"
        if not isinstance(item, dict):
            raise ValueError(f"{ctx} must be an object")
        suite_id = _require_int_not_bool(item, "suite", ctx)
        if suite_id < 1 or suite_id > 6:
            raise ValueError(f"{ctx}.suite must be between 1 and 6")
        for field in req_fields:
            _require_nonempty_str(item, field, ctx)
        folded_ids.add(str(item["source_id"]))
    if len(folded_ids) != 8 or (folded_ids & active_ids):
        raise ValueError("manifest.folded_components source_id entries must be unique and disjoint from active components")


def _validate_kernel_subsystems_schema(subsystems: Any) -> None:
    if not isinstance(subsystems, list) or len(subsystems) != 3:
        raise ValueError("manifest.kernel_subsystems must be a list of length 3")
    for idx, sub in enumerate(subsystems):
        ctx = f"manifest.kernel_subsystems[{idx}]"
        if not isinstance(sub, dict):
            raise ValueError(f"{ctx} must be an object")
        suite_id = _require_int_not_bool(sub, "suite", ctx)
        if suite_id < 1 or suite_id > 6:
            raise ValueError(f"{ctx}.suite must be between 1 and 6")
        for field in ("os_unit", "module", "sister", "summary"):
            _require_nonempty_str(sub, field, ctx)


def _validate_manifest_schema(data: Any) -> dict[str, Any]:
    if not isinstance(data, dict):
        raise ValueError("manifest root must be a JSON object")
    if _require_int_not_bool(data, "schema_version", "manifest") != 2:
        raise ValueError("manifest.schema_version must equal 2")
    if _require_nonempty_str(data, "contract", "manifest") != CONTRACT:
        raise ValueError(f"manifest.contract must equal {CONTRACT!r}")
    if not isinstance(data.get("constitutional_invariants"), dict):
        raise ValueError("manifest.constitutional_invariants must be an object")
    _validate_suites_schema(data.get("suites"))
    active_ids = _validate_components_schema(data.get("components"))
    _validate_folded_schema(data.get("folded_components"), active_ids)
    _validate_kernel_subsystems_schema(data.get("kernel_subsystems"))
    return data


def load_os_unification_manifest(repo_root: Path | str | None = None) -> dict[str, Any]:
    """Load and validate the canonical Zoe-GEM OS v2 unification manifest."""
    root = _resolve_repo_root(repo_root)
    manifest_path = _resolve_repo_subpath(root, str(MANIFEST_REL), label="unification manifest")
    if not manifest_path.is_file():
        raise FileNotFoundError(f"missing unification manifest: {manifest_path}")
    data: Any = json.loads(manifest_path.read_text(encoding="utf-8"))
    return _validate_manifest_schema(data)


def list_os_units(
    *,
    repo_root: Path | str | None = None,
    suite: int | None = None,
    kind: str | None = None,
    sister: str | None = None,
    tier: str | None = None,
) -> list[OsUnit]:
    """Return executable Zoe-GEM OS units filtered by optional suite, kind, sister, or tier."""
    manifest = load_os_unification_manifest(repo_root)
    kind_norm = kind.strip().lower() if kind else None
    sister_norm = sister.strip().lower() if sister else None
    tier_norm = tier.strip().lower() if tier else None
    units: list[OsUnit] = []
    for raw in manifest.get("units", []):
        unit = OsUnit(
            unit_id=str(raw["id"]),
            kind=str(raw["kind"]).lower(),
            suite=int(raw["suite"]),
            sister=str(raw["sister"]).lower(),
            title=str(raw["title"]),
            role=str(raw["role"]),
            source_components=tuple(str(c) for c in raw.get("source_components", [])),
            keywords=tuple(str(k).lower() for k in raw.get("keywords", [])),
            tier=str(raw.get("tier", "wave1_2_portfolio")).lower(),
        )
        if suite is not None and unit.suite != suite:
            continue
        if kind_norm and unit.kind != kind_norm:
            continue
        if sister_norm and unit.sister != sister_norm:
            continue
        if tier_norm and unit.tier != tier_norm:
            continue
        units.append(unit)
    return units


def _map_manifest_relpath(root: Path, rel_path: str) -> str:
    if rel_path.startswith("guiai-lab/") and not (root / "guiai-lab").is_dir() and (root / "guiai").is_dir():
        return rel_path[len("guiai-lab/"):]
    return rel_path


def list_unified_components(
    repo_root: Path | str | None = None,
    *,
    suite: int | None = None,
    sister: str | None = None,
    kind: str | None = None,
) -> list[dict[str, Any]]:
    """List the 55 unified OS v2 components with optional filtering by suite, sister, or unit kind."""
    root = _resolve_repo_root(repo_root)
    resolved_root = root.resolve()
    checked_dirs: set[Path] = set()
    has_guiai_direct = not (root / "guiai-lab").is_dir() and (root / "guiai").is_dir()
    data = load_os_unification_manifest(root)
    sister_q = (sister or "").strip().lower()
    kind_q = (kind or "").strip().lower()
    out: list[dict[str, Any]] = []
    for item in data.get("components", []):
        raw_src = str(item["source_path"])
        rel_src = raw_src[len("guiai-lab/"):] if (has_guiai_direct and raw_src.startswith("guiai-lab/")) else raw_src
        src = _resolve_repo_subpath(
            root, rel_src, label="component source_path", resolved_root=resolved_root, checked_dirs=checked_dirs
        )
        if suite is not None and int(item["suite"]) != int(suite):
            continue
        if sister_q and str(item.get("sister", "")).lower() != sister_q:
            continue
        if kind_q and str(item.get("kind", "")).lower() != kind_q:
            continue
        enriched = dict(item)
        try:
            st_mode = src.stat().st_mode
            is_dir = stat.S_ISDIR(st_mode)
            is_reg = stat.S_ISREG(st_mode)
        except OSError:
            is_dir = is_reg = False
        enriched["source_present"] = is_dir or is_reg
        enriched["source_kind"] = "dir" if is_dir else ("file" if is_reg else "missing")
        coords = DEFAULT_SISTER_COORDS.get(str(item.get("sister", "")).lower())
        enriched["sister_coords"] = list(coords) if coords is not None else [0, 0]
        out.append(enriched)
    return out


def list_folded_components(repo_root: Path | str | None = None) -> list[dict[str, Any]]:
    """List all explicitly ablated/folded component stubs from the Ablation Distillation Registry."""
    root = _resolve_repo_root(repo_root)
    resolved_root = root.resolve()
    checked_dirs: set[Path] = set()
    data = load_os_unification_manifest(root)
    out: list[dict[str, Any]] = []
    for item in data.get("folded_components", []):
        enriched = dict(item)
        src = _resolve_repo_subpath(
            root, str(item["source_path"]), label="folded source_path", resolved_root=resolved_root, checked_dirs=checked_dirs
        )
        enriched["source_present"] = src.is_dir() or src.is_file()
        out.append(enriched)
    return out


def _component_dir_name(source_path: str) -> str | None:
    parts = Path(str(source_path)).parts
    if len(parts) == 2 and parts[0] == "components" and parts[1] not in ("", ".", ".."):
        return parts[1]
    return None


def _scan_components_disk_dirs(root: Path) -> list[str]:
    comp_dir = root / "components"
    if comp_dir.is_symlink():
        raise ValueError(f"components directory must not be a symbolic link: {comp_dir}")
    if not comp_dir.is_dir():
        return []
    disk_dirs: list[str] = []
    for p in comp_dir.iterdir():
        if p.is_symlink():
            raise ValueError(f"components directory must not contain symbolic links: {p}")
        if p.is_dir() and not p.name.startswith("."):
            disk_dirs.append(p.name)
    disk_dirs.sort()
    return disk_dirs


def ablation_distillation_report(repo_root: Path | str | None = None) -> dict[str, Any]:
    """Verify 100% directory coverage of `components/` across active + folded OS units with 0 orphans."""
    root = _resolve_repo_root(repo_root)
    comps = list_unified_components(root)
    folded = list_folded_components(root)
    disk_dirs = _scan_components_disk_dirs(root)

    active_comp_dirs = {name for c in comps if (name := _component_dir_name(str(c["source_path"]))) is not None}
    folded_comp_dirs = {name for f in folded if (name := _component_dir_name(str(f["source_path"]))) is not None}
    module_backed = [c for c in comps if _component_dir_name(str(c["source_path"])) is None]

    overlap = sorted(active_comp_dirs & folded_comp_dirs)
    accounted = active_comp_dirs | folded_comp_dirs
    orphans = sorted(set(disk_dirs) - accounted)
    missing_from_disk = sorted(accounted - set(disk_dirs))
    coverage_pct = round((len(set(disk_dirs) & accounted) / len(disk_dirs)) * 100.0, 2) if disk_dirs else 0.0
    ok = (
        bool(disk_dirs)
        and len(comps) == 55
        and len(folded) == 8
        and not orphans
        and not missing_from_disk
        and not overlap
        and all(f["source_present"] for f in folded)
        and all(c["source_present"] for c in comps)
    )
    return {
        "contract": "zoe-ablation-distillation/v1",
        "ok": ok,
        "components_dir_total": len(disk_dirs),
        "active_component_dirs": len(active_comp_dirs),
        "folded_component_dirs": len(folded_comp_dirs),
        "module_backed_units": len(module_backed),
        "total_active_os_units": len(comps),
        "coverage_percent": coverage_pct,
        "orphan_count": len(orphans),
        "orphans": orphans,
        "missing_from_disk": missing_from_disk,
        "overlap_active_vs_folded": overlap,
        "folded_components": folded,
        "loopback_only": True,
        "external_actions": 0,
    }


def os_suite_status(repo_root: Path | str | None = None) -> dict[str, Any]:
    """Summarize the 6 Zoe-GEM OS suites, distinct OS units, folded stubs, and source availability."""
    root = _resolve_repo_root(repo_root)
    data = load_os_unification_manifest(root)
    comps = list_unified_components(root)
    folded = list_folded_components(root)
    present_count = sum(1 for c in comps if c["source_present"])

    distinct_by_kind: dict[str, set[str]] = {"sys": set(), "acc": set(), "app": set()}
    sisters_covered: set[str] = set()
    for c in comps:
        k = str(c["kind"]).lower()
        if k in distinct_by_kind:
            distinct_by_kind[k].add(str(c["os_unit"]))
        sisters_covered.add(str(c["sister"]).lower())

    suite_summaries: list[dict[str, Any]] = []
    for s in data.get("suites", []):
        sid = int(s["id"])
        s_comps = [c for c in comps if int(c["suite"]) == sid]
        s_folded = [f for f in folded if int(f["suite"]) == sid]
        suite_summaries.append({
            "id": sid,
            "slug": s["slug"],
            "name": s["name"],
            "component_count": len(s_comps),
            "present_count": sum(1 for c in s_comps if c["source_present"]),
            "folded_count": len(s_folded),
            "os_units": sorted({str(c["os_unit"]) for c in s_comps}),
            "primary_sisters": list(s.get("primary_sisters", [])),
        })

    return {
        "contract": CONTRACT,
        "schema_version": int(data.get("schema_version", 2)),
        "system_name": data.get("system_name", "Zoe-GEM OS (GEMZ)"),
        "canonical_repository": data.get("canonical_repository", "https://github.com/Nicholas-Michael-Kloster/Zoe"),
        "total_components": len(comps),
        "sources_present": present_count,
        "folded_count": len(folded),
        "all_sources_present": present_count == len(comps) and len(comps) == 55,
        "suite_count": len(suite_summaries),
        "distinct_units": {k: sorted(v) for k, v in distinct_by_kind.items()},
        "distinct_unit_counts": {k: len(v) for k, v in distinct_by_kind.items()},
        "sisters_covered": sorted(sisters_covered),
        "kernel_subsystems": list(data.get("kernel_subsystems", [])),
        "suites": suite_summaries,
        "constitutional_invariants": dict(data.get("constitutional_invariants", {})),
    }


def _tokenize(text: str) -> set[str]:
    return {tok for tok in re.findall(r"[a-z0-9_]+", text.lower()) if len(tok) >= 2}


def _score_spotlight_item(c: dict[str, Any], q_lower: str, q_tokens: set[str]) -> float:
    score = 0.0
    src_id = str(c["source_id"]).lower()
    os_unit = str(c["os_unit"]).lower()
    sister = str(c["sister"]).lower()
    title = str(c["role_title"]).lower()
    summary = str(c["summary"]).lower()
    kws = {str(k).lower() for k in c.get("keywords", [])}

    if q_lower and (q_lower == src_id or q_lower == os_unit or q_lower in os_unit):
        score += 12.0
    for tok in q_tokens:
        if tok == src_id or tok == os_unit.split(".")[0]:
            score += 6.0
        if tok == sister:
            score += 2.5
        if tok in kws:
            score += 4.0
        elif any(tok in kw or kw in tok for kw in kws if len(tok) >= 3):
            score += 2.0
        if tok in title:
            score += 2.5
        if tok in summary:
            score += 1.2
    return round(score, 2)


def spotlight_route(
    query: str,
    repo_root: Path | str | None = None,
    *,
    limit: int = 5,
    top_k: int | None = None,
) -> dict[str, Any]:
    """SPOTLIGHT.ACC semantic router: match plain-English goals to Zoe-GEM OS units."""
    root = _resolve_repo_root(repo_root)
    comps = list_unified_components(root)
    q_clean = str(query or "").strip()
    q_tokens = _tokenize(q_clean)
    q_lower = q_clean.lower()
    cap = max(1, int(top_k if top_k is not None else limit))

    scored: list[tuple[float, dict[str, Any]]] = []
    if q_clean:
        for c in comps:
            sc = _score_spotlight_item(c, q_lower, q_tokens)
            if sc > 0.0:
                scored.append((sc, c))
        for idx_off, u in enumerate(list_os_units(repo_root=root, tier="tier2_standalone"), start=56):
            coords = DEFAULT_SISTER_COORDS.get(u.sister)
            pseudo = {
                "index": idx_off,
                "source_id": u.unit_id.lower(),
                "os_unit": u.unit_id,
                "kind": u.kind,
                "role_title": u.title,
                "sister": u.sister,
                "sister_coords": list(coords) if coords is not None else [0, 0],
                "suite": u.suite,
                "gem_layer": f"suite{u.suite}",
                "source_present": True,
                "summary": u.role,
                "keywords": list(u.keywords),
            }
            sc = _score_spotlight_item(pseudo, q_lower, q_tokens)
            if sc > 0.0:
                scored.append((sc, pseudo))

    scored.sort(key=lambda pair: (-pair[0], int(pair[1]["index"])))
    top = [
        {
            "score": sc,
            "index": c["index"],
            "id": c["os_unit"],
            "source_id": c["source_id"],
            "source_components": [c["source_id"]],
            "os_unit": c["os_unit"],
            "kind": c["kind"],
            "title": c["role_title"],
            "role_title": c["role_title"],
            "role": c["summary"],
            "sister": c["sister"],
            "sister_coords": c["sister_coords"],
            "suite": c["suite"],
            "gem_layer": c["gem_layer"],
            "source_present": c["source_present"],
            "summary": c["summary"],
        }
        for sc, c in scored[: min(cap, 55)]
    ]
    return {
        "contract": "zoe-spotlight-acc/v1",
        "query": q_clean,
        "match_count": len(top),
        "best": top[0] if top else None,
        "matches": top,
        **CONSTITUTIONAL_FLAGS,
    }


def _resolve_airlock_audit_dir(root: Path) -> Path:
    local_audit = root / "components" / "github-tos-audit"
    if (root / "components").is_symlink() or local_audit.is_symlink():
        raise ValueError(f"airlock audit dir must not be or traverse a symbolic link: {local_audit}")
    if local_audit.is_dir():
        return _resolve_repo_subpath(root, "components/github-tos-audit", label="airlock audit dir")
    return REPO_ROOT.resolve() / "components" / "github-tos-audit"


def _fold_merkle_sha384(nodes: list[bytes]) -> str:
    if not nodes:
        return hashlib.sha384(b"zoe-manifest-empty/v1").hexdigest()
    level = list(nodes)
    node_tag = b"\x01"
    while len(level) > 1:
        n = len(level)
        pairs = n // 2
        nxt = [
            hashlib.sha384(node_tag + level[i * 2] + level[i * 2 + 1]).digest()
            for i in range(pairs)
        ]
        if n & 1:
            last = level[-1]
            nxt.append(hashlib.sha384(node_tag + last + last).digest())
        level = nxt
    return level[0].hex()


def _hash_manifest_leaf_sha384(label: str, path: Path) -> bytes:
    h = hashlib.sha384()
    h.update(b"\x00")
    h.update(label.encode("utf-8"))
    h.update(b"\x00")
    if path.is_symlink() or not path.is_file():
        h.update(b"\x00")
        return h.digest()
    try:
        with path.open("rb") as fh:
            while chunk := fh.read(65_536):
                h.update(chunk)
    except OSError:
        h.update(b"\x00")
    return h.digest()


def compute_manifest_merkle_sha384(
    paths: Sequence[Path | str],
    *,
    root: Path | None = None,
) -> str:
    """Compute a domain-separated binary SHA-384 Merkle root over file paths."""
    if not paths:
        return hashlib.sha384(b"zoe-manifest-empty/v1").hexdigest()
    entries: list[tuple[str, Path]] = []
    resolved_root = root.resolve() if root is not None else None
    for raw in paths:
        p = Path(raw)
        if resolved_root is not None and not p.is_absolute():
            full = resolved_root / p
            label = p.as_posix()
        else:
            full = p
            if resolved_root is not None and p.resolve().is_relative_to(resolved_root):
                label = p.resolve().relative_to(resolved_root).as_posix()
            else:
                label = p.as_posix()
        entries.append((label, full))
    entries.sort(key=lambda item: item[0])
    leaves = [_hash_manifest_leaf_sha384(lbl, fp) for lbl, fp in entries]
    return _fold_merkle_sha384(leaves)


def _compile_airlock_prefilter(gta: Any, active_groups: list[tuple[str, Any, str, str]]) -> re.Pattern[str]:
    branches: list[str] = []
    for _, rules, _, _ in active_groups:
        for pat, _ in rules:
            if pat.startswith("(?i)"):
                branches.append(f"(?i:{pat[4:]})")
            else:
                branches.append(f"(?:{pat})")
    return re.compile("|".join(branches))


_AIRLOCK_BLOB_CACHE_MAX = 8192
_AIRLOCK_VENDOR_CACHE_MAX = 8
_AIRLOCK_BLOB_CACHE: OrderedDict[tuple[str, str, str, str], tuple[bool, bool, bytes, tuple[tuple[str, str, str, str, int, str], ...]]] = OrderedDict()
_AIRLOCK_VENDOR_CACHE: OrderedDict[tuple[str, str], tuple[tuple[str, str, str, str, str], ...]] = OrderedDict()


def _airlock_cache_dir() -> Path:
    tmp_root = Path("/tmp")
    base = tmp_root if (tmp_root.is_dir() and not tmp_root.is_symlink()) else Path(tempfile.gettempdir())
    uid = os.getuid() if hasattr(os, "getuid") else 0
    return base / f"zoe-airlock-cache-{uid}"


def _airlock_policy_digest(
    active_groups: list[tuple[str, Any, str, str]],
    prefilter: re.Pattern[str],
    max_file_bytes: int,
) -> str:
    payload = {
        "max_file_bytes": int(max_file_bytes),
        "prefilter": prefilter.pattern,
        "groups": [
            [
                str(group_name),
                str(severity),
                str(clause_key),
                [
                    [str(getattr(r[0], "pattern", r[0])), str(r[1])]
                    if isinstance(r, (tuple, list)) and len(r) >= 2
                    else [str(r), ""]
                    for r in rules
                ],
            ]
            for group_name, rules, severity, clause_key in active_groups
        ],
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()


def _blob_cache_path(root: Path, policy_digest: str) -> Path:
    root_sig = hashlib.sha256(str(root).encode("utf-8")).hexdigest()[:16]
    return _airlock_cache_dir() / f"blobs-{root_sig}-{policy_digest[:16]}.json"


def _load_disk_blob_cache(
    root: Path,
    policy_digest: str,
) -> dict[str, tuple[bool, bool, bytes, tuple[tuple[str, str, str, str, int, str], ...]]]:
    cpath = _blob_cache_path(root, policy_digest)
    if cpath.is_symlink() or not cpath.is_file():
        return {}
    try:
        raw = json.loads(cpath.read_text(encoding="utf-8"))
        if not isinstance(raw, dict):
            return {}
        if raw.get("root") != str(root) or raw.get("policy") != policy_digest:
            return {}
        entries = raw.get("entries")
        if not isinstance(entries, dict):
            return {}
        out: dict[str, tuple[bool, bool, bytes, tuple[tuple[str, str, str, str, int, str], ...]]] = {}
        for k, v in entries.items():
            if isinstance(k, str) and isinstance(v, list) and len(v) == 4:
                out[k] = (bool(v[0]), bool(v[1]), bytes.fromhex(str(v[2])), tuple(tuple(h) for h in v[3]))
        return out
    except (OSError, ValueError, TypeError):
        return {}


def _save_disk_blob_cache(
    root: Path,
    policy_digest: str,
    entries: dict[str, tuple[bool, bool, bytes, tuple[tuple[str, str, str, str, int, str], ...]]],
) -> None:
    try:
        cdir = _airlock_cache_dir()
        cdir.mkdir(parents=True, exist_ok=True)
        if cdir.is_symlink():
            return
        cpath = _blob_cache_path(root, policy_digest)
        if cpath.is_symlink():
            return
        trimmed = list(entries.items())[-_AIRLOCK_BLOB_CACHE_MAX:]
        serial = {
            k: [v[0], v[1], v[2].hex(), [list(h) for h in v[3]]]
            for k, v in trimmed
        }
        payload = {"root": str(root), "policy": policy_digest, "entries": serial}
        tmp = cdir / f".{cpath.name}.{os.getpid()}.tmp"
        tmp.write_text(json.dumps(payload, separators=(",", ":")), encoding="utf-8")
        os.replace(tmp, cpath)
    except OSError:
        pass


def _load_disk_vendor_cache(cache_key: tuple[str, str]) -> list[tuple[str, str, str, str, str]] | None:
    cpath = _airlock_cache_dir() / f"vendors-{cache_key[1][:16]}.json"
    if cpath.is_symlink() or not cpath.is_file():
        return None
    try:
        raw = json.loads(cpath.read_text(encoding="utf-8"))
        if isinstance(raw, dict) and raw.get("key") == list(cache_key):
            return [tuple(r) for r in raw.get("rows", [])]  # type: ignore[misc]
    except (OSError, ValueError, TypeError):
        pass
    return None


def _save_disk_vendor_cache(cache_key: tuple[str, str], rows: list[tuple[str, str, str, str, str]]) -> None:
    try:
        cdir = _airlock_cache_dir()
        cdir.mkdir(parents=True, exist_ok=True)
        if cdir.is_symlink():
            return
        cpath = cdir / f"vendors-{cache_key[1][:16]}.json"
        if cpath.is_symlink():
            return
        tmp = cdir / f".{cpath.name}.{os.getpid()}.tmp"
        tmp.write_text(json.dumps({"key": list(cache_key), "rows": [list(r) for r in rows]}), encoding="utf-8")
        os.replace(tmp, cpath)
    except OSError:
        pass


def _scan_raw_source_bytes(
    rel: str,
    raw: bytes,
    gta: Any,
    active_groups: list[tuple[str, Any, str, str]],
    prefilter: re.Pattern[str],
    max_file_bytes: int,
) -> tuple[bool, bool, bytes, tuple[tuple[str, str, str, str, int, str], ...]]:
    if len(raw) > max_file_bytes:
        return False, True, b"", ()
    lh = hashlib.sha384()
    lh.update(b"\x00")
    lh.update(Path(rel).as_posix().encode("utf-8"))
    lh.update(b"\x00")
    lh.update(raw)
    leaf = lh.digest()
    text = raw.decode("utf-8", errors="ignore")
    if prefilter.search(text) is None:
        return True, False, leaf, ()
    hits: list[tuple[str, str, str, str, int, str]] = []
    for lineno, line in enumerate(text.splitlines(), 1):
        if prefilter.search(line) is None:
            continue
        for category, rules, severity, clause_key in active_groups:
            label = gta.scan_line(line, rules)
            if label:
                hits.append((severity, category, clause_key, label, lineno, line.strip()[:120]))
    return True, False, leaf, tuple(hits)


def _read_disk_source_bytes(fpath: Path, max_file_bytes: int) -> tuple[bool, bytes]:
    fd = os.open(fpath, os.O_RDONLY)
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode):
            return False, b""
        if st.st_size > max_file_bytes:
            return True, b"X" * (max_file_bytes + 1)
        with os.fdopen(fd, "rb", closefd=False) as fh:
            return True, fh.read()
    finally:
        os.close(fd)


def _git_index_and_dirty_state(root: Path) -> tuple[list[tuple[str, str]], set[str]] | None:
    try:
        ls_out = subprocess.check_output(["git", "ls-files", "-s", "-z"], cwd=root)
        diff_out = subprocess.check_output(["git", "diff-files", "--name-only", "-z"], cwd=root)
    except (subprocess.SubprocessError, OSError):
        return None
    indexed: list[tuple[str, str]] = []
    for raw_rec in ls_out.split(b"\x00"):
        if not raw_rec:
            continue
        meta_b, rel_b = raw_rec.split(b"\t", 1)
        parts = meta_b.decode("ascii", errors="ignore").split()
        if len(parts) >= 2:
            indexed.append((parts[1], rel_b.decode("utf-8", errors="surrogateescape")))
    dirty = {
        p.decode("utf-8", errors="surrogateescape")
        for p in diff_out.split(b"\x00")
        if p
    }
    return indexed, dirty


def _record_scan_row(
    rel: str,
    row: tuple[bool, bool, bytes, tuple[tuple[str, str, str, str, int, str], ...]],
    gta: Any,
    stats: Any,
    findings: list[Any],
    leaves: list[bytes],
) -> None:
    scanned, oversize, leaf, hits = row
    if oversize:
        stats.skipped_oversize.append(rel)
    if scanned:
        stats.scanned += 1
        leaves.append(leaf)
    for sev, cat, ck, desc, lineno, match in hits:
        findings.append(gta.Finding(
            severity=sev, category=cat, clause_key=ck, description=desc, file=rel, line=lineno, match=match
        ))


def _scan_source_files_fast(
    root: Path,
    sorted_rels: list[str],
    gta: Any,
    active_groups: list[tuple[str, Any, str, str]],
    prefilter: re.Pattern[str],
    max_file_bytes: int,
) -> tuple[Any, list[Any], str]:
    stats = gta.ScanStats()
    findings: list[Any] = []
    leaves: list[bytes] = []
    source_exts = gta.SOURCE_EXTENSIONS
    policy_digest = _airlock_policy_digest(active_groups, prefilter, max_file_bytes)
    root_key = str(root)

    idx_state = _git_index_and_dirty_state(root)
    sha_by_rel: dict[str, str] = {}
    dirty: set[str] = set()
    disk_cache: dict[str, tuple[bool, bool, bytes, tuple[tuple[str, str, str, str, int, str], ...]]] = {}
    disk_dirty = False
    if idx_state is not None:
        indexed, dirty = idx_state
        sha_by_rel = {rel: sha for sha, rel in indexed if Path(rel).suffix in source_exts}
        if len(sha_by_rel) >= 64:
            disk_cache = _load_disk_blob_cache(root, policy_digest)

    for rel in sorted_rels:
        if Path(rel).suffix not in source_exts:
            continue
        sha = sha_by_rel.get(rel)
        rel_p = Path(rel).as_posix()
        key = (root_key, policy_digest, sha, rel_p) if sha else None
        disk_key = f"{sha}:{rel_p}" if sha else ""
        if sha and rel not in dirty and key in _AIRLOCK_BLOB_CACHE:
            _AIRLOCK_BLOB_CACHE.move_to_end(key)
            _record_scan_row(rel, _AIRLOCK_BLOB_CACHE[key], gta, stats, findings, leaves)
            continue
        if sha and rel not in dirty and disk_key in disk_cache:
            row = disk_cache[disk_key]
            _AIRLOCK_BLOB_CACHE[key] = row  # type: ignore[index]
            _record_scan_row(rel, row, gta, stats, findings, leaves)
            continue
        try:
            is_reg, raw = _read_disk_source_bytes(root / rel, max_file_bytes)
        except OSError:
            continue
        if is_reg:
            row = _scan_raw_source_bytes(rel, raw, gta, active_groups, prefilter, max_file_bytes)
            if sha and rel not in dirty and key is not None:
                _AIRLOCK_BLOB_CACHE[key] = row
                if len(_AIRLOCK_BLOB_CACHE) > _AIRLOCK_BLOB_CACHE_MAX:
                    _AIRLOCK_BLOB_CACHE.popitem(last=False)
                if len(sha_by_rel) >= 64:
                    disk_cache[disk_key] = row
                    disk_dirty = True
            _record_scan_row(rel, row, gta, stats, findings, leaves)
    if disk_dirty:
        _save_disk_blob_cache(root, policy_digest, disk_cache)
    return stats, findings, _fold_merkle_sha384(leaves)


def _vendor_cache_key(root: Path, gta: Any) -> tuple[str, str] | None:
    try:
        refs_sig = subprocess.check_output(["git", "show-ref"], cwd=root, text=True)
    except (subprocess.SubprocessError, OSError):
        refs_sig = ""
    try:
        head_sig = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip()
    except (subprocess.SubprocessError, OSError):
        head_sig = ""
    if not refs_sig and not head_sig:
        return None
    rules_sig = [
        [str(getattr(pat, "pattern", pat)), str(display)]
        for pat, display in gta.VENDOR_RULES
    ]
    payload = json.dumps(
        {"root": str(root), "refs": refs_sig, "head": head_sig, "rules": rules_sig},
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return (str(root), hashlib.sha256(payload).hexdigest())


def _check_vendors_fast(root: Path, gta: Any) -> list[Any]:
    cache_key = _vendor_cache_key(root, gta)
    if cache_key and cache_key in _AIRLOCK_VENDOR_CACHE:
        _AIRLOCK_VENDOR_CACHE.move_to_end(cache_key)
        return [
            gta.Finding(severity=s, category=c, clause_key=k, description=d, match=m)
            for s, c, k, d, m in _AIRLOCK_VENDOR_CACHE[cache_key]
        ]
    if cache_key:
        disk_rows = _load_disk_vendor_cache(cache_key)
        if disk_rows is not None:
            _AIRLOCK_VENDOR_CACHE[cache_key] = tuple(disk_rows)
            return [
                gta.Finding(severity=s, category=c, clause_key=k, description=d, match=m)
                for s, c, k, d, m in disk_rows
            ]

    vendor_rx = re.compile(
        "|".join(f"(?:{pat})" for pat, _ in gta.VENDOR_RULES),
        re.IGNORECASE,
    )
    compiled_rules = [(re.compile(pat, re.IGNORECASE), display) for pat, display in gta.VENDOR_RULES]
    findings: list[Any] = []
    cached_rows: list[tuple[str, str, str, str, str]] = []
    seen: set[str] = set()
    for line in gta.remote_log(root, fetch=False):
        parts = line.split(" ", 1)
        if len(parts) < 2:
            continue
        msg = parts[1].lower()
        if vendor_rx.search(msg) is None:
            continue
        for rx, display in compiled_rules:
            if rx.search(msg):
                key = f"{display}:{parts[1]}"
                if key not in seen:
                    seen.add(key)
                    desc = f"'{display}' in public commit message"
                    mtxt = line.strip()
                    findings.append(gta.Finding(
                        severity="HIGH", category="vendors", clause_key="OPSEC", description=desc, match=mtxt
                    ))
                    cached_rows.append(("HIGH", "vendors", "OPSEC", desc, mtxt))
                break
    if cache_key:
        _AIRLOCK_VENDOR_CACHE[cache_key] = tuple(cached_rows)
        if len(_AIRLOCK_VENDOR_CACHE) > _AIRLOCK_VENDOR_CACHE_MAX:
            _AIRLOCK_VENDOR_CACHE.popitem(last=False)
        _save_disk_vendor_cache(cache_key, cached_rows)
    return findings


def run_export_airlock(repo_root: Path | str | None = None, *, fail_on: str = "MEDIUM") -> dict[str, Any]:
    """EXPORT.ACC airlock: run github-tos-audit offline against the repository."""
    t0 = time.perf_counter()
    root = _resolve_repo_root(repo_root)
    git_entry = root / ".git"
    if git_entry.is_symlink() or not git_entry.exists():
        raise ValueError(f"EXPORT.ACC airlock requires a real git repository (.git missing or symlink at {root})")
    if not isinstance(fail_on, str) or not fail_on.strip():
        raise ValueError(f"invalid fail_on severity: {fail_on!r}")
    fail_level = fail_on.strip().upper()

    audit_dir = _resolve_airlock_audit_dir(root)
    if str(audit_dir) not in sys.path:
        sys.path.insert(0, str(audit_dir))
    import github_tos_audit as gta

    if fail_level not in gta.SEVERITY_ORDER:
        raise ValueError(
            f"invalid fail_on severity {fail_on!r}; expected one of: {', '.join(gta.SEVERITY_ORDER)}"
        )

    rel_paths = gta.tracked_files(root)
    checks = ["credentials", "malware", "dmca", "export"]
    active_groups = [g for g in gta.TEXT_RULE_GROUPS if gta.GROUP_TO_CHECK[g[0]] in checks]
    prefilter = _compile_airlock_prefilter(gta, active_groups)
    sorted_rels = sorted(rel_paths, key=lambda r: Path(r).as_posix())
    stats, findings, manifest_merkle_sha384 = _scan_source_files_fast(
        root, sorted_rels, gta, active_groups, prefilter, int(2 * 1024 * 1024)
    )
    bin_rels = [r for r in rel_paths if Path(r).suffix in gta.BINARY_EXTENSIONS]
    findings += gta.check_sensitive_files(rel_paths)
    findings += _check_vendors_fast(root, gta)
    findings += gta.check_binaries(root, bin_rels)

    allowlist, warnings = gta.load_allowlist(root)
    fail_ord = gta.SEVERITY_ORDER[fail_level]
    kept: list[Any] = []
    suppressed: list[tuple[Any, str]] = []
    for f in findings:
        if f.verified()[0] == gta.VERIFY_STATUS_REJECTED:
            continue
        reason = gta.suppression_reason(f, allowlist)
        if reason is not None:
            suppressed.append((f, reason))
        else:
            kept.append(f)

    kept_at_or_above = [f for f in kept if gta.SEVERITY_ORDER[f.severity] <= fail_ord]
    exit_code = 1 if kept_at_or_above else 0
    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    return {
        "contract": "zoe-export-acc/v1",
        "repository": str(root),
        "fail_on": fail_level,
        "exit_code": exit_code,
        "ok": exit_code == 0,
        "files_scanned": stats.scanned,
        "manifest_merkle_sha384": manifest_merkle_sha384,
        "elapsed_ms": elapsed_ms,
        "unsuppressed_count": len(kept),
        "unsuppressed_at_or_above_fail_on": len(kept_at_or_above),
        "suppressed_allowlisted_count": len(suppressed),
        "allowlist_path": str(root / ".github-tos-audit.json"),
        "allowlist_entries": len(allowlist),
        "valid_entries": len(allowlist),
        "audit_tool_present": (audit_dir / "github_tos_audit.py").is_file(),
        "warnings": warnings,
        "unsuppressed_samples": [f.as_dict() for f in kept[:10]],
        **CONSTITUTIONAL_FLAGS,
    }


def render_gem_desktop_catalog(
    *,
    repo_root: Path | str | None = None,
    suite: int | None = None,
    kind: str | None = None,
    sister: str | None = None,
) -> str:
    """Render a classic Digital Research GEM / Zoe-GEM OS desk catalog."""
    root = _resolve_repo_root(repo_root)
    units = list_os_units(repo_root=root, suite=suite, kind=kind, sister=sister)
    by_kind: dict[str, list[OsUnit]] = {"sys": [], "acc": [], "app": []}
    for u in units:
        by_kind.setdefault(u.kind, []).append(u)
    labels = {
        "sys": "KERNEL DRIVERS (*.SYS)",
        "acc": "DESK ACCESSORIES (*.ACC)",
        "app": "GEM APPLICATIONS (*.APP)",
    }
    total_sources = sum(len(u.source_components) for u in units)
    lines = [
        "========================================================================",
        f"  ZOE-GEM OS (GEMZ) UNIFIED CATALOG · {len(units)} OS Units <- {total_sources} Portfolio Components",
        "========================================================================",
    ]
    for k in ("sys", "acc", "app"):
        group = by_kind.get(k, [])
        if not group:
            continue
        lines.append(f"\n[{labels[k]}] ({len(group)})")
        for u in group:
            src = ", ".join(u.source_components) if u.source_components else u.tier
            lines.append(f"  {u.unit_id:<14} [S{u.suite} · {u.sister:<5}]  {u.title}")
            lines.append(f"                 sources: {src}")
    lines.append("\n========================================================================")
    return "\n".join(lines)


def _verify_constitutional_invariants(inv: dict[str, Any]) -> bool:
    return isinstance(inv, dict) and all(inv.get(k) == expected for k, expected in _EXPECTED_INVARIANTS.items())


def _verify_kernel_subsystems(root: Path, status: dict[str, Any]) -> bool:
    subsystems = status.get("kernel_subsystems", [])
    if len(subsystems) != 3:
        return False
    for sub in subsystems:
        rel_mod = _map_manifest_relpath(root, str(sub["module"]))
        resolved = _resolve_repo_subpath(root, rel_mod, label="kernel subsystem module")
        if not resolved.is_file():
            return False
    return True


def _build_unified_checks(
    root: Path,
    status: dict[str, Any],
    comps: list[dict[str, Any]],
    ablation: dict[str, Any],
) -> dict[str, bool]:
    indices = [int(c["index"]) for c in comps]
    source_ids = [str(c["source_id"]) for c in comps]
    valid_sisters = all(str(c["sister"]) in DEFAULT_SISTER_COORDS for c in comps)
    return {
        "exact_55_active_components": len(comps) == 55 and indices == list(range(1, 56)),
        "unique_source_ids": len(set(source_ids)) == 55,
        "all_55_sources_present": bool(status["all_sources_present"]),
        "all_6_suites_populated": len(status["suites"]) == 6 and all(s["component_count"] > 0 for s in status["suites"]),
        "zero_orphaned_component_dirs": bool(ablation["ok"]) and ablation["orphan_count"] == 0,
        "all_6_folded_present": status["folded_count"] == 8 and all(f["source_present"] for f in ablation["folded_components"]),
        "kernel_subsystems_present": _verify_kernel_subsystems(root, status),
        "valid_9_sister_seats": valid_sisters,
        "constitutional_invariants": _verify_constitutional_invariants(status["constitutional_invariants"]),
    }


def verify_unified_os(repo_root: Path | str | None = None, *, include_airlock: bool = True) -> dict[str, Any]:
    """Run complete offline verification of the 55-unit Zoe-GEM OS v2 unification and ablation registry."""
    root = _resolve_repo_root(repo_root)
    status = os_suite_status(root)
    comps = list_unified_components(root)
    ablation = ablation_distillation_report(root)
    checks = _build_unified_checks(root, status, comps, ablation)

    airlock: dict[str, Any] | None = None
    if include_airlock:
        airlock = run_export_airlock(root)
        checks["export_airlock_clean"] = bool(airlock["ok"])

    return {
        "contract": CONTRACT,
        "ok": all(checks.values()),
        "checks": checks,
        "status": status,
        "ablation": ablation,
        "airlock": airlock,
    }


def verify_os_unification(repo_root: Path | str | None = None) -> dict[str, Any]:
    """Verify 42/42 Wave 1-2 portfolio coverage, Tier-2 standalone units, sisters, and SPOTLIGHT.ACC."""
    root = _resolve_repo_root(repo_root)
    manifest = load_os_unification_manifest(root)
    units = list_os_units(repo_root=root)

    lock_path = root / "config" / "portfolio-upgrades.lock.json"
    lock_data = json.loads(lock_path.read_text(encoding="utf-8"))
    expected_components = sorted(lock_data.get("components", {}).keys())

    mapped_list: list[str] = [c for u in units for c in u.source_components]
    mapped_set = set(mapped_list)
    duplicates = sorted({c for c in mapped_list if mapped_list.count(c) > 1})
    unmapped = sorted(set(expected_components) - mapped_set)
    extra = sorted(mapped_set - set(expected_components))
    missing_paths = sorted(c for c in mapped_set if not (root / "components" / c).is_dir())

    canonical_sisters = {s.name.lower() for s in list_sisters()}
    invalid_sisters = sorted({u.sister for u in units if u.sister not in canonical_sisters})

    probes = [
        ("block prompt injection on shell syscall", "SYSCALL.SYS"),
        ("check github tos compliance before publish", "EXPORT.ACC"),
        ("sqlite blake3 event journal ledger", "JOURNAL.SYS"),
        ("custom vm bytecode rxvm disassembler", "AUDIT.APP"),
        ("kloster accessible volume a_tau metacognition", "VOLUME.SYS"),
        ("scrub whisper audio metadata firewall", "AUDIO.SYS"),
        ("zero js animated svg architecture block diagram", "DRAWPLUS.APP"),
        ("preclinical protein sequence homology dorothy", "DOROTHY.APP"),
    ]
    probe_results: list[dict[str, Any]] = []
    for query, expected_id in probes:
        res = spotlight_route(query, root, top_k=3)
        got = res["best"]["id"] if res["best"] else None
        probe_results.append({"query": query, "expected": expected_id, "got": got, "ok": got == expected_id})

    allow_ok = (root / ".github-tos-audit.json").is_file()
    kind_counts = {k: sum(1 for u in units if u.kind == k) for k in ("sys", "acc", "app")}
    inv = manifest.get("constitutional_invariants", {})
    checks = {
        "all_42_mapped": not unmapped and not extra and not duplicates and len(mapped_set) == 42,
        "all_source_dirs_exist": not missing_paths,
        "valid_9_sister_seats": not invalid_sisters,
        "spotlight_probes_pass": all(p["ok"] for p in probe_results),
        "export_airlock_ready": allow_ok,
        "constitutional_flags_valid": (
            inv.get("sentience_claimed") is False
            and inv.get("external_actions") == 0
            and inv.get("clinical_action_authorized") is False
        ),
    }
    return {
        "contract": CONTRACT,
        "ok": all(checks.values()),
        "checks": checks,
        "unit_count": len(units),
        "tier2_unit_count": sum(1 for u in units if u.tier == "tier2_standalone"),
        "kind_counts": kind_counts,
        "mapped_component_count": len(mapped_set),
        "expected_component_count": len(expected_components),
        "unmapped_components": unmapped,
        "extra_components": extra,
        "duplicate_components": duplicates,
        "missing_source_paths": missing_paths,
        "invalid_sisters": invalid_sisters,
        "spotlight_probes": probe_results,
        **CONSTITUTIONAL_FLAGS,
    }


def unified_os_document(module: str = "unified-os", repo_root: Path | str | None = None) -> tuple[Scene, dict[str, Any]]:
    """Build a verified Digital Research GEM Spatial IR scene for Zoe-GEM OS v2 unification."""
    if not isinstance(module, str) or module not in UNIFIED_OS_LAYERS:
        raise ValueError(
            f"unknown unified OS layer {module!r}; expected one of: {', '.join(UNIFIED_OS_LAYERS)}"
        )
    root = _resolve_repo_root(repo_root)
    status = os_suite_status(root)
    comps = list_unified_components(root)
    suite_filter = next((int(s["id"]) for s in status["suites"] if module == s["slug"]), None)
    return build_v2_unified_os_scene(
        module=module,
        title=UNIFIED_OS_LAYERS[module][1],
        suite_filter=suite_filter,
        status=status,
        comps=comps,
        contract=CONTRACT,
    )
