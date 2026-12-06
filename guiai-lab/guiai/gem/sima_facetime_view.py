"""Unified `zoe sima-facetime` CLI view & status/check helpers (`zoe-sima-facetime/v1`).

9-Sister Honeycomb Council:
  - Lead: Zoe (0, 0) [ruby]
  - Support: Tosi (1, -1) [atari], Lumen (-1, 0) [prism]
  - Verifier: Mono (2, -1) [sm124]
"""

from __future__ import annotations

import argparse
from collections.abc import Mapping
import importlib.util
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from typing import Any

SIMA_CONTRACT = "zoe-sima-facetime/v1"
EM_DASH = "\u2014"
ALLOWED_LOOPBACK_HOSTS: frozenset[str] = frozenset({"127.0.0.1", "localhost", "::1"})
_TRUTHY_STRINGS: frozenset[str] = frozenset({"1", "true", "yes", "on"})
_DUMMY_KEY_PREFIXES: tuple[str, ...] = ("mock", "test", "demo", "dummy", "placeholder")

CONSTITUTIONAL_FLAGS: dict[str, Any] = {
    "advisory_only": True,
    "clinical_action_authorized": False,
    "cure_claim": False,
    "wet_lab_validation_required": True,
    "sentience_claimed": False,
    "zoe_clone_claimed": False,
    "l5_agi_qualified": False,
}

REQUIRED_ASSETS: tuple[str, ...] = (
    "static/index.html",
    "static/styles.css",
    "static/studio_app.js",
    "static/zoe_facetime_client.js",
    "static/assets/studio_rest.jpg",
    "static/assets/atelier_world.jpg",
)

TEXT_AUDIT_FILES: tuple[str, ...] = (
    "README.md",
    "zoe_sima_orchestrator.py",
    "zoe_sima_mock.py",
    "static/index.html",
    "static/styles.css",
    "static/studio_app.js",
    "static/zoe_facetime_client.js",
)

SECRET_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("google_oauth_client_secret", re.compile(r"GOCSPX" + r"-[A-Za-z0-9_-]{16,}")),
    ("google_oauth_access_token", re.compile(r"ya29" + r"\.[A-Za-z0-9_.-]{20,}")),
    ("google_oauth_refresh_token", re.compile(r"1//" + r"[A-Za-z0-9_-]{20,}")),
    ("google_api_key", re.compile(r"AIza" + r"[0-9A-Za-z_-]{35}")),
    ("private_key_block", re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE " + r"KEY-----")),
)

EXTERNAL_CDN_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("external_script_src", re.compile(r"""<script\b[^>]*\bsrc\s*=\s*(?:["'](?:https?:)?//|(?:https?:)?//)""", re.IGNORECASE)),
    ("external_link_href", re.compile(r"""<link\b[^>]*\bhref\s*=\s*(?:["'](?:https?:)?//|(?:https?:)?//)""", re.IGNORECASE)),
    ("external_css_import", re.compile(r"""@import\s+(?:url\s*\(\s*)?["']?(?:https?:)?//""", re.IGNORECASE)),
)


def _default_repo_root() -> Path:
    env_root = os.environ.get("ZOE_ROOT", "").strip()
    if env_root:
        return Path(env_root).expanduser().resolve()
    return Path(__file__).resolve().parents[3]


def _component_dir(repo_root: Path | str | None = None) -> Path:
    root = Path(repo_root).expanduser().resolve() if repo_root else _default_repo_root()
    return root / "components" / "zoe-sima-facetime"


def _assert_loopback(host: str) -> str:
    cleaned = str(host or "").strip().strip("[]").lower()
    if cleaned not in ALLOWED_LOOPBACK_HOSTS:
        raise ValueError(
            f"Refusing non-loopback host {host!r}; only loopback hosts (127.0.0.1, localhost, ::1) are permitted."
        )
    return cleaned


def _resolve_mode_from_env(env_map: Mapping[str, str]) -> str:
    force_raw = str(env_map.get("ZOE_STUDIO_MOCK", "")).strip().lower()
    if force_raw in _TRUTHY_STRINGS:
        return "mock"
    api_key = str(env_map.get("GEMINI_API_KEY", "")).strip()
    if not api_key or api_key.lower().startswith(_DUMMY_KEY_PREFIXES):
        return "mock"
    return "live_configured"


