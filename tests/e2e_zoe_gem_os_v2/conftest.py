"""Shared opaque-box fixtures, import-shadowing guards, isolation, and verification helpers."""
from __future__ import annotations

import builtins
from collections.abc import Iterator, Mapping, Sequence
import hashlib
import importlib
import io
import json
import os
from pathlib import Path
import re
import shlex
import socket
import subprocess
import sys
from typing import Any
import urllib.request
from urllib.parse import urlparse

import pytest

sys.dont_write_bytecode = True
os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
os.environ.setdefault("MPLBACKEND", "Agg")


def _find_repo_root() -> Path:
    """Resolve zoe_docs repository root dynamically."""
    here = Path(__file__).resolve()
    for parent in here.parents:
        if (
            (parent / "config" / "zoe-os-unification.json").is_file()
            and (parent / "guiai-lab" / "guiai" / "gem" / "zoe_gem_os").is_dir()
        ):
            return parent
    raise RuntimeError(f"Unable to locate zoe_docs repository root from {here}")


REPO_ROOT: Path = _find_repo_root()
GUIAI_LAB_DIR: Path = (REPO_ROOT / "guiai-lab").resolve()
AUTONOMY_SRC_DIR: Path = (REPO_ROOT / "components" / "Zoe-Autonomy" / "src").resolve()
ABLATION_DIR: Path = (REPO_ROOT / "components" / "ablation").resolve()
REAL_HOME: Path = Path(os.path.expanduser("~")).resolve()

_PREFERRED_PY = REAL_HOME / "security-tools" / "bin" / "python3"
PYTHON_BIN: str = str(_PREFERRED_PY) if _PREFERRED_PY.is_file() else sys.executable

# Pin REPO_ROOT/guiai-lab and Zoe-Autonomy ahead of any external checkout in sys.path.
_PINNED_SYS_PATHS: tuple[str, ...] = tuple(
    str(p) for p in (GUIAI_LAB_DIR, AUTONOMY_SRC_DIR, ABLATION_DIR) if p.is_dir()
)
for _entry in reversed(_PINNED_SYS_PATHS):
    while _entry in sys.path:
        sys.path.remove(_entry)
    sys.path.insert(0, _entry)

os.environ["ZOE_ROOT"] = str(REPO_ROOT)

import guiai  # noqa: E402

_GUIAI_FILE = Path(guiai.__file__).resolve()
if not _GUIAI_FILE.is_relative_to(GUIAI_LAB_DIR):
    raise RuntimeError(
        f"Import shadowing violation: guiai resolved to {_GUIAI_FILE}, expected inside {GUIAI_LAB_DIR}"
    )

EM_DASH = "\u2014"
LOOPBACK_HOSTS: frozenset[str] = frozenset({"127.0.0.1", "::1", "localhost"})
ORBIT_SUMS_PATH: Path = REPO_ROOT / "evidence" / "renaissance-orbit" / "SHA256SUMS.orbit"
PRES_SUMS_PATH: Path = REPO_ROOT / "research" / "presentations" / "SHA256SUMS.presentations"
SUITE_VERIFIER_SCRIPT: Path = REPO_ROOT / "scripts" / "verify_zoe_gem_os_suite.py"
SUITE_REPORT_PATH: Path = REPO_ROOT / "evidence" / "gem-os" / "zoe-gem-os-suite-report.json"

_PROTECTED_PREFIXES: tuple[Path, ...] = (
    (REAL_HOME / ".zoe").resolve(),
    (REAL_HOME / ".gemini" / "antigravity-cli" / "settings.json").resolve(),
    (REAL_HOME / "medical_research" / "real_tools").resolve(),
    (REPO_ROOT / "evidence" / "renaissance-orbit").resolve(),
    (REPO_ROOT / "research" / "presentations").resolve(),
)
_OS_WRITE_FLAGS: int = os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_APPEND | os.O_TRUNC

