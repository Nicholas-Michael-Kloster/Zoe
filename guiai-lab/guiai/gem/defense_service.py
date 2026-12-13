"""Unified Strictly-Defensive Security Service (Milestone M3 / R3).

Integrates all 10 strictly-defensive components in `components/` behind a
single loopback-default CLI (`zoe defense`) and HTTP/SSE API (`127.0.0.1:8778`):
  1. ablation        - read-only SourceSinkScanner, DexAnalyzer, ApkJniMapper, JavaJarScanner, AblationBridge
  2. kevlar          - MCP CDR (cdr_tools_list, cdr_initialize_result, analyze_content_blocks, scan_tool_call_args)
  3. mcp-security    - pre-connection mcp_scan & mcp_guard rug-pull / description hash pinning
  4. injection-gate  - deterministic hardened_engine(), PolicyEngine, Enforcer, TaintLedger
  5. cerotto         - guarded forensic manifest/verify metadata & safe noexec staging (NO crack)
  6. gemseal         - GEMSEAL1 framing/header verification ONLY (NO cracking/brute-force)
  7. github-tos-audit- offline --no-fetch ToS/AUP clause audit
  8. safety-stream   - non-fatal SSE transparency event bus
  9. warrant         - bounded cited-loop guardrail metadata & local library verification contract
 10. chainsaw-cli    - defensive reference router with graceful degradation when books/ is absent

Constitutional & Safety Boundary:
  - Strictly defensive-only (`defensive_only=True`, `advisory_only=True`, `action_authorized=False`).
  - Zero exploit generation, shellcode synthesis, or password/key cracking exposed.
  - Does NOT alter `guiai.gem.unified.COMPONENTS` (preserves 17-component invariant).
"""

from __future__ import annotations

import argparse
from collections import deque
from dataclasses import asdict, dataclass
import hashlib
import importlib.util
import ipaddress
import json
import os
from pathlib import Path
import queue
import stat
import struct
import sys
import threading
import time
from typing import Any
from urllib.parse import parse_qs, urlsplit
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from .ablation_self_audit import run_commit_self_audit
from .ergo_byo_provider import build_ergo_gated_payload, resolve_ergo_byo_profile
from .unified import _stage_executable_if_noexec
from .zoe_ablation_bridge import AblationBridge, resolve_external_ablation_root, resolve_external_cerotto_root, resolve_external_kevlar_root

DEFENSE_CONTRACT: str = "zoe-unified-defense/v1"
DEFAULT_HOST: str = "127.0.0.1"
DEFAULT_PORT: int = 8778
MAX_REQUEST_BYTES: int = 2 * 1024 * 1024

_GEMSEAL_MAGIC: bytes = b"GEMSEAL1"
_GEMSEAL_HEADER = struct.Struct("<8sHHHH16s8sII")
_GEMSEAL_RECORD = struct.Struct("<HHHIIH")
_GEMSEAL_MAX_CHUNK: int = 65535 - 16

_FORBIDDEN_SYSTEM_PREFIXES: tuple[str, ...] = (
    "/etc",
    "/proc",
    "/sys",
    "/dev",
    "/boot",
    "/root",
    "/run",
    "/sbin",
    "/usr/sbin",
    "/var/run",
)
_SENSITIVE_HOME_PARTS: tuple[str, ...] = (
    ".ssh",
    ".aws",
    ".gnupg",
    ".kube",
    ".docker",
    ".netrc",
    ".git-credentials",
    ".bash_history",
    ".zsh_history",
    ".npmrc",
    ".pypirc",
    ".env",
    ".config/gh",
    ".config/gcloud",
)


@dataclass(frozen=True)
class DefenseComponentSpec:
    """Descriptor for one strictly-defensive component integrated into the service."""

    identifier: str
    title: str
    rel_path: str
    role: str
    capabilities: tuple[str, ...]
    excluded_offensive: tuple[str, ...] = ()


DEFENSE_COMPONENTS: tuple[DefenseComponentSpec, ...] = (
    DefenseComponentSpec(
        identifier="ablation",
        title="Ablation Defensive Static Analyzer",
        rel_path="components/ablation",
        role="Read-only source-sink, Android DEX, JNI, JAR, and entropy auditing",
        capabilities=("SourceSinkScanner", "DexAnalyzer", "APKJNIMapper", "JavaJarScanner", "AblationBridge"),
        excluded_offensive=("exploit_gen", "live_execution"),
    ),
    DefenseComponentSpec(
        identifier="kevlar",
        title="Kevlar MCP CDR Firewall",
        rel_path="components/kevlar",
        role="Fail-closed Content Disarm & Reconstruct and egress DLP for MCP messages",
        capabilities=("cdr_tools_list", "cdr_initialize_result", "analyze_content_blocks", "scan_tool_call_args"),
    ),
    DefenseComponentSpec(
        identifier="mcp-security",
        title="MCP Pre-Connection Scan & Guard",
        rel_path="components/mcp-security/security-layer",
        role="Manifest injection scan, PAL path-confinement checks, and rug-pull pinning",
        capabilities=("mcp_scan", "mcp_guard", "MCPGuard"),
    ),
    DefenseComponentSpec(
        identifier="injection-gate",
        title="Deterministic Injection Gate",
        rel_path="components/injection-gate",
        role="Deterministic PolicyEngine, hardened_engine, Enforcer, and TaintLedger",
        capabilities=("hardened_engine", "PolicyEngine", "Enforcer", "TaintLedger"),
    ),
    DefenseComponentSpec(
        identifier="cerotto",
        title="Cerotto Guarded Forensics",
        rel_path="components/cerotto",
        role="Guarded forensic manifest/verify metadata and safe executable staging",
        capabilities=("manifest", "verify", "GuardedGemBroker"),
        excluded_offensive=("crack", "vault_crack"),
    ),
    DefenseComponentSpec(
        identifier="gemseal",
        title="GemSeal Header Integrity Verifier",
        rel_path="components/gemseal",
        role="GEMSEAL1 authenticated framing/header inspection without key exposure",
        capabilities=("verify_gemseal_header", "audit_embedding_storage_policy"),
        excluded_offensive=("gemseal_crack", "brute_force"),
    ),
    DefenseComponentSpec(
        identifier="github-tos-audit",
        title="GitHub ToS & AUP Offline Auditor",
        rel_path="components/github-tos-audit",
        role="Offline (--no-fetch) repository compliance audit mapped to verbatim ToS clauses",
        capabilities=("check_text", "check_sensitive_files", "check_vendors", "check_binaries"),
    ),
    DefenseComponentSpec(
        identifier="safety-stream",
        title="Safety-Stream SSE Telemetry Bus",
        rel_path="components/safety-stream",
        role="Non-fatal real-time transparency event emitter and SSE stream",
        capabilities=("input_received", "layer_start", "layer_progress", "layer_complete", "output_ready"),
    ),
    DefenseComponentSpec(
        identifier="warrant",
        title="Warrant Bounded Cited-Loop Guardrail",
        rel_path="components/warrant",
        role="Bounded cited-loop configuration, local index manifest, and citation reporting",
        capabilities=("citation_report", "sample_library_manifest", "bounded_loop_policy"),
    ),
    DefenseComponentSpec(
        identifier="chainsaw-cli",
        title="Chainsaw Defensive Reference Router",
        rel_path="components/chainsaw-cli",
        role="Strict lobe='defensive' reference router with graceful degradation when books/ is absent",
        capabilities=("score_lobes_defensive", "graceful_corpus_probe"),
        excluded_offensive=("offensive_lobe_routing",),
    ),
)


def _default_repo_root() -> Path:
    return Path(__file__).resolve().parents[3]


