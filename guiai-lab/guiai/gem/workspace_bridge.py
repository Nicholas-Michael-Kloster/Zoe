"""Offline-safe Zoe Workspace Bridge (`zoe-workspace-bridge/v1`).

Pure Python 3 stdlib bridge surfacing Google Sites zero-CDN portal validation,
Firebase Hosting CSP precedence checks, skill/MCP readiness, and constitutional
guardrails inside `zoe-monorepo` at $0.00 offline cost (`network_calls_made=0`).

9-Sister Honeycomb Council:
  - Lead: Zoe (0, 0) [ruby]
  - Support: Tosi (1, -1) [atari], Sage (-1, 1) [hat]
  - Verifier: Mono (2, -1) [sm124]
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
from typing import Any

WORKSPACE_CONTRACT = "zoe-workspace-bridge/v1"
MAX_PORTAL_BYTES = 524_288
EM_DASH = "\u2014"

DEFAULT_EXTERNAL_WORKSPACE = Path("/home/cowboy/teamwork_projects/google_sites_workspace")
DEFAULT_MCP_CONFIG_PATH = Path.home() / ".gemini" / "config" / "mcp_config.json"
DEFAULT_PORTAL_SKILL_PATH = Path.home() / ".agents" / "skills" / "google-sites-portal" / "SKILL.md"
DEFAULT_TASK_SKILL_PATH = Path.home() / ".agents" / "skills" / "gws-task-sync" / "SKILL.md"

CONSTITUTIONAL_FLAGS: dict[str, Any] = {
    "advisory_only": True,
    "clinical_action_authorized": False,
    "cure_claim": False,
    "wet_lab_validation_required": True,
    "sentience_claimed": False,
    "zoe_clone_claimed": False,
    "l5_agi_qualified": False,
}

CORE_PORTAL_MARKERS: tuple[str, ...] = (
    "advisory_only=True",
    "clinical_action_authorized=False",
    "cure_claim=False",
    "sentience_claimed=False",
    "zoe_clone_claimed=False",
    "l5_agi_qualified=False",
)

WET_LAB_MARKER = "wet_lab_validation_required=True"

SECRET_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("google_oauth_client_secret", re.compile(r"GOCSPX" + r"-[A-Za-z0-9_-]{16,}")),
    ("google_oauth_access_token", re.compile(r"ya29" + r"\.[A-Za-z0-9_.-]{20,}")),
    ("google_oauth_refresh_token", re.compile(r"1//" + r"[A-Za-z0-9_-]{20,}")),
    ("google_api_key", re.compile(r"AIza" + r"[0-9A-Za-z_-]{35}")),
    ("private_key_block", re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE " + r"KEY-----")),
)

EXTERNAL_HTML_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("external_script_src", re.compile(r"""<script\b[^>]*\bsrc\s*=\s*(?:["'](?:https?:)?//|(?:https?:)?//)""", re.IGNORECASE)),
    ("external_link_href", re.compile(r"""<link\b[^>]*\bhref\s*=\s*(?:["'](?:https?:)?//|(?:https?:)?//)""", re.IGNORECASE)),
    ("external_css_import", re.compile(r"""@import\s+(?:url\s*\(\s*)?["']?(?:https?:)?//""", re.IGNORECASE)),
)

ALLOWED_HTML_EXTENSIONS: tuple[str, ...] = (".html", ".htm")
ALLOWED_JSON_EXTENSIONS: tuple[str, ...] = (".json",)


class WorkspaceValidationError(ValueError):
    """Validation error carrying an HTTP-friendly status code (400, 403, or 413)."""

    def __init__(self, message: str, *, status_code: int = 400) -> None:
        super().__init__(message)
        self.status_code = int(status_code)


def _default_repo_root() -> Path:
    env_root = os.environ.get("ZOE_ROOT", "").strip()
    if env_root:
        return Path(env_root).expanduser().resolve()
    return Path(__file__).resolve().parents[3]


def _default_allowed_roots(repo_root: Path | None = None) -> tuple[Path, ...]:
    root = Path(repo_root).expanduser().resolve() if repo_root else _default_repo_root()
    roots: list[Path] = [root]
    ext_ws = Path(os.environ.get("ZOE_WORKSPACE_DIR", str(DEFAULT_EXTERNAL_WORKSPACE))).expanduser()
    try:
        roots.append(ext_ws.resolve())
    except OSError:
        pass
    return tuple(dict.fromkeys(roots))