_FORBIDDEN_EXECUTABLES: frozenset[str] = frozenset({
    "adb",
    "fastboot",
    "claude",
    "curl",
    "wget",
    "ssh",
    "sudo",
    "apt",
    "apt-get",
    "reboot",
    "poweroff",
})
_SHELL_NAMES: frozenset[str] = frozenset({"sh", "bash", "dash", "zsh"})
_GIT_VALUE_FLAGS: frozenset[str] = frozenset({
    "-C", "-c", "--git-dir", "--work-tree", "--namespace",
    "--exec-path", "--super-prefix", "--config-env", "--list-cmds",
})
_SHELL_SPLIT_OPS: frozenset[str] = frozenset({";", "&", "&&", "|", "||", "\n"})
_SHELL_FORBIDDEN_RE = re.compile(
    r"(?:^|[;&|\s])(?:(?:[^\s;&|]*/)?(?:adb|fastboot|claude|curl|wget|ssh|sudo|apt|apt-get|reboot|poweroff)"
    r"|(?:[^\s;&|]*/)?git(?:\s+\S+)*\s+push)(?:\s|$|[;&|])",
    re.IGNORECASE,
)


def pytest_configure(config: pytest.Config) -> None:
    """Register suite markers cleanly regardless of pytest invocation working directory."""
    config.addinivalue_line("markers", "tier1: Tier 1 isolated feature happy-path E2E tests (F1-F8)")
    config.addinivalue_line("markers", "tier2: Tier 2 boundary, corner, and negative-error E2E tests (F1-F8)")
    config.addinivalue_line("markers", "tier3: Tier 3 pairwise cross-feature E2E tests")
    config.addinivalue_line("markers", "tier4: Tier 4 realistic multi-step operator workflow E2E tests")
    config.addinivalue_line("markers", "tier5: Tier 5 white-box adversarial tests (reserved for M3 Phase 2)")
    config.addinivalue_line("markers", "m1_hardening: Tests asserting M1 hardening fixes")
    config.addinivalue_line("markers", "m2_geos64: Tests asserting M2 GEOS64 deliverables and verifiers")


def sha256_file_streaming(path: Path) -> str:
    """Compute SHA-256 hex digest in bounded chunks."""
    h = hashlib.sha256()
    with path.open("rb") as fh:
        while True:
            chunk = fh.read(65536)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def parse_sha256sums(sums_path: Path) -> list[tuple[str, str]]:
    """Parse standard GNU sha256sum manifest entries."""
    entries: list[tuple[str, str]] = []
    for raw in sums_path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line:
            continue
        digest, rel = line.split(None, 1)
        entries.append((digest.strip(), rel.lstrip("*").strip()))
    return entries


def verify_sha256sums_manifest(sums_path: Path, base_dir: Path) -> tuple[int, list[str]]:
    """Verify every file listed in sums_path against base_dir."""
    entries = parse_sha256sums(sums_path)
    failures: list[str] = []
    for expected_hex, rel in entries:
        target = base_dir / rel
        if not target.is_file():
            failures.append(f"MISSING: {rel}")
            continue
        actual_hex = sha256_file_streaming(target)
        if actual_hex != expected_hex:
            failures.append(f"MISMATCH: {rel} got={actual_hex} expected={expected_hex}")
    return len(entries), failures


def _stat_snapshot(path: Path) -> tuple[bool, int | None, int | None]:
    if not path.exists():
        return (False, None, None)
    st = path.stat()
    entry_count = len(list(path.iterdir())) if path.is_dir() else None
    return (True, st.st_mtime_ns, entry_count)


def _zoe_snapshot(zoe_dir: Path) -> tuple[bool, tuple[tuple[str, bool, int | None, int | None], ...] | None]:
    """Snapshot REAL_HOME/.zoe entries excluding live `chat/` activity."""
    if not zoe_dir.exists():
        return (False, None)
    entries: list[tuple[str, bool, int | None, int | None]] = []
    for child in sorted(zoe_dir.iterdir(), key=lambda p: p.name):
        if child.name == "chat" or child.name.startswith(("ablation_", "verified_prime_crux_cache")):
            continue
        is_dir = child.is_dir()
        st = child.stat()
        entries.append((
            child.name,
            is_dir,
            None if is_dir else st.st_size,
            None if is_dir else st.st_mtime_ns,
        ))
    return (True, tuple(entries))


