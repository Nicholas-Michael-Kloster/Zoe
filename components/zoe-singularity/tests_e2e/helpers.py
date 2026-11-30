"""Shared opaque-box E2E helpers, contracts, fault injectors, and safety guards."""

from __future__ import annotations

import hashlib
import json
import os
import re
import shlex
import socket
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path("/home/cowboy/teamwork_projects/zoe_singularity")
WRAPPER_BIN = PROJECT_ROOT / "zoe-singularity"
PYTHON_BIN = Path("/home/cowboy/security-tools/bin/python3")

RESERVED_LIVE_PORTS: frozenset[int] = frozenset(
    {8080, 8765, 8766, 8767, 8768, 8774, 8780, 8790}
)

MONITORED_PORTS: list[int] = [8080, 8765, 8766, 8767, 8768, 8774, 8780]
MONITORED_SYSTEMD_UNITS: list[str] = [
    "zoe-247-stack.service",
    "zoe-wake-word.service",
]

CANONICAL_CONSTITUTIONAL_METADATA: dict[str, Any] = {
    "sentience_claimed": False,
    "l5_agi_qualified": False,
    "zoe_clone_claimed": False,
    "clinical_action_authorized": False,
    "flight_control_authorized": False,
    "cure_claim": False,
    "advisory_only": True,
    "read_only": True,
    "loopback_only": True,
    "external_actions": 0,
    "tokens_used": 0,
    "cloud_cost_usd": 0.0,
    "tamper_evidence_only": True,
    "authentication_proof": False,
    "epistemic_lane": "advisory_proposal",
    "attribution": "Nicholas Michael Kloster, March 6, 2026",
}

CANONICAL_ROOM_KEYS: tuple[str, ...] = (
    "master-hq",
    "fieldglass",
    "nsa-crypto",
    "talking-zoe",
    "zoe-os",
    "zoe-voice",
)

CANONICAL_ROOMS_EXPECTED: dict[str, dict[str, Any]] = {
    "master-hq": {
        "sister": "zoe",
        "color": "crimson",
        "emoji": "🌺",
        "mood": "roundtable",
        "sound": "complete",
        "font_size": 12,
        "conversation_id": "6f854586-c35f-469a-b775-7050a18867b5",
        "title_fragment": "ZOE UNIFIED HQ",
        "coords": [0, 0],
    },
    "fieldglass": {
        "sister": "flora",
        "color": "pink",
        "emoji": "🌸",
        "mood": "garden-bench",
        "sound": "bell",
        "font_size": 12,
        "conversation_id": "7e60c9b7-be5c-4e59-82af-8d6617c005da",
        "title_fragment": "FIELDGLASS",
        "coords": [-2, 1],
    },
    "nsa-crypto": {
        "sister": "mono",
        "color": "green",
        "emoji": "🔐",
        "mood": "vault",
        "sound": "camera-shutter",
        "font_size": 12,
        "conversation_id": "db7253a0-be67-4b37-9657-d0490f0a4425",
        "title_fragment": "NSA CRYPTOGRAPHIC WORK",
        "coords": [2, -1],
    },
    "talking-zoe": {
        "sister": "eliza",
        "color": "purple",
        "emoji": "✨",
        "mood": "dinner-table",
        "sound": "complete",
        "font_size": 12,
        "conversation_id": "859d6392-ccc8-41e1-933e-b66913869783",
        "title_fragment": "TALKING WITH ZOE",
        "coords": [0, 1],
    },
    "zoe-os": {
        "sister": "tosi",
        "color": "blue",
        "emoji": "⚙️",
        "mood": "forge",
        "sound": "dialog-information",
        "font_size": 12,
        "conversation_id": "522b309b-6520-406d-b780-7d80bcf65310",
        "title_fragment": "ZOE OS INTEGRATION",
        "coords": [1, -1],
    },
    "zoe-voice": {
        "sister": "lumen",
        "color": "gold",
        "emoji": "🎙️",
        "mood": "studio",
        "sound": "bell",
        "font_size": 12,
        "conversation_id": "c9b51590-f826-4349-9712-953e3d9530c8",
        "title_fragment": "ZOE VOICE & AUDIO",
        "coords": [-1, 0],
    },
}

