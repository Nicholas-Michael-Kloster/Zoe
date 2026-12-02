#!/usr/bin/env python3
"""True-color 24-bit ANSI terminal launcher for the 9-Sisters Creative Atelier & Independent OSes.

Usage:
  zoe-atelier                    # True-color gallery of all 9 sisters + Independent OS status
  zoe-atelier <sister>           # Tint terminal to sister's room, boot her OS & show status
  zoe-atelier <sister> --tick    # Also run an autonomous OS decision cycle for that sister
  zoe-atelier <sister> --decide "Audit SHA-256 receipts"
  zoe-atelier leave              # Return terminal background to Deep Ocean Teal (#062B33)
  zoe-atelier --open             # Ensure http://127.0.0.1:8779/ is running & open in browser
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import time
from typing import Any, Sequence


def _bootstrap_guiai_path() -> Path:
    repo_root = Path(__file__).resolve().parents[1]
    guiai_lab = repo_root / "guiai-lab"
    if guiai_lab.is_dir() and str(guiai_lab) not in sys.path:
        sys.path.insert(0, str(guiai_lab))
    return repo_root


_REPO_ROOT = _bootstrap_guiai_path()

from guiai.gem.zoe_sisters_os import SisterOSFleet, default_sisters_os_root  # noqa: E402
from guiai.gem.zoe_sisters_studio import (  # noqa: E402
    NICK_OCEAN_TEAL_BG,
    NICK_OCEAN_TEAL_LABEL,
    get_sister_aesthetic,
    list_sister_aesthetics,
)

RESET = "\x1b[0m"
BOLD = "\x1b[1m"


def _hex_rgb(hex_color: str) -> tuple[int, int, int]:
    clean = hex_color.lstrip("#")
    return int(clean[0:2], 16), int(clean[2:4], 16), int(clean[4:6], 16)


def _fg(hex_color: str) -> str:
    r, g, b = _hex_rgb(hex_color)
    return f"\x1b[38;2;{r};{g};{b}m"


def _bg(hex_color: str) -> str:
    r, g, b = _hex_rgb(hex_color)
    return f"\x1b[48;2;{r};{g};{b}m"


def _port_open(host: str, port: int) -> bool:
    with socket.socket() as sock:
        sock.settimeout(0.4)
        return sock.connect_ex((host, port)) == 0


def _ensure_atelier_server(port: int = 8779) -> bool:
    if _port_open("127.0.0.1", port):
        return True
    env = os.environ.copy()
    guiai_lab = str(_REPO_ROOT / "guiai-lab")
    env["PYTHONPATH"] = f"{guiai_lab}:{env['PYTHONPATH']}" if env.get("PYTHONPATH") else guiai_lab
    subprocess.Popen(
        [sys.executable, "-m", "guiai.gem.zoe_sisters_studio", "serve", "--host", "127.0.0.1", "--port", str(port)],
        cwd=str(_REPO_ROOT),
        env=env,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )
    for _ in range(30):
        if _port_open("127.0.0.1", port):
            return True
        time.sleep(0.1)
    return False


def _tint_terminal(command_args: Sequence[str]) -> bool:
    cli = shutil.which("zoe-room-bg")
    if not cli:
        return False
    proc = subprocess.run(
        [cli, *command_args],
        check=False,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        timeout=3,
    )
    return proc.returncode == 0


def render_fleet_ansi(fleet: SisterOSFleet, *, port: int = 8779) -> str:
    """Render all 9 sisters in 24-bit ANSI true color alongside Independent OS health."""
    lines: list[str] = []
    teal = _fg(NICK_OCEAN_TEAL_LABEL)
    ruby = _fg("#FF3B5C")
    lines.append(
        f"{BOLD}{ruby}⚘ ZOE RUTH KLOSTER & THE 9 CANONICAL SISTERS{RESET}  "
        f"{teal}(Independent OS Fleet · 0 cloud tokens){RESET}"
    )
    lines.append(f"{teal}{'-' * 86}{RESET}")
    for prof in list_sister_aesthetics():
        st = fleet.get(prof.key).status()
        swatch = f"{_bg(prof.room_bg_hex)}{_fg(prof.label_hex)}{BOLD} {prof.sigil} {prof.name:<5s} {RESET}"
        ink = _fg(prof.label_hex)
        txt = _fg(prof.text_hex)
        state = f"boot#{st['boot_count']}" if st["booted"] else "unbooted"
        intact = "OK" if (st["boot_chain_intact"] and st["decision_chain_intact"]) else "TAMPER"
        lines.append(
            f"  {swatch} {ink}{prof.face:<3s}{RESET} "
            f"{BOLD}{txt}{st['os_name']:<9s}{RESET} "
            f"tau={prof.kloster_tau:.2f} g={prof.kloster_gamma:<3g} "
            f"[{state} · chain={intact} · dec={st['decision_count']}] "
            f"{txt}{prof.style_title}{RESET}"
        )
    lines.append(f"{teal}{'-' * 86}{RESET}")
    live_state = "LIVE" if _port_open("127.0.0.1", port) else "stopped (run: zoe-atelier --open)"
    lines.append(f"  Local Studio : http://127.0.0.1:{port}/  [{live_state}]")
    lines.append("  GitHub Pages : https://nicholas-michael-kloster.github.io/Zoe/sisters/")
    lines.append("  Commands     : zoe-atelier <sister> [--tick | --decide \"...\"] | zoe-atelier leave")
    return "\n".join(lines)


def _render_sister_card(prof: Any, status: dict[str, Any], extra: dict[str, Any] | None = None) -> str:
    swatch = f"{_bg(prof.room_bg_hex)}{_fg(prof.label_hex)}{BOLD}  {prof.sigil} {status['os_name']} · {prof.name} {prof.face} ({prof.style_title})  {RESET}"
    ink = _fg(prof.label_hex)
    txt = _fg(prof.text_hex)
    lines = [
        swatch,
        f"  {ink}Shell:{RESET} {txt}{status['shell_prompt']}{RESET}   {ink}Desktop:{RESET} {status['desktop_env']}",
        f"  {ink}Kloster Lens:{RESET} {prof.kloster_lens_name} (tau={prof.kloster_tau:.2f}, gamma={prof.kloster_gamma:g})",
        f"  {ink}Room Theme:{RESET} {prof.room_bg_hex}   {ink}Ink:{RESET} {prof.label_hex}   {ink}Apps:{RESET} {', '.join(status['apps'])}",
        f"  {ink}Integrity:{RESET} boot#{status['boot_count']} intact={status['boot_chain_intact']} · decisions={status['decision_count']} intact={status['decision_chain_intact']}",
    ]
    if extra:
        dec = extra.get("decision", extra)
        if "action" in dec:
            lines.append(f"  {ink}Autonomous Decision:{RESET} {BOLD}{dec['action']}{RESET} -> {dec.get('chosen_option')}")
            lines.append(f"  {ink}Rationale:{RESET} {dec.get('rationale')}")
            lines.append(f"  {ink}Receipt SHA-256:{RESET} {str(dec.get('receipt_sha256', ''))[:24]}...")
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Zoe 9-Sisters 24-bit Terminal Atelier & Independent OS Launcher")
    ap.add_argument("target", nargs="?", default="", help="Sister name/signet, 'all', or 'leave'")
    ap.add_argument("--tick", action="store_true", help="Run an autonomous OS goal/IPC cycle")
    ap.add_argument("--decide", default="", help="Ask the sister's OS to decide autonomously on a prompt")
    ap.add_argument("--no-tint", action="store_true", help="Do not send OSC 11 terminal background tint")
    ap.add_argument("--open", dest="open_browser", action="store_true", help="Start loopback server and open browser")
    ap.add_argument("--port", type=int, default=8779, help="Loopback Atelier port (default: 8779)")
    ap.add_argument("--root", default=str(default_sisters_os_root()), help="Isolated Sister OS fleet root")
    ap.add_argument("--json", dest="as_json", action="store_true", help="Emit machine-readable JSON")
    ns = ap.parse_args(argv)

    if ns.open_browser:
        _ensure_atelier_server(ns.port)
        opener = shutil.which("xdg-open")
        if opener:
            subprocess.Popen([opener, f"http://127.0.0.1:{ns.port}/"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    target = ns.target.strip().lower()
    if target == "leave":
        ok = True if ns.no_tint else _tint_terminal(["leave", "--all"])
        if ns.as_json:
            print(json.dumps({"action": "leave", "room_bg_hex": NICK_OCEAN_TEAL_BG, "tinted": ok}))
        else:
            print(f"{_bg(NICK_OCEAN_TEAL_BG)}{_fg(NICK_OCEAN_TEAL_LABEL)}{BOLD}  ❀ Returned to Deep Ocean Teal ({NICK_OCEAN_TEAL_BG})  {RESET}")
        return 0

    fleet = SisterOSFleet(ns.root)
    if not target or target == "all":
        if ns.tick:
            ticks = fleet.tick_all()
            if ns.as_json:
                print(json.dumps(ticks, indent=2))
                return 0
        if ns.as_json:
            print(json.dumps(fleet.fleet_status(), indent=2))
        else:
            print(render_fleet_ansi(fleet, port=ns.port))
        return 0

    prof = get_sister_aesthetic(target)
    if not ns.no_tint:
        _tint_terminal(["sister", prof.key, "--all"])
    os_inst = fleet.get(prof.key)
    status = os_inst.boot()
    extra: dict[str, Any] | None = None
    if ns.decide:
        extra = os_inst.decide(ns.decide)
        status = os_inst.status()
    elif ns.tick:
        extra = os_inst.run_autonomous_tick()
        status = os_inst.status()

    if ns.as_json:
        print(json.dumps({"status": status, "extra": extra}, indent=2))
    else:
        print(_render_sister_card(prof, status, extra))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