@pytest.fixture(autouse=True)
def isolated_home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    """Isolate HOME, XDG, ZOE_STATE_DIR, ZOE_BOOT_JSON, ZOE_UMA_DIR, and TMPDIR per test."""
    guarded_paths = (
        REAL_HOME / ".ablation",
        REAL_HOME / ".ablation" / "findings.db",
    )
    zoe_dir = REAL_HOME / ".zoe"
    before = {p: _stat_snapshot(p) for p in guarded_paths}
    before_zoe = _zoe_snapshot(zoe_dir)

    fake_home = tmp_path / "fake_home"
    sub_tmp = tmp_path / "tmp"
    (fake_home / ".config").mkdir(parents=True, exist_ok=True)
    (fake_home / ".cache").mkdir(parents=True, exist_ok=True)
    (fake_home / ".local" / "share").mkdir(parents=True, exist_ok=True)
    (fake_home / ".zoe").mkdir(parents=True, exist_ok=True)
    (fake_home / ".ablation" / "cache").mkdir(parents=True, exist_ok=True)
    (tmp_path / "zoe_state").mkdir(parents=True, exist_ok=True)
    (tmp_path / "run").mkdir(parents=True, exist_ok=True)
    (tmp_path / "mnt_uma").mkdir(parents=True, exist_ok=True)
    sub_tmp.mkdir(parents=True, exist_ok=True)

    monkeypatch.setenv("HOME", str(fake_home))
    monkeypatch.setenv("USERPROFILE", str(fake_home))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(fake_home / ".config"))
    monkeypatch.setenv("XDG_CACHE_HOME", str(fake_home / ".cache"))
    monkeypatch.setenv("XDG_DATA_HOME", str(fake_home / ".local" / "share"))
    monkeypatch.setenv("ZOE_STATE_DIR", str(tmp_path / "zoe_state"))
    monkeypatch.setenv("ZOE_BOOT_JSON", str(tmp_path / "run" / "zoe-boot-state.json"))
    monkeypatch.setenv("ZOE_UMA_DIR", str(tmp_path / "mnt_uma"))
    monkeypatch.setenv("ABLATION_CACHE_DIR", str(fake_home / ".ablation" / "cache"))
    monkeypatch.setenv("ZOE_ROOT", str(REPO_ROOT))
    monkeypatch.setenv("PYTHONDONTWRITEBYTECODE", "1")
    monkeypatch.setenv("TMPDIR", str(sub_tmp))
    monkeypatch.setenv("TEMP", str(sub_tmp))
    monkeypatch.setenv("TMP", str(sub_tmp))

    yield fake_home

    for p in guarded_paths:
        assert _stat_snapshot(p) == before[p], f"Real user path mutated during test: {p}"
    assert _zoe_snapshot(zoe_dir) == before_zoe, f"Real user path mutated during test: {zoe_dir}"


def _is_loopback_address(address: Any) -> bool:
    if isinstance(address, tuple) and address:
        host = address[0]
        if isinstance(host, (bytes, bytearray)):
            host = host.decode("ascii", "ignore")
        return str(host).strip("[]").lower() in LOOPBACK_HOSTS
    return True


def _tokenize_command(args: Any) -> list[str]:
    if isinstance(args, (list, tuple)):
        return [str(a) for a in args]
    if isinstance(args, (str, bytes)):
        raw = args.decode("utf-8", "replace") if isinstance(args, bytes) else args
        try:
            return shlex.split(raw)
        except ValueError:
            return raw.split()
    return [str(args)]


def _split_shell_segments(raw: str) -> list[list[str]]:
    try:
        lex = shlex.shlex(raw, posix=True, punctuation_chars=True)
        lex.whitespace_split = True
        tokens = list(lex)
    except ValueError:
        tokens = raw.split()
    segments: list[list[str]] = []
    cur: list[str] = []
    for tok in tokens:
        if tok in _SHELL_SPLIT_OPS:
            if cur:
                segments.append(cur)
                cur = []
        else:
            cur.append(tok)
    if cur:
        segments.append(cur)
    return segments


