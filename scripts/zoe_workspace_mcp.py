#!/usr/bin/env python3
"""Pure-stdlib JSON-RPC 2.0 stdio MCP server: zoe-workspace-bridge.

Provides Google Drive + Google Sites portal + Drive-synced Tasks capabilities
via rclone 'gdrive:' remote, with strict zero-network-on-import defaults and
ZOE_TASKS_STORE isolation.

9-Sister Honeycomb Council:
  - Lead: Zoe (0, 0) [ruby]
  - Support: Tosi (1, -1) [atari], Sage (-1, 1) [hat]
  - Verifier: Mono (2, -1) [sm124]

Tools (all match ^[a-zA-Z0-9_-]{1,64}$):
  - drive_status
  - drive_search_files
  - drive_read_text
  - drive_upload_portal
  - tasks_list_lists
  - tasks_list
  - tasks_create
  - tasks_complete
  - tasks_sync_drive
  - sites_validate_portal
"""

from __future__ import annotations

from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
from typing import Any, Dict, List
import uuid


SERVER_NAME = "zoe-workspace-bridge"
SERVER_VERSION = "1.0.0"
DEFAULT_PROTOCOL_VERSION = "2024-11-05"
DEFAULT_REMOTE = os.environ.get("ZOE_GDRIVE_REMOTE", "gdrive")
DEFAULT_TASKS_FILE = Path(
    os.environ.get(
        "ZOE_TASKS_STORE",
        str(Path.home() / ".local" / "share" / "zoe-workspace" / "tasks.json"),
    )
).expanduser()
DEFAULT_DRIVE_TASKS_PATH = os.environ.get("ZOE_DRIVE_TASKS_PATH", "Zoe-Workspace/tasks.json")
MAX_PORTAL_BYTES = 524_288
EM_DASH = "\u2014"

CONSTITUTIONAL_FLAGS: Dict[str, Any] = {
    "advisory_only": True,
    "clinical_action_authorized": False,
    "cure_claim": False,
    "wet_lab_validation_required": True,
    "sentience_claimed": False,
    "zoe_clone_claimed": False,
    "l5_agi_qualified": False,
}

CONSTITUTIONAL_MARKERS: tuple[str, ...] = (
    "advisory_only=True",
    "clinical_action_authorized=False",
    "cure_claim=False",
    "sentience_claimed=False",
    "zoe_clone_claimed=False",
    "l5_agi_qualified=False",
)

SECRET_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("oauth_client_secret", re.compile(r"GOCSPX" + r"-[A-Za-z0-9_-]{16,}")),
    ("oauth_access_token", re.compile(r"ya29" + r"\.[A-Za-z0-9_.-]{20,}")),
    ("oauth_refresh_token", re.compile(r"1//" + r"[A-Za-z0-9_-]{20,}")),
    ("google_api_key", re.compile(r"AIza" + r"[0-9A-Za-z_-]{35}")),
    ("private_key_block", re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE " + r"KEY-----")),
)

EXTERNAL_HTML_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("external_script_src", re.compile(r"""<script\b[^>]*\bsrc\s*=\s*(?:["'](?:https?:)?//|(?:https?:)?//)""", re.IGNORECASE)),
    ("external_link_href", re.compile(r"""<link\b[^>]*\bhref\s*=\s*(?:["'](?:https?:)?//|(?:https?:)?//)""", re.IGNORECASE)),
    ("external_css_import", re.compile(r"""@import\s+(?:url\s*\(\s*)?["']?(?:https?:)?//""", re.IGNORECASE)),
)

BLOCKED_UPLOAD_NAMES: tuple[str, ...] = (
    "client_secret",
    "token",
    "credential",
    "confidential",
    "kloster-cubed",
    ".env",
)

DEFAULT_LIST_NAMES: tuple[str, ...] = (
    "NuClide Research",
    "Zoe AZA",
    "Ablation",
    "General",
)


