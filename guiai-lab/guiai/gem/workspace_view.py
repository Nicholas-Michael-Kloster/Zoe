"""Unified `zoe workspace` CLI view (status, readiness, validate-portal, serve).

9-Sister Honeycomb Council:
  - Lead: Zoe (0, 0) [ruby]
  - Support: Tosi (1, -1) [atari], Sage (-1, 1) [hat]
  - Verifier: Mono (2, -1) [sm124]
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import sys

from .autonomy_view import configure_autonomy
from .eliza_view import _assert_loopback_host, _maybe_open_browser, create_server
from .workspace_bridge import (
    WorkspaceValidationError,
    get_workspace_bridge_status,
    run_workspace_readiness,
    validate_portal_bundle,
)


def build_parser() -> argparse.ArgumentParser:
    """Build the `zoe workspace` CLI argument parser."""
    parser = argparse.ArgumentParser(
        prog="zoe workspace",
        description="Zoe Workspace Bridge (Google Sites zero-CDN portal validator, Firebase CSP, and readiness)",
    )
    sub = parser.add_subparsers(dest="subcommand")

    st = sub.add_parser("status", help="inspect Workspace Bridge status ($0.00 offline by default)")
    st.add_argument("--probe-rclone", action="store_true", help="probe local rclone remotes (never makes network calls)")
    st.add_argument("--workspace", default=None, help="optional workspace directory path")
    st.add_argument("--json", action="store_true", help="emit JSON output")

    rd = sub.add_parser("readiness", help="run deterministic offline Workspace readiness checks")
    rd.add_argument("--workspace", default=None, help="optional workspace directory path")
    rd.add_argument("--strict", action="store_true", help="fail if optional workspace/config artifacts are missing")
    rd.add_argument("--json", action="store_true", help="emit JSON output")

    vp = sub.add_parser("validate-portal", help="validate a single-file Google Sites HTML portal and/or firebase.json")
    vp.add_argument("--html", default=None, help="path to HTML portal file (<= 524288 bytes)")
    vp.add_argument("--firebase", default=None, help="path to Firebase Hosting JSON config")
    vp.add_argument("--json", action="store_true", help="emit JSON output")

    sv = sub.add_parser("serve", help="launch the loopback Zoe Workspace Bridge workbench at /workspace")
    sv.add_argument("--host", default="127.0.0.1")
    sv.add_argument("--port", type=int, default=8765)
    sv.add_argument("--zoe-root", default=None, help="Zoe monorepo root")
    sv.add_argument("--state", default=None, help="persistent ELIZA state directory")
    sv.add_argument("--no-open", action="store_true", help="do not auto-open browser")

    return parser


def _cmd_status(args: argparse.Namespace) -> int:
    payload = get_workspace_bridge_status(
        workspace_dir=args.workspace,
        probe_rclone=bool(args.probe_rclone),
    )
    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True))
    else:
        ext_ws = payload["external_workspace"]
        print(
            f"Zoe Workspace Bridge: contract={payload['contract']} | "
            f"mcp_script={payload['monorepo_mcp_script']['available']} | "
            f"ext_workspace={ext_ws['available']} | "
            f"rclone_probed={payload['rclone_probed']} | "
            f"net_calls={payload['network_calls_made']} | "
            f"cost=${float(payload['cloud_cost_usd']):.2f}"
        )
    return 0


def _cmd_readiness(args: argparse.Namespace) -> int:
    payload = run_workspace_readiness(
        workspace_dir=args.workspace,
        strict=bool(args.strict),
    )
    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True))
    else:
        summary = payload["summary"]
        print(
            f"Zoe Workspace Readiness: ok={payload['ok']} | "
            f"pass={summary['pass']}/{summary['total']} | "
            f"optional_missing={summary['missing_optional']} | "
            f"fail={summary['fail']} | "
            f"net_calls={payload['network_calls_made']}"
        )
    return 0 if payload["ok"] else 1


def _cmd_validate_portal(args: argparse.Namespace) -> int:
    allowed_roots: tuple[Path, ...] | None = None
    extra_roots: list[Path] = []
    for candidate in (args.html, args.firebase):
        if candidate:
            p = Path(candidate).expanduser()
            if p.parent.exists():
                extra_roots.append(p.parent.resolve())
    if extra_roots:
        from .workspace_bridge import _default_allowed_roots

        allowed_roots = tuple(dict.fromkeys([*_default_allowed_roots(), *extra_roots]))
    payload = validate_portal_bundle(
        html_path=args.html,
        firebase_json_path=args.firebase,
        allowed_roots=allowed_roots,
    )
    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True))
    else:
        html_ok = payload["html"]["valid"] if payload["html"] else None
        fb_ok = payload["firebase"]["valid"] if payload["firebase"] else None
        print(
            f"Portal Validation: ok={payload['ok']} | html={html_ok} | "
            f"firebase={fb_ok} | has_wet_lab_marker={payload['has_wet_lab_marker']}"
        )
    return 0 if payload["ok"] else 1


def _cmd_serve(args: argparse.Namespace, repo_root: Path) -> int:
    bind_host = _assert_loopback_host(args.host)
    zoe_root = Path(args.zoe_root or os.environ.get("ZOE_ROOT") or repo_root).expanduser().resolve()
    server, _engine, _lock = create_server(
        zoe_root,
        state_dir=args.state,
        host=bind_host,
        port=int(args.port),
    )
    actual_port = server.server_address[1]
    url = f"http://{bind_host}:{actual_port}/workspace"
    print(f"Zoe Workspace Bridge serving at {url} (0 cloud tokens | Ctrl+C to stop)")
    if not args.no_open:
        _maybe_open_browser(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint for `zoe workspace`."""
    repo_root = configure_autonomy()
    parser = build_parser()
    args = parser.parse_args(argv)
    cmd = args.subcommand or "status"
    try:
        if cmd == "status":
            return _cmd_status(args)
        if cmd == "readiness":
            return _cmd_readiness(args)
        if cmd == "validate-portal":
            return _cmd_validate_portal(args)
        if cmd == "serve":
            return _cmd_serve(args, repo_root)
    except (WorkspaceValidationError, ValueError, OSError) as exc:
        print(f"zoe workspace: {exc}", file=sys.stderr)
        return 2
    parser.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
