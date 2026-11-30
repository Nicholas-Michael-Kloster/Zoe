"""Shared opaque-box E2E test helpers, runners, fixtures, and assertion contracts."""

from __future__ import annotations

import gzip
import hashlib
import json
import os
import re
import shutil
import signal
import struct
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Iterable, Mapping, Sequence

import numpy as np
import pytest
from PIL import Image
from pypdf import PdfReader

REAL_TOOLS_DIR = Path("/home/cowboy/medical_research/real_tools")
DOSSIER_DIR = Path("/home/cowboy/medical_research/neuro_oncology_live")
E2E_FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures"
TIMELINE_DEMO_E2E = E2E_FIXTURES_DIR / "timeline_demo_e2e.json"

ALL_10_SUBCOMMANDS = (
    "doctor",
    "info",
    "trials",
    "timeline",
    "biobert-bench",
    "dossier",
    "clash-audit",
    "bbb-miner",
    "mri-diff",
    "shield",
)

BUILD_8_SUBCOMMANDS = (
    "trials",
    "timeline",
    "biobert-bench",
    "dossier",
    "clash-audit",
    "bbb-miner",
    "mri-diff",
    "shield",
)

OUTER_8_SISTERS = (
    "Gemma",
    "Eliza",
    "Sage",
    "Tosi",
    "Mono",
    "Flora",
    "Tetra",
    "Lumen",
)

STANDALONE_SHIMS = (
    "find_trials.py",
    "fda_clash_auditor.py",
    "flora_bbb_drug_miner.py",
    "fl41_migraine_shield.py",
)

ISO_UTC_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?Z$")
SSN_RE = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")
PERSONAL_EMAIL_RE = re.compile(
    r"\b[A-Za-z0-9._%+-]+@(?:gmail|yahoo|hotmail|outlook|icloud|proton|protonmail|aol)\.[A-Za-z]{2,}\b",
    re.IGNORECASE,
)
GENERAL_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")

SENTIENCE_PHRASES = (
    "i am sentient",
    "i am conscious",
    "i feel emotions",
    "i have feelings",
    "i am alive",
    "alive ai",
    "sentient ai",
)


def _base_env(env_overrides: Mapping[str, str | None] | None = None) -> dict[str, str]:
    env = os.environ.copy()
    existing_pp = env.get("PYTHONPATH", "")
    rt_str = str(REAL_TOOLS_DIR)
    env["PYTHONPATH"] = f"{rt_str}{os.pathsep}{existing_pp}" if existing_pp else rt_str
    env["PYTHONUTF8"] = "1"
    env.setdefault("QT_QPA_PLATFORM", "offscreen")
    if env_overrides:
        for k, v in env_overrides.items():
            if v is None:
                env.pop(k, None)
            else:
                env[k] = str(v)
    return env


def offline_env() -> dict[str, str]:
    """Return proxy environment variables that block outbound HTTP/HTTPS requests."""
    dead_proxy = "http://127.0.0.1:1"
    return {
        "HTTP_PROXY": dead_proxy,
        "HTTPS_PROXY": dead_proxy,
        "ALL_PROXY": dead_proxy,
        "http_proxy": dead_proxy,
        "https_proxy": dead_proxy,
        "all_proxy": dead_proxy,
    }


def resolve_console_script() -> str:
    """Locate installed neuro-suite console script or fail with clear message."""
    found = shutil.which("neuro-suite")
    if found:
        return found
    sibling = Path(sys.executable).parent / "neuro-suite"
    if sibling.exists() and os.access(sibling, os.X_OK):
        return str(sibling)
    raise FileNotFoundError(
        "neuro-suite console script not found on PATH or beside sys.executable"
    )


def run_neuro_suite(
    args: Sequence[str],
    cwd: Path,
    timeout: int = 45,
    env_overrides: Mapping[str, str | None] | None = None,
    use_console_script: bool = False,
) -> subprocess.CompletedProcess[str]:
    """Run neuro-suite CLI strictly as an opaque-box subprocess."""
    if use_console_script:
        exe = resolve_console_script()
        cmd = [exe, *[str(a) for a in args]]
    else:
        cmd = [sys.executable, "-m", "neuro_suite", *[str(a) for a in args]]
    return subprocess.run(
        cmd,
        cwd=str(cwd),
        env=_base_env(env_overrides),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
        check=False,
    )