def _read_models_from_orchestrator(comp_dir: Path) -> dict[str, str]:
    defaults = {
        "live_model": "gemini-4-live",
        "sima_motor_model": "gemini-3.5-flash-lite",
        "genie_model": "genie-4",
        "omni_model": "gemini-omni-1.2-flash",
    }
    orch_path = comp_dir / "zoe_sima_orchestrator.py"
    if not orch_path.is_file():
        return defaults
    try:
        spec = importlib.util.spec_from_file_location("_zoe_sima_orch_probe", orch_path)
        if spec and spec.loader:
            # Parse model literals safely without triggering side effects if optional deps missing.
            text = orch_path.read_text(encoding="utf-8", errors="replace")
            for key in tuple(defaults.keys()):
                match = re.search(rf"{key}\s*:\s*str\s*=\s*['\"]([^'\"]+)['\"]", text)
                if match:
                    defaults[key] = match.group(1)
    except OSError:
        pass
    return defaults


def get_sima_facetime_status(
    *,
    repo_root: Path | str | None = None,
    env: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    """Return read-only offline Mindful FaceTime + SIMA-Genie 4 studio status ($0.00, 0 net calls)."""
    comp_dir = _component_dir(repo_root)
    orch_file = comp_dir / "zoe_sima_orchestrator.py"
    env_map = dict(os.environ if env is None else env)
    mode = _resolve_mode_from_env(env_map)
    models = _read_models_from_orchestrator(comp_dir)
    assets_present = {rel: (comp_dir / rel).is_file() for rel in REQUIRED_ASSETS}

    return {
        "contract": SIMA_CONTRACT,
        "available": orch_file.is_file(),
        "mode": mode,
        "component_path": str(comp_dir),
        "routes": ["/", "/api/health", "/api/config", "/ws/zoe-studio"],
        "models": models,
        "assets_present": assets_present,
        "all_assets_present": all(assets_present.values()),
        "network_calls_made": 0,
        "cloud_cost_usd": 0.0,
        "executed": False,
        "external_actions": 0,
        **CONSTITUTIONAL_FLAGS,
    }


def run_sima_facetime_check(*, repo_root: Path | str | None = None) -> dict[str, Any]:
    """Verify static assets, zero em dashes, zero external CDN refs, and zero leaked secrets."""
    comp_dir = _component_dir(repo_root)
    assets: dict[str, dict[str, Any]] = {}
    missing_assets: list[str] = []
    for rel in REQUIRED_ASSETS:
        fpath = comp_dir / rel
        exists = fpath.is_file()
        size = fpath.stat().st_size if exists else 0
        assets[rel] = {"present": exists, "bytes": size}
        if not exists or size <= 0:
            missing_assets.append(rel)

    em_dash_findings: list[str] = []
    cdn_findings: list[str] = []
    secret_findings: list[str] = []
    for rel in TEXT_AUDIT_FILES:
        fpath = comp_dir / rel
        if not fpath.is_file():
            continue
        text = fpath.read_text(encoding="utf-8", errors="replace")
        if EM_DASH in text or (rel.endswith(".html") and ((chr(38) + "mdash;") in text.lower() or (chr(38) + "#8212;") in text)):
            em_dash_findings.append(rel)
        if rel.endswith((".html", ".css")):
            for label, pattern in EXTERNAL_CDN_PATTERNS:
                if pattern.search(text):
                    cdn_findings.append(f"{rel}:{label}")
        for label, pattern in SECRET_PATTERNS:
            if pattern.search(text):
                secret_findings.append(f"{rel}:{label}")

    orch_path = comp_dir / "zoe_sima_orchestrator.py"
    loopback_guard_present = False
    if orch_path.is_file():
        orch_text = orch_path.read_text(encoding="utf-8", errors="replace")
        loopback_guard_present = "_ALLOWED_LOOPBACK_HOSTS" in orch_text and "127.0.0.1" in orch_text

    checks = {
        "component_present": orch_path.is_file(),
        "all_required_assets_present": len(missing_assets) == 0,
        "zero_em_dashes": len(em_dash_findings) == 0,
        "zero_external_cdns": len(cdn_findings) == 0,
        "zero_leaked_secrets": len(secret_findings) == 0,
        "loopback_host_guard_present": loopback_guard_present,
    }
    ok = all(checks.values())

    return {
        "contract": SIMA_CONTRACT,
        "ok": ok,
        "component_path": str(comp_dir),
        "checks": checks,
        "assets": assets,
        "missing_assets": missing_assets,
        "em_dash_findings": em_dash_findings,
        "cdn_findings": cdn_findings,
        "secret_findings": secret_findings,
        "network_calls_made": 0,
        "cloud_cost_usd": 0.0,
        "executed": False,
        "external_actions": 0,
        **CONSTITUTIONAL_FLAGS,
    }


def build_parser() -> argparse.ArgumentParser:
    """Build the `zoe sima-facetime` CLI parser."""
    parser = argparse.ArgumentParser(
        prog="zoe sima-facetime",
        description="Zoe Mindful FaceTime, Guided Vision 64->256, and SIMA-Genie 4 offline/live studio",
    )
    sub = parser.add_subparsers(dest="subcommand")

    st = sub.add_parser("status", help="inspect Mindful FaceTime status without opening sockets or calling APIs")
    st.add_argument("--json", action="store_true", help="emit JSON output")

    chk = sub.add_parser("check", help="verify static assets, zero U+2014 em dashes, zero CDNs, and zero secrets")
    chk.add_argument("--json", action="store_true", help="emit JSON output")

    sv = sub.add_parser("serve", help="launch loopback uvicorn server for Zoe Mindful FaceTime")
    sv.add_argument("--host", default="127.0.0.1", help="loopback bind host (127.0.0.1, localhost, or ::1)")
    sv.add_argument("--port", type=int, default=8088, help="port number (default: 8088)")
    sv.add_argument("--mock", action="store_true", help="force ZOE_STUDIO_MOCK=1 $0.00 offline simulation mode")

    return parser


def _cmd_status(args: argparse.Namespace) -> int:
    payload = get_sima_facetime_status()
    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True))
    else:
        print(
            f"Zoe Mindful FaceTime: contract={payload['contract']} | "
            f"available={payload['available']} | mode={payload['mode']} | "
            f"assets={sum(1 for v in payload['assets_present'].values() if v)}/{len(REQUIRED_ASSETS)} | "
            f"net_calls=0 | cost=$0.00 | advisory_only={payload['advisory_only']}"
        )
    return 0