def _is_placeholder_value(val: str) -> bool:
    stripped = val.strip()
    return (stripped.startswith("${") and stripped.endswith("}")) or (
        stripped.startswith("<YOUR_") and stripped.endswith(">")
    )


def _resolve_confined_file(
    raw_path: str | Path,
    *,
    allowed_roots: tuple[Path, ...],
    allowed_extensions: tuple[str, ...],
    label: str,
) -> Path:
    if isinstance(raw_path, Path):
        raw_str = str(raw_path)
    elif isinstance(raw_path, str):
        raw_str = raw_path
    else:
        raise WorkspaceValidationError(f"{label} must be a path string", status_code=400)

    if not raw_str.strip() or "\x00" in raw_str:
        raise WorkspaceValidationError(f"{label} must be a non-empty path without NUL bytes", status_code=400)

    candidate = Path(raw_str).expanduser()
    if ".." in candidate.parts:
        raise WorkspaceValidationError(f"{label} must not contain '..' traversal segments", status_code=403)

    def _reject_symlink_chain(path_obj: Path, *, stop_at: Path | None = None) -> None:
        cur = path_obj
        while True:
            try:
                if cur.is_symlink():
                    raise WorkspaceValidationError(
                        f"{label} must not be or traverse a symbolic link: {cur}",
                        status_code=403,
                    )
            except OSError:
                pass
            if stop_at is not None and cur == stop_at:
                break
            if cur == cur.parent:
                break
            cur = cur.parent

    if not candidate.is_absolute():
        # Check relative path components joined onto allowlisted roots for symlinks before resolving.
        resolved: Path | None = None
        for root in allowed_roots:
            trial = root / candidate
            _reject_symlink_chain(trial, stop_at=root)
            if trial.is_symlink() or trial.exists():
                resolved = trial.resolve()
                break
        if resolved is None:
            fallback_trial = allowed_roots[0] / candidate
            _reject_symlink_chain(fallback_trial, stop_at=allowed_roots[0])
            resolved = fallback_trial.resolve()
    else:
        _reject_symlink_chain(candidate)
        resolved = candidate.resolve()

    if not any(resolved.is_relative_to(root.resolve()) for root in allowed_roots):
        raise WorkspaceValidationError(
            f"{label} is outside allowlisted workspace roots",
            status_code=403,
        )

    if resolved.suffix.lower() not in allowed_extensions:
        raise WorkspaceValidationError(
            f"{label} extension {resolved.suffix!r} is not allowed; expected {', '.join(allowed_extensions)}",
            status_code=400,
        )

    if not resolved.is_file():
        raise WorkspaceValidationError(f"{label} file not found: {resolved}", status_code=400)

    size_bytes = resolved.stat().st_size
    if size_bytes > MAX_PORTAL_BYTES:
        raise WorkspaceValidationError(
            f"{label} exceeds {MAX_PORTAL_BYTES} byte limit ({size_bytes} bytes)",
            status_code=413,
        )
    return resolved


def _read_confined_text(path: Path, *, label: str) -> tuple[str, int]:
    raw_bytes = path.read_bytes()
    if len(raw_bytes) > MAX_PORTAL_BYTES:
        raise WorkspaceValidationError(
            f"{label} exceeds {MAX_PORTAL_BYTES} byte limit ({len(raw_bytes)} bytes)",
            status_code=413,
        )
    return raw_bytes.decode("utf-8", errors="replace"), len(raw_bytes)