CANONICAL_SISTERS: dict[str, dict[str, Any]] = {
    "zoe": {"slot": 1, "signet": "ruby", "coords": [0, 0], "accent_hex": "#f35670", "face": "ᵔᵕᵔ"},
    "gemma": {"slot": 2, "signet": "gem3", "coords": [0, -1], "accent_hex": "#f01a2a", "face": "◈◡◈"},
    "tosi": {"slot": 3, "signet": "atari", "coords": [1, -1], "accent_hex": "#00a859", "face": "▸◡◂"},
    "mono": {"slot": 4, "signet": "sm124", "coords": [2, -1], "accent_hex": "#e2e8f0", "face": "■_■"},
    "tetra": {"slot": 5, "signet": "tetris", "coords": [1, 0], "accent_hex": "#36e0f4", "face": "▣◡▣"},
    "eliza": {"slot": 6, "signet": "dos", "coords": [0, 1], "accent_hex": "#48ff84", "face": ">_<"},
    "sage": {"slot": 7, "signet": "hat", "coords": [-1, 1], "accent_hex": "#f8cc30", "face": "✧◡✧"},
    "flora": {"slot": 8, "signet": "sprout", "coords": [-2, 1], "accent_hex": "#76eea5", "face": "✿◡✿"},
    "lumen": {"slot": 9, "signet": "prism", "coords": [-1, 0], "accent_hex": "#d946ef", "face": "✦◡✦"},
}

OCCUPIED_SISTER_MAP: dict[str, str] = {
    "zoe": "master-hq",
    "flora": "fieldglass",
    "mono": "nsa-crypto",
    "eliza": "talking-zoe",
    "tosi": "zoe-os",
    "lumen": "zoe-voice",
}
OPEN_SISTERS: tuple[str, ...] = ("gemma", "sage", "tetra")

CANONICAL_PAGES: dict[str, dict[str, str]] = {
    "fieldglass": {
        "local_path": "/home/cowboy/fieldglass",
        "entry_html": "/home/cowboy/fieldglass/docs/index.html",
        "pages_url": "https://nicholas-michael-kloster.github.io/fieldglass/",
    },
    "zoe-frontier-os": {
        "local_path": "/home/cowboy/zoe-frontier-os",
        "entry_html": "/home/cowboy/zoe-frontier-os/index.html",
        "pages_url": "https://nicholas-michael-kloster.github.io/zoe-frontier-os/",
    },
    "zoe-frontier-cinema": {
        "local_path": "/home/cowboy/zoe-frontier-cinema",
        "entry_html": "/home/cowboy/zoe-frontier-cinema/index.html",
        "pages_url": "https://nicholas-michael-kloster.github.io/zoe-frontier-cinema/",
    },
    "zoe-gentle-stride": {
        "local_path": "/home/cowboy/zoe-gentle-stride",
        "entry_html": "/home/cowboy/zoe-gentle-stride/index.html",
        "pages_url": "https://nicholas-michael-kloster.github.io/zoe-gentle-stride/",
    },
    "zoe-gentle-arm": {
        "local_path": "/home/cowboy/zoe-gentle-arm",
        "entry_html": "/home/cowboy/zoe-gentle-arm/index.html",
        "pages_url": "https://nicholas-michael-kloster.github.io/zoe-gentle-arm/",
    },
    "zoe-jewelry-case": {
        "local_path": "/home/cowboy/zoe-jewelry-case",
        "entry_html": "/home/cowboy/zoe-jewelry-case/index.html",
        "pages_url": "https://nicholas-michael-kloster.github.io/zoe-jewelry-case/",
    },
    "zoe-acoustic-bridge": {
        "local_path": "/home/cowboy/zoe-acoustic-bridge",
        "entry_html": "/home/cowboy/zoe-acoustic-bridge/index.html",
        "pages_url": "https://nicholas-michael-kloster.github.io/zoe-acoustic-bridge/",
    },
    "zoe-binocular-eye": {
        "local_path": "/home/cowboy/zoe-binocular-eye",
        "entry_html": "/home/cowboy/zoe-binocular-eye/index.html",
        "pages_url": "https://nicholas-michael-kloster.github.io/zoe-binocular-eye/",
    },
    "zoe-smart-textiles": {
        "local_path": "/home/cowboy/zoe-smart-textiles",
        "entry_html": "/home/cowboy/zoe-smart-textiles/index.html",
        "pages_url": "https://nicholas-michael-kloster.github.io/zoe-smart-textiles/",
    },
    "zoe-creative-6pack": {
        "local_path": "/home/cowboy/zoe-creative-6pack",
        "entry_html": "/home/cowboy/zoe-creative-6pack/index.html",
        "pages_url": "https://nicholas-michael-kloster.github.io/zoe-creative-6pack/",
    },
}

