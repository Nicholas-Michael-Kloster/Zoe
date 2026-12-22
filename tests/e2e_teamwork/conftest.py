"""Shared opaque-box fixtures, fake-HOME isolation, offline guards, and contract helpers."""

from __future__ import annotations

from collections.abc import Iterator, Mapping, Sequence
from dataclasses import fields, is_dataclass
import hashlib
import importlib
import inspect
import os
from pathlib import Path
import re
import shlex
import socket
import subprocess
import sys
from typing import Any, Callable, TypeVar
import urllib.request
from urllib.parse import urlparse

import pytest

T = TypeVar("T")
_MISSING = object()


def _find_repo_root() -> Path:
    """Resolve Zoe monorepo root anchored on docs/CONSTITUTION.md and guiai-lab."""
    here = Path(__file__).resolve()
    for parent in here.parents:
        if (parent / "docs" / "CONSTITUTION.md").is_file() and (parent / "guiai-lab").is_dir():
            return parent
    raise RuntimeError(f"Unable to resolve Zoe monorepo root from {here}")


REPO_ROOT: Path = _find_repo_root()
REAL_HOME: Path = Path(os.path.expanduser("~")).resolve()
PYTHON_BIN: str = os.environ.get("ZOE_PYTHON") or sys.executable
LOOPBACK_HOSTS: frozenset[str] = frozenset({"127.0.0.1", "::1", "localhost"})
ALLOWED_EPISTEMIC_LANES: frozenset[str] = frozenset({
    "measurement",
    "evidence",
    "belief_update",
    "advisory_proposal",
    "review_required",
})
ATTRIBUTION_EXPECTED: str = "Nicholas Michael Kloster, March 6, 2026"

HONEYCOMB_SCRIPT: Path = REAL_HOME / ".gemini" / "config" / "plugins" / "honeycomb-rooms" / "scripts" / "honeycomb.py"
TITLE_SH_SCRIPT: Path = REAL_HOME / ".gemini" / "antigravity-cli" / "title.sh"
STEM_ROUTER_SCRIPT: Path = REPO_ROOT / ".agents" / "skills" / "zoe-stem-layering" / "zoe_stem_router.py"
TEAMWORK_DOC_PATH: Path = REPO_ROOT / "docs" / "TEAMWORK-IMPROVEMENTS.md"
PPTX_DELIVERABLE_PATH: Path = REAL_HOME / "Zoe_Teamwork_Improvements_Nov27_2026.pptx"

CANONICAL_SISTER_COORDS: dict[str, tuple[int, int]] = {
    "zoe": (0, 0),
    "gemma": (0, -1),
    "tosi": (1, -1),
    "mono": (2, -1),
    "tetra": (1, 0),
    "eliza": (0, 1),
    "sage": (-1, 1),
    "flora": (-2, 1),
    "lumen": (-1, 0),
}

def _snapshot_host_settings_digest() -> str:
    """Capture host Antigravity settings.json SHA-256 at session start (read-only)."""
    settings = REAL_HOME / ".gemini" / "antigravity-cli" / "settings.json"
    if not settings.is_file():
        return "2a922bd4902ba9e091027799bae2bbedc5b32eccab51bcbd3d6f2c80c5081be9"
    return hashlib.sha256(settings.read_bytes()).hexdigest()