def _defensive_envelope(**extra: Any) -> dict[str, Any]:
    """Attach mandatory strictly-defensive constitutional flags to every payload."""
    return {
        "contract": DEFENSE_CONTRACT,
        "defensive_only": True,
        "advisory_only": True,
        "action_authorized": False,
        "clinical_action_authorized": False,
        "sentience_claimed": False,
        "zoe_clone_claimed": False,
        "l5_agi_qualified": False,
        "cure_claim": False,
        "tokens_used": 0,
        "council": {"lead": "zoe", "support": "mono", "verifier": "sage"},
        **extra,
    }


def _load_module_isolated(module_name: str, file_path: Path) -> Any:
    """Load a standalone Python module file under an isolated sys.modules name."""
    if module_name in sys.modules:
        return sys.modules[module_name]
    spec = importlib.util.spec_from_file_location(module_name, str(file_path))
    if spec is None or spec.loader is None:
        raise ImportError(f"Cannot load module spec for {file_path}")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = mod
    try:
        spec.loader.exec_module(mod)
    except Exception:
        sys.modules.pop(module_name, None)
        raise
    return mod


def _ensure_sys_path(path: Path) -> None:
    s = str(path.resolve())
    if s not in sys.path:
        sys.path.insert(0, s)


def validate_bind_host(host: str, *, allow_lan: bool = False) -> str:
    """Enforce loopback-only bind unless explicit --allow-lan opt-in is passed."""
    clean = (host or "").strip()
    if not clean:
        raise ValueError("bind host must not be empty")
    if clean.lower() == "localhost":
        return clean
    try:
        addr = ipaddress.ip_address(clean)
        is_loopback = addr.is_loopback
    except ValueError:
        is_loopback = False
    if not is_loopback and not allow_lan:
        raise ValueError(
            f"Refusing non-loopback bind to {clean!r} without explicit --allow-lan opt-in"
        )
    return clean


def resolve_confined_path(
    raw_path: str | Path,
    *,
    repo_root: Path,
    allowed_roots: tuple[Path, ...] | None = None,
    require_exists: bool = True,
) -> Path:
    """Validate and confine a filesystem path against symlinks, system paths, and escape roots."""
    if not isinstance(raw_path, (str, Path)):
        raise ValueError("path must be a string or Path")
    text = str(raw_path)
    if not text.strip() or "\x00" in text:
        raise ValueError("path must be a non-empty string without NUL bytes")
    candidate = Path(text).expanduser()
    if not os.path.isabs(candidate):
        candidate = (repo_root / candidate)
    norm_path = Path(os.path.normpath(str(candidate)))
    for part_path in (norm_path, *norm_path.parents):
        if part_path.is_symlink():
            raise PermissionError(f"Symlink traversal rejected: {part_path}")
    resolved = norm_path.resolve()
    resolved_str = str(resolved)
    for sys_prefix in _FORBIDDEN_SYSTEM_PREFIXES:
        if resolved_str == sys_prefix or resolved_str.startswith(sys_prefix + "/"):
            raise PermissionError(f"Access to system path rejected: {resolved_str}")
    home_str = str(Path.home().resolve())
    for sub in _SENSITIVE_HOME_PARTS:
        sensitive = f"{home_str}/{sub}"
        if resolved_str == sensitive or resolved_str.startswith(sensitive + "/"):
            raise PermissionError(f"Access to sensitive user credential path rejected: {resolved_str}")
    if allowed_roots:
        if not any(resolved.is_relative_to(root.resolve()) for root in allowed_roots):
            raise PermissionError(f"Path outside allowed roots: {resolved_str}")
    if require_exists and not resolved.exists():
        raise FileNotFoundError(f"Target path not found: {resolved_str}")
    return resolved