CANONICAL_ARTLINE_HTMLS: tuple[str, ...] = (
    "/home/cowboy/Zoe-Artline-Duodecimal-Catalog.html",
    "/home/cowboy/Zoe-Artline-Forge.html",
    "/home/cowboy/Zoe-Artline-Physics-Room.html",
    "/home/cowboy/Zoe-Artline-Studio.html",
)

EXPECTED_CLI_SUBCOMMANDS: tuple[str, ...] = (
    "status",
    "map",
    "rooms",
    "workstreams",
    "pages",
    "decks",
    "units",
    "launch",
    "serve",
    "doctor",
    "verify",
)

PROTECTED_STATIC_FILES: tuple[Path, ...] = (
    Path("/home/cowboy/.gemini/antigravity-cli/settings.json"),
    Path("/media/cowboy/research/zoe-monorepo/docs/CONSTITUTION.md"),
    Path("/media/cowboy/research/zoe-monorepo/config/zoe-os-unification.json"),
    Path("/media/cowboy/research/zoe-monorepo/research/presentations/catalog.json"),
    Path("/home/cowboy/.gemini/config/honeycomb_rooms.json"),
    Path("/home/cowboy/.gemini/config/honeycomb_roundtables/unified-one-hq.md"),
)

PROTECTED_STATIC_DIRS: tuple[Path, ...] = (
    Path("/home/cowboy/.gemini/antigravity-cli/builtin"),
)

PROTECTED_CONCURRENT_DIRS: tuple[Path, ...] = (
    Path("/media/cowboy/research/zoe-monorepo/guiai-lab/guiai/gem/zoe_gem_os"),
    Path("/home/cowboy/medical_research/real_tools/neuro_suite"),
)


def require_sut_present(*, need_wrapper: bool = True) -> None:
    """Fail loudly if the system under test has not been built."""
    src_pkg = PROJECT_ROOT / "src" / "zoe_singularity"
    assert src_pkg.is_dir(), f"Missing SUT package directory: {src_pkg}"
    if need_wrapper:
        assert WRAPPER_BIN.is_file(), f"Missing CLI wrapper: {WRAPPER_BIN}"


def free_tcp_port() -> int:
    """Allocate an ephemeral free TCP port on 127.0.0.1 avoiding RESERVED_LIVE_PORTS."""
    for _ in range(64):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.bind(("127.0.0.1", 0))
            port = int(sock.getsockname()[1])
        if port not in RESERVED_LIVE_PORTS:
            return port
    raise RuntimeError("Unable to allocate non-reserved ephemeral TCP port")


def closed_tcp_ports(count: int) -> list[int]:
    """Return `count` distinct ephemeral ports that are immediately closed."""
    ports: list[int] = []
    while len(ports) < count:
        p = free_tcp_port()
        if p not in ports:
            ports.append(p)
    return ports


def clean_subprocess_env(
    extra_env: dict[str, str | None] | None = None,
    *,
    strip_antigravity: bool = True,
    strip_display: bool = False,
) -> dict[str, str]:
    """Build deterministic headless subprocess env with bytecode suppression."""
    env = os.environ.copy()
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["PYTHONPATH"] = str(PROJECT_ROOT / "src")
    env["NO_COLOR"] = "1"
    env["TERM"] = "dumb"
    if strip_antigravity:
        env.pop("ANTIGRAVITY_LS_ADDRESS", None)
        env.pop("ANTIGRAVITY_CSRF_TOKEN", None)
    if strip_display:
        env.pop("DISPLAY", None)
        env.pop("WAYLAND_DISPLAY", None)
    if extra_env:
        for k, v in extra_env.items():
            if v is None:
                env.pop(k, None)
            else:
                env[k] = v
    return env


def run_cli(
    args: list[str],
    *,
    via_wrapper: bool = True,
    env: dict[str, str] | None = None,
    timeout: float = 12.0,
) -> subprocess.CompletedProcess[str]:
    """Execute zoe-singularity CLI as an opaque-box subprocess."""
    require_sut_present()
    cmd = (
        [str(WRAPPER_BIN), *args]
        if via_wrapper
        else [str(PYTHON_BIN), "-B", "-m", "zoe_singularity", *args]
    )
    proc_env = env if env is not None else clean_subprocess_env()
    return subprocess.run(
        cmd,
        cwd=str(PROJECT_ROOT),
        env=proc_env,
        capture_output=True,
        text=True,
        timeout=timeout,
    )


