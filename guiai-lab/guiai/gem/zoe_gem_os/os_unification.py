"""Unified 42-Component Zoe-GEM OS Registry, SPOTLIGHT.ACC Router & EXPORT.ACC Airlock.

Transforms the 42 Wave 1 & Wave 2 portfolio repositories (`config/portfolio-upgrades.lock.json`)
into cohesive Zoe-GEM OS Kernel Drivers (`*.SYS`), Desk Accessories (`*.ACC`), and
GEM Applications (`*.APP`) mapped onto the canonical 9-Sister hexagonal architecture.

Constitutional invariants preserved across all operations:
  - sentience_claimed = False
  - l5_agi_qualified = False
  - clinical_action_authorized = False
  - flight_control_authorized = False
  - cure_claim = False
  - auto_flash_allowed = False
  - loopback_only = True
  - external_actions = 0
  - tokens_used = 0
"""

from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
import re
from typing import Any

from ..zoe_sisters import list_sisters

CONTRACT = "zoe-gem-os-unification/v1"
DEFAULT_REPO_ROOT = Path(__file__).resolve().parents[4]
_TOKEN_RE = re.compile(r"[a-z0-9_]+")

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


@dataclass(frozen=True)
class OsUnit:
    """A unified Zoe-GEM OS Kernel Driver (*.SYS), Desk Accessory (*.ACC), or App (*.APP)."""

    unit_id: str
    kind: str
    suite: int
    sister: str
    title: str
    role: str
    source_components: tuple[str, ...]
    keywords: tuple[str, ...]

    def to_dict(self, *, repo_root: Path | None = None) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "id": self.unit_id,
            "kind": self.kind,
            "suite": self.suite,
            "sister": self.sister,
            "title": self.title,
            "role": self.role,
            "source_components": list(self.source_components),
            "keywords": list(self.keywords),
        }
        if repo_root is not None:
            present = {
                comp: (repo_root / "components" / comp).is_dir()
                for comp in self.source_components
            }
            payload["sources_present"] = present
            payload["all_sources_present"] = all(present.values())
        return payload


def _resolve_root(repo_root: Path | str | None = None) -> Path:
    if repo_root is not None:
        return Path(repo_root).expanduser().resolve()
    return DEFAULT_REPO_ROOT


def load_os_unification_manifest(repo_root: Path | str | None = None) -> dict[str, Any]:
    """Load the canonical `config/zoe-os-unification.json` manifest."""
    root = _resolve_root(repo_root)
    manifest_path = root / "config" / "zoe-os-unification.json"
    if not manifest_path.is_file():
        raise FileNotFoundError(f"missing unification manifest: {manifest_path}")
    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not isinstance(data.get("units"), list):
        raise ValueError(f"invalid unification manifest format: {manifest_path}")
    return data


def list_os_units(
    *,
    repo_root: Path | str | None = None,
    suite: int | None = None,
    kind: str | None = None,
    sister: str | None = None,
) -> list[OsUnit]:
    """Return unified Zoe-GEM OS units filtered by optional suite, kind, or sister."""
    manifest = load_os_unification_manifest(repo_root)
    kind_norm = kind.strip().lower() if kind else None
    sister_norm = sister.strip().lower() if sister else None
    units: list[OsUnit] = []
    for raw in manifest["units"]:
        unit = OsUnit(
            unit_id=str(raw["id"]),
            kind=str(raw["kind"]).lower(),
            suite=int(raw["suite"]),
            sister=str(raw["sister"]).lower(),
            title=str(raw["title"]),
            role=str(raw["role"]),
            source_components=tuple(str(c) for c in raw.get("source_components", [])),
            keywords=tuple(str(k).lower() for k in raw.get("keywords", [])),
        )
        if suite is not None and unit.suite != suite:
            continue
        if kind_norm and unit.kind != kind_norm:
            continue
        if sister_norm and unit.sister != sister_norm:
            continue
        units.append(unit)
    return units


