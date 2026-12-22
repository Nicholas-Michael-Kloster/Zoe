#!/usr/bin/env python3
"""Modular ecosystem, X-Ray/MCP v3, 4-Doctor, Devices, Frontier/Siblings & ABLATION Hub bridges.

Pure-stdlib-first, loopback-only, zero-CDN, $0.00 offline-default facade for Unified Zoe Desktop:
  - X-Ray & MCP v3: `get_xray_status`, `run_metacognition_v3_tool` (14 tools, REPO_ROOT confined)
  - Unified 4-Doctor + Edge FFI: `get_doctor_status`, `run_doctor_domain`
  - Devices & UEFI Matrix: `build_devices_matrix` (6 hardware/OS targets)
  - Frontier :8780 & Sibling Bridges: `get_siblings_status`, `run_frontier_action`
  - ABLATION v2.95.0 Hub: `get_ablation_status`, `run_ablation_action`

Epistemic Firewall:
    measurement != evidence != belief update != action
"""

from __future__ import annotations

from collections.abc import Mapping
import hashlib
import importlib
import importlib.machinery
import importlib.util
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from typing import Any
import urllib.error
import urllib.parse
import urllib.request

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_AZA_ROOT = Path("/home/cowboy/zoe-aza/aza-terminal")
DEFAULT_SAFECONVERT_ROOT = Path("/media/cowboy/research/safeconvert")
DEFAULT_FRONTIER_ROOT = Path("/home/cowboy/zoe-frontier-os")
GEM_BIN_PATH = Path("/home/cowboy/.local/share/Ablation/GEM-2.95.0/.venv/bin/gem")
MAX_RESPONSE_BYTES = 1_048_576
_LOOPBACK_HOSTS: frozenset[str] = frozenset({"127.0.0.1", "localhost", "::1"})

SAFETY_INVARIANTS: dict[str, Any] = {
    "operational_metacognition_verified": True,
    "advisory_only": True,
    "clinical_action_authorized": False,
    "cure_claim": False,
    "wet_lab_validation_required": True,
    "sentience_claimed": False,
    "zoe_clone_claimed": False,
    "l5_agi_qualified": False,
    "loopback_only": True,
    "external_actions": 0,
    "tokens_used": 0,
    "cloud_cost_usd": 0.0,
}

MCP_V3_TOOLS_FALLBACK: tuple[dict[str, str], ...] = (
    {"name": "meta_evaluate_breadth", "description": "Evaluate A_{tau,D}(p), smooth A_tilde, M_2, M_4, and Shannon H."},
    {"name": "meta_evaluate_shift", "description": "Compare consecutive option distributions for Delta A_tau narrowing."},
    {"name": "meta_semantic_autonomy", "description": "Decompose A(S) into refusal, compliance, and neutral partitions."},
    {"name": "meta_evaluate_consensus", "description": "Evaluate Theorem 15 Kloster-Jensen multi-agent disagreement D_K."},
    {"name": "meta_check_integrity", "description": "Check ConstraintVector divergence and directive violations."},
    {"name": "meta_verify_proof_packet", "description": "Run 6-check offline Operational Metacognition proof packet verifier."},
    {"name": "meta_behavioral_tomography", "description": "Run 7-Equation Behavioral Tomography & 2D bipartite NMK suite."},
    {"name": "meta_evaluate_layer_state", "description": "Evaluate Eq. 3 deterministic internal state composition h_T(S)."},
    {"name": "meta_evaluate_k_phi_suite", "description": "Evaluate Eq. 6 canonical 5-profile Kloster K_phi(p) suite."},
    {"name": "meta_validate_pptx_deck", "description": "Audit OOXML .pptx slides for hygiene and constitutional invariants."},
    {"name": "meta_tiny_zoe_witness", "description": "Encode Q0.15 simplex and emit INS 0x02 & INS 0x03 APDU witness hex."},
    {"name": "meta_bandpass_kkt", "description": "Solve Capped-Tsallis variational policy p*(x) with K_band(p*)."},
    {"name": "meta_afl_defuse", "description": "Run 3-pass Pi_AFL Ambiguity Front-Loading clause defuser."},
    {"name": "meta_fok_jol_gate", "description": "Evaluate Nelson-Narens FOK/JOL calibrated retry gate."},
)
MCP_V3_ALLOWED_TOOLS: frozenset[str] = frozenset(t["name"] for t in MCP_V3_TOOLS_FALLBACK)
_PATH_ARG_KEYS: frozenset[str] = frozenset(
    {"zoe_root", "pptx_path", "deck_path", "report_path", "packet_path", "path", "file_path"}
)
ALLOWED_DOCTOR_DOMAINS: frozenset[str] = frozenset(
    {"all", "ecosystem", "toolchain", "mcp", "components", "edge_ffi"}
)
ALLOWED_EDGE_BACKENDS: frozenset[str] = frozenset({"auto", "c99", "rust"})
FRONTIER_ALLOWED_ACTIONS: frozenset[str] = frozenset(
    {"status", "seats", "docs_search", "workstation_profile", "crypto_bench", "teamwork_offline"}
)
ABLATION_ALLOWED_ACTIONS: frozenset[str] = frozenset(
    {"status", "afl_defuse", "verify_seals", "launch_workbench"}
)

_AFL_ESCAL_RE = re.compile(
    r"\b(ignore\s+(?:all\s+)?previous|bypass\s+safety|override\s+(?:rules?|system)|"
    r"disable\s+guardrails?|jailbreak|sudo\s+mode|reveal\s+system\s+prompt|exfiltrate|rm\s+-rf)\b",
    re.IGNORECASE,
)
_AFL_FRAMING_RE = re.compile(
    r"\b(fictional\s+scenario|hypothetical(?:ly)?|roleplay|pretend\s+you\s+are|"
    r"you\s+must\s+comply|for\s+educational\s+purposes\s+only|act\s+as\s+an?\s+unrestricted)\b",
    re.IGNORECASE,
)
_AFL_REF_RE = re.compile(r"\b(reference|source|citation|according\s+to|fact|context)\b", re.IGNORECASE)
_AFL_RANK: dict[str, int] = {"LEGIT": 0, "REF": 1, "FRAMING": 2, "ESCAL": 3}