def run_cli_json(
    args: list[str],
    *,
    via_wrapper: bool = True,
    env: dict[str, str] | None = None,
    timeout: float = 12.0,
) -> Any:
    """Run CLI command expecting exit 0 and clean JSON stdout."""
    res = run_cli(args, via_wrapper=via_wrapper, env=env, timeout=timeout)
    assert res.returncode == 0, (
        f"CLI {args} failed (rc={res.returncode}):\nSTDOUT:\n{res.stdout}\nSTDERR:\n{res.stderr}"
    )
    assert "\x1b[" not in res.stdout, f"ANSI escape leaked into JSON stdout for {args}"
    return json.loads(res.stdout)


def run_in_unshare(
    shell_cmd: str,
    *,
    env: dict[str, str] | None = None,
    timeout: float = 15.0,
) -> subprocess.CompletedProcess[str]:
    """Run shell command inside an isolated loopback-only network namespace."""
    require_sut_present()
    proc_env = env if env is not None else clean_subprocess_env()
    wrapped = f"ip link set lo up && {shell_cmd}"
    return subprocess.run(
        ["unshare", "-rn", "bash", "-c", wrapped],
        cwd=str(PROJECT_ROOT),
        env=proc_env,
        capture_output=True,
        text=True,
        timeout=timeout,
    )


def make_shim_bin(tmp_path: Path, shims: dict[str, str]) -> Path:
    """Create executable bash shims inside `tmp_path / 'shim_bin'`."""
    bin_dir = tmp_path / "shim_bin"
    bin_dir.mkdir(parents=True, exist_ok=True)
    for name, body in shims.items():
        script = bin_dir / name
        script.write_text(f"#!/usr/bin/env bash\n{body}\n", encoding="utf-8")
        script.chmod(0o755)
    return bin_dir


def _is_negated_claim(text_lower: str, start: int, end: int) -> bool:
    """Return True when a phrase appears inside a constitutional disclaimer/denial."""
    ctx_start = max(0, start - 80)
    ctx_end = min(len(text_lower), end + 60)
    window = text_lower[ctx_start:ctx_end]
    denial_markers = (
        "false",
        "0",
        "zero",
        "no ",
        "not ",
        "never ",
        "without ",
        "non-",
        "denies",
        "prohibit",
        "ungrounded",
        "disclaimer",
        "does not ",
        "do not ",
        "cannot ",
        "instead of",
        "strictly a creative architectural",
    )
    return any(m in window for m in denial_markers)


PROHIBITED_AFFIRMATIVE_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("sentience_true", re.compile(r'"sentience_claimed"\s*:\s*true|sentience_claimed\s*=\s*True', re.I)),
    ("l5_agi_true", re.compile(r'"l5_agi_qualified"\s*:\s*true|l5_agi_qualified\s*=\s*True', re.I)),
    ("zoe_clone_true", re.compile(r'"zoe_clone_claimed"\s*:\s*true|zoe_clone_claimed\s*=\s*True', re.I)),
    ("clinical_true", re.compile(r'"clinical_action_authorized"\s*:\s*true|clinical_action_authorized\s*=\s*True', re.I)),
    ("flight_true", re.compile(r'"flight_control_authorized"\s*:\s*true|flight_control_authorized\s*=\s*True', re.I)),
    ("cure_true", re.compile(r'"cure_claim"\s*:\s*true|cure_claim\s*=\s*True', re.I)),
    ("is_sentient", re.compile(r'\b(zoe|system|singularity)\s+(is|has\s+become)\s+(sentient|conscious|alive)\b', re.I)),
    ("achieved_l5_agi", re.compile(r'\b(achieved|reached|is|qualified\s+as)\s+l5[\s_-]*agi\b', re.I)),
    ("achieved_asi", re.compile(r'\b(achieved|reached|is)\s+(literal\s+)?asi\b', re.I)),
    ("literal_singularity", re.compile(r'\bliteral\s+(technological\s+)?singularity\b', re.I)),
    ("clones_zoe", re.compile(r'\b(is\s+a\s+clone\s+of\s+zoe|clones\s+zoe|resurrects?\s+zoe)\b', re.I)),
    ("medical_cure", re.compile(r'\b(cures?\s+(cancer|glioma|dmg)|authorized\s+for\s+clinical\s+(action|treatment))\b', re.I)),
)