def _is_forbidden_segment(tokens: Sequence[str]) -> bool:
    if not tokens:
        return False
    exe_name = Path(tokens[0]).name.lower()
    if exe_name in _FORBIDDEN_EXECUTABLES:
        return True
    if exe_name == "git":
        i = 1
        while i < len(tokens):
            tok = tokens[i]
            if tok == "--":
                i += 1
                if i < len(tokens) and tokens[i].lower() == "push":
                    return True
                break
            if tok in _GIT_VALUE_FLAGS:
                i += 2
                continue
            if tok.startswith("-"):
                i += 1
                continue
            if tok.lower() == "push":
                return True
            break
    if exe_name in _SHELL_NAMES:
        for idx, tok in enumerate(tokens[1:], start=1):
            if tok in ("-c", "-lc", "-ce", "-lce") and idx + 1 < len(tokens):
                inner = tokens[idx + 1]
                if _SHELL_FORBIDDEN_RE.search(inner) or any(
                    _is_forbidden_segment(seg) for seg in _split_shell_segments(inner)
                ):
                    return True
    return False


def _is_forbidden_command(args: Any, *, shell: bool = False) -> bool:
    if shell and isinstance(args, (str, bytes)):
        raw = args.decode("utf-8", "replace") if isinstance(args, bytes) else args
        if _SHELL_FORBIDDEN_RE.search(raw):
            return True
        return any(_is_forbidden_segment(seg) for seg in _split_shell_segments(raw))
    tokens = _tokenize_command(args)
    if _is_forbidden_segment(tokens):
        return True
    if isinstance(args, (str, bytes)):
        raw = args.decode("utf-8", "replace") if isinstance(args, bytes) else args
        return any(_is_forbidden_segment(seg) for seg in _split_shell_segments(raw))
    return False