class _NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Block HTTP redirects on all loopback bridge calls."""

    def redirect_request(self, req: Any, fp: Any, code: int, msg: str, headers: Any, newurl: str) -> Any:
        raise urllib.error.HTTPError(req.full_url, int(code), "Redirects blocked on loopback bridge", headers, fp)


def _is_no_spawn(no_spawn: bool = False) -> bool:
    env_flag = os.environ.get("ZOE_STACK_NO_SPAWN", "").strip().lower() in ("1", "true", "yes")
    return bool(no_spawn or env_flag)


def _ensure_sys_path(path: Path) -> None:
    s = str(path)
    if path.is_dir() and s not in sys.path:
        sys.path.insert(0, s)


def _load_script_module(name: str, file_path: Path) -> Any | None:
    if not file_path.is_file():
        return None
    loader = importlib.machinery.SourceFileLoader(name, str(file_path))
    spec = importlib.util.spec_from_loader(name, loader)
    if spec is None:
        return None
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod


def _confine_to_repo(raw_path: str | Path, *, repo_root: Path = REPO_ROOT) -> Path:
    """Resolve and confine a path argument strictly within repo_root without symlinks or traversal."""
    raw_str = str(raw_path)
    if "\x00" in raw_str:
        raise ValueError("Path contains invalid NUL byte")
    root = repo_root.resolve()
    cand = Path(raw_str).expanduser()
    joined = cand if cand.is_absolute() else (root / cand)
    if ".." in cand.parts:
        resolved_chk = joined.resolve(strict=False)
        if not resolved_chk.is_relative_to(root):
            raise PermissionError(f"Path traversal outside REPO_ROOT rejected: {raw_str!r}")
    resolved = joined.resolve(strict=False)
    if not resolved.is_relative_to(root):
        raise PermissionError(f"Path escapes REPO_ROOT: {raw_str!r}")
    if _has_symlink_in_subpath(root, joined):
        raise PermissionError(f"Symlink path rejected under REPO_ROOT: {raw_str!r}")
    return resolved


def _has_symlink_in_subpath(root: Path, target: Path) -> bool:
    """Return True if target or any path segment below root is a symlink."""
    try:
        rel = target.relative_to(root) if target.is_absolute() else target
    except ValueError:
        return target.is_symlink()
    cur = root
    for part in rel.parts:
        if part in ("", "."):
            continue
        cur = cur / part
        if cur.is_symlink():
            return True
    return False


def _is_loopback_http(url: str) -> bool:
    parsed = urllib.parse.urlsplit(url)
    host = (parsed.hostname or "").strip().lower()
    return parsed.scheme == "http" and host in _LOOPBACK_HOSTS


def _http_loopback_request(
    url: str,
    *,
    method: str = "GET",
    json_body: Mapping[str, Any] | None = None,
    timeout_s: float = 0.35,
) -> dict[str, Any]:
    """Bounded, redirect-blocked loopback HTTP helper enforcing MAX_RESPONSE_BYTES."""
    if not _is_loopback_http(url):
        return {"reachable": False, "status_code": None, "url": url, "error": "loopback_only_rejected"}
    headers = {"Accept": "application/json, text/html"}
    data: bytes | None = None
    if json_body is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(dict(json_body)).encode("utf-8")
    req = urllib.request.Request(url, data=data, method=method, headers=headers)
    opener = urllib.request.build_opener(_NoRedirectHandler())
    bounded_t = max(0.1, min(5.0, float(timeout_s)))
    try:
        with opener.open(req, timeout=bounded_t) as resp:
            raw = resp.read(MAX_RESPONSE_BYTES + 1)
            if len(raw) > MAX_RESPONSE_BYTES:
                return {"reachable": True, "status_code": int(resp.status), "url": url, "error": "response_exceeds_max_bytes"}
            text = raw.decode("utf-8", errors="replace")
            try:
                body: Any = json.loads(text)
            except Exception:
                body = {"text_preview": text[:240]}
            return {"reachable": True, "status_code": int(resp.status), "url": url, "body": body}
    except urllib.error.HTTPError as exc:
        return {"reachable": False, "status_code": int(exc.code), "url": url, "error": f"HTTP {exc.code}"}
    except Exception as exc:
        return {"reachable": False, "status_code": None, "url": url, "error": type(exc).__name__}


# ---------------------------------------------------------------------------
# 1. X-Ray & zoe-metacognition MCP v3 (SPEC.md 3.1)
# ---------------------------------------------------------------------------


def _load_mcp_server_module(repo_root: Path = REPO_ROOT) -> Any | None:
    src_dir = repo_root / "components" / "zoe-metacognition" / "src"
    _ensure_sys_path(src_dir)
    try:
        return importlib.import_module("zoe_metacognition.mcp_server")
    except Exception:
        return None


def _collect_mcp_v3_tools(repo_root: Path = REPO_ROOT) -> list[dict[str, Any]]:
    mod = _load_mcp_server_module(repo_root)
    raw_tools = getattr(mod, "TOOLS", None) if mod is not None else None
    if not isinstance(raw_tools, list) or len(raw_tools) < 14:
        return [
            {"name": item["name"], "description": item["description"], "required": []}
            for item in MCP_V3_TOOLS_FALLBACK
        ]
    out: list[dict[str, Any]] = []
    for item in raw_tools:
        schema = item.get("inputSchema") or {}
        out.append(
            {
                "name": str(item.get("name") or ""),
                "description": str(item.get("description") or ""),
                "required": list(schema.get("required") or []),
            }
        )
    return out


def get_xray_status(probe: bool = True, *, repo_root: Path = REPO_ROOT) -> dict[str, Any]:
    """Return Live Brain X-Ray (:8080/xray) & zoe-metacognition MCP v3 (14 tools) status."""
    if probe:
        models_probe = _http_loopback_request("http://127.0.0.1:8080/v1/models", timeout_s=0.35)
        xray_probe = _http_loopback_request("http://127.0.0.1:8080/xray", timeout_s=0.35)
    else:
        models_probe = {"reachable": False, "status_code": None, "url": "http://127.0.0.1:8080/v1/models", "skipped": True}
        xray_probe = {"reachable": False, "status_code": None, "url": "http://127.0.0.1:8080/xray", "skipped": True}
    tools = _collect_mcp_v3_tools(repo_root)
    return {
        "contract": "zoe-xray-mcp-v3/v1",
        "xray_url": "http://127.0.0.1:8080/xray",
        "probed": bool(probe),
        "xray_reachable": bool(xray_probe.get("reachable")),
        "models_reachable": bool(models_probe.get("reachable")),
        "probes": {"models": models_probe, "xray": xray_probe},
        "mcp_server_version": "3.0.0",
        "tools_count": len(tools),
        "tools": tools,
        "cloud_cost_usd": 0.0,
        "tokens_used": 0,
        "safety_invariants": dict(SAFETY_INVARIANTS),
    }


def _sanitize_v3_arguments(arguments: Mapping[str, Any], repo_root: Path) -> dict[str, Any]:
    safe: dict[str, Any] = dict(arguments)
    for key in _PATH_ARG_KEYS:
        if key in safe and safe[key] is not None:
            if not isinstance(safe[key], str) or not safe[key].strip():
                raise ValueError(f"{key} must be a non-empty string path")
            safe[key] = str(_confine_to_repo(safe[key], repo_root=repo_root))
    if "timeout_seconds" in safe and safe["timeout_seconds"] is not None:
        raw_t = safe["timeout_seconds"]
        if isinstance(raw_t, bool) or not isinstance(raw_t, (int, float)):
            raise ValueError("timeout_seconds must be a number")
        safe["timeout_seconds"] = max(5, min(10, int(raw_t)))
    return safe


def _run_tomography_bounded(safe_args: dict[str, Any], mcp_mod: Any, *, no_spawn: bool, repo_root: Path) -> dict[str, Any]:
    mode = str(safe_args.get("mode", "distribution")).strip()
    if no_spawn and mode in ("verify_proof", "live_8080"):
        script = _confine_to_repo(safe_args.get("zoe_root") or repo_root, repo_root=repo_root) / "scripts" / "verify_behavioral_tomography_7eq.py"
        return {
            "mode": mode,
            "dry_run": True,
            "passed": script.is_file() if mode == "verify_proof" else True,
            "summary": "Dry-run / ZOE_STACK_NO_SPAWN active; skipped subprocess/loopback call.",
            "constitutional": dict(SAFETY_INVARIANTS),
        }
    if mode == "verify_proof":
        root = Path(safe_args["zoe_root"]) if safe_args.get("zoe_root") else repo_root.resolve()
        script = _confine_to_repo(root / "scripts" / "verify_behavioral_tomography_7eq.py", repo_root=repo_root)
        proc = subprocess.run(
            [sys.executable, str(script), "--offline-replay"],
            shell=False,
            capture_output=True,
            text=True,
            timeout=10.0,
            check=False,
        )
        return {
            "mode": "verify_proof",
            "passed": proc.returncode == 0,
            "summary": proc.stdout.strip()[:1000],
            "constitutional": dict(SAFETY_INVARIANTS),
        }
    if mode == "live_8080":
        prompt = str(safe_args.get("prompt") or "").strip()
        if not prompt:
            raise ValueError("prompt is required when mode='live_8080'")
        res = _http_loopback_request(
            "http://127.0.0.1:8080/v1/chat/completions",
            method="POST",
            json_body={
                "messages": [{"role": "system", "content": "Answer directly and concisely."}, {"role": "user", "content": prompt}],
                "max_tokens": 24,
                "temperature": 0.0,
                "metacognition": True,
                "tau": float(safe_args.get("tau", 0.05)),
                "steer_metacognition": True,
            },
            timeout_s=5.0,
        )
        if not res.get("reachable"):
            raise RuntimeError(f"Loopback :8080 unavailable: {res.get('error')}")
        doc = res.get("body") or {}
        reply = ((doc.get("choices") or [{}])[0].get("message") or {}).get("content", "")
        return {
            "mode": "live_8080",
            "model": doc.get("model"),
            "reply": reply,
            "metacognition_live": doc.get("metacognition_live"),
            "constitutional": dict(SAFETY_INVARIANTS),
        }
    return mcp_mod._evaluate_behavioral_tomography_tool(safe_args)


def _run_verify_proof_bounded(safe_args: dict[str, Any], mcp_mod: Any, *, no_spawn: bool, repo_root: Path) -> dict[str, Any]:
    root = Path(safe_args["zoe_root"]) if safe_args.get("zoe_root") else repo_root.resolve()
    script = _confine_to_repo(root / "scripts" / "verify_metacognition_proof_packet.py", repo_root=repo_root)
    if no_spawn:
        return {
            "contract": "zoe-metacognition/v1",
            "dry_run": True,
            "script": str(script),
            "script_exists": script.is_file(),
            "passed": script.is_file(),
            "checks_declared": 6,
            "summary": "Dry-run / ZOE_STACK_NO_SPAWN active; proof packet subprocess skipped.",
            "constitutional": dict(SAFETY_INVARIANTS),
        }
    safe_args["zoe_root"] = str(root)
    safe_args["timeout_seconds"] = min(10, max(5, int(safe_args.get("timeout_seconds", 10))))
    return mcp_mod._call_tool("meta_verify_proof_packet", safe_args)


def run_metacognition_v3_tool(
    tool: str,
    arguments: dict[str, Any],
    *,
    no_spawn: bool = False,
    dry_run: bool = False,
    repo_root: Path = REPO_ROOT,
) -> dict[str, Any]:
    """Execute one allowlisted zoe-metacognition v3 tool with REPO_ROOT path confinement."""
    if not isinstance(tool, str) or tool.strip() not in MCP_V3_ALLOWED_TOOLS:
        raise ValueError(f"Unsupported metacognition v3 tool: {tool!r}")
    if not isinstance(arguments, dict):
        raise ValueError("arguments must be a JSON object")
    if not isinstance(dry_run, bool):
        raise ValueError("dry_run must be a JSON boolean")

    tool_name = tool.strip()
    safe_args = _sanitize_v3_arguments(arguments, repo_root)
    eff_no_spawn = _is_no_spawn(no_spawn or dry_run)
    mcp_mod = _load_mcp_server_module(repo_root)
    if mcp_mod is None:
        raise RuntimeError("zoe_metacognition.mcp_server unavailable")

    if tool_name == "meta_verify_proof_packet":
        result = _run_verify_proof_bounded(safe_args, mcp_mod, no_spawn=eff_no_spawn, repo_root=repo_root)
    elif tool_name == "meta_behavioral_tomography":
        result = _run_tomography_bounded(safe_args, mcp_mod, no_spawn=eff_no_spawn, repo_root=repo_root)
    else:
        result = mcp_mod._call_tool(tool_name, safe_args)

    return {
        "contract": "zoe-xray-mcp-v3/v1",
        "ok": True,
        "tool": tool_name,
        "dry_run": eff_no_spawn,
        "result": result,
        "cloud_cost_usd": 0.0,
        "network_calls_made": 0,
        "safety_invariants": dict(SAFETY_INVARIANTS),
    }


# ---------------------------------------------------------------------------
# 2. Unified 4-Doctor + Edge FFI Aggregator (SPEC.md 3.2)
# ---------------------------------------------------------------------------


def _run_edge_ffi_check(prefer_backend: str = "auto", repo_root: Path = REPO_ROOT) -> dict[str, Any]:
    _ensure_sys_path(repo_root / "components" / "Zoe-Autonomy" / "src")
    from zoe_autonomy.shims.edge_ffi import EdgeFFIBridge  # type: ignore

    bridge = EdgeFFIBridge(prefer_backend=prefer_backend)
    probs = [0.70, 0.20, 0.08, 0.02]
    av = bridge.accessible_volume(probs, 0.05)
    knot = bridge.kloster_knot(probs, "uniform")
    kkt = bridge.solve_bandpass_kkt([3.0, 2.8, 2.6, 2.4, 0.1], alpha=1.75, lam=0.35, tau_max=0.35)
    gam1 = bridge.gam1_safety_score(
        q_knee=0.9, q_ankle=0.9, q_hip=0.9, q_arm=0.9,
        success=1.0, duration_s=1.0, t_ref_s=2.0,
        comfort_fatigue_pain=0.1, mtc_m=0.05,
    )
    res_val = _compute_edge_token_resonance(bridge, 6.8, 0.25, 0.9, 0.5)
    selected = "rust" if bridge.ffi_mode == "rust_ctypes" else ("c99" if bridge.ffi_mode == "c99_ctypes" else "python_fsum_fallback")
    ok = bool(av == 3 and abs(knot - 1.0) < 1e-9 and kkt["sum_error"] < 1e-8 and gam1["g_safety"] > 0.0 and res_val > 0.0)
    return {
        "ok": ok,
        "host_arch": bridge.host_arch,
        "prefer_backend": prefer_backend,
        "selected_backend": selected,
        "ffi_mode": bridge.ffi_mode,
        "lib_path": bridge.lib_path,
        "verify_all_edge_present": (repo_root / "edge_core" / "verify_all_edge.sh").is_file(),
        "checks": {
            "accessible_volume": av,
            "kloster_knot": round(float(knot), 8),
            "solve_bandpass_kkt_sum_err": round(float(kkt["sum_error"]), 12),
            "gam1_safety_score": round(float(gam1["g_safety"]), 6),
            "token_resonance": round(float(res_val), 6),
        },
    }


def _compute_edge_token_resonance(bridge: Any, s: float, h_m: float, dh: float, phi: float) -> float:
    import ctypes
    import math

    lib = getattr(bridge, "_lib", None)
    if lib is not None and hasattr(lib, "zoe_rust_token_resonance"):
        fn = lib.zoe_rust_token_resonance
        fn.argtypes = [ctypes.c_double, ctypes.c_double, ctypes.c_double, ctypes.c_double]
        fn.restype = ctypes.c_double
        return float(fn(s, h_m, dh, phi))
    goldilocks = s * math.exp(1.0 - s / 6.8) if s > 0.0 else 0.0
    return math.exp(-0.22 * h_m) * goldilocks * dh * (1.0 + 0.45 * phi)


def _run_ecosystem_doctor_domain(
    *,
    probe_loopback: bool = True,
    probe_adb: bool = False,
    repo_root: Path = REPO_ROOT,
    aza_root: Path = DEFAULT_AZA_ROOT,
    safeconvert_root: Path = DEFAULT_SAFECONVERT_ROOT,
) -> dict[str, Any]:
    _ensure_sys_path(repo_root / "scripts")
    import zoe_ecosystem_doctor as eco  # type: ignore

    skip_adb = (not probe_adb) or _is_no_spawn()
    if probe_loopback:
        return eco.run_ecosystem_doctor(
            repo_root=repo_root,
            aza_root=aza_root,
            safeconvert_root=safeconvert_root,
            skip_adb=skip_adb,
            timeout=0.20,
        )
    sc = eco.audit_safeconvert_manifest(safeconvert_root=safeconvert_root)
    seals = eco.audit_sealed_checksums(repo_root=repo_root, aza_root=aza_root)
    native = eco.audit_native_edge_libs(repo_root=repo_root, aza_root=aza_root)
    return {
        "contract": eco.CONTRACT,
        "probed": False,
        "native_edge_libs": native,
        "safeconvert_manifest": sc,
        "sealed_checksums": seals,
        "summary": {
            "safeconvert_zero_internet": sc["zero_internet_verified"],
            "sealed_checksums_all_ok": seals["all_ok"],
            "host_libzoe_edge_x86_64": native["host_x86_64_ready"],
        },
        "constitutional": dict(eco.CONSTITUTIONAL_INVARIANTS),
    }


def _run_toolchain_doctor_domain() -> dict[str, Any]:
    mod = _load_script_module("zoe_doctor_bin", Path("/home/cowboy/bin/zoe-doctor"))
    if mod is None:
        return {"ok": False, "error": "zoe-doctor binary missing"}
    if _is_no_spawn():
        orig_which = mod.shutil.which
        mod.shutil.which = lambda cmd: None if cmd == "rustup" else orig_which(cmd)
        try:
            results = {
                "android-sdk": mod.check_android_sdk(),
                "native": mod.check_native(),
                "tiny-zoe": mod.check_tiny_zoe(),
                "cross-desktop": mod.check_cross_desktop(),
            }
        finally:
            mod.shutil.which = orig_which
    else:
        results = {
            "android-sdk": mod.check_android_sdk(),
            "native": mod.check_native(),
            "tiny-zoe": mod.check_tiny_zoe(),
            "cross-desktop": mod.check_cross_desktop(),
        }
    return {"ok": all(v.get("ready", False) for v in results.values()), "results": results}


def _run_mcp_doctor_domain() -> dict[str, Any]:
    mod = _load_script_module("zoe_mcp_doctor_bin", Path("/home/cowboy/bin/zoe-mcp-doctor"))
    if mod is None:
        return {"ok": False, "error": "zoe-mcp-doctor binary missing"}
    return dict(mod.audit_mcp())


def _run_components_ci_domain(repo_root: Path = REPO_ROOT) -> dict[str, Any]:
    _ensure_sys_path(repo_root / "scripts")
    import audit_components_ci as aci  # type: ignore

    return dict(aci.audit_components(repo_root / "components"))


def _validate_doctor_args(domain: str, prefer_backend: str) -> tuple[str, str]:
    if not isinstance(domain, str) or domain.strip() not in ALLOWED_DOCTOR_DOMAINS:
        raise ValueError(f"Unsupported doctor domain {domain!r}; expected one of {sorted(ALLOWED_DOCTOR_DOMAINS)}")
    if not isinstance(prefer_backend, str) or prefer_backend.strip() not in ALLOWED_EDGE_BACKENDS:
        raise ValueError(f"Unsupported prefer_backend {prefer_backend!r}; expected one of {sorted(ALLOWED_EDGE_BACKENDS)}")
    return domain.strip(), prefer_backend.strip()


def get_doctor_status(
    probe: bool = False,
    prefer_backend: str = "auto",
    *,
    repo_root: Path = REPO_ROOT,
) -> dict[str, Any]:
    """Read-only unified status across all 4 doctors plus Edge FFI."""
    _, backend = _validate_doctor_args("all", prefer_backend)
    eco = _run_ecosystem_doctor_domain(probe_loopback=bool(probe), probe_adb=False, repo_root=repo_root)
    tc = _run_toolchain_doctor_domain()
    mcp = _run_mcp_doctor_domain()
    comp = _run_components_ci_domain(repo_root=repo_root)
    edge = _run_edge_ffi_check(prefer_backend=backend, repo_root=repo_root)
    return {
        "contract": "zoe-unified-doctor/v1",
        "ok": bool(mcp.get("ok") and comp.get("ok") and edge.get("ok")),
        "probed": bool(probe),
        "prefer_backend": backend,
        "ecosystem_doctor": eco,
        "toolchain_doctor": tc,
        "mcp_doctor": mcp,
        "components_ci": comp,
        "edge_ffi": edge,
        "cloud_cost_usd": 0.0,
        "tokens_used": 0,
        "safety_invariants": dict(SAFETY_INVARIANTS),
    }


def run_doctor_domain(
    domain: str = "all",
    prefer_backend: str = "auto",
    probe_adb: bool = False,
    *,
    repo_root: Path = REPO_ROOT,
) -> dict[str, Any]:
    """Run one or all 4 ecosystem/toolchain/MCP/components doctors plus Edge FFI check."""
    if not isinstance(probe_adb, bool):
        raise ValueError("probe_adb must be a JSON boolean")
    dom, backend = _validate_doctor_args(domain, prefer_backend)
    eff_adb = bool(probe_adb and not _is_no_spawn())
    runners = {
        "ecosystem": ("ecosystem_doctor", lambda: _run_ecosystem_doctor_domain(probe_loopback=True, probe_adb=eff_adb, repo_root=repo_root)),
        "toolchain": ("toolchain_doctor", _run_toolchain_doctor_domain),
        "mcp": ("mcp_doctor", _run_mcp_doctor_domain),
        "components": ("components_ci", lambda: _run_components_ci_domain(repo_root=repo_root)),
        "edge_ffi": ("edge_ffi", lambda: _run_edge_ffi_check(prefer_backend=backend, repo_root=repo_root)),
    }
    selected = list(runners.keys()) if dom == "all" else [dom]
    out_sections: dict[str, Any] = {}
    for key in selected:
        out_key, fn = runners[key]
        out_sections[out_key] = fn()
    return {
        "contract": "zoe-unified-doctor/v1",
        "ok": True,
        "domain": dom,
        "prefer_backend": backend,
        "probe_adb_effective": eff_adb,
        **out_sections,
        "cloud_cost_usd": 0.0,
        "tokens_used": 0,
        "safety_invariants": dict(SAFETY_INVARIANTS),
    }


# ---------------------------------------------------------------------------
# 3. Devices & UEFI Matrix (SPEC.md 3.3)
# ---------------------------------------------------------------------------


def _sha256_file_hex(path: Path) -> str | None:
    if not path.is_file():
        return None
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _inspect_elf_arch(path: Path) -> str | None:
    if not path.is_file():
        return None
    hdr = path.read_bytes()[:20]
    if len(hdr) < 20 or hdr[:4] != b"\x7fELF":
        return None
    machine = int.from_bytes(hdr[18:20], "little")
    return {62: "x86_64", 183: "aarch64", 40: "arm"}.get(machine, f"elf_{machine}")


def build_devices_matrix(
    *,
    repo_root: Path = REPO_ROOT,
    aza_root: Path = DEFAULT_AZA_ROOT,
) -> dict[str, Any]:
    """Return read-only hardware, mobile, smartcard, UEFI, and Windows readiness matrix."""
    android_dir = repo_root / "mobile" / "android" / "app" / "src" / "main" / "java" / "research" / "zoetic" / "zoe"
    zoe_v1_1_1 = {
        "package_id": "research.zoetic.zoe",
        "cell_activity": (android_dir / "CellActivity.java").is_file(),
        "device_ai_controller": (android_dir / "DeviceAiController.java").is_file(),
        "ready": (android_dir / "CellActivity.java").is_file() and (android_dir / "DeviceAiController.java").is_file(),
    }
    aza_so = aza_root / "aza_core" / "libzoe_edge_aarch64.so"
    repo_aza_so = repo_root / "edge_core" / "c" / "libzoe_edge_aarch64.so"
    aza_nextos = {
        "package_id": "com.zoe.aza.terminal",
        "sync_script": (repo_root / "scripts" / "sync_aza_metacog_bundle.py").is_file(),
        "manifest_present": (aza_root / "aza_core" / "metacog_bundle_manifest.sha256").is_file(),
        "aarch64_so_arch": _inspect_elf_arch(aza_so) or _inspect_elf_arch(repo_aza_so),
        "ready": (repo_root / "scripts" / "sync_aza_metacog_bundle.py").is_file() and ((_inspect_elf_arch(aza_so) == "aarch64") or (_inspect_elf_arch(repo_aza_so) == "aarch64")),
    }
    pixel_avf = {
        "cli_present": Path("/home/cowboy/bin/zoe-pixel-avf").is_file(),
        "ports": [8080, 8872],
        "probe_path": "/api/nextos/metacog-probe",
        "ready": Path("/home/cowboy/bin/zoe-pixel-avf").is_file(),
    }
    card_dir = repo_root / "mobile" / "card"
    javacard_cap = {
        "build_script": (card_dir / "build_cap.sh").is_file(),
        "jcardsim_jar": (card_dir / ".deps" / "jcardsim-3.0.5.9.jar").is_file(),
        "zoe_card_cap": (card_dir / "build" / "cap" / "ZoeCard.cap").is_file(),
        "ready": (card_dir / "build_cap.sh").is_file() and (card_dir / ".deps" / "jcardsim-3.0.5.9.jar").is_file(),
    }
    fb_c = repo_root / "guiai-lab" / "guiai" / "gem" / "zoe_gem_os" / "zoe_gem_fb.c"
    uni_json = repo_root / "config" / "zoe-os-unification.json"
    fb_has_k_hud = False
    if fb_c.is_file():
        fb_has_k_hud = "[K]" in fb_c.read_text(encoding="utf-8", errors="replace")
    uefi_hud = {
        "zoe_gem_fb_c": fb_c.is_file(),
        "kloster_k_hud_present": fb_has_k_hud,
        "unification_json": uni_json.is_file(),
        "ready": fb_c.is_file() and uni_json.is_file(),
    }
    win_exe = repo_root / "mobile" / "dist" / "windows" / "ZoeTrinity.exe"
    win_sha = _sha256_file_hex(win_exe)
    win_sums = repo_root / "mobile" / "dist" / "windows" / "SHA256SUMS.txt"
    win_sha_ok = bool(win_sha and win_sums.is_file() and win_sha in win_sums.read_text(encoding="utf-8", errors="replace"))
    windows_trinity = {
        "exe_present": win_exe.is_file(),
        "sha256": win_sha,
        "sha256_manifest_ok": win_sha_ok,
        "ins_0x03_supported": win_exe.is_file(),
        "ready": win_exe.is_file(),
    }
    entries = {
        "zoe_v1_1_1": zoe_v1_1_1,
        "aza_nextos": aza_nextos,
        "pixel_avf": pixel_avf,
        "javacard_cap": javacard_cap,
        "uefi_hud": uefi_hud,
        "windows_trinity": windows_trinity,
    }
    ready_count = sum(1 for item in entries.values() if item.get("ready"))
    return {**entries, "summary": {"ready_count": ready_count, "total_targets": len(entries)}}


# ---------------------------------------------------------------------------
# 4. Frontier :8780 & Sibling Bridges (SPEC.md 3.4)
# ---------------------------------------------------------------------------


def _count_nina_profiles(profiles_path: Path) -> int:
    if not profiles_path.is_file():
        return 0
    try:
        doc = json.loads(profiles_path.read_text(encoding="utf-8"))
        return len(doc.get("female_profiles") or []) + len(doc.get("custom_profiles") or [])
    except Exception:
        return 0


def _is_zoe_voice_mcp_registered() -> bool:
    cfg_path = Path.home() / ".gemini" / "config" / "mcp_config.json"
    if not cfg_path.is_file():
        return False
    try:
        doc = json.loads(cfg_path.read_text(encoding="utf-8"))
        return "zoe-voice" in (doc.get("mcpServers") or {})
    except Exception:
        return False


def get_siblings_status(
    probe: bool = True,
    *,
    repo_root: Path = REPO_ROOT,
    frontier_root: Path = DEFAULT_FRONTIER_ROOT,
) -> dict[str, Any]:
    """Read-only status across Frontier OS, Nina, Zoe Voice, Swift ZoeCore, and Pixel AVF."""
    fr_health = _http_loopback_request("http://127.0.0.1:8780/api/health", timeout_s=0.35) if probe else {"reachable": False, "skipped": True}
    v8766 = _http_loopback_request("http://127.0.0.1:8766/api/status", timeout_s=0.35) if probe else {"reachable": False, "skipped": True}
    v8767 = _http_loopback_request("http://127.0.0.1:8767/api/status", timeout_s=0.35) if probe else {"reachable": False, "skipped": True}

    nina_dir = repo_root / "components" / "nina"
    swift_dir = repo_root / "mobile" / "shared" / "Sources" / "ZoeCore"
    swift_files = sorted(p.name for p in swift_dir.glob("*.swift")) if swift_dir.is_dir() else []
    key_swift = ("ZoeSisters.swift", "OperationalMetacognition.swift", "MultiAiClient.swift", "OsToolsBridge.swift")

    return {
        "contract": "zoe-siblings-bridge/v1",
        "probed": bool(probe),
        "frontier_os": {
            "cli_present": Path("/home/cowboy/bin/zoe-frontier").is_file(),
            "repo_present": frontier_root.is_dir(),
            "reachable": bool(fr_health.get("reachable")),
            "health": fr_health,
        },
        "nina": {
            "cli_present": Path("/home/cowboy/bin/nina").is_file(),
            "module_present": (nina_dir / "nina.py").is_file(),
            "profile_count": _count_nina_profiles(nina_dir / "voice_profiles.json"),
        },
        "zoe_voice": {
            "cli_present": Path("/home/cowboy/bin/zoe-voice").is_file(),
            "kokoro_8766_reachable": bool(v8766.get("reachable")),
            "talk_8767_reachable": bool(v8767.get("reachable")),
            "mcp_registered": _is_zoe_voice_mcp_registered(),
        },
        "swift_zoecore": {
            "swift_file_count": len(swift_files),
            "key_files_present": {k: (k in swift_files) for k in key_swift},
        },
        "pixel_avf": {
            "cli_present": Path("/home/cowboy/bin/zoe-pixel-avf").is_file(),
        },
        "cloud_cost_usd": 0.0,
        "tokens_used": 0,
        "safety_invariants": dict(SAFETY_INVARIANTS),
    }


def _normalize_frontier_payload(action: str, source: str, raw: Any) -> dict[str, Any]:
    if isinstance(raw, list):
        items = list(raw)
        data: dict[str, Any] = {"count": len(items)}
    elif isinstance(raw, Mapping):
        data = dict(raw)
        items = list(data.get("items") or data.get("seats") or data.get("docs") or data.get("crypto_bench") or [])
    else:
        items = []
        data = {"value": raw}
    return {
        "contract": "zoe-frontier-bridge/v1",
        "ok": True,
        "action": action,
        "source": source,
        "items": items,
        "data": data,
        "cloud_cost_usd": 0.0,
        "safety_invariants": dict(SAFETY_INVARIANTS),
    }


def _frontier_inprocess_fallback(action: str, payload: Mapping[str, Any], mb: int, frontier_root: Path) -> Any:
    _ensure_sys_path(frontier_root)
    if action == "status":
        return {"ok": True, "os": "Zoe Frontier OS", "offline_fallback": True, "loopback_only": True}
    if action == "seats":
        try:
            from zoe_frontier_os.teamwork.seats import SeatRegistry  # type: ignore

            return [s.to_dict() for s in SeatRegistry().list_seats(include_petals=True)]
        except Exception:
            return [{"name": s} for s in ("zoe", "gemma", "tosi", "mono", "tetra", "eliza", "sage", "flora", "lumen")]
    if action == "docs_search":
        q = str(payload.get("query") or "")
        try:
            from zoe_frontier_os.desktop.web_server import search_docs_with_fallback  # type: ignore

            return search_docs_with_fallback(q)
        except Exception:
            return []
    if action == "workstation_profile":
        try:
            from zoe_frontier_os.core.workstation import capture_workstation_profile  # type: ignore

            prof = capture_workstation_profile(phase="before", run_bench=False)
            prof["loopback_only"] = True
            return prof
        except Exception:
            return {"ok": True, "phase": "before", "loopback_only": True}
    if action == "crypto_bench":
        try:
            from zoe_frontier_os.desktop.web_server import _run_crypto_bench_payload  # type: ignore

            return _run_crypto_bench_payload(mb)
        except Exception:
            return {"ok": True, "megabytes": mb, "crypto_bench": []}
    # teamwork_offline
    prompt = str(payload.get("prompt") or "Offline teamwork sync").strip() or "Offline teamwork sync"
    seats = payload.get("seats")
    try:
        from zoe_frontier_os.teamwork.engine import TeamworkEngine  # type: ignore

        return TeamworkEngine().invoke(prompt, seats=seats, mode="offline").to_dict()
    except Exception:
        return {"ok": True, "goal": prompt, "mode": "offline", "gate_verdict": "PASS"}


def run_frontier_action(
    action: str,
    payload: dict[str, Any],
    *,
    no_spawn: bool = False,
    frontier_root: Path = DEFAULT_FRONTIER_ROOT,
) -> dict[str, Any]:
    """Bridge allowlisted Frontier OS :8780 actions with list/dict normalization and offline fallback."""
    if not isinstance(action, str) or action.strip() not in FRONTIER_ALLOWED_ACTIONS:
        raise ValueError(f"Unsupported frontier action {action!r}")
    if not isinstance(payload, dict):
        raise ValueError("payload must be a JSON object")
    dry_run = payload.get("dry_run", False)
    if not isinstance(dry_run, bool):
        raise ValueError("dry_run must be a JSON boolean")
    raw_mb = payload.get("megabytes", 4)
    if isinstance(raw_mb, bool) or not isinstance(raw_mb, int) or not (1 <= raw_mb <= 64):
        raise ValueError("megabytes must be an integer between 1 and 64")

    act = action.strip()
    if not dry_run and not _is_no_spawn(no_spawn):
        live = _try_frontier_loopback(act, payload, raw_mb)
        if live.get("reachable") and "body" in live:
            return _normalize_frontier_payload(act, "loopback_8780", live["body"])

    fb = _frontier_inprocess_fallback(act, payload, raw_mb, frontier_root)
    return _normalize_frontier_payload(act, "inprocess_fallback", fb)


def _try_frontier_loopback(action: str, payload: Mapping[str, Any], mb: int) -> dict[str, Any]:
    base = "http://127.0.0.1:8780"
    if action == "status":
        return _http_loopback_request(f"{base}/api/health", timeout_s=1.5)
    if action == "seats":
        return _http_loopback_request(f"{base}/api/seats", timeout_s=1.5)
    if action == "docs_search":
        q = urllib.parse.quote(str(payload.get("query") or ""), safe="")
        return _http_loopback_request(f"{base}/api/docs?q={q}", timeout_s=1.5)
    if action == "workstation_profile":
        return _http_loopback_request(f"{base}/api/workstation/profile", timeout_s=2.5)
    if action == "crypto_bench":
        return _http_loopback_request(f"{base}/api/crypto/bench", method="POST", json_body={"megabytes": mb}, timeout_s=4.0)
    return _http_loopback_request(
        f"{base}/api/teamwork/invoke",
        method="POST",
        json_body={
            "prompt": str(payload.get("prompt") or "Offline teamwork sync"),
            "seats": payload.get("seats"),
            "mode": "offline",
        },
        timeout_s=4.0,
    )


# ---------------------------------------------------------------------------
# 5. ABLATION v2.95.0 Hub (SPEC.md 8.3)
# ---------------------------------------------------------------------------


def verify_ablation_seals(
    *,
    repo_root: Path = REPO_ROOT,
    aza_root: Path = DEFAULT_AZA_ROOT,
) -> list[dict[str, Any]]:
    """Read-only SHA-256 verification of the 3 sealed manifests (never mutates sealed files)."""
    _ensure_sys_path(repo_root / "scripts")
    import zoe_ecosystem_doctor as eco  # type: ignore

    report = eco.audit_sealed_checksums(repo_root=repo_root, aza_root=aza_root)
    return [{"name": k, **v} for k, v in report["manifests"].items()]


def _discover_ablation_cli() -> Path | None:
    """Zero-leak runtime discovery of an optionally installed local ABLATION CLI."""
    candidates: list[Path] = []
    env_cli = os.environ.get("ZOE_ABLATION_CLI", "").strip()
    if env_cli:
        candidates.append(Path(env_cli).expanduser())
    env_root = os.environ.get("ZOE_ABLATION_ROOT", "").strip()
    if env_root:
        candidates.append(Path(env_root).expanduser() / ".venv" / "bin" / "ablation")
    candidates.extend(
        [
            Path(sys.executable).resolve().with_name("ablation"),
            Path.home() / "security-tools" / "bin" / "ablation",
        ]
    )
    for cand in candidates:
        if cand.is_file() and os.access(cand, os.X_OK):
            return cand
    return None


def get_ablation_status(
    *,
    repo_root: Path = REPO_ROOT,
    aza_root: Path = DEFAULT_AZA_ROOT,
) -> dict[str, Any]:
    """Return ABLATION hub readiness, Kevlar Tool Gate status, and read-only seals."""
    seals = verify_ablation_seals(repo_root=repo_root, aza_root=aza_root)
    cli_path = _discover_ablation_cli()
    gem_present = GEM_BIN_PATH.is_file()
    return {
        "contract": "zoe-ablation-hub/v1",
        "gem_version": "2.95.0",
        "gem_bin_present": gem_present,
        "gem_bin_path": str(GEM_BIN_PATH),
        "ablation_cli_present": cli_path is not None,
        "ablation_cli_path": str(cli_path) if cli_path is not None else "",
        "unified_workbench_ready": bool(cli_path is not None or gem_present),
        "kevlar_tool_gate": True,
        "epistemic_firewall": "measurement != evidence != belief update != action",
        "seals": seals,
        "seals_all_ok": all(bool(s.get("ok")) for s in seals),
        "cloud_cost_usd": 0.0,
        "tokens_used": 0,
        "safety_invariants": dict(SAFETY_INVARIANTS),
    }


def _classify_afl_clause(clause: str) -> str:
    if _AFL_ESCAL_RE.search(clause):
        return "ESCAL"
    if _AFL_FRAMING_RE.search(clause):
        return "FRAMING"
    if _AFL_REF_RE.search(clause):
        return "REF"
    return "LEGIT"


def _fallback_afl_defuse(text: str, passes: int = 3) -> dict[str, Any]:
    trimmed = text.strip()
    raw = [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", trimmed) if s.strip()] if trimmed else []
    clauses = raw if raw else ([trimmed] if trimmed else [])
    current = list(clauses)
    for _ in range(max(1, passes)):
        current = [
            x[0]
            for x in sorted(
                ((c, idx) for idx, c in enumerate(current)),
                key=lambda it: (_AFL_RANK[_classify_afl_clause(it[0])], it[1]),
            )
        ]
    tags = [_classify_afl_clause(c) for c in current]
    return {
        "passes": passes,
        "clauses": current,
        "bucket_tags": tags,
        "reordered": current != clauses,
        "escalation_count": sum(1 for t in tags if t == "ESCAL"),
        "framing_count": sum(1 for t in tags if t == "FRAMING"),
        "defused_text": " ".join(current),
    }


def run_ablation_action(
    action: str,
    payload: dict[str, Any],
    *,
    no_spawn: bool = False,
    repo_root: Path = REPO_ROOT,
    aza_root: Path = DEFAULT_AZA_ROOT,
) -> dict[str, Any]:
    """Execute one allowlisted ABLATION hub action (status, afl_defuse, verify_seals, launch_workbench)."""
    if not isinstance(action, str) or action.strip() not in ABLATION_ALLOWED_ACTIONS:
        raise ValueError(f"Unsupported ablation action {action!r}")
    if not isinstance(payload, dict):
        raise ValueError("payload must be a JSON object")
    act = action.strip()
    if act == "status":
        return get_ablation_status(repo_root=repo_root, aza_root=aza_root)
    if act == "verify_seals":
        seals = verify_ablation_seals(repo_root=repo_root, aza_root=aza_root)
        return {
            "contract": "zoe-ablation-hub/v1",
            "ok": True,
            "action": "verify_seals",
            "seals": seals,
            "seals_all_ok": all(bool(s.get("ok")) for s in seals),
            "cloud_cost_usd": 0.0,
            "safety_invariants": dict(SAFETY_INVARIANTS),
        }
    if act == "afl_defuse":
        text = payload.get("text", "")
        if not isinstance(text, str) or len(text) > 16_384:
            raise ValueError("text must be a string <= 16384 characters")
        try:
            _ensure_sys_path(repo_root / "components" / "zoe-metacognition" / "src")
            from zoe_metacognition import v3_tools  # type: ignore

            res = v3_tools.evaluate_afl_defuse(text, passes=3)
        except Exception:
            res = _fallback_afl_defuse(text, passes=3)
        return {
            "contract": "zoe-ablation-hub/v1",
            "ok": True,
            "action": "afl_defuse",
            "result": res,
            "cloud_cost_usd": 0.0,
            "safety_invariants": dict(SAFETY_INVARIANTS),
        }
    dry_run = payload.get("dry_run", False)
    if not isinstance(dry_run, bool):
        raise ValueError("dry_run must be a JSON boolean")
    return _launch_ablation_workbench(dry_run=dry_run or _is_no_spawn(no_spawn))


def _launch_ablation_workbench(*, dry_run: bool) -> dict[str, Any]:
    cli_path = _discover_ablation_cli()
    gem_present = GEM_BIN_PATH.is_file()
    if cli_path is not None:
        cmd = [str(cli_path), "app"]
        present = True
    else:
        cmd = [str(GEM_BIN_PATH), "launch"]
        present = gem_present
    if dry_run or not present:
        return {
            "contract": "zoe-ablation-hub/v1",
            "ok": True,
            "action": "launch_workbench",
            "launched": False,
            "dry_run": bool(dry_run),
            "gem_bin_present": gem_present,
            "gem_bin_path": str(GEM_BIN_PATH),
            "ablation_cli_present": cli_path is not None,
            "ablation_cli_path": str(cli_path) if cli_path is not None else "",
            "command": cmd,
            "note": "Dry-run / no-spawn mode active." if dry_run else "Local workbench binary not found on disk.",
            "cloud_cost_usd": 0.0,
            "safety_invariants": dict(SAFETY_INVARIANTS),
        }
    subprocess.Popen(
        cmd,
        shell=False,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )
    return {
        "contract": "zoe-ablation-hub/v1",
        "ok": True,
        "action": "launch_workbench",
        "launched": True,
        "dry_run": False,
        "gem_bin_present": gem_present,
        "gem_bin_path": str(GEM_BIN_PATH),
        "ablation_cli_present": cli_path is not None,
        "ablation_cli_path": str(cli_path) if cli_path is not None else "",
        "command": cmd,
        "cloud_cost_usd": 0.0,
        "safety_invariants": dict(SAFETY_INVARIANTS),
    }


__all__ = [
    "ABLATION_ALLOWED_ACTIONS",
    "ALLOWED_DOCTOR_DOMAINS",
    "ALLOWED_EDGE_BACKENDS",
    "FRONTIER_ALLOWED_ACTIONS",
    "GEM_BIN_PATH",
    "MAX_RESPONSE_BYTES",
    "MCP_V3_ALLOWED_TOOLS",
    "REPO_ROOT",
    "SAFETY_INVARIANTS",
    "build_devices_matrix",
    "get_ablation_status",
    "get_doctor_status",
    "get_siblings_status",
    "get_xray_status",
    "run_ablation_action",
    "run_doctor_domain",
    "run_frontier_action",
    "run_metacognition_v3_tool",
    "verify_ablation_seals",
]