def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _resolve_tasks_file(store_path: Path | None = None) -> Path:
    if store_path is not None:
        return Path(store_path).expanduser()
    env_override = os.environ.get("ZOE_TASKS_STORE", "").strip()
    if env_override:
        return Path(env_override).expanduser()
    return DEFAULT_TASKS_FILE


def _clean_remote_subpath(raw: str) -> str:
    cleaned = (raw or "").strip().lstrip("/")
    if not cleaned:
        return ""
    if cleaned.startswith("-"):
        raise ValueError("Remote path cannot start with '-'.")
    parts = [p for p in cleaned.split("/") if p]
    if any(p in (".", "..") for p in parts):
        raise ValueError("Path traversal segments ('.' or '..') are not allowed.")
    return "/".join(parts)


def _remote_spec(remote: str, subpath: str = "") -> str:
    rem = (remote or DEFAULT_REMOTE).strip().rstrip(":")
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", rem):
        raise ValueError(f"Invalid rclone remote name: {rem!r}")
    clean_sub = _clean_remote_subpath(subpath)
    return f"{rem}:{clean_sub}"


def _run_rclone(args: List[str], timeout: int = 30) -> subprocess.CompletedProcess[str]:
    rclone_bin = shutil.which("rclone")
    if not rclone_bin:
        raise RuntimeError("rclone is not installed on PATH.")
    return subprocess.run(
        [rclone_bin, *args],
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
    )


def _atomic_write_json(path: Path, data: Dict[str, Any], mode: int = 0o600) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(data, indent=2, sort_keys=False) + "\n"
    fd, tmp_name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=str(path.parent))
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(payload)
        os.chmod(tmp_path, mode)
        os.replace(tmp_path, path)
        os.chmod(path, mode)
    except Exception:
        if tmp_path.exists():
            tmp_path.unlink(missing_ok=True)
        raise


def _load_task_store(store_path: Path | None = None) -> Dict[str, Any]:
    target = _resolve_tasks_file(store_path)
    if target.is_file():
        data = json.loads(target.read_text(encoding="utf-8"))
        if isinstance(data, dict) and isinstance(data.get("lists"), dict):
            return data
    initial: Dict[str, Any] = {
        "schema_version": "zoe-tasks/v1",
        "updated_at": _utc_now(),
        "lists": {name: [] for name in DEFAULT_LIST_NAMES},
    }
    _atomic_write_json(target, initial, mode=0o600)
    return initial


def _save_task_store(data: Dict[str, Any], store_path: Path | None = None) -> None:
    target = _resolve_tasks_file(store_path)
    data["updated_at"] = _utc_now()
    _atomic_write_json(target, data, mode=0o600)


def _validate_portal_file(html_path: Path) -> Dict[str, Any]:
    if not html_path.is_file():
        raise FileNotFoundError(f"HTML file not found: {html_path}")
    raw_bytes = html_path.read_bytes()
    if len(raw_bytes) > MAX_PORTAL_BYTES:
        raise ValueError(f"HTML file exceeds {MAX_PORTAL_BYTES} byte limit ({len(raw_bytes)} bytes)")
    text = raw_bytes.decode("utf-8", errors="replace")
    issues: List[str] = []

    for label, pattern in EXTERNAL_HTML_PATTERNS:
        if pattern.search(text):
            issues.append(f"external CDN reference detected ({label})")
    if EM_DASH in text or (chr(38) + "mdash;") in text.lower() or (chr(38) + "#8212;") in text:
        issues.append("contains prohibited U+2014 em dash")
    for label, pattern in SECRET_PATTERNS:
        if pattern.search(text):
            issues.append(f"matched secret pattern '{label}'")
    missing_markers = [m for m in CONSTITUTIONAL_MARKERS if m not in text]
    if missing_markers:
        issues.append(f"missing constitutional markers: {', '.join(missing_markers)}")
    if "<!doctype html" not in text.lower():
        issues.append("missing <!DOCTYPE html> declaration")

    return {
        "path": str(html_path),
        "bytes": len(raw_bytes),
        "valid": len(issues) == 0,
        "has_wet_lab_marker": "wet_lab_validation_required=True" in text,
        "issues": issues,
    }