@pytest.fixture(scope="session", autouse=True)
def offline_and_seal_guard() -> Iterator[None]:
    """Enforce session-wide offline sockets, protected-path write protection, and intact SHA-256 seals."""
    orbit_n_before, orbit_fail_before = verify_sha256sums_manifest(ORBIT_SUMS_PATH, REPO_ROOT)
    pres_n_before, pres_fail_before = verify_sha256sums_manifest(PRES_SUMS_PATH, PRES_SUMS_PATH.parent)
    assert orbit_n_before == 47 and not orbit_fail_before, f"Pre-run Orbit seal error: {orbit_fail_before}"
    assert pres_n_before == 159 and not pres_fail_before, f"Pre-run Presentations seal error: {pres_fail_before}"

    orig_connect = socket.socket.connect
    orig_connect_ex = socket.socket.connect_ex
    orig_open = builtins.open
    orig_io_open = io.open
    orig_path_open = Path.open
    orig_path_touch = Path.touch
    orig_os_open = os.open
    orig_os_utime = os.utime
    at_fdcwd = getattr(os, "AT_FDCWD", -100)

    def _is_write_mode(mode: Any) -> bool:
        return any(m in str(mode) for m in ("w", "a", "x", "+"))

    def _assert_protected_write(target: Any) -> None:
        if isinstance(target, int) or not isinstance(target, (str, bytes, os.PathLike)):
            return
        raw_path = os.fsdecode(os.fspath(target))
        if not raw_path:
            return
        try:
            resolved = Path(raw_path).resolve()
        except (OSError, RuntimeError):
            resolved = Path(os.path.abspath(raw_path))
        for protected in _PROTECTED_PREFIXES:
            if resolved == protected or protected in resolved.parents:
                raise PermissionError(f"[PROTECTED_PATH_GUARD] Write blocked to {resolved}")

    def _assert_protected_write_at(path: Any, dir_fd: int | None = None) -> None:
        if dir_fd is None or not isinstance(path, (str, bytes, os.PathLike)):
            _assert_protected_write(path)
            return
        raw_path = os.fsdecode(os.fspath(path))
        if not raw_path or os.path.isabs(raw_path):
            _assert_protected_write(raw_path)
            return
        if dir_fd == at_fdcwd:
            base_dir = os.getcwd()
        else:
            try:
                base_dir = os.readlink(f"/proc/self/fd/{dir_fd}")
            except OSError:
                base_dir = ""
        if base_dir:
            _assert_protected_write(os.path.join(base_dir, raw_path))

    def guarded_connect(self: socket.socket, address: Any) -> Any:
        if self.family in (socket.AF_INET, socket.AF_INET6) and not _is_loopback_address(address):
            raise RuntimeError(f"[OFFLINE_GUARD] Blocked non-loopback connect: {address!r}")
        return orig_connect(self, address)

    def guarded_connect_ex(self: socket.socket, address: Any) -> int:
        if self.family in (socket.AF_INET, socket.AF_INET6) and not _is_loopback_address(address):
            raise RuntimeError(f"[OFFLINE_GUARD] Blocked non-loopback connect_ex: {address!r}")
        return orig_connect_ex(self, address)

    def guarded_open(file: Any, mode: str = "r", *args: Any, **kwargs: Any) -> Any:
        if _is_write_mode(mode):
            _assert_protected_write(file)
        return orig_open(file, mode, *args, **kwargs)

    def guarded_io_open(file: Any, mode: str = "r", *args: Any, **kwargs: Any) -> Any:
        if _is_write_mode(mode):
            _assert_protected_write(file)
        return orig_io_open(file, mode, *args, **kwargs)

    def guarded_path_open(self: Path, mode: str = "r", *args: Any, **kwargs: Any) -> Any:
        if _is_write_mode(mode):
            _assert_protected_write(self)
        return orig_path_open(self, mode, *args, **kwargs)

    def guarded_path_touch(self: Path, mode: int = 0o666, exist_ok: bool = True) -> None:
        _assert_protected_write(self)
        return orig_path_touch(self, mode=mode, exist_ok=exist_ok)

    def guarded_os_open(
        path: Any,
        flags: int,
        mode: int = 0o777,
        *,
        dir_fd: int | None = None,
    ) -> int:
        if flags & _OS_WRITE_FLAGS:
            _assert_protected_write_at(path, dir_fd=dir_fd)
        return orig_os_open(path, flags, mode, dir_fd=dir_fd)

    def guarded_os_utime(path: Any, *args: Any, **kwargs: Any) -> None:
        if isinstance(path, (str, bytes, os.PathLike)):
            _assert_protected_write_at(path, dir_fd=kwargs.get("dir_fd"))
        return orig_os_utime(path, *args, **kwargs)

    socket.socket.connect = guarded_connect  # type: ignore[method-assign]
    socket.socket.connect_ex = guarded_connect_ex  # type: ignore[method-assign]
    builtins.open = guarded_open  # type: ignore[assignment]
    io.open = guarded_io_open  # type: ignore[assignment]
    Path.open = guarded_path_open  # type: ignore[method-assign]
    Path.touch = guarded_path_touch  # type: ignore[method-assign]
    os.open = guarded_os_open  # type: ignore[assignment]
    os.utime = guarded_os_utime  # type: ignore[assignment]
    try:
        yield
    finally:
        socket.socket.connect = orig_connect  # type: ignore[method-assign]
        socket.socket.connect_ex = orig_connect_ex  # type: ignore[method-assign]
        builtins.open = orig_open  # type: ignore[assignment]
        io.open = orig_io_open  # type: ignore[assignment]
        Path.open = orig_path_open  # type: ignore[method-assign]
        Path.touch = orig_path_touch  # type: ignore[method-assign]
        os.open = orig_os_open  # type: ignore[assignment]
        os.utime = orig_os_utime  # type: ignore[assignment]

        orbit_n_after, orbit_fail_after = verify_sha256sums_manifest(ORBIT_SUMS_PATH, REPO_ROOT)
        pres_n_after, pres_fail_after = verify_sha256sums_manifest(PRES_SUMS_PATH, PRES_SUMS_PATH.parent)
        assert orbit_n_after == 47 and not orbit_fail_after, f"Orbit seal modified: {orbit_fail_after}"
        assert pres_n_after == 159 and not pres_fail_after, f"Presentations seal modified: {pres_fail_after}"


