"""Strictly read-only ecosystem discovery and snapshot aggregation.

Reads Honeycomb rooms, Roundtable briefs, Zoe-GEM OS unification metadata,
presentation catalogs, GitHub Pages repositories, Artline HTML studios,
``/proc`` PTY state, and R1 workstream artifacts without writing to external
trees, executing ``git``, or importing external packages.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .catalog import (
    ARTLINE_STUDIOS,
    COLORS,
    GITHUB_PAGES_REPOS,
    ROOMS_CATALOG,
    SISTERS,
    WORKSTREAMS_CATALOG,
)
from .constitution import get_constitutional_metadata
from .prober import (
    MONITORED_PORTS,
    MONITORED_SYSTEMD_UNITS,
    PORT_SPECS,
    probe_adb_devices,
    probe_all_ports,
    probe_systemd_units,
)

sys.dont_write_bytecode = True

DEFAULT_ROOMS_JSON = Path.home() / ".gemini/config/honeycomb_rooms.json"
DEFAULT_ROUNDTABLE_MD = Path.home() / ".gemini/config/honeycomb_roundtables/unified-one-hq.md"
DEFAULT_UNIFICATION_JSON = Path("/media/cowboy/research/zoe-monorepo/config/zoe-os-unification.json")
DEFAULT_DECKS_CATALOG_JSON = Path("/media/cowboy/research/zoe-monorepo/research/presentations/catalog.json")
DEFAULT_BRAIN_DB_DIR = Path("/home/cowboy/.gemini/antigravity-cli/brain/db7253a0-be67-4b37-9657-d0490f0a4425")
DEFAULT_NEURO_SUITE_DIR = Path("/home/cowboy/medical_research/real_tools/neuro_suite")
DEFAULT_MONOREPO_DIR = Path("/media/cowboy/research/zoe-monorepo")
DEFAULT_VOICE_DIR = Path("/home/cowboy/zoe-voice")
DEFAULT_ACOUSTIC_BRIDGE_DIR = Path("/home/cowboy/zoe-acoustic-bridge")
DEFAULT_EARS_MOUTH_BIN = Path("/home/cowboy/zoe-ears-mouth-sign")
DEFAULT_FRONTIER_UNDERSCORE_DIR = Path("/home/cowboy/zoe_frontier_os")
DEFAULT_FRONTIER_DASH_DIR = Path("/home/cowboy/zoe-frontier-os")
DEFAULT_DESKTOP_PY = Path("/home/cowboy/zoe_gem_desktop.py")
DEFAULT_HONEYCOMB_DIR = Path("/home/cowboy/.gemini/config/plugins/honeycomb-rooms")


def _safe_exists(path: Path) -> bool:
    try:
        return path.exists()
    except OSError:
        return False


def _safe_is_dir(path: Path) -> bool:
    try:
        return path.is_dir()
    except OSError:
        return False


def _safe_is_file(path: Path) -> bool:
    try:
        return path.is_file()
    except OSError:
        return False


def _safe_size(path: Path) -> int:
    try:
        return int(path.stat().st_size)
    except OSError:
        return 0


def scan_live_agy_ptys(proc_root: Path | None = None) -> dict[str, dict[str, Any]]:
    """Map active conversation_id -> {pid, tty} for running ``agy`` CLI processes."""
    found: dict[str, dict[str, Any]] = {}
    proc = Path("/proc") if proc_root is None else Path(proc_root)
    try:
        entries = list(proc.iterdir())
    except OSError:
        return found

    for entry in entries:
        if not entry.name.isdigit():
            continue
        try:
            comm = (entry / "comm").read_text(encoding="utf-8", errors="ignore").strip()
            if comm != "agy":
                continue
            tty = os.readlink(entry / "fd" / "0")
            if not tty.startswith("/dev/pts/"):
                continue
            for fd in (entry / "fd").iterdir():
                try:
                    target = os.readlink(fd)
                except OSError:
                    continue
                if "/presence/" in target and target.endswith(".lock"):
                    cid = Path(target).name[:-5]
                    found[cid] = {"pid": int(entry.name), "tty": tty}
                    break
        except OSError:
            continue
    return found


def _summarize_capsule(raw_capsule: Any) -> dict[str, Any]:
    """Summarize a room capsule safely without copying huge path lists."""
    if not isinstance(raw_capsule, dict):
        return {
            "summary": "",
            "msg_count": 0,
            "sha256": "",
            "epistemic_lane": "advisory_proposal",
            "captured_at": None,
            "extracted_at": None,
            "last_user": "",
            "file_count": 0,
            "edited_file_count": 0,
            "read_file_count": 0,
            "decisions_count": 0,
            "open_questions_count": 0,
            "ideas_count": 0,
            "recent_prompts": [],
        }

    sha = raw_capsule.get("sha256")
    if not isinstance(sha, str) or not sha:
        canonical = json.dumps(raw_capsule, sort_keys=True, default=str).encode("utf-8")
        sha = hashlib.sha256(canonical).hexdigest()

    last_user_raw = raw_capsule.get("last_user")
    last_user = str(last_user_raw or "")[:240]
    recent_prompts_raw = raw_capsule.get("recent_prompts")
    recent_prompts = (
        [str(p)[:160] for p in recent_prompts_raw[-5:]]
        if isinstance(recent_prompts_raw, list)
        else []
    )

    def _list_len(val: Any) -> int:
        return len(val) if isinstance(val, list) else 0

    return {
        "summary": str(raw_capsule.get("summary") or ""),
        "msg_count": int(raw_capsule.get("msg_count") or 0),
        "sha256": sha,
        "epistemic_lane": str(raw_capsule.get("epistemic_lane") or "advisory_proposal"),
        "captured_at": raw_capsule.get("captured_at"),
        "extracted_at": raw_capsule.get("extracted_at"),
        "last_user": last_user,
        "file_count": _list_len(raw_capsule.get("files")),
        "edited_file_count": _list_len(raw_capsule.get("edited_files")),
        "read_file_count": _list_len(raw_capsule.get("read_files")),
        "decisions_count": _list_len(raw_capsule.get("decisions")),
        "open_questions_count": _list_len(raw_capsule.get("open_questions")),
        "ideas_count": _list_len(raw_capsule.get("ideas")),
        "recent_prompts": recent_prompts,
    }


def _resolve_rooms_json(rooms_json_path: Path | None = None) -> Path:
    if rooms_json_path is not None:
        return Path(rooms_json_path)
    env_reg = os.environ.get("HONEYCOMB_REGISTRY_PATH")
    if env_reg:
        return Path(env_reg)
    env_cfg = os.environ.get("HONEYCOMB_CONFIG_DIR")
    if env_cfg:
        return Path(env_cfg) / "honeycomb_rooms.json"
    return Path.home() / ".gemini/config/honeycomb_rooms.json"


def _resolve_roundtable_md(roundtable_path: Path | None = None) -> Path:
    if roundtable_path is not None:
        return Path(roundtable_path)
    env_rt = os.environ.get("HONEYCOMB_ROUNDTABLES_DIR")
    if env_rt:
        return Path(env_rt) / "unified-one-hq.md"
    env_cfg = os.environ.get("HONEYCOMB_CONFIG_DIR")
    if env_cfg:
        return Path(env_cfg) / "honeycomb_roundtables/unified-one-hq.md"
    return Path.home() / ".gemini/config/honeycomb_roundtables/unified-one-hq.md"


def discover_rooms(
    rooms_json_path: Path | None = None,
    scan_proc: bool = True,
    proc_root: Path | None = None,
) -> dict[str, Any]:
    """Discover the 6 Honeycomb rooms from ``honeycomb_rooms.json`` + ``/proc``."""
    path = _resolve_rooms_json(rooms_json_path)
    source_available = False
    error: str | None = None
    raw_rooms: dict[str, Any] = {}
    updated_at: str | None = None

    try:
        raw_text = path.read_text(encoding="utf-8")
        parsed = json.loads(raw_text)
        if not isinstance(parsed, dict) or not isinstance(parsed.get("rooms"), dict):
            raise ValueError("honeycomb_rooms.json missing top-level 'rooms' mapping")
        raw_rooms = parsed["rooms"]
        updated_at = parsed.get("updated_at")
        source_available = True
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        error = str(exc)

    live_ptys = scan_live_agy_ptys(proc_root=proc_root) if scan_proc else {}

    ordered_keys = list(ROOMS_CATALOG.keys())
    extra_petal_keys = [str(k) for k in raw_rooms if k not in ROOMS_CATALOG]

    rooms: list[dict[str, Any]] = []
    for key in ordered_keys:
        base = dict(ROOMS_CATALOG.get(key, {"key": key}))
        live_rec = raw_rooms.get(key) if isinstance(raw_rooms.get(key), dict) else {}

        sister_name = str(live_rec.get("sister") or base.get("sister") or "zoe")
        sister_info = SISTERS.get(sister_name, SISTERS["zoe"])
        color_name = str(live_rec.get("color") or base.get("color") or "midnight")
        color_info = COLORS.get(color_name, COLORS["midnight"])
        cid = str(live_rec.get("conversation_id") or base.get("conversation_id") or "")
        pty_info = live_ptys.get(cid)

        raw_capsule = live_rec.get("capsule")
        if raw_capsule is None and base.get("summary"):
            raw_capsule = {"summary": base["summary"]}
        capsule_summary = _summarize_capsule(raw_capsule)
        if not capsule_summary["summary"] and base.get("summary"):
            capsule_summary["summary"] = str(base["summary"])

        room_entry = {
            "key": key,
            "conversation_id": cid,
            "title": str(live_rec.get("title") or base.get("title") or key),
            "color": color_name,
            "swatch": color_info["swatch"],
            "titlebar_bg": color_info["titlebar_bg"],
            "titlebar_fg": color_info["titlebar_fg"],
            "accent": color_info["accent"],
            "emoji": str(live_rec.get("emoji") or base.get("emoji") or "🐝"),
            "sister": sister_name,
            "coords": list(sister_info["coords"]),
            "q": sister_info["q"],
            "r": sister_info["r"],
            "hex": sister_info["hex"],
            "face": sister_info["face"],
            "signet": sister_info["signet"],
            "mood": str(live_rec.get("mood") or base.get("mood") or "studio"),
            "sound": str(live_rec.get("sound") or base.get("sound") or "bell"),
            "font_size": int(live_rec.get("font_size") or base.get("font_size") or 12),
            "flair": live_rec.get("flair") if isinstance(live_rec.get("flair"), dict) else {},
            "extra": live_rec.get("extra") if isinstance(live_rec.get("extra"), dict) else {},
            "workspace": str(base.get("workspace") or ""),
            "live": pty_info is not None,
            "live_pty": pty_info is not None,
            "pty_state": "live" if pty_info is not None else "closed",
            "status": "live" if pty_info is not None else ("degraded_offline" if not source_available else "idle"),
            "pid": pty_info["pid"] if pty_info else None,
            "tty": pty_info["tty"] if pty_info else None,
            "capsule": capsule_summary,
        }
        rooms.append(room_entry)

    by_key = {room["key"]: room for room in rooms}
    return {
        "source": "honeycomb_rooms.json" if source_available else "fallback",
        "source_path": str(path),
        "source_available": source_available,
        "degraded": not source_available,
        "updated_at": updated_at,
        "error": error,
        "count": len(rooms),
        "live_count": sum(1 for r in rooms if r["live"]),
        "extra_petal_keys": extra_petal_keys,
        "rooms": rooms,
        "by_key": by_key,
        "rooms_by_key": by_key,
    }


def _extract_backtick_items(line: str) -> list[str]:
    return re.findall(r"`([^`]+)`", line)


def discover_roundtable(
    roundtable_path: Path | None = None,
    rooms_json_path: Path | None = None,
) -> dict[str, Any]:
    """Discover the ``unified-one-hq`` Roundtable brief & consensus metrics."""
    md_path = _resolve_roundtable_md(roundtable_path)
    if rooms_json_path is not None:
        json_path: Path | None = Path(rooms_json_path)
    elif roundtable_path is None:
        json_path = _resolve_rooms_json(None)
    else:
        json_path = None

    slug = md_path.stem or "unified-one-hq"
    status = "missing"
    theme = ""
    updated = ""
    epistemic_lane = "advisory_proposal"
    snapped_petals: list[str] = []
    detached_petals: list[str] = []
    petals: list[dict[str, Any]] = []
    conflict_count = 0
    hex_routes: list[str] = []
    quorum_verdict: dict[str, Any] = {}
    sha256 = ""
    brief_sha256 = ""
    brief_exists = False
    brief_bytes = 0
    md_ok = False
    json_ok = False
    errors: list[str] = []

    try:
        raw_bytes = md_path.read_bytes()
        brief_exists = True
        brief_bytes = len(raw_bytes)
        brief_sha256 = hashlib.sha256(raw_bytes).hexdigest()
        md_text = raw_bytes.decode("utf-8", errors="replace")

        section = "header"
        current_petal: dict[str, Any] | None = None
        for raw_line in md_text.splitlines():
            line = raw_line.strip()
            if line.startswith("## Cross-Petal File Conflicts"):
                section = "conflicts"
                current_petal = None
                continue
            if line.startswith("## 9-Sister Hex Adjacency"):
                section = "hex_routes"
                current_petal = None
                continue
            if line.startswith("## Theorem 15 Consensus"):
                section = "consensus"
                current_petal = None
                continue
            if line.startswith("## "):
                section = "petal"
                current_petal = {
                    "heading": line[3:].strip(),
                    "petal_key": "",
                    "sister": "",
                    "coords": [],
                    "mood": "",
                    "conversation_id": "",
                    "summary": "",
                }
                continue

            if section == "header":
                if line.startswith("- **Slug:**"):
                    items = _extract_backtick_items(line)
                    slug = items[0] if items else line.split(":**", 1)[1].strip()
                elif line.startswith("- **Status:**"):
                    items = _extract_backtick_items(line)
                    status = items[0] if items else line.split(":**", 1)[1].strip()
                elif line.startswith("- **Theme:**"):
                    theme = line.split(":**", 1)[1].strip()
                elif line.startswith("- **Updated:**"):
                    updated = line.split(":**", 1)[1].strip()
                elif line.startswith("- **Snapped Petals"):
                    snapped_petals = _extract_backtick_items(line)
                elif line.startswith("- **Epistemic Lane:**"):
                    items = _extract_backtick_items(line)
                    if items:
                        epistemic_lane = items[0]
            elif section == "petal" and current_petal is not None:
                if line.startswith("- **Petal Key:**"):
                    items = _extract_backtick_items(line)
                    if len(items) >= 1:
                        current_petal["petal_key"] = items[0]
                    if len(items) >= 2:
                        current_petal["sister"] = items[1]
                    if len(items) >= 3:
                        current_petal["mood"] = items[2]
                    coord_match = re.search(r"\[(-?\d+),\s*(-?\d+)\]", line)
                    if coord_match:
                        current_petal["coords"] = [
                            int(coord_match.group(1)),
                            int(coord_match.group(2)),
                        ]
                    petals.append(current_petal)
                elif line.startswith("- **Conversation ID:**"):
                    items = _extract_backtick_items(line)
                    if items:
                        current_petal["conversation_id"] = items[0]
                elif line.startswith("- **Summary:**"):
                    current_petal["summary"] = line.split(":**", 1)[1].strip()
            elif section == "conflicts":
                if line.startswith("- ⚠️"):
                    conflict_count += 1
            elif section == "hex_routes":
                if line.startswith("- "):
                    hex_routes.append(line[2:].strip())
            elif section == "consensus":
                if line.startswith("- **Verdict:**"):
                    items = _extract_backtick_items(line)
                    if items:
                        quorum_verdict["verdict"] = items[0]
                    if len(items) >= 2:
                        quorum_verdict["reason"] = items[1]
                elif line.startswith("- **Metrics:**"):
                    for token in _extract_backtick_items(line):
                        if token.startswith("D_K="):
                            try:
                                quorum_verdict["d_k_disagreement"] = float(token.split("=", 1)[1])
                            except ValueError:
                                pass
                        elif token.startswith("C_K="):
                            try:
                                quorum_verdict["coherence_c_k"] = float(token.split("=", 1)[1])
                            except ValueError:
                                pass
                        elif token.startswith("effective_agents="):
                            raw_eff = token.split("=", 1)[1]
                            if "/" in raw_eff:
                                eff_s, k_s = raw_eff.split("/", 1)
                                try:
                                    quorum_verdict["effective_agents"] = int(eff_s)
                                    quorum_verdict["k_agents"] = int(k_s)
                                except ValueError:
                                    pass
                        elif token.startswith("engine="):
                            quorum_verdict["engine"] = token.split("=", 1)[1]

        if not (petals or snapped_petals or quorum_verdict):
            raise ValueError("Roundtable markdown brief did not contain structured metadata")
        md_ok = True
    except (OSError, ValueError) as exc:
        errors.append(str(exc))

    if json_path is not None:
        try:
            parsed = json.loads(json_path.read_text(encoding="utf-8"))
            roundtables = parsed.get("roundtables") if isinstance(parsed, dict) else None
            rt = roundtables.get(slug) if isinstance(roundtables, dict) else None
            if isinstance(rt, dict):
                json_ok = True
                sha256 = str(rt.get("sha256") or "")
                status = str(rt.get("status") or status)
                theme = str(rt.get("theme") or theme)
                updated = str(rt.get("updated_at") or updated)
                if not snapped_petals and isinstance(rt.get("petals"), list):
                    snapped_petals = [str(p) for p in rt["petals"]]
                if isinstance(rt.get("detached_petals"), list):
                    detached_petals = [str(p) for p in rt["detached_petals"]]
                if conflict_count == 0 and isinstance(rt.get("conflicts"), list):
                    conflict_count = len(rt["conflicts"])
                if not hex_routes and isinstance(rt.get("hex_routes"), list):
                    hex_routes = [str(h) for h in rt["hex_routes"]]
                if isinstance(rt.get("quorum_verdict"), dict):
                    merged_qv = dict(rt["quorum_verdict"])
                    merged_qv.update({k: v for k, v in quorum_verdict.items() if v is not None})
                    quorum_verdict = merged_qv
        except (OSError, ValueError, json.JSONDecodeError) as exc:
            errors.append(str(exc))

    available = md_ok or json_ok
    if available and status == "missing":
        status = "active"
    return {
        "available": available,
        "degraded": not available,
        "path": str(md_path),
        "brief_exists": brief_exists,
        "brief_bytes": brief_bytes,
        "slug": slug,
        "status": status if available else "missing",
        "theme": theme,
        "updated": updated,
        "epistemic_lane": epistemic_lane,
        "snapped_petals": snapped_petals,
        "detached_petals": detached_petals,
        "petal_count": len(snapped_petals) or len(petals),
        "petals": petals,
        "conflict_count": conflict_count,
        "conflicts_count": conflict_count,
        "hex_routes": hex_routes,
        "quorum_verdict": quorum_verdict,
        "d_k": quorum_verdict.get("d_k_disagreement"),
        "c_k": quorum_verdict.get("coherence_c_k"),
        "sha256": sha256,
        "brief_sha256": brief_sha256,
        "error": "; ".join(errors) if errors and not available else None,
    }


def discover_os_units(unification_json_path: Path | None = None) -> dict[str, Any]:
    """Read ``zoe-os-unification.json`` read-only (34 units / 42 components)."""
    path = DEFAULT_UNIFICATION_JSON if unification_json_path is None else Path(unification_json_path)
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(raw, dict) or not isinstance(raw.get("units"), list):
            raise ValueError("zoe-os-unification.json missing 'units' list")
        all_units = [u for u in raw["units"] if isinstance(u, dict)]
        comp_backed_units = [u for u in all_units if u.get("source_components")]
        if comp_backed_units:
            units = comp_backed_units
            v2_ext_units = [u for u in all_units if not u.get("source_components")]
        else:
            units = all_units
            v2_ext_units = []
        active_suite_ids = {u.get("suite") for u in units if u.get("suite") is not None}
        all_suites = [s for s in raw.get("suites", []) if isinstance(s, dict)]
        if active_suite_ids and all_suites:
            suites = [s for s in all_suites if s.get("id") in active_suite_ids]
            v2_ext_suites = [s for s in all_suites if s.get("id") not in active_suite_ids]
        else:
            suites = all_suites
            v2_ext_suites = []
        unique_components = {
            str(comp)
            for unit in units
            for comp in (unit.get("source_components") or [])
        }
        return {
            "available": True,
            "degraded": False,
            "status": "ok",
            "path": str(path),
            "schema_version": raw.get("schema_version"),
            "contract": raw.get("contract"),
            "system": raw.get("system"),
            "expected_component_count": int(raw.get("expected_component_count") or len(unique_components)),
            "component_count": len(unique_components),
            "unit_count": len(units),
            "suite_count": len(suites),
            "suites": suites,
            "units": units,
            "v2_extension_units": v2_ext_units,
            "v2_extension_suites": v2_ext_suites,
            "error": None,
        }
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        return {
            "available": False,
            "degraded": True,
            "status": "unavailable",
            "path": str(path),
            "schema_version": None,
            "contract": None,
            "system": None,
            "expected_component_count": 0,
            "component_count": 0,
            "unit_count": 0,
            "suite_count": 0,
            "suites": [],
            "units": [],
            "error": str(exc),
        }


def discover_decks(catalog_json_path: Path | None = None) -> dict[str, Any]:
    """Read ``research/presentations/catalog.json`` read-only (19 decks / 178 slides)."""
    path = DEFAULT_DECKS_CATALOG_JSON if catalog_json_path is None else Path(catalog_json_path)
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(raw, dict) or not isinstance(raw.get("decks"), list):
            raise ValueError("catalog.json missing 'decks' list")
        decks = [d for d in raw["decks"] if isinstance(d, dict)]
        computed_slides = sum(int(d.get("slides") or 0) for d in decks)
        return {
            "available": True,
            "degraded": False,
            "status": "ok",
            "path": str(path),
            "contract": raw.get("contract"),
            "deck_count": int(raw.get("deck_count") if raw.get("deck_count") is not None else len(decks)),
            "total_slides": int(raw.get("total_slides") if raw.get("total_slides") is not None else computed_slides),
            "decks": decks,
            "error": None,
        }
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        return {
            "available": False,
            "degraded": True,
            "status": "unavailable",
            "path": str(path),
            "contract": None,
            "deck_count": 0,
            "total_slides": 0,
            "decks": [],
            "error": str(exc),
        }


def discover_pages(repos: list[dict[str, Any]] | None = None) -> list[dict[str, Any]]:
    """Inspect all 10 local GitHub Pages repositories strictly via filesystem stat."""
    repo_list = GITHUB_PAGES_REPOS if repos is None else repos
    results: list[dict[str, Any]] = []
    for entry in repo_list:
        local_dir = Path(entry["local_path"])
        entry_rel = str(entry["entry_html"])
        entry_abs = local_dir / entry_rel
        results.append(
            {
                "slug": entry["slug"],
                "title": entry["title"],
                "local_path": str(local_dir),
                "entry_html": entry_rel,
                "primary_entry": str(entry_abs),
                "entry_abs_path": str(entry_abs),
                "pages_url": entry["pages_url"],
                "repo_url": entry["repo_url"],
                "sister": entry["sister"],
                "exists": _safe_is_dir(local_dir),
                "entry_exists": _safe_is_file(entry_abs),
                "entry_bytes": _safe_size(entry_abs),
                "git_present": _safe_exists(local_dir / ".git"),
            }
        )
    return results


def discover_artline(studios: list[dict[str, Any]] | None = None) -> list[dict[str, Any]]:
    """Inspect the 4 ``/home/cowboy/Zoe-Artline-*.html`` studio files."""
    studio_list = ARTLINE_STUDIOS if studios is None else studios
    results: list[dict[str, Any]] = []
    for entry in studio_list:
        html_path = Path(entry["local_path"])
        exists = _safe_is_file(html_path)
        byte_size = _safe_size(html_path) if exists else 0
        html_title = ""
        if exists:
            try:
                with html_path.open("r", encoding="utf-8", errors="ignore") as fh:
                    head = fh.read(4096)
                match = re.search(r"<title>(.*?)</title>", head, re.IGNORECASE | re.DOTALL)
                if match:
                    html_title = " ".join(match.group(1).split())
            except OSError:
                html_title = ""
        results.append(
            {
                "slug": entry["slug"],
                "title": entry["title"],
                "local_path": str(html_path),
                "path": str(html_path),
                "sister": entry["sister"],
                "exists": exists,
                "bytes": byte_size,
                "html_title": html_title,
            }
        )
    return results


def _inspect_nsa_crypto_tracks(
    brain_db_dir: Path,
    neuro_suite_dir: Path,
) -> dict[str, Any]:
    """Read-only inspection of nsa-crypto (db7253a0) Track A & Track B."""
    track_a_files = {
        "geos_gem_blueprint": _safe_is_file(brain_db_dir / "geos_gem_architecture_blueprint.md"),
        "suite6_ablation_blueprint": _safe_is_file(brain_db_dir / "zoe_gem_os_suite6_ablation_blueprint.md"),
        "c64_preview": _safe_is_file(brain_db_dir / "zoe_geos_gem_c64_preview.png"),
        "neuro_onco_dossier": _safe_is_file(brain_db_dir / "neuro_oncology_real_evidence_dossier.md"),
    }
    track_a_available = _safe_is_dir(brain_db_dir) and any(track_a_files.values())

    builds_dir = neuro_suite_dir / "builds"
    build_modules: list[str] = []
    if _safe_is_dir(builds_dir):
        try:
            build_modules = sorted(
                p.stem for p in builds_dir.glob("*.py") if p.name != "__init__.py"
            )
        except OSError:
            build_modules = []

    track_b_available = _safe_is_dir(neuro_suite_dir)
    return {
        "track_a": {
            "name": "Zoe-GEM OS v2 & GEOS64 Hardening",
            "available": track_a_available,
            "path": str(brain_db_dir),
            "artifacts": track_a_files,
        },
        "track_b": {
            "name": "neuro_suite PyQt6 Desktop Workbench",
            "available": track_b_available,
            "path": str(neuro_suite_dir),
            "cli_exists": _safe_is_file(neuro_suite_dir / "cli.py"),
            "gui_exists": _safe_is_file(neuro_suite_dir / "gui" / "main_window.py"),
            "build_count": len(build_modules),
            "builds": build_modules,
        },
    }


def discover_workstreams(
    *,
    os_units: dict[str, Any] | None = None,
    decks: dict[str, Any] | None = None,
    pages: list[dict[str, Any]] | None = None,
    artline: list[dict[str, Any]] | None = None,
    ports: list[dict[str, Any]] | None = None,
    systemd_units: list[dict[str, Any]] | None = None,
    adb_info: dict[str, Any] | None = None,
    rooms: dict[str, Any] | None = None,
    roundtable: dict[str, Any] | None = None,
    monorepo_dir: Path | None = None,
    voice_dir: Path | None = None,
    acoustic_bridge_dir: Path | None = None,
    ears_mouth_bin: Path | None = None,
    frontier_underscore_dir: Path | None = None,
    frontier_dash_dir: Path | None = None,
    desktop_py_path: Path | None = None,
    honeycomb_dir: Path | None = None,
    neuro_suite_dir: Path | None = None,
    brain_db_dir: Path | None = None,
) -> list[dict[str, Any]]:
    """Build structured read-only status across all 6 R1 ecosystem workstreams."""
    os_units_data = discover_os_units() if os_units is None else os_units
    decks_data = discover_decks() if decks is None else decks
    pages_data = discover_pages() if pages is None else pages
    artline_data = discover_artline() if artline is None else artline
    rooms_data = discover_rooms(scan_proc=False) if rooms is None else rooms
    roundtable_data = discover_roundtable() if roundtable is None else roundtable

    port_map = {int(p["port"]): p for p in (ports or []) if isinstance(p, dict) and "port" in p}
    unit_map = {str(u["unit"]): u for u in (systemd_units or []) if isinstance(u, dict) and "unit" in u}

    p_monorepo = DEFAULT_MONOREPO_DIR if monorepo_dir is None else Path(monorepo_dir)
    p_voice = DEFAULT_VOICE_DIR if voice_dir is None else Path(voice_dir)
    p_bridge = DEFAULT_ACOUSTIC_BRIDGE_DIR if acoustic_bridge_dir is None else Path(acoustic_bridge_dir)
    p_ears = DEFAULT_EARS_MOUTH_BIN if ears_mouth_bin is None else Path(ears_mouth_bin)
    p_frontier_u = DEFAULT_FRONTIER_UNDERSCORE_DIR if frontier_underscore_dir is None else Path(frontier_underscore_dir)
    p_frontier_d = DEFAULT_FRONTIER_DASH_DIR if frontier_dash_dir is None else Path(frontier_dash_dir)
    p_desktop = DEFAULT_DESKTOP_PY if desktop_py_path is None else Path(desktop_py_path)
    p_honeycomb = DEFAULT_HONEYCOMB_DIR if honeycomb_dir is None else Path(honeycomb_dir)
    p_neuro = DEFAULT_NEURO_SUITE_DIR if neuro_suite_dir is None else Path(neuro_suite_dir)
    p_brain_db = DEFAULT_BRAIN_DB_DIR if brain_db_dir is None else Path(brain_db_dir)

    nsa_tracks = _inspect_nsa_crypto_tracks(p_brain_db, p_neuro)
    pages_present = sum(1 for p in pages_data if p.get("entry_exists"))
    artline_present = sum(1 for a in artline_data if a.get("exists"))

    path_overrides: dict[str, dict[str, bool]] = {
        "ws1-monorepo": {
            str(p_monorepo): _safe_is_dir(p_monorepo),
            str(os_units_data.get("path", "")): bool(os_units_data.get("available")),
            str(decks_data.get("path", "")): bool(decks_data.get("available")),
        },
        "ws2-voice-247": {
            str(p_voice): _safe_is_dir(p_voice),
            str(p_bridge): _safe_is_dir(p_bridge),
            str(p_ears): _safe_is_file(p_ears),
        },
        "ws3-frontier-pages": {
            str(p_frontier_u): _safe_is_dir(p_frontier_u),
            str(p_frontier_d): _safe_is_dir(p_frontier_d),
            "/home/cowboy/zoe-frontier": _safe_exists(Path("/home/cowboy/zoe-frontier")),
        },
        "ws4-rome-phone-artline": {
            str(p_desktop): _safe_is_file(p_desktop),
            "/home/cowboy/zoe-phone": _safe_exists(Path("/home/cowboy/zoe-phone")),
            "artline_studios": artline_present > 0,
        },
        "ws5-honeycomb": {
            str(p_honeycomb): _safe_is_dir(p_honeycomb),
            str(rooms_data.get("source_path", "")): bool(rooms_data.get("source_available")),
            str(roundtable_data.get("path", "")): bool(roundtable_data.get("brief_exists")),
        },
        "ws6-nsa-crypto": {
            str(p_brain_db): bool(nsa_tracks["track_a"]["available"]),
            str(p_neuro): bool(nsa_tracks["track_b"]["available"]),
        },
    }

    metrics_by_id: dict[str, dict[str, Any]] = {
        "ws1-monorepo": {
            "unit_count": os_units_data.get("unit_count", 0),
            "component_count": os_units_data.get("component_count", 0),
            "suite_count": os_units_data.get("suite_count", 0),
            "deck_count": decks_data.get("deck_count", 0),
            "total_slides": decks_data.get("total_slides", 0),
        },
        "ws2-voice-247": {
            "systemd_active": sum(
                1 for u in ("zoe-247-stack.service", "zoe-wake-word.service")
                if unit_map.get(u, {}).get("status") == "online"
            ),
            "systemd_total": 2,
            "ears_mouth_sign_exists": _safe_is_file(p_ears),
        },
        "ws3-frontier-pages": {
            "zoe_frontier_os_underscore_exists": _safe_is_dir(p_frontier_u),
            "zoe_frontier_os_dash_exists": _safe_is_dir(p_frontier_d),
            "pages_local_ready": pages_present,
            "pages_total": len(pages_data),
        },
        "ws4-rome-phone-artline": {
            "artline_ready": artline_present,
            "artline_total": len(artline_data),
            "adb_status": (adb_info or {}).get("status", "skipped"),
            "adb_device_count": (adb_info or {}).get("count", 0),
            "adb_devices": (adb_info or {}).get("devices", []),
        },
        "ws5-honeycomb": {
            "sister_count": len(SISTERS),
            "room_count": rooms_data.get("count", 0),
            "live_room_count": rooms_data.get("live_count", 0),
            "roundtable_slug": roundtable_data.get("slug", "unified-one-hq"),
            "roundtable_verdict": (roundtable_data.get("quorum_verdict") or {}).get("verdict"),
            "roundtable_conflicts": roundtable_data.get("conflict_count", 0),
        },
        "ws6-nsa-crypto": nsa_tracks,
    }

    workstreams: list[dict[str, Any]] = []
    for base in WORKSTREAMS_CATALOG:
        ws_id = base["id"]
        path_status = path_overrides.get(ws_id, {})
        ws_ports = [port_map[p] for p in base["ports"] if p in port_map]
        ws_units = [unit_map[u] for u in base["systemd_units"] if u in unit_map]
        any_path_ok = any(path_status.values())
        any_port_online = any(p.get("status") == "online" for p in ws_ports)
        if any_port_online or (any_path_ok and not ws_ports):
            status = "active"
        elif any_path_ok:
            status = "ready"
        else:
            status = "offline"

        workstreams.append(
            {
                "id": ws_id,
                "name": base["name"],
                "title": base["title"],
                "sister": base["sister"],
                "room": base["room"],
                "description": base["description"],
                "tracks": list(base["tracks"]),
                "paths": list(path_status.keys()),
                "path_status": path_status,
                "ports": list(base["ports"]),
                "port_statuses": ws_ports,
                "systemd_units": ws_units,
                "metrics": metrics_by_id.get(ws_id, {}),
                "status": status,
            }
        )
    return workstreams


def _skipped_ports() -> list[dict[str, Any]]:
    return [
        {
            "port": port,
            "host": "127.0.0.1",
            "name": PORT_SPECS[port]["name"],
            "workstream": PORT_SPECS[port]["workstream"],
            "endpoint": PORT_SPECS[port]["endpoints"][0],
            "url": f"http://127.0.0.1:{port}/",
            "status": "skipped",
            "http_status": None,
            "latency_ms": 0.0,
            "summary": {},
            "error": None,
        }
        for port in MONITORED_PORTS
    ]


def _skipped_systemd() -> list[dict[str, Any]]:
    return [
        {
            "unit": unit,
            "status": "skipped",
            "active_state": "skipped",
            "sub_state": "skipped",
            "load_state": "skipped",
            "unit_file_state": "skipped",
            "main_pid": None,
            "description": "",
            "error": None,
        }
        for unit in MONITORED_SYSTEMD_UNITS
    ]


def build_snapshot(probe_live: bool = True, timeout: float = 1.0) -> dict[str, Any]:
    """Assemble the unified read-only Singularity Observatory snapshot."""
    rooms = discover_rooms(scan_proc=probe_live)
    roundtable = discover_roundtable()
    os_units = discover_os_units()
    decks = discover_decks()
    pages = discover_pages()
    artline = discover_artline()

    if probe_live:
        eff_timeout = min(max(float(timeout), 0.1), 0.9)
        with ThreadPoolExecutor(max_workers=3) as pool:
            f_ports = pool.submit(probe_all_ports, None, eff_timeout)
            f_sys = pool.submit(probe_systemd_units, None, eff_timeout)
            f_adb = pool.submit(probe_adb_devices, eff_timeout)
            ports = f_ports.result()
            systemd = f_sys.result()
            adb = f_adb.result()
    else:
        ports = _skipped_ports()
        systemd = _skipped_systemd()
        adb = {
            "status": "skipped",
            "available": False,
            "devices": [],
            "count": 0,
            "error": None,
        }

    workstreams = discover_workstreams(
        os_units=os_units,
        decks=decks,
        pages=pages,
        artline=artline,
        ports=ports,
        systemd_units=systemd,
        adb_info=adb,
        rooms=rooms,
        roundtable=roundtable,
    )

    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "probe_live": bool(probe_live),
        "sisters": SISTERS,
        "colors": COLORS,
        "rooms": rooms,
        "roundtable": roundtable,
        "workstreams": workstreams,
        "pages": pages,
        "os_units": os_units,
        "decks": decks,
        "artline": artline,
        "ports": ports,
        "systemd": systemd,
        "adb": adb,
        "constitutional_metadata": get_constitutional_metadata(
            read_only=True,
            external_actions=0,
        ),
    }


def _extract_rooms_by_key_internal(rooms_obj: Any) -> dict[str, dict[str, Any]]:
    if isinstance(rooms_obj, dict):
        if isinstance(rooms_obj.get("by_key"), dict):
            return dict(rooms_obj["by_key"])
        if isinstance(rooms_obj.get("rooms"), list):
            return {
                str(r["key"]): r
                for r in rooms_obj["rooms"]
                if isinstance(r, dict) and "key" in r
            }
        return {str(k): v for k, v in rooms_obj.items() if isinstance(v, dict)}
    if isinstance(rooms_obj, list):
        return {
            str(r["key"]): r
            for r in rooms_obj
            if isinstance(r, dict) and "key" in r
        }
    return {}


def build_sisters_roster(rooms_by_key: dict[str, dict[str, Any]] | None = None) -> list[dict[str, Any]]:
    """Return all 9 canonical sisters ordered by slot 1..9 with seat occupancy."""
    occupied_by_sister: dict[str, str] = {}
    for rkey, room in (rooms_by_key or {}).items():
        sname = str(room.get("sister") or "")
        if sname and sname not in occupied_by_sister:
            occupied_by_sister[sname] = rkey

    roster: list[dict[str, Any]] = []
    for name, info in sorted(SISTERS.items(), key=lambda kv: int(kv[1]["slot"])):
        room_key = occupied_by_sister.get(name)
        entry = {
            "name": name,
            "id": name,
            "sister": name,
            **info,
            "primary_commands": list(info["primary_commands"]),
            "commands": list(info["commands"]),
            "keywords": list(info["keywords"]),
            "accent_rgb": list(info["accent_rgb"]),
            "occupied": room_key is not None,
            "room": room_key,
            "room_key": room_key,
            "occupied_by": room_key,
            "seat_state": "occupied" if room_key is not None else "open",
        }
        roster.append(entry)
    return roster


def normalize_pages_for_wire(pages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Normalize pages list so ``entry_html`` holds the canonical absolute path."""
    out: list[dict[str, Any]] = []
    for p in pages:
        item = dict(p)
        rel = str(item.get("entry_html") or "")
        abs_entry = str(
            item.get("primary_entry")
            or item.get("entry_abs_path")
            or (str(Path(item["local_path"]) / rel) if rel and not rel.startswith("/") and item.get("local_path") else rel)
        )
        if rel and not rel.startswith("/"):
            item["entry_rel_html"] = rel
        item["entry_html"] = abs_entry
        item["primary_entry"] = abs_entry
        out.append(item)
    return out