def tool_drive_status(args: Dict[str, Any]) -> Dict[str, Any]:
    remote = str(args.get("remote") or DEFAULT_REMOTE)
    spec = _remote_spec(remote)
    proc = _run_rclone(["about", spec, "--json"], timeout=20)
    if proc.returncode != 0:
        raise RuntimeError(f"rclone about failed (exit {proc.returncode}): {proc.stderr.strip()}")
    quota = json.loads(proc.stdout or "{}")
    return {
        "authenticated": True,
        "backend": "rclone",
        "remote": spec,
        "quota_bytes": quota,
        "constitutional": CONSTITUTIONAL_FLAGS,
    }


def tool_drive_search_files(args: Dict[str, Any]) -> Dict[str, Any]:
    remote = str(args.get("remote") or DEFAULT_REMOTE)
    subpath = str(args.get("subpath") or "")
    query = str(args.get("query") or "").strip().lower()
    mime_filter = str(args.get("mime_contains") or "").strip().lower()
    limit = max(1, min(int(args.get("limit", 25)), 200))
    max_depth = max(1, min(int(args.get("max_depth", 1)), 3))
    dirs_only = bool(args.get("dirs_only", False))

    spec = _remote_spec(remote, subpath)
    cmd = ["lsjson", spec, "--max-depth", str(max_depth), "--drive-export-formats", "html"]
    if dirs_only:
        cmd.append("--dirs-only")

    proc = _run_rclone(cmd, timeout=35)
    if proc.returncode != 0:
        raise RuntimeError(f"rclone lsjson failed (exit {proc.returncode}): {proc.stderr.strip()}")
    raw_items = json.loads(proc.stdout or "[]")

    matched: List[Dict[str, Any]] = []
    for item in raw_items:
        name = str(item.get("Name", ""))
        rel_path = str(item.get("Path", name))
        mime = str(item.get("MimeType", ""))
        if query and (query not in name.lower() and query not in rel_path.lower()):
            continue
        if mime_filter and mime_filter not in mime.lower():
            continue
        matched.append(
            {
                "name": name,
                "path": rel_path,
                "mime_type": mime,
                "is_dir": bool(item.get("IsDir", False)),
                "size": item.get("Size", -1),
                "mod_time": item.get("ModTime", ""),
                "id": item.get("ID", ""),
            }
        )

    matched.sort(key=lambda x: str(x.get("mod_time", "")), reverse=True)
    return {
        "remote": spec,
        "total_scanned": len(raw_items),
        "matched_count": len(matched),
        "returned_count": min(len(matched), limit),
        "items": matched[:limit],
        "constitutional": CONSTITUTIONAL_FLAGS,
    }


def tool_drive_read_text(args: Dict[str, Any]) -> Dict[str, Any]:
    remote = str(args.get("remote") or DEFAULT_REMOTE)
    remote_path = str(args.get("remote_path") or "").strip()
    if not remote_path:
        raise ValueError("remote_path is required.")
    max_bytes = max(256, min(int(args.get("max_bytes", 32768)), 131072))

    spec = _remote_spec(remote, remote_path)
    proc = _run_rclone(["cat", spec, "--drive-export-formats", "txt,html"], timeout=30)
    if proc.returncode != 0:
        raise RuntimeError(f"rclone cat failed (exit {proc.returncode}): {proc.stderr.strip()}")
    raw = proc.stdout or ""
    truncated = len(raw.encode("utf-8")) > max_bytes
    content = raw.encode("utf-8")[:max_bytes].decode("utf-8", errors="replace")
    return {
        "remote_path": spec,
        "truncated": truncated,
        "chars_returned": len(content),
        "content": content,
        "constitutional": CONSTITUTIONAL_FLAGS,
    }


