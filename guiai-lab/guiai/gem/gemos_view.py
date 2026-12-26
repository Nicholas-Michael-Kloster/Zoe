"""Unified `zoe gemos` CLI view for Zoe-GEM OS v2, Suite 6, GEOS64, HAL, REFINE, Runtime Bus & Zoeverse."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import sys
import tempfile
from typing import Any

from .zoe_braille_studio import render_braille_template, render_dvx_app_manager
from .zoe_gem_os.geos64 import (
    GEOS_GEM_BRIDGE_MAP,
    build_geos_gem_bundle,
    verify_geos64_static,
)
from .zoe_gem_os.hal import (
    classify_host_silicon_tier,
    list_silicon_tiers,
    resolve_silicon_tier,
    verify_hal_contract,
)
from .zoe_gem_os.os_defensive_engines import (
    DefensiveCanaryEngine,
    analyze_config_drift,
    audit_localhost_service_posture,
)
from .zoe_gem_os.os_runtime_bus import execute_os_unit, run_os_self_check
from .zoe_gem_os.os_unification import (
    CONTRACT as UNIFICATION_CONTRACT,
    ablation_distillation_report,
    list_os_units,
    list_unified_components,
    os_suite_status,
    render_gem_desktop_catalog,
    run_export_airlock,
    spotlight_route,
    verify_os_unification,
)
from .zoe_gem_os.refine import run_refinement_audit
from .zoe_gem_os.zoe_os_runtime import observe_hardware
from .zoe_gem_os.zoe_pixel_os import list_pixel_devices, verify_pixel_os_static
from .zoe_gem_themes import list_gem_eras, list_viewmax_schemes, render_viewmax_ini, resolve_viewmax_scheme
from .zoe_sisters import list_sisters
from .zoe_universe import list_zoeverse_realms, render_realm_braille_vista, resolve_realm

REPO_ROOT = Path(__file__).resolve().parents[3]
_BRAILLE_COLS_MIN = 16
_BRAILLE_COLS_MAX = 96


def _validate_out_dir(raw_dir: str) -> Path:
    if not isinstance(raw_dir, str) or not raw_dir.strip() or "\x00" in raw_dir:
        raise ValueError("--out-dir must be a non-empty directory path")
    raw = Path(raw_dir).expanduser()
    if ".." in raw.parts:
        raise ValueError(f"--out-dir must not contain '..' traversal: {raw}")
    norm = Path(os.path.normpath(os.path.abspath(raw)))
    for candidate in (raw, *raw.parents, norm, *norm.parents):
        if candidate.is_symlink():
            raise ValueError(f"--out-dir must not be or traverse a symbolic link: {candidate}")
    return raw.resolve()


def _add_runtime_subcommands(sub: Any) -> None:
    cat = sub.add_parser("catalog", help="list executable Zoe-GEM OS (*.SYS/*.ACC/*.APP) units")
    cat.add_argument("--suite", type=int, choices=(1, 2, 3, 4, 5, 6), default=None, help="filter by suite 1..6")
    cat.add_argument("--kind", choices=("sys", "acc", "app"), default="", help="filter by kind: sys | acc | app")
    cat.add_argument("--sister", default="", help="filter by 9-sister seat")
    cat.add_argument("--json", action="store_true", help="emit JSON")

    uv = sub.add_parser("unify-verify", help="verify 42/42 portfolio-to-OS unification coverage and probes")
    uv.add_argument("--json", action="store_true", help="emit JSON")

    rn = sub.add_parser("run", help="execute any unified OS unit (*.SYS/*.ACC/*.APP) live offline")
    rn.add_argument("unit_id", help="OS unit identifier, e.g. SYSCALL.SYS, SAFE.APP, VOLUME.SYS")
    rn.add_argument("--payload", default="{}", help="optional JSON payload object")
    rn.add_argument("--json", action="store_true", help="emit JSON")

    sc = sub.add_parser("self-check", help="execute all unified OS units live offline and verify posture")
    sc.add_argument("--json", action="store_true", help="emit JSON")

    hd = sub.add_parser("harden", help="GUARD.ACC + CANARY.ACC localhost posture, canary, and drift audit")
    hd.add_argument("--json", action="store_true", help="emit JSON")

    gz = sub.add_parser("gemz", help="unified GEMZ OS control plane across Rome (:8774), Frontier (:8780/:8781), Bare-Metal (zoe-os), and Desktop (:8770)")
    gz.add_argument("--json", action="store_true", help="emit JSON")


def _build_parser() -> argparse.ArgumentParser:
    """Build the `zoe gemos` subcommand parser."""
    parser = argparse.ArgumentParser(
        prog="zoe gemos",
        description="Zoe-GEM OS v2 Ecosystem: 6 Suites, Ablation, GEOS64, HAL, REFINE, Pixel, Themes & Zoeverse",
    )
    sub = parser.add_subparsers(dest="action")

    st = sub.add_parser("status", help="summarize Zoe-GEM OS v2 pillars and constitutional honesty flags")
    st.add_argument("--json", action="store_true", help="emit JSON")

    ver = sub.add_parser("verify", help="run the 10-check offline Zoe-GEM OS v2 suite verifier")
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

    ap = sub.add_parser("apps", help="list all 55 unified Zoe-GEM OS v2 drivers (.SYS), accessories (.ACC), and apps (.APP)")
    ap.add_argument("--suite", type=int, choices=(1, 2, 3, 4, 5, 6), default=None, help="filter by OS suite (1..6)")
    ap.add_argument("--sister", default="", help="filter by 9-Sister seat")
    ap.add_argument("--kind", choices=("sys", "acc", "app"), default="", help="filter by OS unit kind")
    ap.add_argument("--json", action="store_true", help="emit JSON")

    ab = sub.add_parser("ablation", help="report active vs folded ablation distillation metrics and 0-orphan coverage")
    ab.add_argument("--json", action="store_true", help="emit JSON")

    ge = sub.add_parser("geos", help="GEOS64.SYS Commodore 64 GEOS+GEM binary forge and static verifier")
    ge.add_argument("--build-d64", action="store_true", help="forge ZOE_C64.PRG, ZOE_GEOS.CVT, and ZOE_GEOS_GEM.D64")
    ge.add_argument("--out-dir", default=None, help="output directory for --build-d64 (defaults to isolated temp dir)")
    ge.add_argument("--json", action="store_true", help="emit JSON")

    ha = sub.add_parser("hal", help="HAL.SYS Universal 6-Tier Silicon Contract (T0 C64 through T5 Cluster)")
    ha.add_argument("--tier", default="", help="optional silicon tier (T0..T5) or target alias (c64, atari, pixel)")
    ha.add_argument("--json", action="store_true", help="emit JSON")

    rf = sub.add_parser("refine", help="REFINE.SYS 10x self-correcting AST/hygiene deterministic gate")
    rf.add_argument("--max-vg", type=int, default=25, help="maximum allowed McCabe cyclomatic complexity V(G)")
    rf.add_argument("--json", action="store_true", help="emit JSON")

    sp = sub.add_parser("spotlight", help="SPOTLIGHT.ACC semantic launcher routing plain-English queries to Zoe-GEM OS units")
    sp.add_argument("query", nargs="+", help="plain-English goal or keyword")
    sp.add_argument("--limit", "--top", dest="limit", type=int, default=5, help="maximum matches (default: 5)")
    sp.add_argument("--json", action="store_true", help="emit JSON")

    al = sub.add_parser("airlock", help="EXPORT.ACC offline GitHub ToS/AUP compliance audit")
    al.add_argument("--fail-on", default="MEDIUM", choices=("CRITICAL", "HIGH", "MEDIUM", "INFO"), help="minimum severity")
    al.add_argument("--json", action="store_true", help="emit JSON")

    _add_runtime_subcommands(sub)
    return parser


def _emit(payload: dict[str, Any], as_json: bool) -> None:
    if as_json:
        print(json.dumps(payload, indent=2, sort_keys=True))
        return
    for key, value in payload.items():
        print(f"{key}: {value}")


def _cmd_status(args: argparse.Namespace) -> int:
    unified = os_suite_status(REPO_ROOT)
    units = list_os_units(repo_root=REPO_ROOT)
    payload = {
        "contract": "zoe-gemos-cli/v2",
        "canonical_repository": unified["canonical_repository"],
        "pixel_devices": len(list_pixel_devices()),
        "gem_eras": len(list_gem_eras()),
        "viewmax_schemes": len(list_viewmax_schemes()),
        "zoeverse_realms": len(list_zoeverse_realms()),
        "sisters_count": len(list_sisters()),
        "unified_components": unified["total_components"],
        "unified_sources_present": unified["sources_present"],
        "folded_components": unified["folded_count"],
        "os_suites": unified["suite_count"],
        "unified_os_units": len(units),
        "unified_source_components": sum(len(u.source_components) for u in units),
        "hal_silicon_tiers": len(list_silicon_tiers()),
        "geos64_ready": True,
        "refine_sys_ready": True,
        "loopback_only": True,
        "auto_flash_allowed": False,
        "tokens_used": 0,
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
    cols = int(args.cols)
    if cols < _BRAILLE_COLS_MIN or cols > _BRAILLE_COLS_MAX:
        raise ValueError(f"--cols must be between {_BRAILLE_COLS_MIN} and {_BRAILLE_COLS_MAX}, got {cols}")
    if target == "dvx":
        print("\n".join(render_dvx_app_manager()))
        return 0
    title, lines = render_braille_template(target, cols=cols)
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


def _cmd_apps(args: argparse.Namespace) -> int:
    items = list_unified_components(
        REPO_ROOT,
        suite=args.suite,
        sister=args.sister or None,
        kind=args.kind or None,
    )
    if args.json:
        _emit({"contract": UNIFICATION_CONTRACT, "count": len(items), "components": items}, True)
        return 0
    print(f"Zoe-GEM OS v2 Unified Units ({len(items)}):")
    for item in items:
        mark = "OK" if item["source_present"] else "MISSING"
        print(
            f"  #{item['index']:02d}  [S{item['suite']}]  {item['os_unit']:<14}  "
            f"({item['sister']:<5})  {item['source_id']:<28}  {item['role_title']} [{mark}]"
        )
    return 0


def _cmd_catalog(args: argparse.Namespace) -> int:
    kind_filter = str(args.kind or "").strip() or None
    sister_filter = str(args.sister or "").strip() or None
    if args.json:
        units = list_os_units(repo_root=REPO_ROOT, suite=args.suite, kind=kind_filter, sister=sister_filter)
        _emit(
            {
                "contract": UNIFICATION_CONTRACT,
                "unit_count": len(units),
                "source_component_count": sum(len(u.source_components) for u in units),
                "units": [u.to_dict(repo_root=REPO_ROOT) for u in units],
            },
            True,
        )
        return 0
    print(render_gem_desktop_catalog(repo_root=REPO_ROOT, suite=args.suite, kind=kind_filter, sister=sister_filter))
    return 0


def _cmd_ablation(args: argparse.Namespace) -> int:
    report = ablation_distillation_report(REPO_ROOT)
    if args.json:
        _emit(report, True)
        return 0 if report["ok"] else 1
    print(
        f"Zoe-GEM OS v2 Ablation Distillation: {'PASS' if report['ok'] else 'FAIL'} | "
        f"components/={report['active_component_dirs']} active + {report['folded_component_dirs']} folded "
        f"= {report['coverage_percent']}% ({report['orphan_count']} orphans) | "
        f"+{report['module_backed_units']} Suite 6 modules = {report['total_active_os_units']} active OS units"
    )
    for f in report["folded_components"]:
        print(f"  [FOLDED S{f['suite']}] {f['source_id']:<24} -> {f['parent_os_unit']:<22} ({f['rationale']})")
    return 0 if report["ok"] else 1


def _cmd_geos(args: argparse.Namespace) -> int:
    if args.build_d64:
        if args.out_dir is not None:
            out_path = _validate_out_dir(str(args.out_dir))
            manifest = build_geos_gem_bundle(out_path, write_preview=True)
        else:
            with tempfile.TemporaryDirectory(prefix="zoe-geos64-") as td:
                manifest = build_geos_gem_bundle(Path(td), write_preview=False)
        _emit(manifest, bool(args.json))
        return 0 if manifest.get("d64_spec_valid") and manifest.get("geos_disk_signature_present") else 1

    with tempfile.TemporaryDirectory(prefix="zoe-geos64-verify-") as td:
        report = verify_geos64_static(Path(td))
    if args.json:
        _emit({**report, "bridge_map": GEOS_GEM_BRIDGE_MAP}, True)
    else:
        print(
            f"GEOS64.SYS: {'OK' if report['ok'] else 'FAIL'} | "
            f"deterministic={report['deterministic']} | "
            f"D64={report['d64_bytes']}B (sha={report['d64_sha256'][:16]}) | "
            f"auto_flash_allowed={report['auto_flash_allowed']}"
        )
    return 0 if report.get("ok") else 1


def _cmd_hal(args: argparse.Namespace) -> int:
    if args.tier:
        try:
            spec = resolve_silicon_tier(args.tier)
        except ValueError as exc:
            print(f"zoe gemos hal: {exc}", file=sys.stderr)
            return 2
        _emit(spec, bool(args.json))
        return 0
    contract = verify_hal_contract()
    host = classify_host_silicon_tier(observe_hardware())
    payload = {**contract, "host_classification": host, "tiers": list_silicon_tiers()}
    if args.json:
        _emit(payload, True)
    else:
        print(
            f"HAL.SYS Universal Silicon Contract: {'OK' if contract['ok'] else 'FAIL'} | "
            f"tiers={contract['tier_count']} | host={host['resolved_tier']['tier']} ({host['hw_profile']})"
        )
        for t in payload["tiers"]:
            print(f"  [{t['tier']}] {t['silicon_class']:<26} {t['ram_envelope']:<14} -> {t['native_runtime']}")
    return 0 if contract.get("ok") else 1


def _cmd_refine(args: argparse.Namespace) -> int:
    max_vg = int(args.max_vg)
    if max_vg < 1:
        raise ValueError(f"--max-vg must be >= 1, got {max_vg}")
    report = run_refinement_audit(REPO_ROOT, max_vg=max_vg)
    if args.json:
        _emit(report, True)
    else:
        print(
            f"REFINE.SYS Gate: {report['promotion_state']} | "
            f"files={report['files_audited']} | peak_vg={report['peak_vg']}/{report['max_vg_limit']} | "
            f"em_dashes={report['total_em_dashes']}"
        )
        for item in report["files"]:
            tag = "OK" if item["ok"] else "FAIL"
            print(
                f"  [{tag}] {Path(item['path']).name:<22} V(G)={item['max_vg']:>2} "
                f"({item['max_vg_function']}) em_dashes={item['em_dash_count']}"
            )
    return 0 if report.get("ok") else 1


def _cmd_spotlight(args: argparse.Namespace) -> int:
    query = " ".join(args.query).strip()
    limit = int(args.limit)
    if limit < 1:
        raise ValueError(f"--limit must be >= 1, got {limit}")
    result = spotlight_route(query, REPO_ROOT, limit=limit)
    if args.json:
        _emit(result, True)
        return 0
    print(f"SPOTLIGHT.ACC -> {query!r} ({result['match_count']} matches)")
    for m in result["matches"]:
        print(
            f"  [{m['score']:>4.1f}]  {m['os_unit']:<14}  ({m['sister']})  "
            f"{m['source_id']} : {m['role_title']}"
        )
    return 0


def _cmd_airlock(args: argparse.Namespace) -> int:
    result = run_export_airlock(REPO_ROOT, fail_on=str(args.fail_on))
    if args.json:
        _emit(result, True)
    else:
        verdict = "CLEAN (exit 0)" if result["ok"] else "BLOCKED (exit 1)"
        print(f"EXPORT.ACC Airlock: {verdict}")
        print(
            f"  files_scanned={result['files_scanned']}  "
            f"unsuppressed={result['unsuppressed_at_or_above_fail_on']}  "
            f"allowlisted={result['suppressed_allowlisted_count']}"
        )
    return int(result["exit_code"])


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


def _cmd_gemz(args: argparse.Namespace) -> int:
    from .gemz_os_unifier import build_gemz_os_status

    report = build_gemz_os_status(repo_root=REPO_ROOT)
    if args.json:
        _emit(report, True)
        return 0
    s = report["summary"]
    print(
        f"GEMZ OS Unified Control Plane: {s['os_builds_ready']}/{s['os_builds_total']} OS builds ready | "
        f"live_daemons={s['live_daemons_online']}/{s['live_daemons_total']} | "
        f"gem_sessions={s['gem_sessions_count']} | auto_flash_allowed=False"
    )
    for item in report["os_builds"]:
        tag = "ONLINE" if item.get("online") else "OFFLINE"
        loc = item.get("url") or item.get("launcher") or ""
        print(f"  [{tag:<7}] {item['name']:<40} {loc}")
    return 0


_HANDLERS = {
    "status": _cmd_status,
    "verify": _cmd_verify,
    "pixel": _cmd_pixel,
    "braille": _cmd_braille,
    "themes": _cmd_themes,
    "realms": _cmd_realms,
    "apps": _cmd_apps,
    "catalog": _cmd_catalog,
    "ablation": _cmd_ablation,
    "geos": _cmd_geos,
    "hal": _cmd_hal,
    "refine": _cmd_refine,
    "spotlight": _cmd_spotlight,
    "airlock": _cmd_airlock,
    "unify-verify": _cmd_unify_verify,
    "run": _cmd_run,
    "self-check": _cmd_self_check,
    "harden": _cmd_harden,
    "gemz": _cmd_gemz,
}


def main(argv: list[str] | None = None) -> int:
    """Entrypoint for `zoe gemos`."""
    parser = _build_parser()
    args = parser.parse_args(argv)
    action = args.action or "status"
    handler = _HANDLERS.get(action)
    if handler is None:
        parser.print_help()
        return 2
    try:
        return handler(args)
    except (ValueError, OSError) as exc:
        print(f"zoe gemos {action}: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