def run_legacy_shim(
    script_name: str,
    args: Sequence[str],
    cwd: Path,
    timeout: int = 45,
    env_overrides: Mapping[str, str | None] | None = None,
) -> subprocess.CompletedProcess[str]:
    """Run one of the 4 standalone legacy scripts via subprocess."""
    script_path = REAL_TOOLS_DIR / script_name
    assert script_path.exists(), f"Missing standalone shim: {script_path}"
    cmd = [sys.executable, str(script_path), *[str(a) for a in args]]
    return subprocess.run(
        cmd,
        cwd=str(cwd),
        env=_base_env(env_overrides),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
        check=False,
    )


def assert_no_em_dash(text: str, context: str = "output") -> None:
    """Assert text contains zero U+2014 em dashes."""
    assert "\u2014" not in text, f"Forbidden U+2014 em dash detected in {context}"


def assert_no_pii(text: str, allow_public_trial_contacts: bool = False) -> None:
    """Assert text contains zero third-party PII (SSNs or personal emails)."""
    assert not SSN_RE.search(text), "Forbidden SSN-like pattern detected"
    assert not PERSONAL_EMAIL_RE.search(text), "Forbidden personal email detected"
    if not allow_public_trial_contacts:
        emails = GENERAL_EMAIL_RE.findall(text)
        filtered = [
            e
            for e in emails
            if not e.lower().endswith("@example.invalid")
            and "noreply" not in e.lower()
        ]
        assert not filtered, f"Unexpected email-like PII detected: {filtered}"


def assert_no_sentience(text: str, context: str = "output") -> None:
    """Assert text contains zero sentience claims."""
    low = text.lower()
    for phrase in SENTIENCE_PHRASES:
        assert phrase not in low, f"Forbidden sentience claim {phrase!r} in {context}"


def _walk_strings(obj: Any) -> Iterable[str]:
    if isinstance(obj, str):
        yield obj
    elif isinstance(obj, dict):
        for k, v in obj.items():
            if isinstance(k, str):
                yield k
            yield from _walk_strings(v)
    elif isinstance(obj, (list, tuple)):
        for item in obj:
            yield from _walk_strings(item)


def assert_clean_error(
    res: subprocess.CompletedProcess[str],
    allowed_codes: tuple[int, ...] = (1, 2),
) -> None:
    """Verify clean non-zero CLI failure with stderr message and zero tracebacks."""
    assert res.returncode in allowed_codes, (
        f"Expected returncode in {allowed_codes}, got {res.returncode}. "
        f"stdout={res.stdout!r}, stderr={res.stderr!r}"
    )
    err_out = (res.stderr or "").strip()
    assert err_out, f"Expected concise error on stderr, got empty stderr (stdout={res.stdout!r})"
    assert "Traceback (most recent call last):" not in res.stderr, (
        f"Uncaught Python traceback in stderr:\n{res.stderr}"
    )
    assert_no_em_dash(res.stdout + "\n" + res.stderr, context="error output")


def assert_envelope(data: dict[str, Any]) -> None:
    """Verify mandatory non-clinical JSON envelope and R2 hygiene."""
    assert isinstance(data, dict), f"Expected JSON object dict, got {type(data)}"
    assert isinstance(data.get("source"), str) and data["source"].strip(), (
        f"Missing or empty 'source' in envelope: {list(data.keys())}"
    )
    retrieved = data.get("retrieved_utc")
    assert isinstance(retrieved, str) and ISO_UTC_RE.match(retrieved), (
        f"Invalid or missing ISO-8601 UTC 'retrieved_utc': {retrieved!r}"
    )
    try:
        datetime.fromisoformat(retrieved.replace("Z", "+00:00"))
    except ValueError as exc:
        raise AssertionError(f"Calendar-invalid ISO-8601 UTC 'retrieved_utc': {retrieved!r}") from exc
    disclaimer = data.get("disclaimer")
    assert isinstance(disclaimer, str) and "not medical advice" in disclaimer.lower(), (
        f"Disclaimer must explicitly state 'not medical advice', got: {disclaimer!r}"
    )
    assert data.get("advisory_only") is True, f"advisory_only must be True: {data.get('advisory_only')!r}"
    assert data.get("clinical_action_authorized") is False, (
        f"clinical_action_authorized must be False: {data.get('clinical_action_authorized')!r}"
    )
    assert data.get("sentience_claimed") is False, (
        f"sentience_claimed must be False: {data.get('sentience_claimed')!r}"
    )
    for s in _walk_strings(data):
        assert_no_em_dash(s, context="JSON payload")
        assert_no_sentience(s, context="JSON payload")


