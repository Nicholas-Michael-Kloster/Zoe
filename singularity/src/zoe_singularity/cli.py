"""Unified command-line hub for Zoe Singularity.

Provides all 11 canonical subcommands (``status``, ``map``, ``rooms``,
``workstreams``, ``pages``, ``decks``, ``units``, ``launch``, ``serve``,
``doctor``, ``verify``) with clean human-readable output and pure UTF-8
ANSI-free ``--json`` output.
"""

from __future__ import annotations

import argparse
import json
import sys
from typing import Any

from . import __version__
from .audit import run_doctor, run_verify
from .constitution import get_constitutional_metadata
from .discovery import (
    build_map_payload,
    build_snapshot,
    discover_decks,
    discover_os_units,
    discover_pages,
    discover_rooms,
    discover_workstreams,
    normalize_pages_for_wire,
    normalize_snapshot_for_wire,
)
from .launcher import (
    LaunchValidationError,
    UnknownLaunchTargetError,
    execute_launch,
    list_launch_targets,
)
from .server import run_server

sys.dont_write_bytecode = True


def _emit_json(payload: Any) -> None:
    """Write strictly ANSI-free UTF-8 JSON to stdout."""
    sys.stdout.write(json.dumps(payload, indent=2, ensure_ascii=False))
    sys.stdout.write("\n")
    sys.stdout.flush()


def _format_footer(meta: dict[str, Any]) -> str:
    return (
        f"\nConstitutional Grounding: {meta['attribution']} | "
        f"lane={meta['epistemic_lane']} | cost=$0.00 | tokens={meta['tokens_used']} | "
        f"external_actions={meta['external_actions']} | sentience_claimed={meta['sentience_claimed']} | "
        f"l5_agi_qualified={meta['l5_agi_qualified']} | clinical_action_authorized={meta['clinical_action_authorized']}"
    )


def _cmd_status(args: argparse.Namespace) -> int:
    probe_live = not bool(args.no_probe)
    raw = build_snapshot(probe_live=probe_live, timeout=float(args.timeout))
    wire = normalize_snapshot_for_wire(raw)
    if not probe_live:
        wire["ports"] = raw["ports"]
    if args.json:
        _emit_json(wire)
        return 0

    lines: list[str] = [
        f"=== Zoe Singularity Unified Observatory (v{__version__}) ===",
        f"Rooms: {len(wire['rooms'])} canonical | Workstreams: {len(wire['workstreams'])} | "
        f"GitHub Pages: {len(wire['pages'])} | Artline Studios: {len(wire['artline'])}",
        f"OS Units: {wire['os_units'].get('unit_count', 0)} ({wire['os_units'].get('expected_component_count', 0)} components) | "
        f"Decks: {wire['decks'].get('deck_count', 0)} ({wire['decks'].get('total_slides', 0)} slides)",
        "",
        "[6 Honeycomb Rooms]",
    ]
    for rkey, room in wire["rooms"].items():
        lines.append(
            f"  {room.get('emoji', '*')} {rkey:<13} {room.get('title', ''):<30} "
            f"sister={room.get('sister')} [{room.get('q')},{room.get('r')}] pty={room.get('pty_state')}"
        )
    lines.append("\n[Loopback Service Probes]")
    for p in wire["ports"]:
        lines.append(
            f"  127.0.0.1:{p['port']:<5} {p.get('name', ''):<32} status={p.get('status')}"
        )
    lines.append("\n[24/7 Systemd User Units]")
    for u in wire["systemd"]:
        lines.append(f"  {u['unit']:<28} status={u.get('status')}")
    lines.append(_format_footer(wire["constitutional_metadata"]))
    sys.stdout.write("\n".join(lines) + "\n")
    return 0