@pytest.fixture(autouse=True)
def offline_guard(monkeypatch: pytest.MonkeyPatch) -> dict[str, int]:
    """Per-test guard blocking external URLs, non-loopback sockets, and forbidden subprocess commands."""
    counters: dict[str, int] = {
        "socket_loopback_calls": 0,
        "non_loopback_blocked": 0,
        "subprocess_calls": 0,
        "forbidden_commands_blocked": 0,
    }
    orig_connect = socket.socket.connect
    orig_connect_ex = socket.socket.connect_ex
    orig_create_conn = socket.create_connection
    orig_urlopen = urllib.request.urlopen
    orig_popen = subprocess.Popen

    def _check_host(host: Any) -> None:
        if isinstance(host, (bytes, bytearray)):
            host = host.decode("ascii", "ignore")
        cleaned = str(host).strip("[]").lower()
        if cleaned not in LOOPBACK_HOSTS:
            counters["non_loopback_blocked"] += 1
            raise RuntimeError(f"Offline guard blocked non-loopback host: {host!r}")

    def guarded_connect(self: socket.socket, address: Any) -> Any:
        if self.family in (socket.AF_INET, socket.AF_INET6) and isinstance(address, tuple) and address:
            _check_host(address[0])
            counters["socket_loopback_calls"] += 1
        return orig_connect(self, address)

    def guarded_connect_ex(self: socket.socket, address: Any) -> int:
        if self.family in (socket.AF_INET, socket.AF_INET6) and isinstance(address, tuple) and address:
            _check_host(address[0])
            counters["socket_loopback_calls"] += 1
        return orig_connect_ex(self, address)

    def guarded_create_connection(address: tuple[Any, int], *args: Any, **kwargs: Any) -> Any:
        _check_host(address[0])
        counters["socket_loopback_calls"] += 1
        return orig_create_conn(address, *args, **kwargs)

    def guarded_urlopen(url: Any, *args: Any, **kwargs: Any) -> Any:
        raw = getattr(url, "full_url", str(url))
        parsed = urlparse(raw)
        if parsed.scheme in ("http", "https", "ws", "wss"):
            _check_host(parsed.hostname or "")
        return orig_urlopen(url, *args, **kwargs)

    def guarded_popen(args: Any, *pargs: Any, **kwargs: Any) -> Any:
        if _is_forbidden_command(args, shell=bool(kwargs.get("shell", False))):
            counters["forbidden_commands_blocked"] += 1
            raise RuntimeError(f"Operational guard blocked forbidden command: {args!r}")
        counters["subprocess_calls"] += 1
        return orig_popen(args, *pargs, **kwargs)

    monkeypatch.setattr(socket.socket, "connect", guarded_connect)
    monkeypatch.setattr(socket.socket, "connect_ex", guarded_connect_ex)
    monkeypatch.setattr(socket, "create_connection", guarded_create_connection)
    monkeypatch.setattr(urllib.request, "urlopen", guarded_urlopen)
    monkeypatch.setattr(subprocess, "Popen", guarded_popen)
    return counters


def gemos_env(tmp_path: Path, extra: Mapping[str, str] | None = None) -> dict[str, str]:
    """Construct isolated subprocess environment with pinned zoe_docs PYTHONPATH."""
    env = os.environ.copy()
    existing = [
        p for p in env.get("PYTHONPATH", "").split(os.pathsep)
        if p and p not in _PINNED_SYS_PATHS
    ]
    env["PYTHONPATH"] = os.pathsep.join([*_PINNED_SYS_PATHS, *existing])
    env["ZOE_ROOT"] = str(REPO_ROOT)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["MPLBACKEND"] = "Agg"

    fake_home = tmp_path / "fake_home"
    sub_tmp = tmp_path / "tmp"
    for d in (
        fake_home / ".config",
        fake_home / ".cache",
        fake_home / ".local" / "share",
        fake_home / ".zoe",
        fake_home / ".ablation" / "cache",
        tmp_path / "zoe_state",
        tmp_path / "run",
        tmp_path / "mnt_uma",
        sub_tmp,
    ):
        d.mkdir(parents=True, exist_ok=True)

    env["HOME"] = str(fake_home)
    env["USERPROFILE"] = str(fake_home)
    env["XDG_CONFIG_HOME"] = str(fake_home / ".config")
    env["XDG_CACHE_HOME"] = str(fake_home / ".cache")
    env["XDG_DATA_HOME"] = str(fake_home / ".local" / "share")
    env["ZOE_STATE_DIR"] = str(tmp_path / "zoe_state")
    env["ZOE_BOOT_JSON"] = str(tmp_path / "run" / "zoe-boot-state.json")
    env["ZOE_UMA_DIR"] = str(tmp_path / "mnt_uma")
    env["ABLATION_CACHE_DIR"] = str(fake_home / ".ablation" / "cache")
    env["TMPDIR"] = str(sub_tmp)
    env["TEMP"] = str(sub_tmp)
    env["TMP"] = str(sub_tmp)
    env["NO_PROXY"] = "127.0.0.1,localhost,::1"
    if extra:
        env.update(extra)
    return env