def _audit_html_text(text: str, *, path_label: str, byte_size: int) -> dict[str, Any]:
    issues: list[str] = []
    for label, pattern in EXTERNAL_HTML_PATTERNS:
        if pattern.search(text):
            issues.append(f"external CDN reference detected ({label})")
    if EM_DASH in text or (chr(38) + "mdash;") in text.lower() or (chr(38) + "#8212;") in text:
        issues.append("contains prohibited U+2014 em dash")
    for label, pattern in SECRET_PATTERNS:
        if pattern.search(text):
            issues.append(f"matched secret pattern '{label}'")
    if "<!doctype html" not in text.lower():
        issues.append("missing <!DOCTYPE html> declaration")

    missing_core = [m for m in CORE_PORTAL_MARKERS if m not in text]
    if missing_core:
        issues.append(f"missing constitutional markers: {', '.join(missing_core)}")

    has_wet_lab = WET_LAB_MARKER in text
    recommended_notices: list[str] = []
    if not has_wet_lab:
        recommended_notices.append(f"Recommended for monorepo surfaces: include {WET_LAB_MARKER}")

    return {
        "path": path_label,
        "bytes": byte_size,
        "valid": len(issues) == 0,
        "issues": issues,
        "core_markers_present": len(CORE_PORTAL_MARKERS) - len(missing_core),
        "core_markers_total": len(CORE_PORTAL_MARKERS),
        "has_wet_lab_marker": has_wet_lab,
        "wet_lab_validation_required": True,
        "constitutional_markers_matched": (len(CORE_PORTAL_MARKERS) - len(missing_core)) + (1 if has_wet_lab else 0),
        "constitutional_markers_total": len(CORE_PORTAL_MARKERS) + 1,
        "recommended_notices": recommended_notices,
    }


def _audit_firebase_doc(fb_data: Any, *, path_label: str) -> dict[str, Any]:
    issues: list[str] = []
    if not isinstance(fb_data, dict):
        issues.append("firebase JSON root must be an object")
        return {"path": path_label, "valid": False, "issues": issues}

    serialized = json.dumps(fb_data, ensure_ascii=False)
    for label, pattern in SECRET_PATTERNS:
        if pattern.search(serialized):
            issues.append(f"matched secret pattern '{label}'")
    if EM_DASH in serialized or (chr(38) + "mdash;") in serialized.lower() or (chr(38) + "#8212;") in serialized:
        issues.append("contains prohibited U+2014 em dash")

    hosting = fb_data.get("hosting")
    if not isinstance(hosting, dict):
        issues.append("missing 'hosting' object")
    else:
        headers_rules = hosting.get("headers")
        if not isinstance(headers_rules, list):
            issues.append("missing 'hosting.headers' list")
        else:
            rule_indices: dict[str, int] = {}
            rule_headers: dict[str, dict[str, str]] = {}
            for idx, rule in enumerate(headers_rules):
                if not isinstance(rule, dict):
                    continue
                src = rule.get("source")
                if not isinstance(src, str):
                    continue
                if src not in rule_indices:
                    rule_indices[src] = idx
                hdr_map: dict[str, str] = {}
                for h in rule.get("headers", []):
                    if isinstance(h, dict) and h.get("key") is not None:
                        hdr_map[str(h["key"]).lower()] = str(h.get("value", ""))
                rule_headers[src] = hdr_map

            wildcard_idx = rule_indices.get("**")
            if wildcard_idx is None:
                issues.append("missing '**' header rule")
            else:
                wildcard_csp = rule_headers["**"].get("content-security-policy", "")
                if "frame-ancestors" not in wildcard_csp or "https://sites.google.com" not in wildcard_csp:
                    issues.append("'**' rule missing Content-Security-Policy frame-ancestors allowing https://sites.google.com")

            isolated_routes = ("/buy", "/buy/**", "/checkout", "/checkout/**")
            for route in isolated_routes:
                r_idx = rule_indices.get(route)
                if r_idx is None:
                    issues.append(f"missing isolated route '{route}'")
                    continue
                if wildcard_idx is not None and wildcard_idx >= r_idx:
                    issues.append(f"rule '**' (index {wildcard_idx}) must appear before '{route}' (index {r_idx})")
                r_hdrs = rule_headers[route]
                r_csp = r_hdrs.get("content-security-policy", "")
                if "frame-ancestors 'self';" not in r_csp:
                    issues.append(f"route '{route}' missing \"frame-ancestors 'self';\" in Content-Security-Policy")
                if "sites.google.com" in r_csp or "*.google.com" in r_csp:
                    issues.append(f"route '{route}' CSP must not include sites.google.com or *.google.com")
                if r_hdrs.get("x-frame-options") != "SAMEORIGIN":
                    issues.append(f"route '{route}' missing \"X-Frame-Options\": \"SAMEORIGIN\"")

    return {
        "path": path_label,
        "valid": len(issues) == 0,
        "issues": issues,
    }


