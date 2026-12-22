"""Unified command-line front door for Zoe.

Provides direct product commands (`zoe start`, `zoe gate`, `zoe sisters`,
`zoe check`, `zoe version`) with zero required third-party dependencies, and
transparently forwards extended workbench subcommands to `guiai.gem.unified_cli`
when available.
"""

from __future__ import annotations

import argparse
import importlib
import json
import os
import socket
import subprocess
import sys
from pathlib import Path
from typing import Any, Sequence

from . import CONSTITUTIONAL_INVARIANTS, __version__
from .gate import DEFAULT_DK_THRESHOLD, DEFAULT_PHI4_THRESHOLD, DEFAULT_TAU, build_preset, evaluate_whitebox_gate
from .sisters import SISTERS, route_task

_PRODUCT_COMMANDS = frozenset({"start", "gate", "sisters", "check", "version"})


def _find_repo_root() -> Path | None:
    """Locate a Zoe repository checkout containing desktop/zoe_desktop.py."""
    candidates: list[Path] = []
    env_root = os.environ.get("ZOE_ROOT")
    if env_root:
        candidates.append(Path(env_root))
    pkg_parent = Path(__file__).resolve().parents[1]
    candidates.extend([pkg_parent, Path.cwd(), Path.home() / "Zoe"])
    for cand in candidates:
        if (cand / "desktop" / "zoe_desktop.py").is_file():
            return cand
    return None


def _probe_port(port: int, timeout: float = 0.15) -> bool:
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=timeout):
            return True
    except OSError:
        return False


def _parse_probs(raw: str) -> list[float]:
    parts = [chunk.strip() for chunk in raw.replace(";", ",").split(",") if chunk.strip()]
    if not parts:
        raise ValueError("Provide a comma-separated list of probabilities, e.g. 0.85,0.08,0.04,0.03")
    return [float(x) for x in parts]


def _cmd_gate(args: argparse.Namespace) -> int:
    note = ""
    if args.probs:
        probs = _parse_probs(args.probs)
    else:
        probs, note = build_preset(args.preset)

    peer_probs = _parse_probs(args.peer_probs) if args.peer_probs else None
    result = evaluate_whitebox_gate(
        probs,
        tau=args.tau,
        phi4_threshold=args.phi4_min,
        dk_threshold=args.dk_max,
        peer_probs=peer_probs,
        top_k_only=args.top_k,
    )
    if note:
        result["preset"] = args.preset
        result["preset_note"] = note

    if args.json:
        print(json.dumps(result, indent=2))
        return 0

    print(f"Zoe White-Box Gate v{__version__}")
    if note:
        print(f"  Preset         : {args.preset} ({note})")
    print(f"  Verdict        : {result['verdict']}")
    print(f"  Vocab / p_max  : N={result['vocab_size']} | p_max={result['p_max']:.4f}")
    print(f"  A_tau (tau={result['tau']:.2f}): {result['a_tau']} viable options")
    print(f"  Sharpness Phi4 : {result['phi4']:.4f} (threshold >= {args.phi4_min:.2f})")
    print(f"  Shannon H(p)   : {result['shannon_bits']:.4f} bits (comparison only)")
    if result["consensus"] is not None:
        print(f"  Brier D_K      : {result['consensus']['d_k_normalized']:.4f} (threshold <= {args.dk_max:.2f})")
    print(f"  Reason         : {result['reason']}")
    return 0