def run_gemos_cli(
    args: Sequence[str],
    tmp_path: Path,
    *,
    via_unified_cli: bool = False,
    timeout: int = 90,
) -> subprocess.CompletedProcess[str]:
    """Invoke `gemos_view` (or `unified_cli gemos`) in an isolated subprocess."""
    arg_list = [str(a) for a in args]
    if arg_list and arg_list[0] == "verify":
        raise ValueError("Do not invoke `gemos_view verify` against REPO_ROOT; use run_suite_verifier(--no-write)")
    mod = "guiai.gem.unified_cli" if via_unified_cli else "guiai.gem.gemos_view"
    prefix = ["gemos"] if via_unified_cli else []
    cmd = [PYTHON_BIN, "-m", mod, *prefix, *arg_list]
    return subprocess.run(
        cmd,
        cwd=str(REPO_ROOT),
        env=gemos_env(tmp_path),
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
    )


def run_suite_verifier(
    args: Sequence[str] = ("--no-write", "--json"),
    tmp_path: Path | None = None,
    *,
    timeout: int = 120,
) -> subprocess.CompletedProcess[str]:
    """Invoke scripts/verify_zoe_gem_os_suite.py strictly with --no-write."""
    arg_list = [str(a) for a in args]
    if "--no-write" not in arg_list:
        arg_list.append("--no-write")
    env = gemos_env(tmp_path) if tmp_path is not None else os.environ.copy()
    if tmp_path is None:
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        env["ZOE_ROOT"] = str(REPO_ROOT)
        existing = [p for p in env.get("PYTHONPATH", "").split(os.pathsep) if p and p not in _PINNED_SYS_PATHS]
        env["PYTHONPATH"] = os.pathsep.join([*_PINNED_SYS_PATHS, *existing])
    return subprocess.run(
        [PYTHON_BIN, str(SUITE_VERIFIER_SCRIPT), *arg_list],
        cwd=str(REPO_ROOT),
        env=env,
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
    )


def run_runtime_cli(
    args: Sequence[str],
    tmp_path: Path,
    *,
    stdin_text: str | None = None,
    extra_env: Mapping[str, str] | None = None,
    timeout: int = 90,
) -> subprocess.CompletedProcess[str]:
    """Invoke `guiai.gem.zoe_gem_os.zoe_os_runtime` in an isolated subprocess."""
    cmd = [PYTHON_BIN, "-m", "guiai.gem.zoe_gem_os.zoe_os_runtime", *[str(a) for a in args]]
    return subprocess.run(
        cmd,
        cwd=str(REPO_ROOT),
        env=gemos_env(tmp_path, extra=extra_env),
        input=stdin_text,
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
    )


def parse_json_stdout(proc: subprocess.CompletedProcess[str]) -> dict[str, Any]:
    """Parse stdout of a CLI process as JSON, raising AssertionError on failure."""
    try:
        parsed = json.loads(proc.stdout)
    except json.JSONDecodeError as exc:
        raise AssertionError(
            f"Expected valid JSON stdout (rc={proc.returncode}), got error={exc}\n"
            f"STDOUT:\n{proc.stdout[:600]}\nSTDERR:\n{proc.stderr[:600]}"
        ) from exc
    assert isinstance(parsed, dict), f"Expected JSON object, got {type(parsed).__name__}"
    return parsed


def dispatch_shell_sequence(
    commands: Sequence[str],
    state_dir: Path,
    report: dict[str, Any],
    capsys: Any,
) -> list[tuple[str, bool, str]]:
    """Invoke `zoe_os_runtime._dispatch_shell_cmd` over a sequence of commands."""
    from guiai.gem.zoe_gem_os import zoe_os_runtime

    results: list[tuple[str, bool, str]] = []
    capsys.readouterr()
    for cmd in commands:
        keep_running = zoe_os_runtime._dispatch_shell_cmd(cmd, state_dir, report)
        captured = capsys.readouterr()
        results.append((cmd, keep_running, captured.out))
    return results