def tool_drive_upload_portal(args: Dict[str, Any]) -> Dict[str, Any]:
    local_raw = str(args.get("local_path") or "").strip()
    if not local_raw:
        raise ValueError("local_path is required.")
    local_path = Path(local_raw).expanduser().resolve()
    if not local_path.is_file():
        raise FileNotFoundError(f"Local file not found: {local_path}")

    lower_name = local_path.name.lower()
    if any(tok in lower_name for tok in BLOCKED_UPLOAD_NAMES) or local_path.suffix.lower() in (".key", ".pem"):
        raise ValueError(f"Refusing to upload sensitive or blocked filename: {local_path.name}")

    validate = bool(args.get("validate", True))
    validation_report: Dict[str, Any] | None = None
    if validate and local_path.suffix.lower() in (".html", ".htm"):
        validation_report = _validate_portal_file(local_path)
        if not validation_report["valid"]:
            raise ValueError(
                "Portal validation failed before upload: " + "; ".join(validation_report["issues"])
            )

    remote = str(args.get("remote") or DEFAULT_REMOTE)
    dest_folder = _clean_remote_subpath(str(args.get("dest_folder") or "Google-Sites-Portals"))
    dest_name = _clean_remote_subpath(str(args.get("dest_name") or local_path.name))
    dest_rel = f"{dest_folder}/{dest_name}" if dest_folder else dest_name
    dest_spec = _remote_spec(remote, dest_rel)

    proc = _run_rclone(["copyto", str(local_path), dest_spec], timeout=60)
    if proc.returncode != 0:
        raise RuntimeError(f"rclone copyto failed (exit {proc.returncode}): {proc.stderr.strip()}")

    return {
        "uploaded": True,
        "local_path": str(local_path),
        "remote_path": dest_spec,
        "bytes": local_path.stat().st_size,
        "validation": validation_report,
        "constitutional": CONSTITUTIONAL_FLAGS,
    }


def tool_tasks_list_lists(args: Dict[str, Any], store_path: Path | None = None) -> Dict[str, Any]:
    _ = args
    target = _resolve_tasks_file(store_path)
    store = _load_task_store(target)
    summaries = []
    for name, items in store["lists"].items():
        open_count = sum(1 for item in items if item.get("status") != "completed")
        done_count = sum(1 for item in items if item.get("status") == "completed")
        summaries.append(
            {
                "name": name,
                "total": len(items),
                "open": open_count,
                "completed": done_count,
            }
        )
    return {
        "store_path": str(target),
        "updated_at": store.get("updated_at", ""),
        "lists": summaries,
        "constitutional": CONSTITUTIONAL_FLAGS,
    }


def tool_tasks_list(args: Dict[str, Any], store_path: Path | None = None) -> Dict[str, Any]:
    target = _resolve_tasks_file(store_path)
    store = _load_task_store(target)
    list_name = str(args.get("list_name") or "").strip()
    status_filter = str(args.get("status") or "all").strip().lower()
    if status_filter not in ("all", "open", "completed"):
        raise ValueError("status must be 'all', 'open', or 'completed'.")

    results: List[Dict[str, Any]] = []
    target_lists = [list_name] if list_name else list(store["lists"].keys())
    for lname in target_lists:
        for item in store["lists"].get(lname, []):
            st = str(item.get("status", "open"))
            if status_filter != "all" and st != status_filter:
                continue
            results.append({**item, "list_name": lname})

    return {
        "list_name": list_name or "*",
        "status_filter": status_filter,
        "count": len(results),
        "tasks": results,
        "constitutional": CONSTITUTIONAL_FLAGS,
    }