def _cmd_check(args: argparse.Namespace) -> int:
    payload = run_sima_facetime_check()
    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True))
    else:
        print(
            f"Zoe Mindful FaceTime Check: ok={payload['ok']} | "
            f"missing_assets={len(payload['missing_assets'])} | "
            f"em_dashes={len(payload['em_dash_findings'])} | "
            f"cdn_refs={len(payload['cdn_findings'])} | "
            f"secrets={len(payload['secret_findings'])}"
        )
    return 0 if payload["ok"] else 1


def _cmd_serve(args: argparse.Namespace) -> int:
    bind_host = _assert_loopback(args.host)
    comp_dir = _component_dir()
    if not (comp_dir / "zoe_sima_orchestrator.py").is_file():
        raise FileNotFoundError(f"zoe_sima_orchestrator.py not found in {comp_dir}")
    env = os.environ.copy()
    if args.mock:
        env["ZOE_STUDIO_MOCK"] = "1"
    cmd = [
        sys.executable,
        "-m",
        "uvicorn",
        "zoe_sima_orchestrator:app",
        "--app-dir",
        str(comp_dir),
        "--host",
        bind_host,
        "--port",
        str(int(args.port)),
    ]
    proc = subprocess.run(cmd, env=env, check=False)
    return int(proc.returncode)


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint for `zoe sima-facetime`."""
    parser = build_parser()
    args = parser.parse_args(argv)
    cmd = args.subcommand or "status"
    try:
        if cmd == "status":
            return _cmd_status(args)
        if cmd == "check":
            return _cmd_check(args)
        if cmd == "serve":
            return _cmd_serve(args)
    except (ValueError, OSError) as exc:
        print(f"zoe sima-facetime: {exc}", file=sys.stderr)
        return 2
    parser.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