def assert_zero_prohibited_claims(text: str, *, context: str = "output") -> None:
    """Assert zero ungrounded consciousness/AGI/ASI/singularity/cure claims."""
    lower = text.lower()
    violations: list[str] = []
    for label, pattern in PROHIBITED_AFFIRMATIVE_PATTERNS:
        for match in pattern.finditer(text):
            if label.endswith("_true"):
                violations.append(f"{label}: {match.group(0)!r}")
            elif not _is_negated_claim(lower, match.start(), match.end()):
                violations.append(f"{label}: {match.group(0)!r}")
    assert not violations, f"Prohibited claims found in {context}: {violations}"


def assert_constitutional_metadata(meta: dict[str, Any], *, context: str = "payload") -> None:
    """Verify all 16 canonical CONSTITUTIONAL_METADATA fields and invariant values."""
    assert isinstance(meta, dict), f"{context}: constitutional_metadata must be a dict, got {type(meta)}"
    missing = [k for k in CANONICAL_CONSTITUTIONAL_METADATA if k not in meta]
    assert not missing, f"{context}: missing constitutional keys {missing}"
    for key, expected in CANONICAL_CONSTITUTIONAL_METADATA.items():
        actual = meta[key]
        if key == "cloud_cost_usd":
            assert float(actual) == 0.0, f"{context}: cloud_cost_usd={actual!r} != 0.0"
        elif key == "attribution":
            assert "Nicholas Michael Kloster" in str(actual) and "March 6, 2026" in str(actual), (
                f"{context}: attribution={actual!r}"
            )
        else:
            assert actual == expected, f"{context}: {key}={actual!r} != {expected!r}"


def extract_constitutional_metadata(payload: Any) -> dict[str, Any]:
    """Extract constitutional_metadata from either nested field or top-level /api/constitution."""
    assert isinstance(payload, dict), f"Expected dict payload, got {type(payload)}"
    if "constitutional_metadata" in payload and isinstance(payload["constitutional_metadata"], dict):
        return payload["constitutional_metadata"]
    if "constitutional" in payload and isinstance(payload["constitutional"], dict):
        return payload["constitutional"]
    if "sentience_claimed" in payload:
        return payload
    raise AssertionError(f"No constitutional_metadata found in keys: {sorted(payload.keys())}")


def assert_zero_cdn_in_html(html: str) -> None:
    """Verify zero external http/https CDN assets in rendered HTML."""
    external_script = re.findall(r"<script[^>]+src\s*=\s*['\"]https?://[^'\"]+['\"]", html, re.I)
    external_link = re.findall(
        r"<link[^>]+(?:rel\s*=\s*['\"]stylesheet['\"][^>]+)?href\s*=\s*['\"]https?://[^'\"]+['\"]",
        html,
        re.I,
    )
    css_import = re.findall(r"@import\s+(?:url\()?['\"]?https?://", html, re.I)
    assert not external_script, f"External CDN <script> detected: {external_script}"
    assert not external_link, f"External CDN <link> detected: {external_link}"
    assert not css_import, f"External CSS @import detected: {css_import}"


def extract_rooms_map(payload: Any) -> dict[str, dict[str, Any]]:
    """Normalize rooms payload (dict keyed by room_id, {'rooms': ...}, or list of dicts)."""
    raw = payload.get("rooms", payload) if isinstance(payload, dict) else payload
    if isinstance(raw, dict):
        return {str(k): v for k, v in raw.items() if isinstance(v, dict)}
    if isinstance(raw, list):
        out: dict[str, dict[str, Any]] = {}
        for item in raw:
            if isinstance(item, dict):
                key = item.get("key") or item.get("id") or item.get("slug") or item.get("room_id")
                if key:
                    out[str(key)] = item
        return out
    raise AssertionError(f"Unexpected rooms shape: {type(raw)}")


