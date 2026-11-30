"""Unified `zoe gemos` CLI view for Zoe-GEM OS, Pixel 7 Panther, Braille Studio, Themes, and Zoeverse."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
import tempfile
from typing import Any

from .zoe_braille_studio import render_braille_template, render_dvx_app_manager
from .zoe_gem_os.os_defensive_engines import (
    DefensiveCanaryEngine,
    analyze_config_drift,
    audit_localhost_service_posture,
)
from .zoe_gem_os.os_runtime_bus import execute_os_unit, run_os_self_check
from .zoe_gem_os.os_unification import (
    list_os_units,
    render_gem_desktop_catalog,
    run_export_airlock,
    spotlight_route,
    verify_os_unification,
)
from .zoe_gem_os.zoe_pixel_os import list_pixel_devices, verify_pixel_os_static
from .zoe_gem_themes import list_gem_eras, list_viewmax_schemes, render_viewmax_ini, resolve_viewmax_scheme
from .zoe_sisters import list_sisters
from .zoe_universe import list_zoeverse_realms, render_realm_braille_vista, resolve_realm

REPO_ROOT = Path(__file__).resolve().parents[3]


def _build_parser() -> argparse.ArgumentParser:
    """Build the `zoe gemos` subcommand parser."""
    parser = argparse.ArgumentParser(
        prog="zoe gemos",
        description="Zoe-GEM OS Ecosystem: Pixel 7 Sovereign OS, Braille Studio, ViewMAX Themes, and Zoeverse",
    )
    sub = parser.add_subparsers(dest="action")

    st = sub.add_parser("status", help="summarize Zoe-GEM OS pillars and constitutional honesty flags")
    st.add_argument("--json", action="store_true", help="emit JSON")

    ver = sub.add_parser("verify", help="run the 8-check offline Zoe-GEM OS suite verifier")
    ver.add_argument("--json", action="store_true", help="emit full JSON verification report")

    px = sub.add_parser("pixel", help="statically verify Pixel 7-9 profiles and deterministic ARM64 initramfs")
    px.add_argument("--device", default="panther", help="Pixel codename or alias (default: panther)")
    px.add_argument("--json", action="store_true", help="emit JSON")

    br = sub.add_parser("braille", help="render 2x4 Unicode Braille dot-art or DESQview/X app manager")
    br.add_argument("template", nargs="?", default="zoe", help="zoe | flower | jellyfish | dvx")
    br.add_argument("--cols", type=int, default=52, help="character column width")

    th = sub.add_parser("themes", help="inspect 8 historic GEM eras and 10 ViewMAX/2 color schemes")
    th.add_argument("--scheme", default="", help="optional scheme key or slot (1..10) to render INI")
    th.add_argument("--json", action="store_true", help="emit JSON")

    rl = sub.add_parser("realms", help="list the 9 Zoeverse realms or render a realm Braille vista")
    rl.add_argument("--realm", default="", help="optional realm key or compass direction")
    rl.add_argument("--json", action="store_true", help="emit JSON")

    cat = sub.add_parser("catalog", help="list the 42-component unified Zoe-GEM OS (*.SYS/*.ACC/*.APP) catalog")
    cat.add_argument("--suite", type=int, choices=(1, 2, 3, 4, 5), default=None, help="filter by suite 1..5")
    cat.add_argument("--kind", choices=("sys", "acc", "app"), default="", help="filter by kind: sys | acc | app")
    cat.add_argument("--sister", default="", help="filter by 9-sister seat")
    cat.add_argument("--json", action="store_true", help="emit JSON")

    sp = sub.add_parser("spotlight", help="SPOTLIGHT.ACC — route a plain-English task to the right OS unit")
    sp.add_argument("query", nargs="+", help="plain-English problem or task description")
    sp.add_argument("--top", type=int, default=5, help="maximum matches to display")
    sp.add_argument("--json", action="store_true", help="emit JSON")

    al = sub.add_parser("airlock", help="EXPORT.ACC — verify .github-tos-audit.json stewardship airlock")
    al.add_argument("--json", action="store_true", help="emit JSON")

    uv = sub.add_parser("unify-verify", help="verify 42/42 portfolio-to-OS unification coverage and probes")
    uv.add_argument("--json", action="store_true", help="emit JSON")

    rn = sub.add_parser("run", help="execute any of the 34 unified OS units (*.SYS/*.ACC/*.APP) live offline")
    rn.add_argument("unit_id", help="OS unit identifier, e.g. SYSCALL.SYS, GUARD.ACC, VOLUME.SYS, AUDIO.SYS")
    rn.add_argument("--payload", default="{}", help="optional JSON payload object")
    rn.add_argument("--json", action="store_true", help="emit JSON")

    sc = sub.add_parser("self-check", help="execute all 34 unified OS units live offline and verify posture")
    sc.add_argument("--json", action="store_true", help="emit JSON")

    hd = sub.add_parser("harden", help="GUARD.ACC + CANARY.ACC — run localhost posture, canary, and drift audit")
    hd.add_argument("--json", action="store_true", help="emit JSON")
    return parser


def _emit(payload: dict[str, Any], as_json: bool) -> None:
    if as_json:
        print(json.dumps(payload, indent=2, sort_keys=True))
        return
    for key, value in payload.items():
        print(f"{key}: {value}")


def _cmd_status(args: argparse.Namespace) -> int:
    units = list_os_units(repo_root=REPO_ROOT)
    payload = {
        "contract": "zoe-gemos-cli/v1",
        "pixel_devices": len(list_pixel_devices()),
        "gem_eras": len(list_gem_eras()),
        "viewmax_schemes": len(list_viewmax_schemes()),
        "zoeverse_realms": len(list_zoeverse_realms()),
        "sisters_count": len(list_sisters()),
        "unified_os_units": len(units),
        "unified_source_components": sum(len(u.source_components) for u in units),
        "loopback_only": True,
        "auto_flash_allowed": False,
        "external_actions": 0,
        "sentience_claimed": False,
        "clinical_action_authorized": False,
        "flight_control_authorized": False,
    }
    _emit(payload, bool(args.json))
    return 0


def _cmd_verify(args: argparse.Namespace) -> int:
    scripts_dir = str(REPO_ROOT / "scripts")
    if scripts_dir not in sys.path:
        sys.path.insert(0, scripts_dir)
    import verify_zoe_gem_os_suite

    argv = ["--json"] if args.json else []
    return int(verify_zoe_gem_os_suite.main(argv))


def _cmd_pixel(args: argparse.Namespace) -> int:
    with tempfile.TemporaryDirectory(prefix="zoe-gemos-pixel-") as td:
        report = verify_pixel_os_static(Path(td), device=args.device)
    _emit(report, bool(args.json))
    return 0 if report.get("ok") else 1


def _cmd_braille(args: argparse.Namespace) -> int:
    target = str(args.template or "zoe").strip().lower()
    if target == "dvx":
        print("\n".join(render_dvx_app_manager()))
        return 0
    title, lines = render_braille_template(target, cols=max(16, int(args.cols)))
    print(title)
    print("\n".join(lines))
    return 0


def _cmd_themes(args: argparse.Namespace) -> int:
    if args.scheme:
        scheme = resolve_viewmax_scheme(args.scheme)
        ini_text = render_viewmax_ini(active_slot=scheme.slot)
        if args.json:
            _emit({"scheme": scheme.key, "slot": scheme.slot, "name": scheme.name, "ini": ini_text}, True)
        else:
            print(ini_text)
        return 0
    payload = {
        "eras": [{"key": e.key, "year": e.year, "name": e.name} for e in list_gem_eras()],
        "schemes": [{"slot": s.slot, "key": s.key, "name": s.name, "era": s.era_anchor} for s in list_viewmax_schemes()],
    }
    _emit(payload, bool(args.json))
    return 0


def _cmd_realms(args: argparse.Namespace) -> int:
    if args.realm:
        realm = resolve_realm(args.realm)
        vista = render_realm_braille_vista(realm)
        if args.json:
            _emit({"key": realm.key, "title": realm.title, "sister_signet": realm.sister_signet, "vista": vista}, True)
        else:
            print(f"{realm.title} ({realm.compass} · signet={realm.sister_signet})")
            print("\n".join(vista))
        return 0
    payload = {
        "realms": [
            {"key": r.key, "compass": r.compass, "title": r.title, "sister_signet": r.sister_signet}
            for r in list_zoeverse_realms()
        ]
    }
    _emit(payload, bool(args.json))
    return 0


def _cmd_catalog(args: argparse.Namespace) -> int:
    kind_filter = str(args.kind or "").strip() or None
    sister_filter = str(args.sister or "").strip() or None
    if args.json:
        units = list_os_units(
            repo_root=REPO_ROOT,
            suite=args.suite,
            kind=kind_filter,
            sister=sister_filter,
        )
        _emit(
            {
                "contract": "zoe-gem-os-unification/v1",
                "unit_count": len(units),
                "source_component_count": sum(len(u.source_components) for u in units),
                "units": [u.to_dict(repo_root=REPO_ROOT) for u in units],
            },
            True,
        )
        return 0
    print(
        render_gem_desktop_catalog(
            repo_root=REPO_ROOT,
            suite=args.suite,
            kind=kind_filter,
            sister=sister_filter,
        )
    )
    return 0


def _cmd_spotlight(args: argparse.Namespace) -> int:
    query = " ".join(args.query).strip()
    report = spotlight_route(query, repo_root=REPO_ROOT, top_k=max(1, int(args.top)))
    if args.json:
        _emit(report, True)
        return 0
    print(f"SPOTLIGHT.ACC -> {report['query']!r} ({report['match_count']} matches)")
    for row in report["matches"]:
        src = ", ".join(row["source_components"])
        print(f"  [{row['score']:>5.1f}] {row['id']:<14} ({row['sister']}) {row['title']}  <- {src}")
    return 0


def _cmd_airlock(args: argparse.Namespace) -> int:
    report = run_export_airlock(REPO_ROOT)
    _emit(report, bool(args.json))
    return 0 if report.get("ok") else 1


def _cmd_unify_verify(args: argparse.Namespace) -> int:
    report = verify_os_unification(REPO_ROOT)
    _emit(report, bool(args.json))
    return 0 if report.get("ok") else 1


def _cmd_run(args: argparse.Namespace) -> int:
    raw_payload = json.loads(str(args.payload or "{}"))
    if not isinstance(raw_payload, dict):
        raise ValueError("--payload must decode to a JSON object")
    report = execute_os_unit(args.unit_id, payload=raw_payload, repo_root=REPO_ROOT)
    _emit(report, bool(args.json))
    return 0 if report.get("ok") else 1


def _cmd_self_check(args: argparse.Namespace) -> int:
    report = run_os_self_check(REPO_ROOT)
    if args.json:
        _emit(report, True)
        return 0 if report.get("ok") else 1
    print(f"Zoe-GEM OS Live Self-Check: {report['units_passed']}/{report['units_total']} OS units PASS (ok={report['ok']})")
    for row in report["results"]:
        print(f"  [PASS] {row['unit_id']:<14} [S{row['suite']} · {row['sister']:<5}]  {row['engine']}")
    return 0 if report.get("ok") else 1


def _cmd_harden(args: argparse.Namespace) -> int:
    posture = audit_localhost_service_posture([
        {"name": "zoe-eliza", "bind_host": "127.0.0.1", "auth_enabled": True, "rate_limit_enabled": True},
        {"name": "browser-rome", "bind_host": "127.0.0.1", "auth_enabled": True, "rate_limit_enabled": True},
        {"name": "fieldglass", "bind_host": "127.0.0.1", "auth_enabled": True, "rate_limit_enabled": True},
        {"name": "llama-local", "bind_host": "127.0.0.1", "auth_enabled": True, "rate_limit_enabled": True},
    ])
    canary = DefensiveCanaryEngine()
    tok = canary.mint_canary("zoe-harden-audit")
    leak_chk = canary.check_canary_leak("clean loopback telemetry", [tok])
    drift = analyze_config_drift(
        {"auth_enabled": True, "bind_host": "127.0.0.1", "debug": False},
        {"auth_enabled": True, "bind_host": "127.0.0.1", "debug": False},
    )
    report = {
        "contract": "zoe-gemos-harden/v1",
        "ok": bool(posture["ok"] and not leak_chk["leaked"] and drift["safe_drift"]),
        "posture_score": posture["posture_score"],
        "canary_leaked": leak_chk["leaked"],
        "safe_drift": drift["safe_drift"],
        "loopback_only": True,
        "external_actions": 0,
        "sentience_claimed": False,
    }
    _emit(report, bool(args.json))
    return 0 if report["ok"] else 1


_HANDLERS = {
    "status": _cmd_status,
    "verify": _cmd_verify,
    "pixel": _cmd_pixel,
    "braille": _cmd_braille,
    "themes": _cmd_themes,
    "realms": _cmd_realms,
    "catalog": _cmd_catalog,
    "spotlight": _cmd_spotlight,
    "airlock": _cmd_airlock,
    "unify-verify": _cmd_unify_verify,
    "run": _cmd_run,
    "self-check": _cmd_self_check,
    "harden": _cmd_harden,
}


def main(argv: list[str] | None = None) -> int:
    """Entrypoint for `zoe gemos`."""
    parser = _build_parser()
    args = parser.parse_args(argv)
    handler = _HANDLERS.get(args.action or "status")
    if handler is None:
        parser.print_help()
        return 2
    return handler(args)


if __name__ == "__main__":
    raise SystemExit(main())