def tool_tasks_create(args: Dict[str, Any], store_path: Path | None = None) -> Dict[str, Any]:
    target = _resolve_tasks_file(store_path)
    title = str(args.get("title") or "").strip()
    if not title:
        raise ValueError("title is required.")
    list_name = str(args.get("list_name") or "NuClide Research").strip()
    notes = str(args.get("notes") or "").strip()
    due = str(args.get("due") or "").strip()

    store = _load_task_store(target)
    bucket = store["lists"].setdefault(list_name, [])

    norm = title.lower()
    for existing in bucket:
        if str(existing.get("title", "")).strip().lower() == norm:
            if notes:
                existing["notes"] = notes
            if due:
                existing["due"] = due
            existing["updated_at"] = _utc_now()
            _save_task_store(store, target)
            return {
                "action": "updated_existing",
                "list_name": list_name,
                "task": existing,
                "constitutional": CONSTITUTIONAL_FLAGS,
            }

    task = {
        "id": uuid.uuid4().hex[:12],
        "title": title,
        "notes": notes,
        "due": due,
        "status": "open",
        "created_at": _utc_now(),
        "updated_at": _utc_now(),
        "completed_at": "",
    }
    bucket.append(task)
    _save_task_store(store, target)
    return {
        "action": "created",
        "list_name": list_name,
        "task": task,
        "constitutional": CONSTITUTIONAL_FLAGS,
    }


def tool_tasks_complete(args: Dict[str, Any], store_path: Path | None = None) -> Dict[str, Any]:
    target = _resolve_tasks_file(store_path)
    task_id = str(args.get("task_id") or "").strip()
    title = str(args.get("title") or "").strip().lower()
    list_name = str(args.get("list_name") or "").strip()
    verification_note = str(args.get("verification_note") or "").strip()
    if not task_id and not title:
        raise ValueError("Provide either task_id or title.")

    store = _load_task_store(target)
    target_lists = [list_name] if list_name else list(store["lists"].keys())
    for lname in target_lists:
        for item in store["lists"].get(lname, []):
            if (task_id and item.get("id") == task_id) or (title and str(item.get("title", "")).strip().lower() == title):
                item["status"] = "completed"
                item["completed_at"] = _utc_now()
                item["updated_at"] = item["completed_at"]
                if verification_note:
                    existing_notes = str(item.get("notes") or "").strip()
                    item["notes"] = f"{existing_notes}\nVerified: {verification_note}".strip()
                _save_task_store(store, target)
                return {
                    "completed": True,
                    "list_name": lname,
                    "task": item,
                    "constitutional": CONSTITUTIONAL_FLAGS,
                }
    raise LookupError("Matching task not found.")


def tool_tasks_sync_drive(args: Dict[str, Any], store_path: Path | None = None) -> Dict[str, Any]:
    target = _resolve_tasks_file(store_path)
    direction = str(args.get("direction") or "push").strip().lower()
    if direction not in ("push", "pull"):
        raise ValueError("direction must be 'push' or 'pull'.")
    remote = str(args.get("remote") or DEFAULT_REMOTE)
    drive_path = _clean_remote_subpath(str(args.get("drive_path") or DEFAULT_DRIVE_TASKS_PATH))
    remote_spec = _remote_spec(remote, drive_path)

    if direction == "push":
        _load_task_store(target)
        proc = _run_rclone(["copyto", str(target), remote_spec], timeout=40)
        if proc.returncode != 0:
            raise RuntimeError(f"rclone push failed (exit {proc.returncode}): {proc.stderr.strip()}")
        return {
            "synced": True,
            "direction": "push",
            "local_path": str(target),
            "remote_path": remote_spec,
            "constitutional": CONSTITUTIONAL_FLAGS,
        }

    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(prefix=".tasks-pull-", suffix=".json", dir=str(target.parent), delete=False) as tf:
        tmp_path = Path(tf.name)
    try:
        proc = _run_rclone(["copyto", remote_spec, str(tmp_path)], timeout=40)
        if proc.returncode != 0:
            raise RuntimeError(f"rclone pull failed (exit {proc.returncode}): {proc.stderr.strip()}")
        pulled = json.loads(tmp_path.read_text(encoding="utf-8"))
        if not isinstance(pulled, dict) or not isinstance(pulled.get("lists"), dict):
            raise ValueError("Remote tasks.json does not contain a valid 'lists' object.")
        _atomic_write_json(target, pulled, mode=0o600)
    finally:
        tmp_path.unlink(missing_ok=True)

    return {
        "synced": True,
        "direction": "pull",
        "local_path": str(target),
        "remote_path": remote_spec,
        "list_count": len(pulled["lists"]),
        "constitutional": CONSTITUTIONAL_FLAGS,
    }