def validate_portal_bundle(
    *,
    html_path: str | Path | None = None,
    html_content: str | None = None,
    firebase_json_path: str | Path | None = None,
    firebase_doc: dict[str, Any] | None = None,
    allowed_roots: tuple[Path, ...] | None = None,
    repo_root: Path | str | None = None,
) -> dict[str, Any]:
    """Validate a single-file Google Sites HTML portal and/or Firebase Hosting CSP bundle."""
    if html_path is None and html_content is None and firebase_json_path is None and firebase_doc is None:
        raise WorkspaceValidationError(
            "Provide html_path, html_content, firebase_json_path, or firebase_doc",
            status_code=400,
        )

    roots = (
        tuple(Path(r).expanduser().resolve() for r in allowed_roots)
        if allowed_roots is not None
        else _default_allowed_roots(Path(repo_root) if repo_root else None)
    )

    html_report: dict[str, Any] | None = None
    if html_path is not None:
        resolved_html = _resolve_confined_file(
            html_path,
            allowed_roots=roots,
            allowed_extensions=ALLOWED_HTML_EXTENSIONS,
            label="html_path",
        )
        text, byte_size = _read_confined_text(resolved_html, label="html_path")
        html_report = _audit_html_text(text, path_label=str(resolved_html), byte_size=byte_size)
    elif html_content is not None:
        if not isinstance(html_content, str):
            raise WorkspaceValidationError("html_content must be a string", status_code=400)
        encoded = html_content.encode("utf-8")
        if len(encoded) > MAX_PORTAL_BYTES:
            raise WorkspaceValidationError(
                f"html_content exceeds {MAX_PORTAL_BYTES} byte limit ({len(encoded)} bytes)",
                status_code=413,
            )
        html_report = _audit_html_text(html_content, path_label="<inline>", byte_size=len(encoded))

    firebase_report: dict[str, Any] | None = None
    if firebase_json_path is not None:
        resolved_fb = _resolve_confined_file(
            firebase_json_path,
            allowed_roots=roots,
            allowed_extensions=ALLOWED_JSON_EXTENSIONS,
            label="firebase_json_path",
        )
        fb_text, _ = _read_confined_text(resolved_fb, label="firebase_json_path")
        try:
            parsed_fb = json.loads(fb_text)
        except json.JSONDecodeError as exc:
            raise WorkspaceValidationError(f"Invalid JSON in firebase_json_path: {exc}", status_code=400) from exc
        firebase_report = _audit_firebase_doc(parsed_fb, path_label=str(resolved_fb))
    elif firebase_doc is not None:
        if not isinstance(firebase_doc, dict):
            raise WorkspaceValidationError("firebase_doc must be a JSON object", status_code=400)
        fb_bytes = json.dumps(firebase_doc, ensure_ascii=False).encode("utf-8")
        if len(fb_bytes) > MAX_PORTAL_BYTES:
            raise WorkspaceValidationError(
                f"firebase_doc exceeds {MAX_PORTAL_BYTES} byte limit ({len(fb_bytes)} bytes)",
                status_code=413,
            )
        firebase_report = _audit_firebase_doc(firebase_doc, path_label="<inline>")

    ok = True
    if html_report is not None and not html_report["valid"]:
        ok = False
    if firebase_report is not None and not firebase_report["valid"]:
        ok = False

    return {
        "contract": WORKSPACE_CONTRACT,
        "ok": ok,
        "html": html_report,
        "firebase": firebase_report,
        "has_wet_lab_marker": bool(html_report["has_wet_lab_marker"]) if html_report is not None else False,
        "max_portal_bytes": MAX_PORTAL_BYTES,
        "network_calls_made": 0,
        "cloud_cost_usd": 0.0,
        "executed": False,
        "external_actions": 0,
        **CONSTITUTIONAL_FLAGS,
    }