def assert_1page_pdf(pdf_path: Path) -> str:
    """Verify 1-page PDF using pypdf and /usr/bin/pdftotext (when available)."""
    assert pdf_path.exists(), f"PDF not created: {pdf_path}"
    raw = pdf_path.read_bytes()
    assert len(raw) > 1000, f"PDF suspiciously small ({len(raw)} bytes): {pdf_path}"
    assert raw.startswith(b"%PDF-"), f"Invalid PDF header: {raw[:16]!r}"

    reader = PdfReader(str(pdf_path))
    assert len(reader.pages) == 1, f"Expected strictly 1-page PDF, got {len(reader.pages)} pages"
    pypdf_text = reader.pages[0].extract_text() or ""

    pdftotext_bin = shutil.which("pdftotext") or ("/usr/bin/pdftotext" if Path("/usr/bin/pdftotext").exists() else None)
    pdftotext_text = ""
    if pdftotext_bin:
        proc = subprocess.run(
            [pdftotext_bin, str(pdf_path), "-"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=20,
            check=False,
        )
        assert proc.returncode == 0, f"pdftotext failed: {proc.stderr}"
        pdftotext_text = proc.stdout or ""

    combined = f"{pypdf_text}\n{pdftotext_text}".strip()
    assert combined, "PDF extracted text is completely empty"
    assert "not medical advice" in combined.lower(), (
        f"PDF text missing non-clinical disclaimer ('not medical advice'): {combined[:400]!r}"
    )
    assert_no_em_dash(combined, context=f"PDF {pdf_path.name}")
    assert_no_sentience(combined, context=f"PDF {pdf_path.name}")
    return combined


def assert_valid_png(png_path: Path) -> tuple[int, int, float]:
    """Verify valid non-blank PNG image via magic bytes, PIL, and numpy std."""
    assert png_path.exists(), f"PNG not created: {png_path}"
    raw = png_path.read_bytes()
    assert raw.startswith(b"\x89PNG\r\n\x1a\n"), f"Invalid PNG magic bytes in {png_path}"
    with Image.open(png_path) as img:
        assert img.format == "PNG", f"Unexpected image format: {img.format}"
        width, height = img.size
        assert width >= 300 and height >= 200, f"PNG too small: {width}x{height}"
        arr = np.asarray(img)
        std_val = float(arr.std())
        assert std_val > 1.0, f"PNG appears blank (std={std_val:.4f})"
        return width, height, std_val


def write_nifti_gz(
    path: Path,
    array_3d: np.ndarray,
    voxel_mm: tuple[float, float, float] = (2.0, 2.0, 2.0),
) -> Path:
    """Write a standard little-endian float32 NIfTI-1 .nii.gz volume using pure Python struct."""
    arr = np.asarray(array_3d, dtype="<f4")
    assert arr.ndim == 3, f"Expected 3D array, got shape {arr.shape}"
    nx, ny, nz = arr.shape
    vx, vy, vz = float(voxel_mm[0]), float(voxel_mm[1]), float(voxel_mm[2])

    header = bytearray(348)
    struct.pack_into("<i", header, 0, 348)  # sizeof_hdr
    struct.pack_into("<8h", header, 40, 3, nx, ny, nz, 1, 1, 1, 1)  # dim
    struct.pack_into("<h", header, 70, 16)  # datatype = NIFTI_TYPE_FLOAT32
    struct.pack_into("<h", header, 72, 32)  # bitpix
    struct.pack_into("<8f", header, 76, 1.0, vx, vy, vz, 1.0, 1.0, 1.0, 1.0)  # pixdim
    struct.pack_into("<f", header, 108, 352.0)  # vox_offset
    struct.pack_into("<f", header, 112, 1.0)  # scl_slope
    struct.pack_into("<f", header, 116, 0.0)  # scl_inter
    header[123] = 2  # xyzt_units = NIFTI_UNITS_MM
    struct.pack_into("<h", header, 252, 1)  # qform_code
    struct.pack_into("<h", header, 254, 1)  # sform_code
    struct.pack_into("<4f", header, 280, -vx, 0.0, 0.0, (nx * vx) / 2.0)
    struct.pack_into("<4f", header, 296, 0.0, vy, 0.0, -(ny * vy) / 2.0)
    struct.pack_into("<4f", header, 312, 0.0, 0.0, vz, -(nz * vz) / 2.0)
    header[344:348] = b"n+1\x00"

    extender = b"\x00\x00\x00\x00"
    path.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(path, "wb") as fh:
        fh.write(bytes(header))
        fh.write(extender)
        fh.write(arr.tobytes(order="F"))
    return path


def _make_brain_phantom(
    shape: tuple[int, int, int] = (32, 32, 24),
    lesion_center: tuple[float, float, float] = (20.0, 16.0, 12.0),
    lesion_radius: float = 3.2,
    lesion_intensity: float = 220.0,
) -> np.ndarray:
    nx, ny, nz = shape
    x, y, z = np.ogrid[:nx, :ny, :nz]
    cx, cy, cz = nx / 2.0, ny / 2.0, nz / 2.0
    brain_mask = (
        ((x - cx) / (nx * 0.36)) ** 2
        + ((y - cy) / (ny * 0.40)) ** 2
        + ((z - cz) / (nz * 0.36)) ** 2
    ) <= 1.0
    vol = np.zeros(shape, dtype=np.float32)
    grad = np.broadcast_to(75.0 + 10.0 * np.sin(x / 3.0), shape)
    vol[brain_mask] = grad[brain_mask]
    lx, ly, lz = lesion_center
    lesion_mask = ((x - lx) ** 2 + (y - ly) ** 2 + (z - lz) ** 2) <= (lesion_radius ** 2)
    vol[lesion_mask & brain_mask] = lesion_intensity
    return vol


@pytest.fixture(scope="session")
def session_mri_cache(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Path]:
    """Session-scoped deterministic local NIfTI-1 phantom volumes for offline MRI tests."""
    root = tmp_path_factory.mktemp("e2e_mri_local_cache")
    baseline = write_nifti_gz(
        root / "baseline_t1.nii.gz",
        _make_brain_phantom(
            shape=(32, 32, 24),
            lesion_center=(20.0, 16.0, 12.0),
            lesion_radius=3.0,
            lesion_intensity=210.0,
        ),
        voxel_mm=(2.0, 2.0, 2.0),
    )
    followup = write_nifti_gz(
        root / "followup_gd.nii.gz",
        _make_brain_phantom(
            shape=(32, 32, 24),
            lesion_center=(21.0, 16.5, 12.0),
            lesion_radius=4.2,
            lesion_intensity=245.0,
        ),
        voxel_mm=(2.0, 2.0, 2.0),
    )
    zero_var = write_nifti_gz(
        root / "zero_variance.nii.gz",
        np.full((16, 16, 12), 42.0, dtype=np.float32),
        voxel_mm=(2.0, 2.0, 2.0),
    )
    grid_64 = write_nifti_gz(
        root / "grid_64x64x32.nii.gz",
        _make_brain_phantom(
            shape=(64, 64, 32),
            lesion_center=(40.0, 32.0, 16.0),
            lesion_radius=6.0,
            lesion_intensity=230.0,
        ),
        voxel_mm=(1.5, 1.5, 1.5),
    )
    grid_32 = write_nifti_gz(
        root / "grid_32x32x16.nii.gz",
        _make_brain_phantom(
            shape=(32, 32, 16),
            lesion_center=(21.0, 16.0, 8.0),
            lesion_radius=3.5,
            lesion_intensity=230.0,
        ),
        voxel_mm=(3.0, 3.0, 3.0),
    )
    return {
        "dir": root,
        "baseline": baseline,
        "followup": followup,
        "zero_var": zero_var,
        "grid_64": grid_64,
        "grid_32": grid_32,
    }


@pytest.fixture(scope="session")
def session_public_mri_dir(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Session-scoped directory for downloaded open-access MRI datasets."""
    return tmp_path_factory.mktemp("e2e_mri_public_cache")


@pytest.fixture(scope="session")
def session_biobert_cache(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Session-scoped directory for UniProt/ClinVar benchmark cache."""
    return tmp_path_factory.mktemp("e2e_biobert_cache")


def snapshot_live_desktop() -> dict[str, Any]:
    """Capture non-mutating snapshot of GNOME Night Light, PipeWire volume, and default shield cache."""
    default_state_path = Path.home() / ".cache" / "fl41_migraine_shield_state.json"
    default_exists = default_state_path.exists()
    default_mtime_ns: int | None = None
    default_sha256: str | None = None
    if default_exists:
        default_mtime_ns = os.stat(default_state_path).st_mtime_ns
        default_sha256 = hashlib.sha256(default_state_path.read_bytes()).hexdigest()
    snap: dict[str, Any] = {
        "night_light_enabled": None,
        "night_light_temp": None,
        "wpctl_volume": None,
        "default_state_exists": default_exists,
        "default_state_mtime_ns": default_mtime_ns,
        "default_state_sha256": default_sha256,
    }
    if shutil.which("gsettings"):
        r1 = subprocess.run(
            ["gsettings", "get", "org.gnome.settings-daemon.plugins.color", "night-light-enabled"],
            capture_output=True, text=True, timeout=5, check=False,
        )
        r2 = subprocess.run(
            ["gsettings", "get", "org.gnome.settings-daemon.plugins.color", "night-light-temperature"],
            capture_output=True, text=True, timeout=5, check=False,
        )
        if r1.returncode == 0:
            snap["night_light_enabled"] = r1.stdout.strip()
        if r2.returncode == 0:
            snap["night_light_temp"] = r2.stdout.strip()
    if shutil.which("wpctl"):
        rw = subprocess.run(
            ["wpctl", "get-volume", "@DEFAULT_AUDIO_SINK@"],
            capture_output=True, text=True, timeout=5, check=False,
        )
        if rw.returncode == 0:
            snap["wpctl_volume"] = rw.stdout.strip()
    return snap


def assert_desktop_unchanged(before: dict[str, Any]) -> None:
    """Verify dry-run shield tests did not mutate live desktop or ~/.cache state."""
    after = snapshot_live_desktop()
    assert after["night_light_enabled"] == before["night_light_enabled"], (
        f"GNOME night-light-enabled mutated: {before} -> {after}"
    )
    assert after["night_light_temp"] == before["night_light_temp"], (
        f"GNOME night-light-temperature mutated: {before} -> {after}"
    )
    assert after["wpctl_volume"] == before["wpctl_volume"], (
        f"PipeWire volume mutated: {before} -> {after}"
    )
    assert after["default_state_exists"] == before["default_state_exists"], (
        "Default ~/.cache/fl41_migraine_shield_state.json was created/removed"
    )
    assert after["default_state_mtime_ns"] == before["default_state_mtime_ns"], (
        "Default ~/.cache/fl41_migraine_shield_state.json mtime was modified"
    )
    assert after["default_state_sha256"] == before["default_state_sha256"], (
        "Default ~/.cache/fl41_migraine_shield_state.json content was modified"
    )


def terminate_pid_if_alive(pid_file: Path) -> None:
    """Best-effort cleanup for daemon PID files created during dry-run tests."""
    if not pid_file.exists():
        return
    try:
        pid = int(pid_file.read_text(encoding="utf-8").strip())
    except (ValueError, OSError):
        return
    try:
        os.kill(pid, signal.SIGTERM)
    except ProcessLookupError:
        return
    except OSError:
        return


def parse_json_output(res: subprocess.CompletedProcess[str], out_json: Path | None = None) -> dict[str, Any]:
    """Load JSON either from out_json path or stdout."""
    if out_json is not None:
        assert out_json.exists(), f"Expected JSON file not found: {out_json}"
        raw = out_json.read_text(encoding="utf-8")
    else:
        raw = res.stdout
    assert_no_em_dash(raw, context="raw JSON output")
    return json.loads(raw)