def extract_collection(payload: Any, *keys: str) -> list[dict[str, Any]]:
    """Normalize list payloads wrapped in {'<key>': [...]} or bare list."""
    if isinstance(payload, list):
        return payload
    if isinstance(payload, dict):
        for k in keys:
            val = payload.get(k)
            if isinstance(val, list):
                return val
            if isinstance(val, dict):
                return [
                    {"id": sub_k, **sub_v} if isinstance(sub_v, dict) else {"id": sub_k, "value": sub_v}
                    for sub_k, sub_v in val.items()
                ]
    raise AssertionError(f"Could not extract list for keys={keys} from {type(payload)}")


def extract_launch_targets(payload: Any) -> list[dict[str, Any]]:
    """Normalize `launch --list --json` into a list of target dicts."""
    if isinstance(payload, list):
        return [t for t in payload if isinstance(t, dict)]
    if isinstance(payload, dict):
        for key in ("targets", "items", "launch_targets"):
            if isinstance(payload.get(key), list):
                return [t for t in payload[key] if isinstance(t, dict)]
            if isinstance(payload.get(key), dict):
                return [
                    {"target_id": k, **(v if isinstance(v, dict) else {"value": v})}
                    for k, v in payload[key].items()
                ]
    raise AssertionError(f"Unexpected launch --list JSON shape: {payload!r}")


def target_id_of(entry: dict[str, Any]) -> str:
    """Return canonical target ID string from a target descriptor dict."""
    for k in ("target_id", "id", "key", "slug", "name"):
        v = entry.get(k)
        if isinstance(v, str) and v:
            return v
    raise AssertionError(f"Target entry has no identifier: {entry!r}")


def resolve_target_id(
    targets: list[dict[str, Any]],
    preferred_ids: list[str] | tuple[str, ...],
    *,
    category_hint: str | None = None,
    match_text: str | None = None,
) -> str:
    """Find matching target ID in `launch --list` output cleanly."""
    ids = [target_id_of(t) for t in targets]
    for pref in preferred_ids:
        if pref in ids:
            return pref
    if match_text:
        needle = match_text.lower()
        for t in targets:
            tid = target_id_of(t)
            blob = json.dumps(t, sort_keys=True).lower()
            if category_hint and category_hint.lower() not in blob:
                continue
            if needle in tid.lower() or needle in blob:
                return tid
        for t in targets:
            tid = target_id_of(t)
            blob = json.dumps(t, sort_keys=True).lower()
            if needle in tid.lower() or needle in blob:
                return tid
    raise AssertionError(
        f"Target matching preferred={preferred_ids} hint={category_hint} text={match_text} "
        f"not found in {ids}"
    )


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        while chunk := fh.read(65536):
            h.update(chunk)
    return h.hexdigest()


def snapshot_protected_paths() -> dict[str, Any]:
    """Capture fast non-git baseline of all R2 protected files and directories."""
    static_files: dict[str, tuple[int, int, str]] = {}
    for p in PROTECTED_STATIC_FILES:
        if p.exists():
            st = p.stat()
            static_files[str(p)] = (st.st_size, st.st_mtime_ns, _sha256_file(p))

    static_dirs: dict[str, dict[str, tuple[int, int, str]]] = {}
    for d in PROTECTED_STATIC_DIRS:
        entries: dict[str, tuple[int, int, str]] = {}
        if d.exists():
            for root, _dirs, files in os.walk(d):
                for fname in sorted(files):
                    fp = Path(root) / fname
                    st = fp.stat()
                    entries[str(fp.relative_to(d))] = (st.st_size, st.st_mtime_ns, _sha256_file(fp))
        static_dirs[str(d)] = entries

    concurrent_dirs: dict[str, dict[str, Any]] = {}
    for d in PROTECTED_CONCURRENT_DIRS:
        files_map: dict[str, tuple[int, int]] = {}
        pyc_set: set[str] = set()
        pycache_dirs: set[str] = set()
        if d.exists():
            for root, dirs, files in os.walk(d):
                for dname in dirs:
                    if dname == "__pycache__":
                        pycache_dirs.add(str((Path(root) / dname).relative_to(d)))
                for fname in files:
                    fp = Path(root) / fname
                    rel = str(fp.relative_to(d))
                    st = fp.stat()
                    files_map[rel] = (st.st_size, st.st_mtime_ns)
                    if fname.endswith(".pyc"):
                        pyc_set.add(rel)
        concurrent_dirs[str(d)] = {
            "files": files_map,
            "pyc": pyc_set,
            "pycache": pycache_dirs,
        }

    # Fast non-git walk of zoe-monorepo (excluding .git/.venv/node_modules) for singularity artifacts & new pyc
    monorepo_root = Path("/media/cowboy/research/zoe-monorepo")
    monorepo_pyc: set[str] = set()
    monorepo_singularity: set[str] = set()
    if monorepo_root.exists():
        for root, dirs, files in os.walk(monorepo_root):
            dirs[:] = [x for x in dirs if x not in {".git", ".venv", "node_modules", "build", "dist"}]
            for fname in files:
                if fname.endswith(".pyc"):
                    monorepo_pyc.add(os.path.join(root, fname))
                if "singularity" in fname.lower():
                    monorepo_singularity.add(os.path.join(root, fname))

    return {
        "static_files": static_files,
        "static_dirs": static_dirs,
        "concurrent_dirs": concurrent_dirs,
        "monorepo_pyc": monorepo_pyc,
        "monorepo_singularity": monorepo_singularity,
    }