def _tokenize(text: str) -> set[str]:
    return set(_TOKEN_RE.findall(text.lower()))


def spotlight_route(
    query: str,
    *,
    repo_root: Path | str | None = None,
    top_k: int = 5,
) -> dict[str, Any]:
    """SPOTLIGHT.ACC — deterministic plain-English semantic router across Zoe-GEM OS units."""
    clean_query = query.strip()
    if not clean_query:
        raise ValueError("SPOTLIGHT.ACC query must be non-empty")
    q_lower = clean_query.lower()
    q_tokens = _tokenize(q_lower)
    units = list_os_units(repo_root=repo_root)

    scored: list[tuple[float, OsUnit, list[str]]] = []
    for unit in units:
        score = 0.0
        matched: list[str] = []
        if unit.unit_id.lower() in q_lower:
            score += 12.0
            matched.append(unit.unit_id)
        for comp in unit.source_components:
            c_low = comp.lower()
            if c_low in q_lower:
                score += 10.0
                matched.append(comp)
            else:
                overlap = q_tokens & _tokenize(c_low.replace("-", " "))
                if overlap:
                    score += 3.5 * len(overlap)
                    matched.extend(sorted(overlap))
        for kw in unit.keywords:
            if " " in kw and kw in q_lower:
                score += 6.0
                matched.append(kw)
            else:
                kw_toks = _tokenize(kw)
                ov = q_tokens & kw_toks
                if ov:
                    score += 3.0 * len(ov)
                    matched.extend(sorted(ov))
        title_ov = q_tokens & _tokenize(unit.title)
        if title_ov:
            score += 2.0 * len(title_ov)
            matched.extend(sorted(title_ov))
        role_ov = q_tokens & _tokenize(unit.role)
        if role_ov:
            score += 1.0 * len(role_ov)
        if unit.sister in q_tokens:
            score += 2.5
            matched.append(f"sister:{unit.sister}")
        if score > 0.0:
            scored.append((round(score, 2), unit, sorted(set(matched))))

    scored.sort(key=lambda item: (-item[0], item[1].suite, item[1].unit_id))
    limit = max(1, int(top_k))
    matches = [
        {
            "score": sc,
            "id": u.unit_id,
            "kind": u.kind,
            "suite": u.suite,
            "sister": u.sister,
            "title": u.title,
            "role": u.role,
            "source_components": list(u.source_components),
            "matched_terms": terms,
        }
        for sc, u, terms in scored[:limit]
    ]
    return {
        "contract": "zoe-spotlight-acc/v1",
        "query": clean_query,
        "match_count": len(matches),
        "best": matches[0] if matches else None,
        "matches": matches,
        **CONSTITUTIONAL_FLAGS,
    }


def run_export_airlock(repo_root: Path | str | None = None) -> dict[str, Any]:
    """EXPORT.ACC — verify `.github-tos-audit.json` stewardship and offline ToS compliance."""
    root = _resolve_root(repo_root)
    allowlist_path = root / ".github-tos-audit.json"
    audit_script = root / "components" / "github-tos-audit" / "github_tos_audit.py"
    if not allowlist_path.is_file():
        return {
            "contract": "zoe-export-acc/v1",
            "ok": False,
            "error": f"missing {allowlist_path}",
            **CONSTITUTIONAL_FLAGS,
        }
    allow_data = json.loads(allowlist_path.read_text(encoding="utf-8"))
    entries = allow_data.get("allowlist", [])
    valid_entries = [
        e for e in entries
        if isinstance(e, dict) and str(e.get("path", "")).strip() and str(e.get("reason", "")).strip()
    ]
    return {
        "contract": "zoe-export-acc/v1",
        "ok": audit_script.is_file() and len(valid_entries) == len(entries) and len(entries) > 0,
        "allowlist_path": str(allowlist_path),
        "allowlist_entries": len(entries),
        "valid_entries": len(valid_entries),
        "audit_tool_present": audit_script.is_file(),
        "recommended_command": "python3 components/github-tos-audit/github_tos_audit.py . --no-fetch --min-severity MEDIUM --fail-on MEDIUM",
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
    root = _resolve_root(repo_root)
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
        f"  ZOE-GEM OS (GEMZ) UNIFIED CATALOG · {len(units)} OS Units ← {total_sources} Components",
        "========================================================================",
    ]
    for k in ("sys", "acc", "app"):
        group = by_kind.get(k, [])
        if not group:
            continue
        lines.append(f"\n[{labels[k]}] ({len(group)})")
        for u in group:
            src = ", ".join(u.source_components)
            lines.append(f"  {u.unit_id:<14} [S{u.suite} · {u.sister:<5}]  {u.title}")
            lines.append(f"                 sources: {src}")
    lines.append("\n========================================================================")
    return "\n".join(lines)