def _cmd_map(args: argparse.Namespace) -> int:
    payload = build_map_payload()
    if args.json:
        _emit_json(payload)
        return 0

    rt = payload["roundtable"]
    qv = rt.get("quorum_verdict") or {}
    lines: list[str] = [
        "=== 9-Sister Flat-Topped Hexagonal Honeycomb Constellation ===",
    ]
    for s in payload["sisters"]:
        seat = f"room={s['room']}" if s["occupied"] else "OPEN SEAT"
        lines.append(
            f"  [{s['slot']}] {s['name']:<7} ({s['signet']:<6}) coords={s['coords']} "
            f"{s['face']} hex={s['accent_hex']} -> {seat}"
        )
    lines.append(
        f"\nRoundtable: {rt.get('slug', 'unified-one-hq')} | status={rt.get('status')} | "
        f"verdict={qv.get('verdict', 'N/A')} | conflicts={rt.get('conflict_count', 0)}"
    )
    lines.append(_format_footer(payload["constitutional_metadata"]))
    sys.stdout.write("\n".join(lines) + "\n")
    return 0


def _cmd_rooms(args: argparse.Namespace) -> int:
    rooms_data = discover_rooms(scan_proc=True)
    meta = get_constitutional_metadata(read_only=True, external_actions=0)
    payload = {
        "rooms": rooms_data["by_key"],
        "count": rooms_data["count"],
        "live_count": rooms_data["live_count"],
        "source": rooms_data["source"],
        "degraded": rooms_data["degraded"],
        "constitutional_metadata": meta,
    }
    if args.json:
        _emit_json(payload)
        return 0

    lines = ["=== 6 Canonical Honeycomb Rooms ==="]
    for key, r in rooms_data["by_key"].items():
        lines.append(
            f"  {r['emoji']} {key:<13} | {r['title']:<30} | sister={r['sister']:<6} | "
            f"color={r['color']:<7} | mood={r['mood']:<12} | pty={r['pty_state']}"
        )
    lines.append(_format_footer(meta))
    sys.stdout.write("\n".join(lines) + "\n")
    return 0


def _cmd_workstreams(args: argparse.Namespace) -> int:
    ws = discover_workstreams()
    meta = get_constitutional_metadata(read_only=True, external_actions=0)
    payload = {
        "count": len(ws),
        "workstreams": ws,
        "constitutional_metadata": meta,
    }
    if args.json:
        _emit_json(payload)
        return 0

    lines = ["=== 6 Zoe Ecosystem Workstreams ==="]
    for item in ws:
        lines.append(
            f"  {item['id']:<24} [{item['status']:<7}] sister={item['sister']:<6} {item['title']}"
        )
        lines.append(f"    {item['description']}")
    lines.append(_format_footer(meta))
    sys.stdout.write("\n".join(lines) + "\n")
    return 0


def _cmd_pages(args: argparse.Namespace) -> int:
    pages = normalize_pages_for_wire(discover_pages())
    meta = get_constitutional_metadata(read_only=True, external_actions=0)
    payload = {
        "count": len(pages),
        "pages": pages,
        "constitutional_metadata": meta,
    }
    if args.json:
        _emit_json(payload)
        return 0

    lines = ["=== 10 Local GitHub Pages Repositories ==="]
    for p in pages:
        ready = "READY" if p.get("entry_exists") else "MISSING"
        lines.append(f"  {p['slug']:<22} [{ready}] {p['entry_html']}")
    lines.append(_format_footer(meta))
    sys.stdout.write("\n".join(lines) + "\n")
    return 0


def _cmd_decks(args: argparse.Namespace) -> int:
    decks = discover_decks()
    meta = get_constitutional_metadata(read_only=True, external_actions=0)
    payload = {
        **decks,
        "constitutional_metadata": meta,
    }
    if args.json:
        _emit_json(payload)
        return 0

    lines = [
        f"=== Presentation Catalog ({decks['deck_count']} Decks / {decks['total_slides']} Total Slides) ==="
    ]
    for d in decks["decks"]:
        lines.append(f"  {d.get('slug', ''):<40} slides={d.get('slides', 0)}")
    lines.append(_format_footer(meta))
    sys.stdout.write("\n".join(lines) + "\n")
    return 0