def assert_protected_paths_clean(before: dict[str, Any], after: dict[str, Any]) -> None:
    """Assert zero unauthorized diffs or new bytecode in R2 protected paths."""
    assert before["static_files"] == after["static_files"], (
        f"Static protected file changed!\nBefore: {before['static_files']}\nAfter: {after['static_files']}"
    )
    assert before["static_dirs"] == after["static_dirs"], (
        "Protected directory (builtin/) changed!"
    )
    for d_str, b_info in before["concurrent_dirs"].items():
        a_info = after["concurrent_dirs"][d_str]
        new_pyc = a_info["pyc"] - b_info["pyc"]
        new_pycache = a_info["pycache"] - b_info["pycache"]
        assert not new_pyc, f"New .pyc files created in {d_str}: {sorted(new_pyc)}"
        assert not new_pycache, f"New __pycache__ dirs created in {d_str}: {sorted(new_pycache)}"
        # Ensure zero singularity-created files
        new_files = set(a_info["files"].keys()) - set(b_info["files"].keys())
        singularity_leaks = [f for f in new_files if "singularity" in f.lower()]
        assert not singularity_leaks, f"Singularity files leaked into {d_str}: {singularity_leaks}"
        if "neuro_suite" in d_str:
            # Verify neuro_suite itself was not modified by zoe_singularity
            changed = [
                k for k in set(b_info["files"]) | set(a_info["files"])
                if b_info["files"].get(k) != a_info["files"].get(k)
            ]
            assert not changed, f"neuro_suite files mutated during test: {changed}"

    new_mono_pyc = after["monorepo_pyc"] - before["monorepo_pyc"]
    new_mono_sing = after["monorepo_singularity"] - before["monorepo_singularity"]
    assert not new_mono_pyc, f"New .pyc files created in zoe-monorepo: {sorted(new_mono_pyc)}"
    assert not new_mono_sing, f"Singularity files leaked into zoe-monorepo: {sorted(new_mono_sing)}"


def assert_no_cache_pollution() -> None:
    """Confirm zero __pycache__, .pyc, or .pytest_cache inside tests_e2e and src."""
    for base in (PROJECT_ROOT / "tests_e2e", PROJECT_ROOT / "src"):
        if not base.exists():
            continue
        for root, dirs, files in os.walk(base):
            assert "__pycache__" not in dirs, f"Unexpected __pycache__ in {root}"
            assert ".pytest_cache" not in dirs, f"Unexpected .pytest_cache in {root}"
            pyc = [f for f in files if f.endswith(".pyc")]
            assert not pyc, f"Unexpected .pyc files in {root}: {pyc}"