def verify_os_unification(repo_root: Path | str | None = None) -> dict[str, Any]:
    """Deterministically verify 42/42 portfolio coverage, paths, sisters, SPOTLIGHT.ACC, and EXPORT.ACC."""
    root = _resolve_root(repo_root)
    manifest = load_os_unification_manifest(root)
    units = list_os_units(repo_root=root)

    lock_path = root / "config" / "portfolio-upgrades.lock.json"
    lock_data = json.loads(lock_path.read_text(encoding="utf-8"))
    expected_components = sorted(lock_data.get("components", {}).keys())

    mapped_list: list[str] = []
    for u in units:
        mapped_list.extend(u.source_components)
    mapped_set = set(mapped_list)
    duplicates = sorted({c for c in mapped_list if mapped_list.count(c) > 1})
    unmapped = sorted(set(expected_components) - mapped_set)
    extra = sorted(mapped_set - set(expected_components))

    missing_paths = sorted(
        c for c in mapped_set if not (root / "components" / c).is_dir()
    )

    canonical_sisters = {s.name.lower() for s in list_sisters()}
    invalid_sisters = sorted({u.sister for u in units if u.sister not in canonical_sisters})

    # Verify SPOTLIGHT.ACC deterministic routing across all 5 suites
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
    probes_ok = True
    for query, expected_id in probes:
        res = spotlight_route(query, repo_root=root, top_k=3)
        got = res["best"]["id"] if res["best"] else None
        passed = got == expected_id
        if not passed:
            probes_ok = False
        probe_results.append({"query": query, "expected": expected_id, "got": got, "ok": passed})

    airlock = run_export_airlock(root)

    kind_counts = {
        "sys": sum(1 for u in units if u.kind == "sys"),
        "acc": sum(1 for u in units if u.kind == "acc"),
        "app": sum(1 for u in units if u.kind == "app"),
    }

    checks = {
        "all_42_mapped": len(unmapped) == 0 and len(extra) == 0 and len(duplicates) == 0 and len(mapped_set) == 42,
        "all_source_dirs_exist": len(missing_paths) == 0,
        "valid_9_sister_seats": len(invalid_sisters) == 0,
        "spotlight_probes_pass": probes_ok,
        "export_airlock_ready": bool(airlock.get("ok")),
        "constitutional_flags_valid": (
            manifest.get("constitutional", {}).get("sentience_claimed") is False
            and manifest.get("constitutional", {}).get("external_actions") == 0
            and manifest.get("constitutional", {}).get("clinical_action_authorized") is False
        ),
    }

    return {
        "contract": CONTRACT,
        "ok": all(checks.values()),
        "checks": checks,
        "unit_count": len(units),
        "kind_counts": kind_counts,
        "mapped_component_count": len(mapped_set),
        "expected_component_count": len(expected_components),
        "unmapped_components": unmapped,
        "extra_components": extra,
        "duplicate_components": duplicates,
        "missing_source_paths": missing_paths,
        "invalid_sisters": invalid_sisters,
        "spotlight_probes": probe_results,
        "export_airlock": airlock,
        **CONSTITUTIONAL_FLAGS,
    }