def _cmd_units(args: argparse.Namespace) -> int:
    units = discover_os_units()
    meta = get_constitutional_metadata(read_only=True, external_actions=0)
    payload = {
        **units,
        "constitutional_metadata": meta,
    }
    if args.json:
        _emit_json(payload)
        return 0

    lines = [
        f"=== Zoe-GEM OS Unification ({units['unit_count']} Units / {units['expected_component_count']} Components) ==="
    ]
    for u in units["units"]:
        lines.append(f"  {u.get('id', ''):<18} suite={u.get('suite', ''):<16} {u.get('title', u.get('name', ''))}")
    lines.append(_format_footer(meta))
    sys.stdout.write("\n".join(lines) + "\n")
    return 0


def _cmd_launch(args: argparse.Namespace) -> int:
    if args.list_targets:
        payload = list_launch_targets()
        if args.json:
            _emit_json(payload)
            return 0
        lines = [f"=== {payload['count']} Registered Launch Targets ==="]
        for t in payload["targets"]:
            lines.append(f"  {t['target_id']:<30} [{t['category']:<14}] {t['title']}")
        sys.stdout.write("\n".join(lines) + "\n")
        return 0

    if not args.target_id:
        err_meta = get_constitutional_metadata(read_only=True, external_actions=0)
        if args.json:
            _emit_json({"ok": False, "error": "Missing target_id (or pass --list)", "constitutional_metadata": err_meta})
        else:
            sys.stderr.write("zoe-singularity launch: error: provide a target_id or --list\n")
        return 2

    try:
        res = execute_launch(args.target_id, dry_run=bool(args.dry_run), workdir=args.workdir)
    except (LaunchValidationError, UnknownLaunchTargetError) as exc:
        err_meta = get_constitutional_metadata(read_only=True, external_actions=0)
        if args.json:
            _emit_json({"ok": False, "error": str(exc), "constitutional_metadata": err_meta})
        else:
            sys.stderr.write(f"zoe-singularity launch: error: {exc}\n")
        return 2

    if args.json:
        _emit_json(res)
    else:
        mode = "DRY-RUN" if res.get("dry_run") else ("LAUNCHED" if res.get("ok") else "FAILED")
        if res.get("ok"):
            sys.stdout.write(f"[{mode}] {res['target_id']}: {' '.join(res['command'])}\n")
        else:
            sys.stderr.write(f"[{mode}] {res['target_id']}: {res.get('error')}\n")
    return 0 if res.get("ok") else 1


def _cmd_serve(args: argparse.Namespace) -> int:
    try:
        return run_server(host=args.host, port=args.port)
    except (ValueError, OSError) as exc:
        sys.stderr.write(f"zoe-singularity serve: error: {exc}\n")
        return 1


def _cmd_doctor(args: argparse.Namespace) -> int:
    report = run_doctor()
    if args.json:
        _emit_json(report)
        return 0 if report["passed"] else 1

    lines = ["=== Zoe Singularity Doctor Diagnostics ==="]
    for chk in report["checks"]:
        lines.append(f"  [{chk['status'].upper():<20}] {chk['name']}: {chk['detail']}")
    lines.append(_format_footer(report["constitutional_metadata"]))
    sys.stdout.write("\n".join(lines) + "\n")
    return 0 if report["passed"] else 1