def tool_sites_validate_portal(args: Dict[str, Any]) -> Dict[str, Any]:
    html_raw = str(args.get("html_path") or "").strip()
    fb_raw = str(args.get("firebase_json_path") or "").strip()
    if not html_raw and not fb_raw:
        raise ValueError("Provide html_path and/or firebase_json_path.")

    out: Dict[str, Any] = {"ok": True, "constitutional": CONSTITUTIONAL_FLAGS}
    if html_raw:
        html_report = _validate_portal_file(Path(html_raw).expanduser())
        out["html"] = html_report
        if not html_report["valid"]:
            out["ok"] = False

    if fb_raw:
        fb_path = Path(fb_raw).expanduser()
        if not fb_path.is_file():
            raise FileNotFoundError(f"firebase.json not found: {fb_path}")
        raw_fb = fb_path.read_bytes()
        if len(raw_fb) > MAX_PORTAL_BYTES:
            raise ValueError(f"firebase.json exceeds {MAX_PORTAL_BYTES} byte limit ({len(raw_fb)} bytes)")
        fb_data = json.loads(raw_fb.decode("utf-8"))
        fb_issues: List[str] = []
        if not isinstance(fb_data, dict):
            fb_issues.append("firebase JSON root must be an object")
        else:
            serialized = json.dumps(fb_data, ensure_ascii=False)
            for label, pattern in SECRET_PATTERNS:
                if pattern.search(serialized):
                    fb_issues.append(f"matched secret pattern '{label}'")
            if (
                EM_DASH in serialized
                or (chr(38) + "mdash;") in serialized.lower()
                or (chr(38) + "#8212;") in serialized
            ):
                fb_issues.append("contains prohibited U+2014 em dash")

            hosting = fb_data.get("hosting")
            if not isinstance(hosting, dict):
                fb_issues.append("missing 'hosting' object")
            else:
                headers_rules = hosting.get("headers")
                if not isinstance(headers_rules, list):
                    fb_issues.append("missing 'hosting.headers' list")
                else:
                    rule_indices: Dict[str, int] = {}
                    rule_headers: Dict[str, Dict[str, str]] = {}
                    for idx, rule in enumerate(headers_rules):
                        if not isinstance(rule, dict):
                            continue
                        src = rule.get("source")
                        if not isinstance(src, str):
                            continue
                        if src not in rule_indices:
                            rule_indices[src] = idx
                        hdr_map: Dict[str, str] = {}
                        for hdr in rule.get("headers", []):
                            if isinstance(hdr, dict) and hdr.get("key") is not None:
                                hdr_map[str(hdr["key"]).lower()] = str(hdr.get("value", ""))
                        rule_headers[src] = hdr_map

                    wildcard_idx = rule_indices.get("**")
                    if wildcard_idx is None:
                        fb_issues.append("missing '**' header rule")
                    else:
                        wildcard_csp = rule_headers["**"].get("content-security-policy", "")
                        if "frame-ancestors" not in wildcard_csp or "https://sites.google.com" not in wildcard_csp:
                            fb_issues.append(
                                "'**' rule missing Content-Security-Policy frame-ancestors allowing https://sites.google.com"
                            )

                    isolated_routes = ("/buy", "/buy/**", "/checkout", "/checkout/**")
                    for route in isolated_routes:
                        r_idx = rule_indices.get(route)
                        if r_idx is None:
                            fb_issues.append(f"missing isolated route '{route}'")
                            continue
                        if wildcard_idx is not None and wildcard_idx >= r_idx:
                            fb_issues.append(
                                f"rule '**' (index {wildcard_idx}) must appear before '{route}' (index {r_idx})"
                            )
                        r_hdrs = rule_headers[route]
                        r_csp = r_hdrs.get("content-security-policy", "")
                        if "frame-ancestors 'self';" not in r_csp:
                            fb_issues.append(
                                f"route '{route}' missing \"frame-ancestors 'self';\" in Content-Security-Policy"
                            )
                        if "sites.google.com" in r_csp or "*.google.com" in r_csp:
                            fb_issues.append(
                                f"route '{route}' CSP must not include sites.google.com or *.google.com"
                            )
                        if r_hdrs.get("x-frame-options") != "SAMEORIGIN":
                            fb_issues.append(f"route '{route}' missing \"X-Frame-Options\": \"SAMEORIGIN\"")
        out["firebase"] = {"path": str(fb_path), "valid": len(fb_issues) == 0, "issues": fb_issues}
        if fb_issues:
            out["ok"] = False

    return out