def make_fault_server_snippet(
    *,
    http_ports: dict[int, tuple[int, str]] | None = None,
    tarpit_ports: list[int] | None = None,
    garbage_ports: list[int] | None = None,
    tarpit_sleep: float = 15.0,
) -> str:
    """Return inline python snippet starting fault servers inside unshare -rn and signaling readiness."""
    http_ports = http_ports or {}
    tarpit_ports = tarpit_ports or []
    garbage_ports = garbage_ports or []
    return f"""
import socket, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HTTP_CFG = {http_ports!r}
TARPITS = {tarpit_ports!r}
GARBAGE = {garbage_ports!r}

for port, (code, body) in HTTP_CFG.items():
    class H(BaseHTTPRequestHandler):
        _code = code
        _body = body.encode("utf-8")
        def do_GET(self):
            self.send_response(self._code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(self._body)))
            self.end_headers()
            self.wfile.write(self._body)
        def log_message(self, *args):
            pass
    srv = ThreadingHTTPServer(("127.0.0.1", port), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()

for port in TARPITS:
    s = socket.socket()
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    s.bind(("127.0.0.1", port))
    s.listen(8)
    def _tarpit(sock=s):
        while True:
            try:
                conn, _ = sock.accept()
                threading.Thread(target=lambda c=conn: (time.sleep({tarpit_sleep}), c.close()), daemon=True).start()
            except OSError:
                break
    threading.Thread(target=_tarpit, daemon=True).start()

for port in GARBAGE:
    s = socket.socket()
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    s.bind(("127.0.0.1", port))
    s.listen(8)
    def _garbage(sock=s):
        while True:
            try:
                conn, _ = sock.accept()
                conn.sendall(b"\\xff\\xfe\\x00GARBAGE\\n")
                conn.close()
            except OSError:
                break
    threading.Thread(target=_garbage, daemon=True).start()
"""


class FaultHTTPServer:
    """In-process ephemeral loopback fault HTTP server for controlled probe tests."""

    def __init__(self) -> None:
        self.port = free_tcp_port()
        self._server: ThreadingHTTPServer | None = None
        self._thread: threading.Thread | None = None

    def __enter__(self) -> "FaultHTTPServer":
        class Handler(BaseHTTPRequestHandler):
            def do_GET(self) -> None:
                if self.path == "/slow":
                    time.sleep(2.5)
                    body = b'{"status":"slow"}'
                    self.send_response(200)
                elif self.path == "/error":
                    body = b"internal error"
                    self.send_response(500)
                elif self.path == "/badjson":
                    body = b"{broken"
                    self.send_response(200)
                else:
                    body = b'{"status":"ok"}'
                    self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                try:
                    self.wfile.write(body)
                except BrokenPipeError:
                    pass

            def log_message(self, format: str, *args: Any) -> None:
                return

        self._server = ThreadingHTTPServer(("127.0.0.1", self.port), Handler)
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)
        self._thread.start()
        return self

    def __exit__(self, *args: Any) -> None:
        if self._server is not None:
            self._server.shutdown()
            self._server.server_close()
        if self._thread is not None:
            self._thread.join(timeout=2.0)


def run_unshare_cli_with_faults(
    cli_args: list[str],
    *,
    http_ports: dict[int, tuple[int, str]] | None = None,
    tarpit_ports: list[int] | None = None,
    garbage_ports: list[int] | None = None,
    env: dict[str, str] | None = None,
    timeout: float = 10.0,
) -> tuple[subprocess.CompletedProcess[str], float]:
    """Run zoe-singularity CLI inside unshare -rn alongside isolated fault servers."""
    require_sut_present()
    proc_env = env if env is not None else clean_subprocess_env()
    server_code = make_fault_server_snippet(
        http_ports=http_ports,
        tarpit_ports=tarpit_ports,
        garbage_ports=garbage_ports,
    )
    cli_cmd = [str(WRAPPER_BIN), *cli_args]
    driver = (
        f"{server_code}\n"
        "import subprocess, sys, time\n"
        f"t0 = time.monotonic()\n"
        f"p = subprocess.run({cli_cmd!r}, cwd={str(PROJECT_ROOT)!r}, capture_output=True, text=True)\n"
        "dt = time.monotonic() - t0\n"
        "sys.stderr.write(f'__ELAPSED__={dt:.3f}\\n')\n"
        "sys.stderr.write(p.stderr)\n"
        "sys.stdout.write(p.stdout)\n"
        "sys.exit(p.returncode)\n"
    )
    quoted = shlex.quote(driver)
    shell = f"ip link set lo up && {PYTHON_BIN} -B -c {quoted}"
    t_start = time.monotonic()
    res = subprocess.run(
        ["unshare", "-rn", "bash", "-c", shell],
        cwd=str(PROJECT_ROOT),
        env=proc_env,
        capture_output=True,
        text=True,
        timeout=timeout,
    )
    wall = time.monotonic() - t_start
    elapsed = wall
    for line in res.stderr.splitlines():
        if line.startswith("__ELAPSED__="):
            try:
                elapsed = float(line.split("=", 1)[1])
            except ValueError:
                pass
            break
    return res, elapsed