def _inspect_mcp_config_safe(mcp_config_path: Path) -> dict[str, Any]:
    """Inspect mcp_config.json safely without ever returning secret values."""
    if not mcp_config_path.is_file():
        return {
            "probed": True,
            "available": False,
            "path": str(mcp_config_path),
            "valid_json": False,
            "server_names": [],
            "oauth_is_placeholder": {},
        }
    try:
        raw = json.loads(mcp_config_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {
            "probed": True,
            "available": True,
            "path": str(mcp_config_path),
            "valid_json": False,
            "server_names": [],
            "oauth_is_placeholder": {},
        }

    servers = raw.get("mcpServers") if isinstance(raw, dict) else None
    if not isinstance(servers, dict):
        return {
            "probed": True,
            "available": True,
            "path": str(mcp_config_path),
            "valid_json": True,
            "server_names": [],
            "oauth_is_placeholder": {},
        }

    oauth_placeholder: dict[str, bool] = {}
    for srv_name, entry in sorted(servers.items()):
        if isinstance(entry, dict) and isinstance(entry.get("oauth"), dict):
            cid = str(entry["oauth"].get("clientId", ""))
            csec = str(entry["oauth"].get("clientSecret", ""))
            oauth_placeholder[srv_name] = bool(
                cid and csec and _is_placeholder_value(cid) and _is_placeholder_value(csec)
            )
    return {
        "probed": True,
        "available": True,
        "path": str(mcp_config_path),
        "valid_json": True,
        "server_names": sorted(str(k) for k in servers.keys()),
        "oauth_is_placeholder": oauth_placeholder,
    }


def _probe_rclone_local() -> dict[str, Any]:
    """Local-only rclone binary and remote-list inspection (zero remote network calls)."""
    rclone_bin = shutil.which("rclone")
    if not rclone_bin:
        return {"probed": True, "installed": False, "remotes": [], "gdrive_configured": False}
    try:
        proc = subprocess.run(
            [rclone_bin, "listremotes"],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
        remotes = [line.strip().rstrip(":") for line in (proc.stdout or "").splitlines() if line.strip()]
        return {
            "probed": True,
            "installed": True,
            "path": rclone_bin,
            "remotes": remotes,
            "gdrive_configured": "gdrive" in remotes,
        }
    except (OSError, subprocess.SubprocessError) as exc:
        return {
            "probed": True,
            "installed": True,
            "path": rclone_bin,
            "remotes": [],
            "gdrive_configured": False,
            "error": str(exc),
        }


def get_workspace_bridge_status(
    repo_root: Path | str | None = None,
    *,
    workspace_dir: Path | str | None = None,
    mcp_config_path: Path | str | None = None,
    probe_rclone: bool = False,
    probe_mcp_config: bool = True,
) -> dict[str, Any]:
    """Return read-only offline Workspace Bridge status ($0.00, 0 network calls)."""
    if not isinstance(probe_rclone, bool):
        raise ValueError("probe_rclone must be a boolean")
    if not isinstance(probe_mcp_config, bool):
        raise ValueError("probe_mcp_config must be a boolean")

    root = Path(repo_root).expanduser().resolve() if repo_root else _default_repo_root()
    ext_ws = Path(workspace_dir or os.environ.get("ZOE_WORKSPACE_DIR") or DEFAULT_EXTERNAL_WORKSPACE).expanduser()
    mcp_cfg = Path(mcp_config_path or DEFAULT_MCP_CONFIG_PATH).expanduser()

    monorepo_mcp = root / "scripts" / "zoe_workspace_mcp.py"
    ext_mcp = ext_ws / "scripts" / "zoe_workspace_mcp.py"
    portal_html = ext_ws / "public" / "index.html"
    fb_sample = ext_ws / "firebase.google-sites.sample.json"

    skills_status = {
        "google-sites-portal": {
            "path": str(DEFAULT_PORTAL_SKILL_PATH),
            "available": DEFAULT_PORTAL_SKILL_PATH.is_file(),
        },
        "gws-task-sync": {
            "path": str(DEFAULT_TASK_SKILL_PATH),
            "available": DEFAULT_TASK_SKILL_PATH.is_file(),
        },
    }

    if probe_mcp_config:
        mcp_status = _inspect_mcp_config_safe(mcp_cfg)
    else:
        mcp_status = {
            "probed": False,
            "available": mcp_cfg.is_file(),
            "path": str(mcp_cfg),
            "server_names": [],
            "oauth_is_placeholder": {},
        }

    rclone_info = (
        _probe_rclone_local()
        if probe_rclone
        else {
            "probed": False,
            "installed": None,
            "remotes": [],
            "gdrive_configured": False,
        }
    )

    return {
        "contract": WORKSPACE_CONTRACT,
        "repo_root": str(root),
        "monorepo_mcp_script": {
            "path": str(monorepo_mcp),
            "available": monorepo_mcp.is_file(),
        },
        "external_workspace": {
            "path": str(ext_ws),
            "available": ext_ws.is_dir(),
            "mcp_script_available": ext_mcp.is_file(),
            "portal_html_present": portal_html.is_file(),
            "firebase_sample_present": fb_sample.is_file(),
        },
        "skills": skills_status,
        "mcp_config": mcp_status,
        "rclone_probed": probe_rclone,
        "rclone": rclone_info,
        "tasks_store_env": os.environ.get("ZOE_TASKS_STORE", ""),
        "network_calls_made": 0,
        "cloud_cost_usd": 0.0,
        "executed": False,
        "external_actions": 0,
        **CONSTITUTIONAL_FLAGS,
    }


def _split_yaml_frontmatter(text: str) -> tuple[dict[str, str] | None, str]:
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return None, text
    end_idx = None
    for idx in range(1, len(lines)):
        if lines[idx].strip() == "---":
            end_idx = idx
            break
    if end_idx is None:
        return None, text
    meta: dict[str, str] = {}
    for raw in lines[1:end_idx]:
        stripped = raw.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if ":" in raw and not raw.startswith((" ", "\t")):
            k, v = raw.split(":", 1)
            meta[k.strip()] = v.strip().strip('"').strip("'")
    body = "\n".join(lines[end_idx + 1 :])
    return meta, body


def _check_skill_file(path: Path, expected_name: str, *, required_terms: tuple[str, ...] = ()) -> dict[str, Any]:
    if not path.is_file():
        return {"name": f"skill:{expected_name}", "status": "missing_optional", "detail": f"Skill file not found: {path}"}
    text = path.read_text(encoding="utf-8", errors="replace")
    issues: list[str] = []
    meta, body = _split_yaml_frontmatter(text)
    if meta is None:
        issues.append("missing or unterminated YAML frontmatter")
    else:
        if meta.get("name") != expected_name:
            issues.append(f"frontmatter name expected {expected_name!r}, got {meta.get('name')!r}")
        if not meta.get("description"):
            issues.append("frontmatter description is empty")
    body_lower = body.lower()
    for term in required_terms:
        if term not in body_lower:
            issues.append(f"missing reference {term!r}")
    missing_inv = [m for m in CORE_PORTAL_MARKERS if m not in body]
    if missing_inv:
        issues.append(f"missing constitutional markers: {', '.join(missing_inv)}")
    if EM_DASH in text:
        issues.append("contains prohibited U+2014 em dash")
    for label, pattern in EXTERNAL_HTML_PATTERNS:
        if pattern.search(text):
            issues.append(f"contains external CDN tag ({label})")
    if issues:
        return {"name": f"skill:{expected_name}", "status": "fail", "detail": "; ".join(issues)}
    return {"name": f"skill:{expected_name}", "status": "pass", "detail": f"Valid skill frontmatter and invariants at {path}"}


def run_workspace_readiness(
    workspace_dir: Path | str | None = None,
    *,
    strict: bool = False,
    repo_root: Path | str | None = None,
    mcp_config_path: Path | str | None = None,
    portal_skill_path: Path | str | None = None,
    task_skill_path: Path | str | None = None,
) -> dict[str, Any]:
    """Run deterministic offline Workspace Bridge readiness checks (0 network calls, $0.00)."""
    if not isinstance(strict, bool):
        raise ValueError("strict must be a boolean")

    root = Path(repo_root).expanduser().resolve() if repo_root else _default_repo_root()
    ext_ws = Path(workspace_dir or os.environ.get("ZOE_WORKSPACE_DIR") or DEFAULT_EXTERNAL_WORKSPACE).expanduser()
    mcp_cfg = Path(mcp_config_path or DEFAULT_MCP_CONFIG_PATH).expanduser()
    p_skill = Path(portal_skill_path or DEFAULT_PORTAL_SKILL_PATH).expanduser()
    t_skill = Path(task_skill_path or DEFAULT_TASK_SKILL_PATH).expanduser()

    checks: list[dict[str, Any]] = []

    mcp_script = root / "scripts" / "zoe_workspace_mcp.py"
    if mcp_script.is_file():
        checks.append({"name": "monorepo:zoe_workspace_mcp", "status": "pass", "detail": f"Present at {mcp_script}"})
    else:
        checks.append({"name": "monorepo:zoe_workspace_mcp", "status": "fail", "detail": f"Missing {mcp_script}"})

    checks.append(
        _check_skill_file(
            p_skill,
            "google-sites-portal",
            required_terms=("gws-drive", "sites.google.com", "frame-ancestors"),
        )
    )
    checks.append(_check_skill_file(t_skill, "gws-task-sync"))

    mcp_info = _inspect_mcp_config_safe(mcp_cfg)
    if not mcp_info["available"]:
        checks.append({"name": "config:mcp_config", "status": "missing_optional", "detail": f"Not found at {mcp_cfg}"})
    elif not mcp_info["valid_json"]:
        checks.append({"name": "config:mcp_config", "status": "fail", "detail": f"Invalid JSON at {mcp_cfg}"})
    else:
        checks.append(
            {
                "name": "config:mcp_config",
                "status": "pass",
                "detail": f"Valid JSON ({len(mcp_info['server_names'])} servers configured)",
            }
        )

    if ext_ws.is_dir():
        ws_resolved = ext_ws.resolve()
        html_file = ws_resolved / "public" / "index.html"
        fb_sample = ws_resolved / "firebase.google-sites.sample.json"
        if html_file.is_file() or fb_sample.is_file():
            bundle = validate_portal_bundle(
                html_path=html_file if html_file.is_file() else None,
                firebase_json_path=fb_sample if fb_sample.is_file() else None,
                allowed_roots=(root, ws_resolved),
            )
            bundle_issues: list[str] = []
            if bundle["html"] and not bundle["html"]["valid"]:
                bundle_issues.extend(bundle["html"]["issues"])
            if bundle["firebase"] and not bundle["firebase"]["valid"]:
                bundle_issues.extend(bundle["firebase"]["issues"])
            checks.append(
                {
                    "name": "workspace:portal_bundle",
                    "status": "pass" if not bundle_issues else "fail",
                    "detail": (
                        "Portal HTML & Firebase CSP sample verified"
                        if not bundle_issues
                        else "; ".join(bundle_issues)
                    ),
                }
            )
        else:
            checks.append(
                {
                    "name": "workspace:portal_bundle",
                    "status": "missing_optional",
                    "detail": f"No portal HTML or Firebase sample found under {ws_resolved}",
                }
            )
    else:
        checks.append(
            {
                "name": "workspace:portal_bundle",
                "status": "missing_optional",
                "detail": f"External workspace directory not present at {ext_ws}",
            }
        )

    fail_count = sum(1 for c in checks if c["status"] == "fail")
    optional_count = sum(1 for c in checks if c["status"] == "missing_optional")
    overall_ok = fail_count == 0 and (not strict or optional_count == 0)

    return {
        "contract": WORKSPACE_CONTRACT,
        "ok": overall_ok,
        "strict": strict,
        "platform": {
            "system": platform.system(),
            "machine": platform.machine(),
            "python_version": platform.python_version(),
        },
        "workspace_dir": str(ext_ws),
        "summary": {
            "total": len(checks),
            "pass": sum(1 for c in checks if c["status"] == "pass"),
            "missing_optional": optional_count,
            "fail": fail_count,
        },
        "checks": checks,
        "network_calls_made": 0,
        "cloud_cost_usd": 0.0,
        "executed": False,
        "external_actions": 0,
        **CONSTITUTIONAL_FLAGS,
    }


__all__ = [
    "CONSTITUTIONAL_FLAGS",
    "CORE_PORTAL_MARKERS",
    "MAX_PORTAL_BYTES",
    "WET_LAB_MARKER",
    "WORKSPACE_CONTRACT",
    "WorkspaceValidationError",
    "get_workspace_bridge_status",
    "run_workspace_readiness",
    "validate_portal_bundle",
]