TOOLS: List[Dict[str, Any]] = [
    {
        "name": "drive_status",
        "description": "Verify live authenticated Google Drive access and quota via rclone gdrive remote.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "remote": {"type": "string", "default": DEFAULT_REMOTE},
            },
        },
    },
    {
        "name": "drive_search_files",
        "description": "Search or list files, folders, Google Docs, and Google Sites HTML portals in Google Drive via rclone.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "remote": {"type": "string", "default": DEFAULT_REMOTE},
                "subpath": {"type": "string", "default": ""},
                "query": {"type": "string", "default": ""},
                "mime_contains": {"type": "string", "default": ""},
                "limit": {"type": "integer", "minimum": 1, "maximum": 200, "default": 25},
                "max_depth": {"type": "integer", "minimum": 1, "maximum": 3, "default": 1},
                "dirs_only": {"type": "boolean", "default": False},
            },
        },
    },
    {
        "name": "drive_read_text",
        "description": "Read a text, Markdown, JSON, HTML, or exported Google Doc file from Google Drive (capped at 128 KiB).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "remote": {"type": "string", "default": DEFAULT_REMOTE},
                "remote_path": {"type": "string"},
                "max_bytes": {"type": "integer", "minimum": 256, "maximum": 131072, "default": 32768},
            },
            "required": ["remote_path"],
        },
    },
    {
        "name": "drive_upload_portal",
        "description": "Validate and upload a single-file zero-CDN Google Sites HTML portal into Google Drive via rclone.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "local_path": {"type": "string"},
                "dest_folder": {"type": "string", "default": "Google-Sites-Portals"},
                "dest_name": {"type": "string", "default": ""},
                "remote": {"type": "string", "default": DEFAULT_REMOTE},
                "validate": {"type": "boolean", "default": True},
            },
            "required": ["local_path"],
        },
    },
    {
        "name": "tasks_list_lists",
        "description": "List all Zoe Workspace task lists and counts.",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "tasks_list",
        "description": "List tasks across all lists or a specific list, optionally filtered by status (all, open, completed).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "list_name": {"type": "string", "default": ""},
                "status": {"type": "string", "enum": ["all", "open", "completed"], "default": "all"},
            },
        },
    },
    {
        "name": "tasks_create",
        "description": "Create or deduplicate-update a task in the local Zoe Workspace task store.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "title": {"type": "string"},
                "list_name": {"type": "string", "default": "NuClide Research"},
                "notes": {"type": "string", "default": ""},
                "due": {"type": "string", "default": ""},
            },
            "required": ["title"],
        },
    },
    {
        "name": "tasks_complete",
        "description": "Mark a task completed by task_id or title with an optional verification note.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "task_id": {"type": "string", "default": ""},
                "title": {"type": "string", "default": ""},
                "list_name": {"type": "string", "default": ""},
                "verification_note": {"type": "string", "default": ""},
            },
        },
    },
    {
        "name": "tasks_sync_drive",
        "description": "Push or pull the Zoe Workspace task store to/from Google Drive (gdrive:Zoe-Workspace/tasks.json) via rclone.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "direction": {"type": "string", "enum": ["push", "pull"], "default": "push"},
                "remote": {"type": "string", "default": DEFAULT_REMOTE},
                "drive_path": {"type": "string", "default": DEFAULT_DRIVE_TASKS_PATH},
            },
        },
    },
    {
        "name": "sites_validate_portal",
        "description": "Audit a single-file Google Sites HTML portal and/or firebase.json for zero-CDN, CSP frame-ancestors, hygiene, and constitutional invariants.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "html_path": {"type": "string", "default": ""},
                "firebase_json_path": {"type": "string", "default": ""},
            },
        },
    },
]