def normalize_systemd_for_wire(units: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Normalize systemd status strings to canonical systemctl state tokens."""
    out: list[dict[str, Any]] = []
    for u in units:
        item = dict(u)
        raw_status = str(item.get("status") or "").lower()
        active_state = str(item.get("active_state") or "").lower()
        item["probe_status"] = raw_status
        if raw_status == "online" or active_state == "active":
            wire_state = "active"
        elif active_state == "failed":
            wire_state = "failed"
        elif raw_status == "offline" or active_state in {"inactive", "deactivating", "activating", "reloading"}:
            wire_state = "inactive"
        elif raw_status in {"active", "inactive", "failed", "unavailable", "unknown"}:
            wire_state = raw_status
        else:
            wire_state = "unavailable"
        item["status"] = wire_state
        item["state"] = wire_state
        out.append(item)
    return out


def normalize_artline_for_wire(artline: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Ensure every Artline entry carries ``name``, ``path``, and ``local_path``."""
    out: list[dict[str, Any]] = []
    for a in artline:
        item = dict(a)
        p = str(item.get("path") or item.get("local_path") or "")
        item["path"] = p
        item["local_path"] = p
        if "name" not in item and p:
            item["name"] = Path(p).name
        out.append(item)
    return out


def normalize_snapshot_for_wire(raw_snap: dict[str, Any]) -> dict[str, Any]:
    """Normalize internal or custom snapshot dict into canonical CLI/API wire contract."""
    rooms_raw = raw_snap.get("rooms", {})
    rooms_by_key = _extract_rooms_by_key_internal(rooms_raw)
    rooms_meta: dict[str, Any] = {}
    if isinstance(rooms_raw, dict) and "by_key" in rooms_raw:
        rooms_meta = {
            "source": rooms_raw.get("source"),
            "source_path": rooms_raw.get("source_path"),
            "source_available": rooms_raw.get("source_available"),
            "degraded": rooms_raw.get("degraded"),
            "updated_at": rooms_raw.get("updated_at"),
            "count": rooms_raw.get("count", len(rooms_by_key)),
            "live_count": rooms_raw.get("live_count", 0),
            "extra_petal_keys": rooms_raw.get("extra_petal_keys", []),
            "error": rooms_raw.get("error"),
        }
    else:
        rooms_meta = {
            "source": "custom",
            "source_available": True,
            "degraded": False,
            "count": len(rooms_by_key),
            "live_count": sum(1 for r in rooms_by_key.values() if r.get("live")),
        }

    sisters_roster = build_sisters_roster(rooms_by_key)
    pages = normalize_pages_for_wire(list(raw_snap.get("pages") or []))
    systemd = normalize_systemd_for_wire(list(raw_snap.get("systemd") or []))
    artline = normalize_artline_for_wire(list(raw_snap.get("artline") or []))

    return {
        "generated_at": raw_snap.get("generated_at") or datetime.now(timezone.utc).isoformat(),
        "probe_live": bool(raw_snap.get("probe_live", True)),
        "sisters": sisters_roster,
        "colors": raw_snap.get("colors", COLORS),
        "rooms": rooms_by_key,
        "rooms_meta": rooms_meta,
        "roundtable": raw_snap.get("roundtable") or {"slug": "unified-one-hq", "status": "missing", "conflicts_count": 0},
        "workstreams": list(raw_snap.get("workstreams") or []),
        "pages": pages,
        "os_units": raw_snap.get("os_units") or {"unit_count": 0, "expected_component_count": 0, "units": []},
        "decks": raw_snap.get("decks") or {"deck_count": 0, "total_slides": 0, "decks": []},
        "artline": artline,
        "ports": list(raw_snap.get("ports") or []),
        "systemd": systemd,
        "adb": raw_snap.get("adb") or {"status": "unavailable", "devices": [], "count": 0},
        "routing": {
            "engine": "deterministic_0_token_hex_bfs",
            "tokens_used": 0,
            "cloud_cost_usd": 0.0,
            "center_hub": {"sister": "zoe", "coords": [0, 0]},
            "occupied_seats": {s["name"]: s["room"] for s in sisters_roster if s["occupied"]},
            "open_seats": [s["name"] for s in sisters_roster if not s["occupied"]],
            "hex_routes": list((raw_snap.get("roundtable") or {}).get("hex_routes") or []),
        },
        "constitutional_metadata": get_constitutional_metadata(read_only=True, external_actions=0),
    }


def build_map_payload() -> dict[str, Any]:
    """Assemble the 9-Sister Honeycomb hexagonal map + Roundtable + 0-token routing payload."""
    rooms_data = discover_rooms(scan_proc=True)
    roundtable_data = discover_roundtable()
    rooms_by_key = rooms_data["by_key"]
    sisters_roster = build_sisters_roster(rooms_by_key)
    return {
        "sisters": sisters_roster,
        "rooms": rooms_by_key,
        "rooms_meta": {
            "source": rooms_data["source"],
            "source_available": rooms_data["source_available"],
            "degraded": rooms_data["degraded"],
            "count": rooms_data["count"],
            "live_count": rooms_data["live_count"],
        },
        "roundtable": roundtable_data,
        "routing": {
            "engine": "deterministic_0_token_hex_bfs",
            "tokens_used": 0,
            "cloud_cost_usd": 0.0,
            "center_hub": {"sister": "zoe", "coords": [0, 0]},
            "occupied_seats": {s["name"]: s["room"] for s in sisters_roster if s["occupied"]},
            "open_seats": [s["name"] for s in sisters_roster if not s["occupied"]],
            "hex_routes": list(roundtable_data.get("hex_routes") or []),
        },
        "constitutional_metadata": get_constitutional_metadata(read_only=True, external_actions=0),
    }


__all__ = [
    "build_map_payload",
    "build_sisters_roster",
    "build_snapshot",
    "discover_artline",
    "discover_decks",
    "discover_os_units",
    "discover_pages",
    "discover_rooms",
    "discover_roundtable",
    "discover_workstreams",
    "normalize_artline_for_wire",
    "normalize_pages_for_wire",
    "normalize_snapshot_for_wire",
    "normalize_systemd_for_wire",
    "scan_live_agy_ptys",
]