def _cmd_sisters(args: argparse.Namespace) -> int:
    if args.list or not args.task:
        rows = [
            {"name": s.name, "seat": list(s.seat), "tau": s.tau, "gamma": s.gamma, "role": s.role}
            for s in SISTERS
        ]
        if args.json:
            print(json.dumps({"sisters": rows, "count": len(rows)}, indent=2))
            return 0
        print("Zoe 9-Sister Honeycomb Council:")
        for s in SISTERS:
            print(f"  {s.name:<6} seat={str(s.seat):<8} tau={s.tau:.2f} gamma={s.gamma:.1f}  {s.role}")
        return 0

    task_text = " ".join(args.task).strip()
    routed = route_task(task_text)
    if args.json:
        print(json.dumps(routed, indent=2))
        return 0

    c = routed["council"]
    print(f"Task     : {task_text}")
    print(f"Lead     : {c['lead']['name']} {tuple(c['lead']['seat'])} - {c['lead']['role']}")
    print(f"Support  : {c['support']['name']} {tuple(c['support']['seat'])} - {c['support']['role']}")
    print(f"Verifier : {c['verifier']['name']} {tuple(c['verifier']['seat'])} - {c['verifier']['role']}")
    print("Tokens   : 0 cloud tokens")
    return 0


def _cmd_check(args: argparse.Namespace) -> int:
    repo_root = _find_repo_root()
    gate_probe = evaluate_whitebox_gate(build_preset("tail100k")[0])
    gate_ok = gate_probe["verdict"] == "COMMIT_LOCAL" and gate_probe["a_tau"] == 1

    guiai_available = False
    try:
        importlib.import_module("guiai.gem.unified_cli")
        guiai_available = True
    except Exception:
        if repo_root is not None and (repo_root / "guiai-lab" / "guiai").is_dir():
            guiai_available = True

    loopback_services = {
        "desktop_8770": _probe_port(8770),
        "qwen4_8088": _probe_port(8088),
        "xray_8080": _probe_port(8080),
        "ollama_11434": _probe_port(11434),
    }

    report: dict[str, Any] = {
        "version": __version__,
        "python": sys.version.split()[0],
        "whitebox_gate_selftest": "PASS" if gate_ok else "FAIL",
        "repo_checkout": str(repo_root) if repo_root else None,
        "desktop_app_available": repo_root is not None,
        "gem_workbench_available": guiai_available,
        "loopback_services": loopback_services,
        "invariants": dict(CONSTITUTIONAL_INVARIANTS),
    }

    if args.json:
        print(json.dumps(report, indent=2))
        return 0 if gate_ok else 1

    print(f"Zoe v{__version__} environment check")
    print(f"  Python           : {report['python']}")
    print(f"  White-Box Gate   : {report['whitebox_gate_selftest']} (100k-token tail check: A_0.16=1, Phi_4=0.85)")
    print(f"  Desktop App      : {'available' if report['desktop_app_available'] else 'not found in cwd (download portable bundle or clone repo)'}")
    print(f"  GEM Workbench    : {'available' if guiai_available else 'optional (install guiai-lab)'}")
    active = [name for name, up in loopback_services.items() if up]
    print(f"  Local Services   : {', '.join(active) if active else 'none currently running (run `zoe start`)'}")
    return 0 if gate_ok else 1


def _cmd_start(args: argparse.Namespace) -> int:
    repo_root = _find_repo_root()
    if repo_root is None:
        print(
            "Zoe Desktop runtime (desktop/zoe_desktop.py) was not found in the current directory or ZOE_ROOT.\n"
            "Clone https://github.com/Nicholas-Michael-Kloster/Zoe or download the portable Zoe Desktop archive "
            "from GitHub Releases, then run `zoe start`.",
            file=sys.stderr,
        )
        return 2

    cmd = [sys.executable, str(repo_root / "desktop" / "zoe_desktop.py")]
    if args.port:
        cmd.extend(["--port", str(args.port)])
    if args.headless:
        cmd.append("--headless")
    if args.browser:
        cmd.append("--browser")
    if args.autostart_companions:
        cmd.append("--autostart-companions")
    if args.status:
        cmd.append("--status")
    if args.json:
        cmd.append("--json")
    return subprocess.call(cmd, cwd=str(repo_root))