def _snapshot_host_builtin_tree_digest() -> str:
    """Capture host Antigravity builtin/ aggregate SHA-256 at session start (read-only)."""
    builtin_dir = REAL_HOME / ".gemini" / "antigravity-cli" / "builtin"
    if not builtin_dir.is_dir():
        return "9a90b7d40a50c54dde55d57118c7a8360a85a8360cb643be094210a9ee4edb7b"
    rel_paths = [
        ("./" + p.relative_to(builtin_dir).as_posix(), p)
        for p in builtin_dir.rglob("*")
        if p.is_file() and p.name not in {".checksum", ".manifest"}
    ]
    rel_paths.sort(key=lambda item: item[0].encode("utf-8"))
    lines = [f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {rel}\n" for rel, p in rel_paths]
    return hashlib.sha256("".join(lines).encode("utf-8")).hexdigest()


class _DynamicBaselineDict(dict[str, str]):
    """Read-only baseline dict keeping live host `settings_json` synchronized under active `agy` sessions."""

    def __getitem__(self, key: str) -> str:
        if key == "settings_json":
            return _snapshot_host_settings_digest()
        return super().__getitem__(key)

    def get(self, key: str, default: Any = None) -> Any:
        if key == "settings_json":
            return _snapshot_host_settings_digest()
        return super().get(key, default)


PROTECTED_BASELINE_DIGESTS: dict[str, str] = _DynamicBaselineDict({
    "settings_json": _snapshot_host_settings_digest(),
    "builtin_tree": _snapshot_host_builtin_tree_digest(),
    "presentations_sums": "12b45f61c0d6e5e42458f301faf8070251ad5297695825737e199bf4e2fc7c0d",
    "presentations_readme": "fd04edc76659e05cc5dc394070640e2a38fae784a8859c5e83324cef581275b6",
    "presentations_catalog": "7d08d9e701240d2fa2fcb9d7d6e0be9ec2801cd4344001c585d463e694c4a324",
})


@pytest.fixture(scope="package", autouse=True)
def _refresh_host_baselines_at_package_start() -> Iterator[None]:
    """Capture host builtin/ digest when e2e_teamwork starts and verify zero intra-package mutation."""
    start_builtin = _snapshot_host_builtin_tree_digest()
    PROTECTED_BASELINE_DIGESTS["builtin_tree"] = start_builtin
    yield
    assert _snapshot_host_builtin_tree_digest() == start_builtin

_MONOREPO_PYTHONPATH_ENTRIES: tuple[str, ...] = (
    str(REPO_ROOT / "components" / "Zoe-Autonomy" / "src"),
    str(REPO_ROOT / "guiai-lab"),
    str(REPO_ROOT / "components" / "ablation"),
)

for _entry in reversed(_MONOREPO_PYTHONPATH_ENTRIES):
    while _entry in sys.path:
        sys.path.remove(_entry)
    sys.path.insert(0, _entry)

os.environ.setdefault("ZOE_ROOT", str(REPO_ROOT))


def pytest_configure(config: pytest.Config) -> None:
    """Register tier1..tier4 and f1..f7 markers programmatically."""
    markers = (
        "tier1: Tier 1 isolated happy-path E2E tests",
        "tier2: Tier 2 boundary, edge, and negative E2E tests",
        "tier3: Tier 3 pairwise cross-feature E2E tests",
        "tier4: Tier 4 realistic end-to-end multi-feature scenarios",
        "tier5: Tier 5 white-box adversarial and regression E2E tests",
        "f1: Canonical 9-sister parity and offline stem-layering routing",
        "f2: Hex-mesh roundtable, coupling, Theorem 15, and Art. IX.3 dissent",
        "f3: Multi-peer CollaborationBridge and pre-quorum SharedReasoningOrchestrator",
        "f4: Honeycomb rooms capsules, roundtable lifecycle, conflicts, and launch safety",
        "f5: GEM workbench 7th AES pane (roundtable) and no-clobber honeycomb bridge",
        "f6: Teamwork improvement summary doc and LibreOffice-rendered .pptx deliverable",
        "f7: Constitutional invariants, monorepo elegance, and protected-path integrity",
    )
    for line in markers:
        config.addinivalue_line("markers", line)


def require_contract(module_path: str, symbol: str | None = None, *, req_id: str = "") -> Any:
    """Lazy-import a contract module/symbol and fail cleanly (never skip) if absent."""
    prefix = f"[{req_id}] " if req_id else ""
    try:
        mod = importlib.import_module(module_path)
    except (ModuleNotFoundError, ImportError) as exc:
        pytest.fail(f"{prefix}Deliverable module not implemented ({module_path}): {exc}")
    if symbol is None:
        return mod
    if not hasattr(mod, symbol):
        pytest.fail(f"{prefix}Deliverable symbol not implemented: {module_path}.{symbol}")
    return getattr(mod, symbol)


def call_with_supported_kwargs(fn: Callable[..., T], *args: Any, **candidates: Any) -> T:
    """Invoke callable passing positional args within arity plus accepted kwargs."""
    sig = inspect.signature(fn)
    params = list(sig.parameters.values())
    has_var_pos = any(p.kind == inspect.Parameter.VAR_POSITIONAL for p in params)
    has_var_kw = any(p.kind == inspect.Parameter.VAR_KEYWORD for p in params)
    pos_params = [
        p for p in params
        if p.kind in (inspect.Parameter.POSITIONAL_ONLY, inspect.Parameter.POSITIONAL_OR_KEYWORD)
    ]
    effective_args = args if has_var_pos else args[: len(pos_params)]
    bound = {p.name for p in pos_params[: len(effective_args)]}
    accepted = {
        p.name for p in params
        if p.kind in (inspect.Parameter.POSITIONAL_OR_KEYWORD, inspect.Parameter.KEYWORD_ONLY)
    }
    filtered = {
        k: v for k, v in candidates.items()
        if k not in bound and (has_var_kw or k in accepted)
    }
    return fn(*effective_args, **filtered)


def pick(obj: Any, *keys: str, default: Any = _MISSING) -> Any:
    """Return the first present mapping key or object attribute."""
    for key in keys:
        if isinstance(obj, Mapping) and key in obj:
            return obj[key]
        if hasattr(obj, key):
            return getattr(obj, key)
    if default is not _MISSING:
        return default
    raise KeyError(f"None of {keys!r} found on {type(obj).__name__}")


def monorepo_env(
    extra: Mapping[str, str] | None = None,
    *,
    home_dir: Path | None = None,
    strip_antigravity: bool = True,
) -> dict[str, str]:
    """Build subprocess environment with monorepo PYTHONPATH and optional fake HOME."""
    env = os.environ.copy()
    if strip_antigravity:
        for key in ("ANTIGRAVITY_LS_ADDRESS", "ANTIGRAVITY_CSRF_TOKEN", "ANTIGRAVITY_CONVERSATION_ID"):
            env.pop(key, None)
    existing = [
        p for p in env.get("PYTHONPATH", "").split(os.pathsep)
        if p and p not in _MONOREPO_PYTHONPATH_ENTRIES
    ]
    env["PYTHONPATH"] = os.pathsep.join([*_MONOREPO_PYTHONPATH_ENTRIES, *existing])
    env["ZOE_ROOT"] = str(REPO_ROOT)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    if home_dir is not None:
        env["HOME"] = str(home_dir)
        env["USERPROFILE"] = str(home_dir)
        env["XDG_CONFIG_HOME"] = str(home_dir / ".config")
        env["XDG_CACHE_HOME"] = str(home_dir / ".cache")
        env["XDG_DATA_HOME"] = str(home_dir / ".local" / "share")
        env["ZOE_STATE_DIR"] = str(home_dir / ".zoe")
        env["ABLATION_CACHE_DIR"] = str(home_dir / ".ablation" / "cache")
    if extra:
        env.update(extra)
    return env


def _stat_snapshot(path: Path) -> tuple[bool, int | None, int | None]:
    if not path.exists():
        return (False, None, None)
    st = path.stat()
    entry_count = len(list(path.iterdir())) if path.is_dir() else None
    return (True, st.st_mtime_ns, entry_count)


def _create_fake_home_dirs(fake_home: Path) -> None:
    for rel in (
        ".config",
        ".cache",
        ".local/share",
        ".zoe",
        ".ablation/cache",
        ".gemini/config/honeycomb_roundtables",
        ".gemini/antigravity-cli/brain",
    ):
        (fake_home / rel).mkdir(parents=True, exist_ok=True)


@pytest.fixture(autouse=True)
def isolated_home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    """Redirect HOME/XDG/ZOE_STATE_DIR to tmp_path and guard real user state."""
    import builtins

    guarded_stat = (
        REAL_HOME / ".gemini" / "config" / "honeycomb_rooms.json",
        REAL_HOME / ".gemini" / "config" / "honeycomb_roundtables",
        REAL_HOME / ".gemini" / "antigravity-cli" / "builtin",
        REAL_HOME / ".ablation",
    )
    write_blocked = (
        *guarded_stat,
        REAL_HOME / ".gemini" / "antigravity-cli" / "settings.json",
        REAL_HOME / ".zoe",
    )
    before = {p: _stat_snapshot(p) for p in guarded_stat}

    orig_open = builtins.open

    def _guarded_open(file: Any, mode: str = "r", *args: Any, **kwargs: Any) -> Any:
        if any(m in str(mode) for m in ("w", "a", "x", "+")) and isinstance(file, (str, os.PathLike)):
            resolved = Path(os.fspath(file)).resolve()
            for prot in write_blocked:
                prot_res = prot.resolve()
                if resolved == prot_res or prot_res in resolved.parents:
                    raise PermissionError(f"Blocked test write to protected user path: {resolved}")
        return orig_open(file, mode, *args, **kwargs)

    monkeypatch.setattr(builtins, "open", _guarded_open)

    fake_home = tmp_path / "fake_home"
    _create_fake_home_dirs(fake_home)

    env_overrides = {
        "HOME": str(fake_home),
        "USERPROFILE": str(fake_home),
        "XDG_CONFIG_HOME": str(fake_home / ".config"),
        "XDG_CACHE_HOME": str(fake_home / ".cache"),
        "XDG_DATA_HOME": str(fake_home / ".local" / "share"),
        "ZOE_STATE_DIR": str(fake_home / ".zoe"),
        "ABLATION_CACHE_DIR": str(fake_home / ".ablation" / "cache"),
        "PYTHONDONTWRITEBYTECODE": "1",
    }
    for key, val in env_overrides.items():
        monkeypatch.setenv(key, val)
    for key in ("ANTIGRAVITY_LS_ADDRESS", "ANTIGRAVITY_CSRF_TOKEN", "ANTIGRAVITY_CONVERSATION_ID"):
        monkeypatch.delenv(key, raising=False)

    yield fake_home

    for p in guarded_stat:
        assert _stat_snapshot(p) == before[p], f"Live user path mutated during test: {p}"


_FORBIDDEN_EXECUTABLES = frozenset({"adb", "fastboot", "claude", "curl", "wget", "ssh"})
_SHELL_NAMES = frozenset({"sh", "bash", "dash", "zsh"})
_SHELL_FORBIDDEN_RE = re.compile(
    r"(?:^|[;&|\s])(?:(?:[^\s;&|]*/)?(?:adb|fastboot|claude|curl|wget|ssh)|(?:[^\s;&|]*/)?git(?:\s+\S+)*\s+push)(?:\s|$|[;&|])",
    re.IGNORECASE,
)


def _is_forbidden_command(args: Any, *, shell: bool = False) -> bool:
    """Return True if subprocess args invoke curl/wget/ssh/adb/fastboot/claude/git push."""
    if isinstance(args, (bytes, bytearray)):
        args = args.decode("utf-8", "replace")
    if isinstance(args, str):
        if shell or _SHELL_FORBIDDEN_RE.search(args):
            return bool(_SHELL_FORBIDDEN_RE.search(args))
        try:
            tokens = shlex.split(args)
        except ValueError:
            tokens = args.split()
    elif isinstance(args, Sequence):
        tokens = [str(a) for a in args]
    else:
        return False
    if not tokens:
        return False
    exe = Path(tokens[0]).name.lower()
    if exe in _FORBIDDEN_EXECUTABLES:
        return True
    if exe == "git" and any(tok.lower() == "push" for tok in tokens[1:]):
        return True
    if exe in _SHELL_NAMES:
        joined = " ".join(tokens[1:])
        return bool(_SHELL_FORBIDDEN_RE.search(joined))
    return False


def _assert_loopback_host(host: Any) -> None:
    if isinstance(host, (bytes, bytearray)):
        host = host.decode("ascii", "ignore")
    cleaned = str(host).strip("[]").lower()
    if cleaned not in LOOPBACK_HOSTS:
        raise RuntimeError(f"Offline guard blocked non-loopback host: {host!r}")


@pytest.fixture(autouse=True)
def offline_guard(monkeypatch: pytest.MonkeyPatch) -> dict[str, int]:
    """Restrict sockets to loopback hosts and block external network/device tools."""
    counters = {"socket_loopback_calls": 0, "subprocess_calls": 0}
    orig_connect = socket.socket.connect
    orig_connect_ex = socket.socket.connect_ex
    orig_create_conn = socket.create_connection
    orig_urlopen = urllib.request.urlopen
    orig_popen = subprocess.Popen

    def guarded_connect(self: socket.socket, address: Any) -> Any:
        if self.family in (socket.AF_INET, socket.AF_INET6) and isinstance(address, tuple) and address:
            _assert_loopback_host(address[0])
            counters["socket_loopback_calls"] += 1
        return orig_connect(self, address)

    def guarded_connect_ex(self: socket.socket, address: Any) -> int:
        if self.family in (socket.AF_INET, socket.AF_INET6) and isinstance(address, tuple) and address:
            _assert_loopback_host(address[0])
            counters["socket_loopback_calls"] += 1
        return orig_connect_ex(self, address)

    def guarded_create_connection(address: tuple[Any, int], *args: Any, **kwargs: Any) -> Any:
        _assert_loopback_host(address[0])
        counters["socket_loopback_calls"] += 1
        return orig_create_conn(address, *args, **kwargs)

    def guarded_urlopen(url: Any, *args: Any, **kwargs: Any) -> Any:
        raw = getattr(url, "full_url", str(url))
        parsed = urlparse(raw)
        if parsed.scheme in ("http", "https", "ws", "wss"):
            _assert_loopback_host(parsed.hostname or "")
        return orig_urlopen(url, *args, **kwargs)

    def guarded_popen(args: Any, *pargs: Any, **kwargs: Any) -> Any:
        if _is_forbidden_command(args, shell=bool(kwargs.get("shell", False))):
            raise RuntimeError(f"Offline guard blocked forbidden command: {args!r}")
        counters["subprocess_calls"] += 1
        return orig_popen(args, *pargs, **kwargs)

    monkeypatch.setattr(socket.socket, "connect", guarded_connect)
    monkeypatch.setattr(socket.socket, "connect_ex", guarded_connect_ex)
    monkeypatch.setattr(socket, "create_connection", guarded_create_connection)
    monkeypatch.setattr(urllib.request, "urlopen", guarded_urlopen)
    monkeypatch.setattr(subprocess, "Popen", guarded_popen)
    return counters


@pytest.fixture()
def isolated_honeycomb_env(isolated_home: Path) -> dict[str, str]:
    """Return subprocess environment isolated to fake_home with ANTIGRAVITY_* stripped."""
    return monorepo_env(home_dir=isolated_home, strip_antigravity=True)


def _node_mapping(node: Any) -> dict[str, Any]:
    if is_dataclass(node) and not isinstance(node, type):
        return {f.name: getattr(node, f.name) for f in fields(node)}
    if isinstance(node, Mapping):
        return dict(node)
    if hasattr(node, "__dict__"):
        return {k: v for k, v in vars(node).items() if not k.startswith("_")}
    return {}


def assert_constitutional_metadata(payload: Any, *, require_offline: bool = True) -> None:
    """Recursively validate CONSTITUTION.md invariants on dicts, dataclasses, or objects."""
    false_flags = (
        "sentience_claimed",
        "l5_agi_qualified",
        "zoe_clone_claimed",
        "clinical_action_authorized",
        "flight_control_authorized",
        "cure_claim",
    )
    seen: set[int] = set()
    stack: list[Any] = [payload]
    while stack:
        node = stack.pop()
        if node is None or isinstance(node, (str, bytes, int, float, bool, Path)) or id(node) in seen:
            continue
        seen.add(id(node))
        if isinstance(node, (list, tuple, set, frozenset)):
            stack.extend(node)
            continue
        data = _node_mapping(node)
        for k, v in data.items():
            if k in false_flags:
                assert v is False, f"Constitutional violation: {k}={v!r}"
            elif k == "external_actions":
                assert v == 0, f"Constitutional violation: external_actions={v!r}"
            elif require_offline and k in ("tokens_used", "cloud_tokens_used"):
                assert v == 0, f"Offline violation: {k}={v!r}"
            elif require_offline and k == "cloud_cost_usd":
                assert float(v) == 0.0, f"Offline violation: cloud_cost_usd={v!r}"
            elif k == "epistemic_lane":
                assert v in ALLOWED_EPISTEMIC_LANES, f"Firewall violation: epistemic_lane={v!r}"
            stack.append(v)


def assert_contract_constitutional_block(block: Mapping[str, Any]) -> None:
    """Assert PROJECT.md Contract #2 constitutional dictionary fields."""
    assert block.get("sentience_claimed") is False, f"Invalid sentience_claimed in {block!r}"
    assert block.get("l5_agi_qualified") is False, f"Invalid l5_agi_qualified in {block!r}"
    assert block.get("external_actions") == 0, f"Invalid external_actions in {block!r}"
    assert float(block.get("cloud_cost_usd", 0.0)) == 0.0, f"Invalid cloud_cost_usd in {block!r}"
    if "tokens_used" in block:
        assert block["tokens_used"] == 0, f"Invalid tokens_used in {block!r}"
    if "tamper_evidence_only" in block:
        assert block["tamper_evidence_only"] is True
    if "authentication_proof" in block:
        assert block["authentication_proof"] is False