def _cmd_verify(args: argparse.Namespace) -> int:
    report = run_verify()
    if args.json:
        _emit_json(report)
        return 0 if report["passed"] else 1

    status_word = "PASSED" if report["passed"] else "FAILED"
    lines = [
        f"=== Zoe Singularity Constitutional Self-Audit: {status_word} ===",
        f"Scanned files: {report['scanned_files']} | Violations: {len(report['violations'])}",
    ]
    for v in report["violations"]:
        lines.append(f"  VIOLATION: {v}")
    lines.append(_format_footer(report["constitutional_metadata"]))
    sys.stdout.write("\n".join(lines) + "\n")
    return 0 if report["passed"] else 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="zoe-singularity",
        description=(
            "Zoe Singularity — Non-invasive unified local observatory & entry-point "
            "(loopback-only, $0.00 offline, R2/R3 constitutional)."
        ),
    )
    parser.add_argument("--version", action="version", version=f"zoe-singularity {__version__}")

    sub = parser.add_subparsers(dest="subcommand", metavar="<subcommand>")

    p_status = sub.add_parser("status", help="Unified snapshot of rooms, workstreams, ports, systemd, and pages")
    p_status.add_argument("--json", action="store_true", help="Output clean UTF-8 JSON")
    p_status.add_argument("--no-probe", action="store_true", help="Skip live loopback/systemd/ADB probes")
    p_status.add_argument("--timeout", type=float, default=0.75, help="Per-probe timeout in seconds")
    p_status.set_defaults(handler=_cmd_status)

    p_map = sub.add_parser("map", help="9-Sister flat-topped hexagonal Honeycomb map & Roundtable status")
    p_map.add_argument("--json", action="store_true", help="Output clean UTF-8 JSON")
    p_map.set_defaults(handler=_cmd_map)

    p_rooms = sub.add_parser("rooms", help="Inspect all 6 canonical Honeycomb rooms and Petal Capsules")
    p_rooms.add_argument("--json", action="store_true", help="Output clean UTF-8 JSON")
    p_rooms.set_defaults(handler=_cmd_rooms)

    p_ws = sub.add_parser("workstreams", help="Inspect all 6 ecosystem workstreams")
    p_ws.add_argument("--json", action="store_true", help="Output clean UTF-8 JSON")
    p_ws.set_defaults(handler=_cmd_workstreams)

    p_pages = sub.add_parser("pages", help="List all 10 local GitHub Pages repositories")
    p_pages.add_argument("--json", action="store_true", help="Output clean UTF-8 JSON")
    p_pages.set_defaults(handler=_cmd_pages)

    p_decks = sub.add_parser("decks", help="List all 19 presentation decks (178 slides)")
    p_decks.add_argument("--json", action="store_true", help="Output clean UTF-8 JSON")
    p_decks.set_defaults(handler=_cmd_decks)

    p_units = sub.add_parser("units", help="List all 34 Zoe-GEM OS units (42 components)")
    p_units.add_argument("--json", action="store_true", help="Output clean UTF-8 JSON")
    p_units.set_defaults(handler=_cmd_units)

    p_launch = sub.add_parser("launch", help="List or launch rooms, workstream apps, GH Pages, and Artline studios")
    p_launch.add_argument("target_id", nargs="?", default=None, help="Target ID to launch")
    p_launch.add_argument("--list", dest="list_targets", action="store_true", help="List all registered launch targets")
    p_launch.add_argument("--dry-run", action="store_true", help="Plan launch command without spawning processes")
    p_launch.add_argument("--workdir", default=None, help="Override working directory for target")
    p_launch.add_argument("--json", action="store_true", help="Output clean UTF-8 JSON")
    p_launch.set_defaults(handler=_cmd_launch)

    p_serve = sub.add_parser("serve", help="Run loopback-only HTTP cockpit server (default 127.0.0.1:8790)")
    p_serve.add_argument("--host", default="127.0.0.1", help="Loopback host (127.0.0.1, localhost, ::1)")
    p_serve.add_argument("--port", type=int, default=8790, help="Loopback TCP port (1..65535)")
    p_serve.set_defaults(handler=_cmd_serve)

    p_doc = sub.add_parser("doctor", help="Run non-invasive readiness and protected-path diagnostics")
    p_doc.add_argument("--json", action="store_true", help="Output clean UTF-8 JSON")
    p_doc.set_defaults(handler=_cmd_doctor)

    p_ver = sub.add_parser("verify", help="Run constitutional invariants and prohibited-claim self-audit")
    p_ver.add_argument("--json", action="store_true", help="Output clean UTF-8 JSON")
    p_ver.set_defaults(handler=_cmd_verify)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        code = exc.code if isinstance(exc.code, int) else 2
        return code

    if not getattr(args, "subcommand", None):
        args = parser.parse_args(["status"])

    handler = getattr(args, "handler", None)
    if handler is None:
        parser.print_help(sys.stderr)
        return 2

    try:
        return int(handler(args))
    except KeyboardInterrupt:
        return 0
    except Exception as exc:  # noqa: BLE001
        sys.stderr.write(f"zoe-singularity: error: {exc}\n")
        return 1


__all__ = ["build_parser", "main"]