def _forward_to_guiai(argv: Sequence[str]) -> int | None:
    """Delegate extended subcommands to guiai.gem.unified_cli if installed or in checkout."""
    repo_root = _find_repo_root()
    if repo_root is not None:
        guiai_dir = str(repo_root / "guiai-lab")
        if os.path.isdir(guiai_dir) and guiai_dir not in sys.path:
            sys.path.insert(0, guiai_dir)
    try:
        mod = importlib.import_module("guiai.gem.unified_cli")
    except Exception:
        return None
    return int(mod.main(list(argv)))


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="zoe",
        description="Zoe: Local AI assistant, unified desktop workbench, and white-box control engine.",
    )
    parser.add_argument("--version", action="version", version=f"zoe {__version__}")
    sub = parser.add_subparsers(dest="command")

    p_start = sub.add_parser("start", help="Launch the Zoe Unified Desktop app")
    p_start.add_argument("--port", type=int, default=8770, help="Loopback TCP port (default: 8770)")
    p_start.add_argument("--headless", action="store_true", help="Serve on 127.0.0.1 without opening a window")
    p_start.add_argument("--browser", action="store_true", help="Open in standalone browser app window")
    p_start.add_argument("--autostart-companions", action="store_true", help="Also boot optional companion services")
    p_start.add_argument("--status", action="store_true", help="Print local stack status and exit")
    p_start.add_argument("--json", action="store_true", help="Emit JSON output (with --status)")
    p_start.set_defaults(func=_cmd_start)

    p_gate = sub.add_parser("gate", help="Run the Operational Metacognition white-box gate")
    p_gate.add_argument("--probs", help="Comma-separated probability vector (e.g. 0.85,0.08,0.05,0.02)")
    p_gate.add_argument(
        "--preset",
        choices=("focused", "tail100k", "tie3", "flat"),
        default="tail100k",
        help="Built-in probability preset (default: tail100k)",
    )
    p_gate.add_argument("--peer-probs", help="Optional second model probability vector for Theorem 15 consensus")
    p_gate.add_argument("--tau", type=float, default=DEFAULT_TAU, help="Accessible Volume threshold (default: 0.16)")
    p_gate.add_argument("--phi4-min", type=float, default=DEFAULT_PHI4_THRESHOLD, help="Minimum quartic sharpness")
    p_gate.add_argument("--dk-max", type=float, default=DEFAULT_DK_THRESHOLD, help="Maximum Brier disagreement")
    p_gate.add_argument("--top-k", action="store_true", help="Treat --probs as unnormalized Top-K probabilities")
    p_gate.add_argument("--json", action="store_true", help="Emit JSON output")
    p_gate.set_defaults(func=_cmd_gate)

    p_sisters = sub.add_parser("sisters", help="Consult the deterministic 0-token 9-Sister router")
    p_sisters.add_argument("task", nargs="*", help="Task summary to route across the 9 Sisters")
    p_sisters.add_argument("--list", action="store_true", help="List all 9 Sisters and their hex coordinates")
    p_sisters.add_argument("--json", action="store_true", help="Emit JSON output")
    p_sisters.set_defaults(func=_cmd_sisters)

    p_check = sub.add_parser("check", help="Verify local Zoe installation, math gate, and loopback services")
    p_check.add_argument("--json", action="store_true", help="Emit JSON output")
    p_check.set_defaults(func=_cmd_check)

    p_ver = sub.add_parser("version", help="Print Zoe version")
    p_ver.set_defaults(func=lambda _a: (print(f"zoe {__version__}") or 0))
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    raw = list(sys.argv[1:] if argv is None else argv)
    if not raw:
        _build_parser().print_help()
        return 0
    first = raw[0]
    if first not in _PRODUCT_COMMANDS and first not in ("-h", "--help", "--version"):
        forwarded = _forward_to_guiai(raw)
        if forwarded is not None:
            return forwarded
    parser = _build_parser()
    args = parser.parse_args(raw)
    if not hasattr(args, "func"):
        parser.print_help()
        return 0
    return int(args.func(args))


def main_gate(argv: Sequence[str] | None = None) -> int:
    raw = list(sys.argv[1:] if argv is None else argv)
    return main(["gate", *raw])


if __name__ == "__main__":
    raise SystemExit(main())