_TOOL_DISPATCH = {
    "drive_status": tool_drive_status,
    "drive_search_files": tool_drive_search_files,
    "drive_read_text": tool_drive_read_text,
    "drive_upload_portal": tool_drive_upload_portal,
    "tasks_list_lists": tool_tasks_list_lists,
    "tasks_list": tool_tasks_list,
    "tasks_create": tool_tasks_create,
    "tasks_complete": tool_tasks_complete,
    "tasks_sync_drive": tool_tasks_sync_drive,
    "sites_validate_portal": tool_sites_validate_portal,
}


def handle_request(req: Dict[str, Any]) -> Dict[str, Any] | None:
    req_id = req.get("id")
    method = req.get("method")
    if req_id is None:
        return None

    def ok(result: Any) -> Dict[str, Any]:
        return {"jsonrpc": "2.0", "id": req_id, "result": result}

    def err(code: int, message: str) -> Dict[str, Any]:
        return {"jsonrpc": "2.0", "id": req_id, "error": {"code": code, "message": message}}

    raw_params = req.get("params")
    if raw_params is None:
        params: Dict[str, Any] = {}
    elif not isinstance(raw_params, dict):
        return err(-32602, "params must be a JSON object")
    else:
        params = raw_params

    if method == "initialize":
        proto = str(params.get("protocolVersion") or DEFAULT_PROTOCOL_VERSION)
        return ok(
            {
                "protocolVersion": proto,
                "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": {"name": SERVER_NAME, "version": SERVER_VERSION},
            }
        )
    if method == "ping":
        return ok({})
    if method == "tools/list":
        return ok({"tools": TOOLS})
    if method == "tools/call":
        name = params.get("name")
        raw_arguments = params.get("arguments")
        arguments = {} if raw_arguments is None else raw_arguments
        if name not in _TOOL_DISPATCH:
            return err(-32602, f"Unknown tool: {name!r}")
        if not isinstance(arguments, dict):
            return err(-32602, "Tool arguments must be a JSON object")
        try:
            payload = _TOOL_DISPATCH[name](arguments)
            return ok(
                {
                    "content": [{"type": "text", "text": json.dumps(payload, indent=2, sort_keys=True)}],
                    "structuredContent": payload,
                    "isError": False,
                }
            )
        except Exception as exc:  # noqa: BLE001
            error_payload = {"error": str(exc), "constitutional": CONSTITUTIONAL_FLAGS}
            return ok(
                {
                    "content": [{"type": "text", "text": json.dumps(error_payload, indent=2)}],
                    "structuredContent": error_payload,
                    "isError": True,
                }
            )
    return err(-32601, f"Method not found: {method!r}")


def serve_stdio() -> int:
    while True:
        line = sys.stdin.readline()
        if not line:
            break
        raw = line.strip()
        if not raw:
            continue
        try:
            req = json.loads(raw)
        except json.JSONDecodeError as exc:
            resp = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": f"Parse error: {exc}"}}
            sys.stdout.write(json.dumps(resp) + "\n")
            sys.stdout.flush()
            continue
        if not isinstance(req, dict):
            resp = {"jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": "Invalid Request"}}
            sys.stdout.write(json.dumps(resp) + "\n")
            sys.stdout.flush()
            continue
        try:
            resp = handle_request(req)
        except Exception as exc:  # noqa: BLE001
            req_id = req.get("id")
            if req_id is not None:
                resp = {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32603, "message": f"Internal error: {exc}"}}
            else:
                resp = None
        if resp is not None:
            sys.stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
            sys.stdout.flush()
    return 0


if __name__ == "__main__":
    print(f"[{SERVER_NAME}] starting stdio MCP server", file=sys.stderr)
    raise SystemExit(serve_stdio())