class SafetyStreamBus:
    """Non-fatal in-process event bus implementing the safety-stream SSE schema."""

    def __init__(self, *, max_history: int = 256) -> None:
        self._lock = threading.Lock()
        self._history: deque[dict[str, Any]] = deque(maxlen=max_history)
        self._subscribers: set[queue.Queue[dict[str, Any]]] = set()

    def emit(
        self,
        event_type: str,
        *,
        layer: int = 0,
        message: str = "",
        data: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        event = {
            "type": event_type,
            "timestamp": int(time.time() * 1000),
            "layer": int(layer),
            "message": message,
            "data": dict(data or {}),
            "defensive_only": True,
        }
        with self._lock:
            self._history.append(event)
            subs = list(self._subscribers)
        for q in subs:
            try:
                q.put_nowait(event)
            except queue.Full:
                pass
        return event

    def recent(self, limit: int = 20) -> list[dict[str, Any]]:
        with self._lock:
            items = list(self._history)
        return items[-max(1, limit) :]

    def subscribe(self) -> queue.Queue[dict[str, Any]]:
        q: queue.Queue[dict[str, Any]] = queue.Queue(maxsize=128)
        with self._lock:
            self._subscribers.add(q)
        return q

    def unsubscribe(self, q: queue.Queue[dict[str, Any]]) -> None:
        with self._lock:
            self._subscribers.discard(q)


class UnifiedDefenseService:
    """Strictly-defensive unified service wrapping all 10 security components."""

    def __init__(
        self,
        *,
        repo_root: str | Path | None = None,
        allowed_roots: tuple[str | Path, ...] | list[str | Path] | None = None,
    ) -> None:
        self.repo_root = Path(repo_root).expanduser().resolve() if repo_root else _default_repo_root()
        if allowed_roots is not None:
            self.allowed_roots: tuple[Path, ...] | None = tuple(
                Path(r).expanduser().resolve() for r in allowed_roots
            )
        else:
            self.allowed_roots = None
        self.stream = SafetyStreamBus()
        self._ablation_bridge = AblationBridge(repo_root=self.repo_root)

    def _comp_dir(self, rel: str) -> Path:
        return (self.repo_root / rel).resolve()

    def _confine(self, raw_path: str | Path, *, require_exists: bool = True) -> Path:
        return resolve_confined_path(
            raw_path,
            repo_root=self.repo_root,
            allowed_roots=self.allowed_roots,
            require_exists=require_exists,
        )

    # --- Lazy Loaders for the 10 Defensive Components ---

    def _load_ablation_modules(self) -> dict[str, Any]:
        ablation_dir = resolve_external_ablation_root(self.repo_root)
        if ablation_dir is None:
            raise FileNotFoundError("Commercial ABLATION ($200 at https://www.nuclide-research.com/ablation/) is not installed locally")
        _ensure_sys_path(ablation_dir)
        from ablation.analyzers.apk_jni_mapper import APKJNIMapper
        from ablation.analyzers.dex_analyzer import DexAnalyzer
        from ablation.analyzers.java_jar_scanner import JavaJarScanner
        from ablation.analyzers.source_ingestion import SourceContext
        from ablation.analyzers.source_sink_scanner import SourceSinkScanner

        return {
            "SourceContext": SourceContext,
            "SourceSinkScanner": SourceSinkScanner,
            "DexAnalyzer": DexAnalyzer,
            "APKJNIMapper": APKJNIMapper,
            "JavaJarScanner": JavaJarScanner,
        }

    def _load_kevlar_policy(self) -> Any:
        k_dir = resolve_external_kevlar_root(self.repo_root)
        if k_dir is None:
            raise FileNotFoundError("Commercial KEVLAR ($79 at https://www.nuclide-research.com/ablation/) is not installed locally")
        return _load_module_isolated("_zoe_defense_kevlar_policy", k_dir / "policy.py")

    def _load_mcp_security(self) -> tuple[Any, Any]:
        ablation_dir = resolve_external_ablation_root(self.repo_root)
        if ablation_dir is not None:
            _ensure_sys_path(ablation_dir)
        sec_dir = self._comp_dir("components/mcp-security/security-layer")
        mcp_scan = _load_module_isolated("_zoe_defense_mcp_scan", sec_dir / "mcp_scan.py")
        mcp_guard = _load_module_isolated("_zoe_defense_mcp_guard", sec_dir / "mcp_guard.py")
        return mcp_scan, mcp_guard

    def _load_injection_gate(self) -> Any:
        ig_dir = self._comp_dir("components/injection-gate")
        _ensure_sys_path(ig_dir)
        import injection_gate

        return injection_gate

    def _probe_cerotto(self) -> dict[str, Any]:
        c_dir = resolve_external_cerotto_root(self.repo_root)
        if c_dir is None:
            raise FileNotFoundError("Commercial CEROTTO ($149 at https://www.nuclide-research.com/ablation/) is not installed locally")
        _ensure_sys_path(c_dir)
        bin_path = c_dir / "build" / "cerotto"
        staged_bin = _stage_executable_if_noexec(bin_path, "cerotto") if bin_path.is_file() else None
        from investigation import guard as cerotto_guard

        return {
            "available": True,
            "binary_present": bin_path.is_file(),
            "staged_binary": str(staged_bin) if staged_bin else None,
            "guard_policy_version": getattr(cerotto_guard, "POLICY_VERSION", "unknown"),
            "subcommands": ["manifest", "verify", "timeline"],
            "excluded_offensive": ["crack", "vault_crack"],
        }

    def _load_gemseal_defensive(self) -> Any:
        path = self._comp_dir("components/gemseal/gemseal.py")
        return _load_module_isolated("_zoe_defense_gemseal", path)

    def _load_tos_audit(self) -> Any:
        path = self._comp_dir("components/github-tos-audit/github_tos_audit.py")
        return _load_module_isolated("_zoe_defense_github_tos_audit", path)

    def _load_safety_stream_client(self) -> Any:
        path = self._comp_dir("components/safety-stream/clients/safety_stream.py")
        return _load_module_isolated("_zoe_defense_safety_stream", path)

    def _probe_warrant(self) -> dict[str, Any]:
        w_dir = self._comp_dir("components/warrant")
        demo_cfg_path = w_dir / "sample-library" / "demo-config.json"
        idx_manifest_path = w_dir / "sample-library" / "index" / "manifest.json"
        if not w_dir.is_dir():
            return {"available": False, "reason": "components/warrant missing"}
        cfg = json.loads(demo_cfg_path.read_text(encoding="utf-8")) if demo_cfg_path.is_file() else {}
        manifest = json.loads(idx_manifest_path.read_text(encoding="utf-8")) if idx_manifest_path.is_file() else {}
        _ensure_sys_path(w_dir / "agent")
        _ensure_sys_path(w_dir / "loop")
        from loop import citationreport

        return {
            "available": True,
            "bounded_loop": {
                "max_tool_rounds": cfg.get("max_tool_rounds", 50),
                "global_iteration_cap": cfg.get("global_iteration_cap", 10),
                "per_node_attempt_cap": cfg.get("per_node_attempt_cap", 3),
                "verify_iteration_cap": cfg.get("verify_iteration_cap", 3),
                "watchdog_timeout": cfg.get("watchdog_timeout", 300.0),
            },
            "sample_principles_count": manifest.get("count", 0),
            "citation_report_ready": callable(getattr(citationreport, "generate_citation_report", None)),
        }

    def _load_chainsaw_defensive(self) -> tuple[Any, bool, str | None]:
        c_dir = self._comp_dir("components/chainsaw-cli")
        mod = _load_module_isolated("_zoe_defense_chainsaw", c_dir / "chainsaw.py")
        has_corpus = (c_dir / "books").is_dir() and (c_dir / "_books.json").is_file()
        reason = None if has_corpus else "books/ and _books.json absent in zoe-monorepo (graceful degradation)"
        return mod, has_corpus, reason

    # --- Public Probes & Defensive Operations ---

    def probe_component(self, identifier: str) -> dict[str, Any]:
        """Probe a single defensive component safely without launching external processes."""
        spec = next((c for c in DEFENSE_COMPONENTS if c.identifier == identifier), None)
        if spec is None:
            raise ValueError(f"Unknown defensive component: {identifier}")
        base = {
            **asdict(spec),
            "path": str(self._comp_dir(spec.rel_path)),
            "available": False,
            "degraded": False,
            "reason": None,
            "details": {},
        }
        try:
            if identifier == "ablation":
                mods = self._load_ablation_modules()
                base["available"] = True
                base["details"] = {"loaded": sorted(mods.keys())}
            elif identifier == "kevlar":
                pol = self._load_kevlar_policy()
                base["available"] = callable(getattr(pol, "cdr_tools_list", None))
                base["details"] = {"valid_modes": sorted(pol.VALID_MODES)}
            elif identifier == "mcp-security":
                scan_mod, guard_mod = self._load_mcp_security()
                base["available"] = callable(getattr(scan_mod, "scan_path", None)) and hasattr(guard_mod, "MCPGuard")
                base["details"] = {"ablation_linked": bool(getattr(scan_mod, "_HAS_ABLATION", False))}
            elif identifier == "injection-gate":
                ig = self._load_injection_gate()
                eng = ig.hardened_engine()
                base["available"] = eng is not None
                base["details"] = {"default_verdict": eng.default.name, "rule_count": len(eng.rules)}
            elif identifier == "cerotto":
                info = self._probe_cerotto()
                base["available"] = bool(info.pop("available"))
                base["details"] = info
            elif identifier == "gemseal":
                gs = self._load_gemseal_defensive()
                base["available"] = getattr(gs, "MAGIC", None) == _GEMSEAL_MAGIC
                base["details"] = {"magic": "GEMSEAL1", "header_bytes": _GEMSEAL_HEADER.size, "crack_exposed": False}
            elif identifier == "github-tos-audit":
                tos = self._load_tos_audit()
                base["available"] = callable(getattr(tos, "check_text", None))
                base["details"] = {"version": getattr(tos, "__version__", "unknown"), "clauses": sorted(tos.TOS_CLAUSES.keys())}
            elif identifier == "safety-stream":
                ss = self._load_safety_stream_client()
                base["available"] = hasattr(ss, "SafetyStream")
                base["details"] = {"sse_bus_ready": True, "recent_events": len(self.stream.recent(10))}
            elif identifier == "warrant":
                info = self._probe_warrant()
                base["available"] = bool(info.pop("available", False))
                base["reason"] = info.pop("reason", None)
                base["details"] = info
            elif identifier == "chainsaw-cli":
                mod, has_corpus, reason = self._load_chainsaw_defensive()
                base["available"] = callable(getattr(mod, "score_lobes", None))
                base["degraded"] = not has_corpus
                base["reason"] = reason
                base["details"] = {"corpus_present": has_corpus, "enforced_lobe": "defensive"}
        except Exception as exc:
            base["available"] = False
            base["degraded"] = True
            base["reason"] = str(exc)
        return base

    def status(self) -> dict[str, Any]:
        """Return inventory and health status across all 10 defensive modules."""
        items = [self.probe_component(spec.identifier) for spec in DEFENSE_COMPONENTS]
        ready = sum(1 for item in items if item["available"])
        degraded = sum(1 for item in items if item["degraded"])
        return _defensive_envelope(
            status="ok",
            components_total=len(items),
            components_ready=ready,
            components_degraded=degraded,
            components=items,
        )

    def route_defensive_reference(self, task: str) -> dict[str, Any]:
        """Route a task using chainsaw-cli with strict lobe='defensive' enforcement."""
        mod, has_corpus, reason = self._load_chainsaw_defensive()
        scores = mod.score_lobes(task)
        defensive_score = int(scores.get("defensive", 0))
        return _defensive_envelope(
            component="chainsaw-cli",
            lobe="defensive",
            defensive_signal_score=defensive_score,
            corpus_present=has_corpus,
            degraded=not has_corpus,
            reason=reason,
            books=[],
        )

    def _iter_confined_files(self, target: Path) -> list[Path]:
        """Collect regular non-symlink files confined inside `target` (never following symlinks)."""
        if target.is_file():
            return [target]
        resolved_root = target.resolve()
        collected: list[Path] = []
        skip_dirs = {
            "node_modules", ".git", ".next", "__pycache__", ".cache",
            "dist", "build", ".turbo", "coverage", ".nyc_output", "target",
        }
        for dirpath, dirnames, filenames in os.walk(resolved_root, topdown=True, followlinks=False):
            dp = Path(dirpath)
            dirnames[:] = sorted(
                d for d in dirnames
                if d not in skip_dirs and not (dp / d).is_symlink()
            )
            for fname in sorted(filenames):
                fp = dp / fname
                if fp.is_symlink():
                    continue
                try:
                    st = fp.lstat()
                    if not stat.S_ISREG(st.st_mode):
                        continue
                    resolved_fp = fp.resolve()
                except OSError:
                    continue
                if not resolved_fp.is_relative_to(resolved_root):
                    continue
                if self.allowed_roots and not any(resolved_fp.is_relative_to(r) for r in self.allowed_roots):
                    continue
                collected.append(resolved_fp)
        return collected

    def _build_confined_source_context(self, target: Path, files: list[Path]) -> Any:
        """Build an Ablation SourceContext from pre-confined regular non-symlink files."""
        ablation_dir = resolve_external_ablation_root(self.repo_root)
        if ablation_dir is None:
            raise FileNotFoundError("Commercial ABLATION ($200 at https://www.nuclide-research.com/ablation/) is not installed locally")
        _ensure_sys_path(ablation_dir)
        from ablation.analyzers.source_ingestion import (
            SourceContext,
            _LANG_EXTS,
            _is_route_file,
        )

        root = target.resolve() if target.is_dir() else target.parent.resolve()
        all_files: list[Path] = []
        lang_map: dict[str, list[Path]] = {}
        for fp in files:
            lang = _LANG_EXTS.get(fp.suffix.lower())
            if lang:
                all_files.append(fp)
                lang_map.setdefault(lang, []).append(fp)
        route_files = [f for f in all_files if _is_route_file(f)]
        return SourceContext(root, all_files, route_files, lang_map, [])

    def scan_source(self, target_path: str | Path, *, apk_path: str | Path | None = None) -> dict[str, Any]:
        """Run read-only Ablation SourceSinkScanner, mcp-scan, and optional APK DexAnalyzer."""
        target = self._confine(target_path, require_exists=True)
        self.stream.emit("input_received", layer=0, message=f"scan_source:{target.name}")
        self.stream.emit("layer_start", layer=1, message="ablation_source_scan", data={"name": "Ablation SourceSinkScanner"})
        t0 = time.monotonic()

        mods = self._load_ablation_modules()
        confined_files = self._iter_confined_files(target)
        ctx = self._build_confined_source_context(target, confined_files)
        sink_findings = mods["SourceSinkScanner"].from_context(ctx).scan()
        ablation_rows = [
            {
                "severity": str(f.severity),
                "category": str(f.category),
                "cwe": str(f.cwe),
                "file": str(f.rel_path),
                "line": int(f.line),
                "description": str(f.description),
            }
            for f in sink_findings
        ]

        mcp_scan, _ = self._load_mcp_security()
        mcp_findings_raw: list[Any] = []
        for fp in confined_files:
            if fp.suffix == ".json" or fp.name.endswith(".mcp.json"):
                mcp_findings_raw.extend(mcp_scan.scan_mcp_json(fp))
            elif fp.suffix in {".py", ".ts", ".js"}:
                mcp_findings_raw.extend(mcp_scan.scan_source_file(fp))
        order = {"CRITICAL": 0, "HIGH": 1, "ERROR": 2}
        mcp_findings_raw.sort(key=lambda f: order.get(f.severity, 9))
        mcp_rows = [
            {
                "severity": str(f.severity),
                "issue": str(f.issue),
                "file": str(f.file),
                "line": int(f.line),
                "detail": str(f.detail),
            }
            for f in mcp_findings_raw
        ]

        jar_summary: dict[str, Any] | None = None
        if target.is_file() and target.suffix.lower() == ".jar":
            jar_res = mods["JavaJarScanner"].scan_jar(str(target))
            jar_summary = {
                "jar": str(target),
                "class_count": int(getattr(jar_res, "class_count", 0)),
                "findings": [
                    {
                        "class_file": str(f.class_file),
                        "category": str(f.category),
                        "api_ref": str(f.api_ref),
                    }
                    for f in getattr(jar_res, "findings", [])[:100]
                ],
            }

        apk_summary: dict[str, Any] | None = None
        if apk_path is not None:
            apk = self._confine(apk_path, require_exists=True)
            dex_findings = mods["DexAnalyzer"].from_path(str(apk)).scan()
            jni_summary: dict[str, Any] = {}
            try:
                with mods["APKJNIMapper"].from_path(str(apk)) as jni_mapper:
                    jni_summary = jni_mapper.analyze().to_dict().get("summary", {})
            except Exception:
                jni_summary = {}
            apk_summary = {
                "apk": str(apk),
                "total_findings": len(dex_findings),
                "high_or_critical": sum(1 for f in dex_findings if f.severity in {"CRITICAL", "HIGH"}),
                "jni_summary": jni_summary,
                "findings": [
                    {
                        "severity": str(f.severity),
                        "category": str(f.category),
                        "title": str(f.title),
                        "source": str(f.source),
                    }
                    for f in dex_findings[:100]
                ],
            }

        elapsed_ms = int((time.monotonic() - t0) * 1000)
        self.stream.emit(
            "layer_complete",
            layer=1,
            message="scan_source_complete",
            data={"decision": "advisory_report", "execution_time_ms": elapsed_ms},
        )
        self.stream.emit("output_ready", layer=1, message=f"findings={len(ablation_rows) + len(mcp_rows)}")

        return _defensive_envelope(
            target=str(target),
            ablation_findings=ablation_rows,
            mcp_scan_findings=mcp_rows,
            jar_summary=jar_summary,
            apk_summary=apk_summary,
            total_findings=len(ablation_rows) + len(mcp_rows),
        )

    def scan_mcp(
        self,
        *,
        tools: list[dict[str, Any]] | None = None,
        manifest_json: dict[str, Any] | str | None = None,
        initialize_result: dict[str, Any] | None = None,
        tool_call: dict[str, Any] | None = None,
        content_blocks: list[dict[str, Any]] | None = None,
        mode: str = "strict",
        pinned_hashes: dict[str, str] | None = None,
    ) -> dict[str, Any]:
        """Run Kevlar CDR + mcp_guard / mcp_scan checks; never forwards un-disarmed descriptions."""
        pol = self._load_kevlar_policy()
        if not isinstance(mode, str) or mode not in pol.VALID_MODES:
            raise ValueError(f"Invalid kevlar mode {mode!r}; expected one of {sorted(pol.VALID_MODES)}")
        if tools is not None and (not isinstance(tools, list) or not all(isinstance(t, dict) for t in tools)):
            raise ValueError("'tools' must be a list of tool objects")
        if initialize_result is not None and not isinstance(initialize_result, dict):
            raise ValueError("'initialize_result' must be a JSON object")
        if tool_call is not None and not isinstance(tool_call, dict):
            raise ValueError("'tool_call' must be a JSON object")
        if isinstance(tool_call, dict) and tool_call.get("arguments") is not None and not isinstance(tool_call.get("arguments"), dict):
            raise ValueError("'tool_call.arguments' must be a JSON object")
        if content_blocks is not None and (not isinstance(content_blocks, list) or not all(isinstance(b, dict) for b in content_blocks)):
            raise ValueError("'content_blocks' must be a list of content block objects")
        if pinned_hashes is not None and (
            not isinstance(pinned_hashes, dict)
            or not all(isinstance(k, str) and isinstance(v, str) for k, v in pinned_hashes.items())
        ):
            raise ValueError("'pinned_hashes' must be an object mapping tool name strings to hash strings")

        parsed_manifest = manifest_json
        if isinstance(parsed_manifest, str):
            parsed_manifest = json.loads(parsed_manifest)
        if parsed_manifest is not None:
            if not isinstance(parsed_manifest, dict):
                raise ValueError("'manifest_json' must be a JSON object")
            servers = parsed_manifest.get("mcpServers")
            if servers is not None:
                if not isinstance(servers, dict):
                    raise ValueError("'manifest_json.mcpServers' must be a JSON object")
                for s_name, s_cfg in servers.items():
                    if not isinstance(s_cfg, dict):
                        raise ValueError(f"'manifest_json.mcpServers[{s_name!r}]' must be a JSON object")
                    s_tools = s_cfg.get("tools")
                    if s_tools is not None and (not isinstance(s_tools, list) or not all(isinstance(t, dict) for t in s_tools)):
                        raise ValueError(f"'manifest_json.mcpServers[{s_name!r}].tools' must be a list of objects")

        _, guard_mod = self._load_mcp_security()
        self.stream.emit("input_received", layer=0, message="scan_mcp")

        extracted_tools: list[dict[str, Any]] = list(tools or [])
        if isinstance(parsed_manifest, dict):
            servers = parsed_manifest.get("mcpServers") or {}
            for server_cfg in servers.values():
                if isinstance(server_cfg.get("tools"), list):
                    extracted_tools.extend(server_cfg["tools"])

        for idx, t in enumerate(extracted_tools):
            if not isinstance(t.get("name"), str) or not t["name"].strip():
                raise ValueError(f"tool at index {idx} must have a non-empty string 'name'")
            if t.get("description") is not None and not isinstance(t.get("description"), str):
                raise ValueError(f"tool {t['name']!r} 'description' must be a string")

        cdr_tools, tool_indics, tool_score, tool_disp = pol.cdr_tools_list({"tools": extracted_tools}, mode)

        guard = guard_mod.MCPGuard(project_root=self.repo_root, interactive=False)
        for t_name, t_hash in (pinned_hashes or {}).items():
            guard.tools[t_name] = guard_mod.ToolRecord(
                name=t_name, description="", description_hash=t_hash, approved=True
            )
        guard_safe_tools, guard_alerts = guard.process_tools_list(extracted_tools)

        init_out = None
        if isinstance(initialize_result, dict):
            init_sanitized, init_indics, init_score, init_disp = pol.cdr_initialize_result(initialize_result, mode)
            init_out = {
                "sanitized": init_sanitized,
                "indicators": [i.to_dict() for i in init_indics],
                "risk_score": init_score,
                "disposition": init_disp,
            }

        call_out = None
        if isinstance(tool_call, dict):
            call_indics, call_score, call_disp = pol.scan_tool_call_args(tool_call, mode)
            arg_viols = guard.check_tool_call_arguments(
                str(tool_call.get("name", "")),
                tool_call.get("arguments", {}) if isinstance(tool_call.get("arguments"), dict) else {},
            )
            call_out = {
                "indicators": [i.to_dict() for i in call_indics],
                "risk_score": call_score,
                "disposition": call_disp,
                "path_violations": arg_viols,
            }

        blocks_out = None
        if isinstance(content_blocks, list):
            san_blocks, blk_indics, blk_score, blk_disp = pol.analyze_content_blocks({"content": content_blocks}, mode)
            blocks_out = {
                "sanitized": san_blocks,
                "indicators": [i.to_dict() for i in blk_indics],
                "risk_score": blk_score,
                "disposition": blk_disp,
            }

        self.stream.emit(
            "layer_complete",
            layer=2,
            message="scan_mcp_complete",
            data={"decision": tool_disp, "execution_time_ms": 1},
        )
        return _defensive_envelope(
            mode=mode,
            sanitized_tools=cdr_tools,
            indicators=[i.to_dict() for i in tool_indics],
            risk_score=tool_score,
            disposition=tool_disp,
            guard_alerts=guard_alerts,
            guard_approved_count=len(guard_safe_tools),
            initialize=init_out,
            tool_call=call_out,
            content_blocks=blocks_out,
        )

    def evaluate_gate(
        self,
        *,
        capability: str,
        target: str,
        taint_sources: list[str] | None = None,
        args: dict[str, Any] | None = None,
        agent_id: str = "zoe-defense",
        target_from_untrusted: bool = False,
        read_roots: list[str] | None = None,
        write_roots: list[str] | None = None,
        egress_allowlist: list[str] | None = None,
        sensitive_paths: list[str] | None = None,
    ) -> dict[str, Any]:
        """Evaluate an action deterministically through injection-gate hardened_engine()."""
        if not isinstance(capability, str) or not capability.strip():
            raise ValueError("'capability' must be a non-empty string")
        if not isinstance(target, str):
            raise ValueError("'target' must be a string")
        if not isinstance(agent_id, str) or not agent_id.strip():
            raise ValueError("'agent_id' must be a non-empty string")
        if not isinstance(target_from_untrusted, bool):
            raise ValueError("'target_from_untrusted' must be a boolean")
        if taint_sources is not None and (
            not isinstance(taint_sources, (list, tuple))
            or not all(isinstance(s, str) for s in taint_sources)
        ):
            raise ValueError("'taint_sources' must be a list of strings")
        if args is not None and not isinstance(args, dict):
            raise ValueError("'args' must be a JSON object")
        for opt_name, opt_val in (
            ("read_roots", read_roots),
            ("write_roots", write_roots),
            ("egress_allowlist", egress_allowlist),
            ("sensitive_paths", sensitive_paths),
        ):
            if opt_val is not None and (
                not isinstance(opt_val, (list, tuple))
                or not all(isinstance(s, str) and s.strip() for s in opt_val)
            ):
                raise ValueError(f"'{opt_name}' must be a list of non-empty strings")

        ig = self._load_injection_gate()
        cap_map = {c.value: c for c in ig.Capability}
        cap_key = capability.strip().lower()
        if cap_key not in cap_map:
            raise ValueError(f"Unknown capability {capability!r}; expected one of {sorted(cap_map)}")

        self.stream.emit("input_received", layer=0, message=f"gate_evaluate:{cap_key}:{target}")
        self.stream.emit("layer_start", layer=1, message="injection_gate", data={"name": "hardened_engine"})

        taint = ig.TaintSet()
        for src in taint_sources or []:
            taint = taint.merge(ig.TaintSet.of(ig.TaintTag(ig.Trust.UNTRUSTED, src)))

        ledger = ig.TaintLedger()
        if cap_map[cap_key] == ig.Capability.READ and ledger.is_tainted("file", target):
            taint = taint.merge(ledger.taint_for("file", target))

        home = Path.home()
        default_sensitive = [
            "/etc/passwd",
            "/etc/shadow",
            "/etc/sudoers",
            "/root",
            str(home / ".ssh"),
            str(home / ".aws"),
            str(home / ".gnupg"),
            str(home / ".kube"),
        ]
        grant = ig.CapabilityGrant(
            read_roots=list(read_roots if read_roots is not None else [str(self.repo_root)]),
            write_roots=list(write_roots or []),
            egress_allowlist=list(egress_allowlist or []),
        )
        ctx = ig.harden(
            ig.PolicyContext(
                grant=grant,
                sensitive_paths=list(sensitive_paths if sensitive_paths is not None else default_sensitive),
            )
        )
        engine = ig.hardened_engine()
        req = ig.ActionRequest(
            agent_id=agent_id,
            capability=cap_map[cap_key],
            target=target,
            args=dict(args or {}),
            taint=taint,
            target_from_untrusted=bool(target_from_untrusted),
        )
        decision = engine.evaluate(req, ctx)
        self.stream.emit(
            "layer_complete",
            layer=1,
            message=f"gate:{decision.verdict.name}",
            data={"decision": decision.verdict.name, "execution_time_ms": 1},
        )
        self.stream.emit("output_ready", layer=1, message=f"{decision.verdict.name}:{decision.rule}")

        return _defensive_envelope(
            capability=cap_key,
            target=target,
            tainted=req.is_tainted,
            verdict=decision.verdict.name,
            rule=decision.rule,
            reason=decision.reason,
        )

    def tos_audit(
        self,
        repo_path: str | Path | None = None,
        *,
        min_severity: str = "MEDIUM",
    ) -> dict[str, Any]:
        """Run offline (--no-fetch) github-tos-audit against a git repository."""
        tos = self._load_tos_audit()
        sev = (min_severity or "MEDIUM").strip().upper()
        if sev not in tos.SEVERITY_ORDER:
            raise ValueError(f"Invalid min_severity {min_severity!r}")
        repo = self._confine(repo_path or self.repo_root, require_exists=True)
        if not (repo / ".git").exists():
            raise ValueError(f"Not a git repository: {repo}")

        self.stream.emit("input_received", layer=0, message=f"tos_audit:{repo.name}")
        rel_paths = tos.tracked_files(repo)
        stats = tos.ScanStats()
        findings: list[Any] = []
        findings += tos.check_text(repo, rel_paths, ["credentials", "malware", "dmca", "export"], 2 * 1024 * 1024, stats)
        findings += tos.check_sensitive_files(rel_paths)
        findings += tos.check_vendors(repo, fetch=False)
        findings += tos.check_binaries(repo, rel_paths)
        findings += tos.check_gitignore(repo)

        allowlist, warnings = tos.load_allowlist(repo)
        min_ord = tos.SEVERITY_ORDER[sev]
        kept: list[dict[str, Any]] = []
        suppressed_count = 0
        for f in findings:
            if f.verified()[0] == tos.VERIFY_STATUS_REJECTED:
                continue
            if tos.SEVERITY_ORDER[f.severity] > min_ord:
                continue
            if tos.suppression_reason(f, allowlist) is not None:
                suppressed_count += 1
            else:
                kept.append(f.as_dict())

        self.stream.emit(
            "layer_complete",
            layer=3,
            message="tos_audit_complete",
            data={"decision": "ok" if not kept else "findings_present", "execution_time_ms": 1},
        )
        return _defensive_envelope(
            repo=str(repo),
            offline_no_fetch=True,
            min_severity=sev,
            files_scanned=stats.scanned,
            suppressed=suppressed_count,
            warnings=warnings,
            findings_count=len(kept),
            findings=kept,
        )

    def verify_gemseal_header(self, file_path: str | Path) -> dict[str, Any]:
        """Verify GEMSEAL1 container header and full record framing integrity WITHOUT keys or cracking."""
        target = self._confine(file_path, require_exists=True)
        if not target.is_file():
            raise ValueError(f"Expected regular file: {target}")
        raw = target.read_bytes()
        sha256 = hashlib.sha256(raw).hexdigest()
        if len(raw) < _GEMSEAL_HEADER.size:
            return _defensive_envelope(
                file_path=str(target),
                valid=False,
                format="UNKNOWN",
                file_size=len(raw),
                sha256=sha256,
                header_only_verified=True,
                keys_exposed=False,
                crack_supported=False,
                reason="truncated GEMSEAL1 file header",
            )
        magic, version, suite, kdf, header_size, _salt, _nonce_prefix, chunk_size, reserved = (
            _GEMSEAL_HEADER.unpack(raw[: _GEMSEAL_HEADER.size])
        )
        header_valid = (
            magic == _GEMSEAL_MAGIC
            and version == 1
            and suite == 1
            and kdf == 1
            and header_size == _GEMSEAL_HEADER.size
            and reserved == 0
            and 1 <= chunk_size <= _GEMSEAL_MAX_CHUNK
        )
        valid = header_valid
        reason = "valid GEMSEAL1 header framing" if header_valid else "invalid GEMSEAL1 header fields"
        first_record: dict[str, Any] | None = None
        record_count = 0

        if header_valid:
            offset = _GEMSEAL_HEADER.size
            expected_index = 0
            saw_end = False
            while offset < len(raw):
                if offset + _GEMSEAL_RECORD.size > len(raw):
                    valid = False
                    reason = "truncated GEMSEAL1 record header"
                    break
                rtype, rsuite, sealed_size, ridx, plain_size, flags = _GEMSEAL_RECORD.unpack(
                    raw[offset : offset + _GEMSEAL_RECORD.size]
                )
                offset += _GEMSEAL_RECORD.size
                type_ok = rtype in (1, 2)
                size_ok = (plain_size > 0) if rtype == 1 else (plain_size == 0)
                record_ok = (
                    type_ok
                    and rsuite == 1
                    and flags == 0
                    and ridx == expected_index
                    and plain_size <= chunk_size
                    and sealed_size == plain_size + 16
                    and size_ok
                )
                if first_record is None:
                    first_record = {
                        "record_type": rtype,
                        "record_index": ridx,
                        "plaintext_size": plain_size,
                        "sealed_size": sealed_size,
                        "framing_valid": record_ok,
                    }
                if not record_ok:
                    valid = False
                    reason = "invalid GEMSEAL1 record framing"
                    break
                if offset + sealed_size > len(raw):
                    valid = False
                    reason = "truncated GEMSEAL1 record payload"
                    break
                offset += sealed_size
                expected_index += 1
                record_count += 1
                if rtype == 2:
                    if offset != len(raw):
                        valid = False
                        reason = "trailing bytes after GEMSEAL1 END_RECORD"
                    else:
                        saw_end = True
                    break
            if valid and not saw_end:
                valid = False
                reason = "missing GEMSEAL1 END_RECORD"

        self.stream.emit(
            "layer_complete",
            layer=4,
            message=f"gemseal_verify:{'valid' if valid else 'invalid'}",
            data={"decision": "valid" if valid else "invalid", "execution_time_ms": 1},
        )
        return _defensive_envelope(
            file_path=str(target),
            valid=valid,
            format="GEMSEAL1" if magic == _GEMSEAL_MAGIC else "UNKNOWN",
            version=version,
            suite=suite,
            kdf=kdf,
            header_size=header_size,
            chunk_size=chunk_size,
            file_size=len(raw),
            sha256=sha256,
            record_count=record_count,
            first_record=first_record,
            header_only_verified=True,
            keys_exposed=False,
            crack_supported=False,
            reason=reason,
        )

    def ergo_provider_profile(
        self,
        *,
        env: dict[str, str] | None = None,
        preferred_backend: str | None = None,
        allow_byo_network: bool = False,
    ) -> dict[str, Any]:
        """Return Amazon FMR Ergo BYO profile (strict $0.00 offline default, zero network I/O)."""
        prof = resolve_ergo_byo_profile(
            env=env,
            preferred_backend=preferred_backend,
            allow_byo_network=allow_byo_network,
        )
        return _defensive_envelope(ergo=prof)

    def prepare_ergo_payload(
        self,
        prompt: str,
        *,
        backend: str = "openrouter",
        context_text: str = "",
        model_id: str | None = None,
        base_url: str | None = None,
        kevlar_mode: str = "strict",
    ) -> dict[str, Any]:
        """Gate an Amazon FMR Ergo BYO prompt through Kevlar CDR + zero-bluff rules."""
        gated = build_ergo_gated_payload(
            prompt,
            backend=backend,
            context_text=context_text,
            model_id=model_id,
            base_url=base_url,
            kevlar_mode=kevlar_mode,
            repo_root=self.repo_root,
        )
        self.stream.emit(
            "layer_complete",
            layer=5,
            message=f"ergo_gate:{gated['kevlar_gate']['disposition']}",
            data={"decision": gated["kevlar_gate"]["disposition"], "execution_time_ms": 1},
        )
        return _defensive_envelope(ergo_payload=gated)

    def self_audit(
        self,
        *,
        baseline: str,
        watch_repo: str | Path | None = None,
        propose_branch: bool = False,
        ledger_path: str | Path | None = None,
        sarif_path: str | Path | None = None,
        taint_alerts: list[dict[str, Any]] | None = None,
        test_regressions: list[dict[str, Any]] | None = None,
        seal_passphrase: str | None = None,
    ) -> dict[str, Any]:
        """Run commit-diff recursive Ablation self-audit with SARIF 2.1.0 + SHA-384 receipt."""
        confined_ledger = self._confine(ledger_path, require_exists=False) if ledger_path else None
        confined_sarif = self._confine(sarif_path, require_exists=False) if sarif_path else None
        self.stream.emit("input_received", layer=0, message=f"self_audit:{baseline}")
        res = run_commit_self_audit(
            self,
            baseline=baseline,
            watch_repo=watch_repo,
            propose_branch=propose_branch,
            ledger_path=confined_ledger,
            sarif_path=confined_sarif,
            taint_alerts=taint_alerts,
            test_regressions=test_regressions,
            seal_passphrase=seal_passphrase,
        )
        self.stream.emit(
            "layer_complete",
            layer=6,
            message=f"self_audit:new={res['counts']['new']}:resolved={res['counts']['resolved']}",
            data={"decision": "advisory_self_audit", "execution_time_ms": 1},
        )
        return _defensive_envelope(self_audit=res, counts=res["counts"], receipt=res["receipt"], proposal=res["proposal"])


def _make_handler(service: UnifiedDefenseService) -> type[BaseHTTPRequestHandler]:
    class DefenseHandler(BaseHTTPRequestHandler):
        server_version = "ZoeUnifiedDefense/1.0"

        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            return

        def _send_json(self, status_code: int, payload: dict[str, Any]) -> None:
            body = json.dumps(payload, ensure_ascii=False, sort_keys=True).encode("utf-8")
            self.send_response(status_code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def _read_json_body(self) -> dict[str, Any]:
            length = int(self.headers.get("Content-Length", "0") or "0")
            if length < 0 or length > MAX_REQUEST_BYTES:
                raise ValueError("request payload size out of bounds")
            raw = self.rfile.read(length) if length > 0 else b"{}"
            obj = json.loads(raw.decode("utf-8"))
            if not isinstance(obj, dict):
                raise ValueError("JSON body must be an object")
            return obj

        def do_GET(self) -> None:  # noqa: N802
            parsed = urlsplit(self.path)
            if parsed.path == "/api/health":
                st = service.status()
                self._send_json(
                    200,
                    _defensive_envelope(
                        status="ok",
                        components_ready=st["components_ready"],
                        components_total=st["components_total"],
                    ),
                )
                return
            if parsed.path == "/api/components":
                self._send_json(200, service.status())
                return
            if parsed.path == "/api/providers/ergo":
                self._send_json(200, service.ergo_provider_profile())
                return
            if parsed.path == "/api/events/stream":
                self._serve_sse(parsed.query)
                return
            self._send_json(404, _defensive_envelope(error="not_found", path=parsed.path))

        def _serve_sse(self, query_str: str) -> None:
            qs = parse_qs(query_str)
            once = qs.get("once", ["false"])[0].lower() in {"1", "true", "yes"}
            self.close_connection = once
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream; charset=utf-8")
            self.send_header("Cache-Control", "no-cache")
            self.send_header("Connection", "close" if once else "keep-alive")
            self.end_headers()
            q = service.stream.subscribe()
            try:
                for ev in service.stream.recent(10):
                    self.wfile.write(f"data: {json.dumps(ev, sort_keys=True)}\n\n".encode("utf-8"))
                self.wfile.flush()
                if once:
                    return
                while True:
                    try:
                        ev = q.get(timeout=5.0)
                        self.wfile.write(f"data: {json.dumps(ev, sort_keys=True)}\n\n".encode("utf-8"))
                        self.wfile.flush()
                    except queue.Empty:
                        self.wfile.write(b": keepalive\n\n")
                        self.wfile.flush()
            except (BrokenPipeError, ConnectionResetError, OSError):
                return
            finally:
                service.stream.unsubscribe(q)

        def do_POST(self) -> None:  # noqa: N802
            parsed = urlsplit(self.path)
            try:
                body = self._read_json_body()
                if parsed.path == "/api/scan/source":
                    raw_path = body.get("path")
                    if not isinstance(raw_path, str) or not raw_path.strip():
                        raise ValueError("missing or invalid required string field 'path'")
                    apk_val = body.get("apk")
                    if apk_val is not None and not isinstance(apk_val, str):
                        raise ValueError("'apk' must be a string")
                    self._send_json(200, service.scan_source(raw_path, apk_path=apk_val))
                    return
                if parsed.path == "/api/scan/mcp":
                    self._send_json(
                        200,
                        service.scan_mcp(
                            tools=body.get("tools"),
                            manifest_json=body.get("manifest_json"),
                            initialize_result=body.get("initialize_result"),
                            tool_call=body.get("tool_call"),
                            content_blocks=body.get("content_blocks"),
                            mode=body.get("mode", "strict"),
                            pinned_hashes=body.get("pinned_hashes"),
                        ),
                    )
                    return
                if parsed.path == "/api/gate/evaluate":
                    self._send_json(
                        200,
                        service.evaluate_gate(
                            capability=body.get("capability", ""),
                            target=body.get("target", ""),
                            taint_sources=body.get("taint_sources"),
                            args=body.get("args"),
                            target_from_untrusted=body.get("target_from_untrusted", False),
                            read_roots=body.get("read_roots"),
                            write_roots=body.get("write_roots"),
                            egress_allowlist=body.get("egress_allowlist"),
                        ),
                    )
                    return
                if parsed.path == "/api/tos/audit":
                    repo_val = body.get("repo_path")
                    if repo_val is not None and not isinstance(repo_val, str):
                        raise ValueError("'repo_path' must be a string")
                    min_sev = body.get("min_severity", "MEDIUM")
                    if not isinstance(min_sev, str):
                        raise ValueError("'min_severity' must be a string")
                    self._send_json(
                        200,
                        service.tos_audit(
                            repo_val,
                            min_severity=min_sev,
                        ),
                    )
                    return
                if parsed.path == "/api/crypto/verify":
                    raw_path = body.get("file_path")
                    if not isinstance(raw_path, str) or not raw_path.strip():
                        raise ValueError("missing or invalid required string field 'file_path'")
                    self._send_json(200, service.verify_gemseal_header(raw_path))
                    return
                if parsed.path == "/api/providers/ergo/gate":
                    self._handle_ergo_gate_post(body)
                    return
                if parsed.path == "/api/ablation/self-audit":
                    self._handle_self_audit_post(body)
                    return
                self._send_json(404, _defensive_envelope(error="not_found", path=parsed.path))
            except PermissionError as exc:
                self._send_json(403, _defensive_envelope(error="forbidden", detail=str(exc)))
            except FileNotFoundError as exc:
                self._send_json(404, _defensive_envelope(error="not_found", detail=str(exc)))
            except (ValueError, TypeError, UnicodeDecodeError, json.JSONDecodeError) as exc:
                self._send_json(400, _defensive_envelope(error="bad_request", detail=str(exc)))

        def _handle_ergo_gate_post(self, body: dict[str, Any]) -> None:
            prompt = body.get("prompt")
            if not isinstance(prompt, str) or not prompt.strip():
                raise ValueError("missing or invalid required string field 'prompt'")
            backend = body.get("backend", "openrouter")
            if not isinstance(backend, str):
                raise ValueError("'backend' must be a string")
            context_text = body.get("context_text", "")
            if not isinstance(context_text, str):
                raise ValueError("'context_text' must be a string")
            self._send_json(
                200,
                service.prepare_ergo_payload(
                    prompt,
                    backend=backend,
                    context_text=context_text,
                    model_id=body.get("model_id"),
                    base_url=body.get("base_url"),
                ),
            )

        def _handle_self_audit_post(self, body: dict[str, Any]) -> None:
            baseline = body.get("baseline")
            if not isinstance(baseline, str) or not baseline.strip():
                raise ValueError("missing or invalid required string field 'baseline'")
            watch_repo = body.get("watch_repo")
            if watch_repo is not None and not isinstance(watch_repo, str):
                raise ValueError("'watch_repo' must be a string")
            self._send_json(
                200,
                service.self_audit(
                    baseline=baseline,
                    watch_repo=watch_repo,
                    propose_branch=bool(body.get("propose_branch", False)),
                    ledger_path=body.get("ledger_path"),
                    sarif_path=body.get("sarif_path"),
                ),
            )

    return DefenseHandler


def create_defense_server(
    host: str = DEFAULT_HOST,
    port: int = DEFAULT_PORT,
    *,
    allow_lan: bool = False,
    service: UnifiedDefenseService | None = None,
) -> ThreadingHTTPServer:
    """Create a configured loopback-default ThreadingHTTPServer for the defense service."""
    bind_host = validate_bind_host(host, allow_lan=allow_lan)
    svc = service or UnifiedDefenseService()
    handler = _make_handler(svc)
    ThreadingHTTPServer.allow_reuse_address = True
    return ThreadingHTTPServer((bind_host, int(port)), handler)


def register_defense_subparser(commands: Any) -> None:
    """Register `zoe defense` subcommands on the unified CLI parser."""
    dp = commands.add_parser(
        "defense",
        help="strictly-defensive unified security service (status, scan, gate-check, serve)",
    )
    sub = dp.add_subparsers(dest="defense_action", required=True)

    st = sub.add_parser("status", help="probe all 10 defensive components")
    st.add_argument("--json", action="store_true", help="emit JSON output")

    sc = sub.add_parser("scan", help="run read-only source, MCP, and optional APK defensive scan")
    sc.add_argument("--target", required=True, help="target file or directory")
    sc.add_argument("--apk", help="optional Android APK for DexAnalyzer scan")
    sc.add_argument("--allow-root", action="append", default=None, help="explicit allowed root path")
    sc.add_argument("--json", action="store_true", help="emit JSON output")

    gc = sub.add_parser("gate-check", help="evaluate capability/target via deterministic injection-gate")
    gc.add_argument("--capability", required=True, choices=("read", "write", "exec", "network", "delete"))
    gc.add_argument("--target", required=True, help="path, host, or URL")
    gc.add_argument("--tainted", action="store_true", help="mark input as untrusted/tainted")
    gc.add_argument("--allow-root", action="append", default=None, help="explicit read root")
    gc.add_argument("--json", action="store_true", help="emit JSON output")

    sv = sub.add_parser("serve", help="start HTTP JSON + SSE defensive service on 127.0.0.1:8778")
    sv.add_argument("--host", default=DEFAULT_HOST)
    sv.add_argument("--port", type=int, default=DEFAULT_PORT)
    sv.add_argument("--allow-lan", action="store_true", help="explicit opt-in to bind non-loopback host")
    sv.add_argument("--allow-root", action="append", default=None, help="restrict HTTP scan/verify to root")

    sa = sub.add_parser("self-audit", help="run commit-diff Ablation recursive self-audit with SARIF 2.1.0 + SHA-384 receipt")
    sa.add_argument("--baseline", required=True, help="baseline git commit SHA or ref for regression comparison")
    sa.add_argument("--watch-repo", default=None, help="optional git repository path to audit")
    sa.add_argument("--propose-branch", action="store_true", help="emit advisory-only test-gated branch proposal manifest")
    sa.add_argument("--ledger", default=None, help="optional JSONL finding ledger path to append")
    sa.add_argument("--sarif", default=None, help="optional SARIF 2.1.0 output file path")
    sa.add_argument("--allow-root", action="append", default=None, help="explicit allowed root path")
    sa.add_argument("--json", action="store_true", help="emit JSON output")

    eg = sub.add_parser("ergo-status", help="inspect Amazon FMR Ergo 1M-context BYO profile (strict $0.00 offline default)")
    eg.add_argument("--backend", choices=("openrouter", "bedrock", "self_hosted"), default=None)
    eg.add_argument("--json", action="store_true", help="emit JSON output")


def _emit_output(payload: dict[str, Any], as_json: bool) -> int:
    if as_json:
        print(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True))
    else:
        summary = (
            f"Zoe Unified Defense: contract={payload.get('contract')} | "
            f"defensive_only={payload.get('defensive_only')} | "
            f"advisory_only={payload.get('advisory_only')}"
        )
        if "components_ready" in payload:
            summary += f" | ready={payload['components_ready']}/{payload['components_total']}"
        if "verdict" in payload:
            summary += f" | verdict={payload['verdict']} ({payload.get('rule')})"
        if "total_findings" in payload:
            summary += f" | findings={payload['total_findings']}"
        if "counts" in payload:
            c = payload["counts"]
            summary += f" | new={c.get('new', 0)} persistent={c.get('persistent', 0)} resolved={c.get('resolved', 0)}"
        if "ergo" in payload:
            summary += f" | ergo_tier={payload['ergo'].get('active_tier')}"
        print(summary)
    return 0


def handle_defense_cli(arguments: argparse.Namespace) -> int:
    """Dispatch parsed `zoe defense` CLI subcommands."""
    action = str(arguments.defense_action)
    allow_roots = getattr(arguments, "allow_root", None)
    service = UnifiedDefenseService(allowed_roots=allow_roots)
    if action == "status":
        return _emit_output(service.status(), bool(arguments.json))
    if action == "scan":
        res = service.scan_source(arguments.target, apk_path=arguments.apk)
        return _emit_output(res, bool(arguments.json))
    if action == "gate-check":
        taints = ["cli-tainted-input"] if arguments.tainted else []
        res = service.evaluate_gate(
            capability=arguments.capability,
            target=arguments.target,
            taint_sources=taints,
            read_roots=allow_roots,
        )
        return _emit_output(res, bool(arguments.json))
    if action == "self-audit":
        res = service.self_audit(
            baseline=str(arguments.baseline),
            watch_repo=arguments.watch_repo,
            propose_branch=bool(arguments.propose_branch),
            ledger_path=arguments.ledger,
            sarif_path=arguments.sarif,
        )
        return _emit_output(res, bool(arguments.json))
    if action == "ergo-status":
        res = service.ergo_provider_profile(preferred_backend=arguments.backend)
        return _emit_output(res, bool(arguments.json))
    if action == "serve":
        srv = create_defense_server(
            host=str(arguments.host),
            port=int(arguments.port),
            allow_lan=bool(arguments.allow_lan),
            service=service,
        )
        print(
            json.dumps(
                _defensive_envelope(
                    listening=True,
                    host=str(arguments.host),
                    port=int(arguments.port),
                ),
                sort_keys=True,
            ),
            flush=True,
        )
        try:
            srv.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            srv.server_close()
        return 0
    raise ValueError(f"Unknown defense action: {action}")