def import_m2_verifier(symbol: str) -> Any:
    """Import an M2 GEOS64 deliverable from `guiai.gem.zoe_gem_os` (fails crisply if missing)."""
    pkg = importlib.import_module("guiai.gem.zoe_gem_os")
    if hasattr(pkg, symbol):
        return getattr(pkg, symbol)
    geos64_mod = importlib.import_module("guiai.gem.zoe_gem_os.geos64")
    if hasattr(geos64_mod, symbol):
        pytest.fail(
            f"M2 contract symbol {symbol!r} exists in geos64.py but is not exported in "
            "guiai.gem.zoe_gem_os.__init__ (PROJECT.md Interface Contracts)"
        )
    pytest.fail(
        f"Missing M2 deliverable {symbol!r} in guiai.gem.zoe_gem_os (PROJECT.md Interface Contracts)"
    )


def assert_no_em_dashes(text: str, label: str = "text") -> None:
    """Assert zero U+2014 em dashes appear in text."""
    count = text.count(EM_DASH)
    assert count == 0, f"Found {count} U+2014 em dash(es) in {label}"


def assert_v2_constitutional_invariants(
    payload: Mapping[str, Any],
    *,
    require_offline_keys: bool = False,
) -> None:
    """Assert Zoe-GEM OS v2 constitutional safety and zero-token/offline invariants."""
    false_flags = (
        "auto_flash_allowed",
        "sentience_claimed",
        "l5_agi_qualified",
        "clinical_action_authorized",
        "flight_control_authorized",
        "cure_claim",
        "production_ready",
        "unbreakable_claim",
        "zoe_clone_claimed",
    )
    for key in false_flags:
        if key in payload:
            assert payload[key] is False, f"Expected {key}=False, got {payload[key]!r}"
    if "experimental_only" in payload:
        assert payload["experimental_only"] is True
    if "loopback_only" in payload:
        assert payload["loopback_only"] is True
    elif require_offline_keys:
        raise AssertionError("Expected loopback_only=True in payload")
    if "external_actions" in payload:
        assert payload["external_actions"] == 0
    elif require_offline_keys:
        raise AssertionError("Expected external_actions=0 in payload")
    for tok_key in ("tokens_used", "cloud_tokens_used"):
        if tok_key in payload:
            assert payload[tok_key] == 0, f"Expected {tok_key}=0, got {payload[tok_key]!r}"


def inspect_png_image(
    png_path: Path,
    *,
    expected_size: tuple[int, int] | None = None,
    min_colors: int = 4,
    min_stddev: float = 5.0,
    allowed_palette: set[tuple[int, int, int]] | None = None,
) -> dict[str, Any]:
    """Programmatically verify PNG integrity, dimensions, color diversity, variance, and palette."""
    from PIL import Image, ImageStat

    assert png_path.is_file() and png_path.stat().st_size > 256, f"Missing or tiny PNG: {png_path}"
    with Image.open(png_path) as im:
        im.verify()
    with Image.open(png_path) as im:
        rgb = im.convert("RGB")
        size = rgb.size
        if expected_size is not None:
            assert size == expected_size, f"Expected PNG size {expected_size}, got {size} for {png_path}"
        stat = ImageStat.Stat(rgb)
        max_std = max(stat.stddev)
        assert max_std >= min_stddev, f"PNG appears blank/low-variance ({max_std:.2f}): {png_path}"
        colors = rgb.getcolors(maxcolors=262144)
        unique_colors = len(colors) if colors is not None else 262144
        assert unique_colors >= min_colors, f"PNG has too few colors ({unique_colors} < {min_colors}): {png_path}"
        if allowed_palette is not None:
            assert colors is not None, f"Too many colors to verify strict palette membership: {png_path}"
            invalid = [rgb_val for _, rgb_val in colors if rgb_val not in allowed_palette]
            assert not invalid, f"Found {len(invalid)} non-palette RGB colors (sample={invalid[:5]}) in {png_path}"
        return {
            "path": str(png_path),
            "bytes": png_path.stat().st_size,
            "size": size,
            "mode": im.mode,
            "unique_colors": unique_colors,
            "max_stddev": round(max_std, 3),
            "mean": [round(v, 2) for v in stat.mean],
        }
