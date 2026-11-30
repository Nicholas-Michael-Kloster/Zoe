"""Build 8 (Lumen -1,0): FL-41 Optical + Acoustic Migraine Shield OS Daemon."""

from __future__ import annotations

import argparse
import errno
import fcntl
import io
import json
import math
import os
import random
import re
import shutil
import signal
import struct
import subprocess
import sys
import tempfile
import threading
import time
import wave
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from neuro_suite.core.formatting import (
    assert_no_em_dashes,
    build_json_envelope,
    dumps_json,
    strip_em_dashes,
    utc_now_iso,
)
from neuro_suite.core.validation import (
    ValidationError,
    validate_float_range,
    validate_nonempty_str,
)

BUILD_ID: int = 8
SISTER: str = "Lumen"
COORDS: tuple[int, int] = (-1, 0)
SUBCOMMAND: str = "shield"

STATE_FILE = Path.home() / ".cache" / "fl41_migraine_shield_state.json"
PID_FILE = Path.home() / ".cache" / "fl41_migraine_shield.pid"
GNOME_COLOR_SCHEMA = "org.gnome.settings-daemon.plugins.color"
GNOME_COLOR_KEYS: tuple[str, ...] = (
    "night-light-enabled",
    "night-light-schedule-automatic",
    "night-light-schedule-from",
    "night-light-schedule-to",
    "night-light-temperature",
)

LEVEL_PRESETS: dict[str, dict[str, Any]] = {
    "mild": {"temp": 2900, "overlay_alpha": 32, "max_vol": 0.55},
    "standard": {"temp": 2350, "overlay_alpha": 54, "max_vol": 0.45},
    "deep": {"temp": 1850, "overlay_alpha": 78, "max_vol": 0.35},
}

MIN_VOL = 0.05
MAX_VOL = 1.0

_DRY_RUN_MEMORY_STATE: dict[str, Any] = {}


def _run(cmd: list[str], *, timeout: float = 3.0) -> tuple[int, str]:
    try:
        cp = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
        out = (cp.stdout or "").strip() or (cp.stderr or "").strip()
        return cp.returncode, out
    except Exception as exc:
        return 1, strip_em_dashes(str(exc))


def validate_level(level: str) -> str:
    if not isinstance(level, str) or level not in LEVEL_PRESETS:
        raise ValidationError(
            f"Invalid --level {level!r}. Valid choices: {', '.join(LEVEL_PRESETS.keys())}."
        )
    return level


def validate_max_vol(max_vol: float | None) -> float | None:
    if max_vol is None:
        return None
    return validate_float_range(max_vol, MIN_VOL, MAX_VOL, name="--max-vol")


def detect_display_server(env: Mapping[str, str] | None = None) -> dict[str, Any]:
    """Detect X11/Wayland/headless display availability before initializing Qt."""
    e = os.environ if env is None else env
    display = (e.get("DISPLAY") or "").strip()
    wayland = (e.get("WAYLAND_DISPLAY") or "").strip()
    xdg_session = (e.get("XDG_SESSION_TYPE") or "").strip().lower()
    qt_platform = (e.get("QT_QPA_PLATFORM") or "").strip()

    offscreen_platforms = {"offscreen", "minimal", "minimalegl", "vnc", "linuxfb"}
    if qt_platform:
        if qt_platform.lower() in offscreen_platforms:
            return {
                "has_display": True,
                "session_type": f"qt-{qt_platform.lower()}",
                "recommended_qt_platform": qt_platform,
                "display": display,
                "wayland_display": wayland,
            }
        has_disp = bool(display or wayland)
        return {
            "has_display": has_disp,
            "session_type": xdg_session or ("wayland" if wayland else ("x11" if display else "headless")),
            "recommended_qt_platform": qt_platform if has_disp else None,
            "display": display,
            "wayland_display": wayland,
        }

    if wayland:
        return {
            "has_display": True,
            "session_type": "wayland",
            "recommended_qt_platform": "wayland",
            "display": display,
            "wayland_display": wayland,
        }
    if display:
        return {
            "has_display": True,
            "session_type": "x11",
            "recommended_qt_platform": "xcb",
            "display": display,
            "wayland_display": wayland,
        }
    return {
        "has_display": False,
        "session_type": "headless",
        "recommended_qt_platform": None,
        "display": "",
        "wayland_display": "",
    }


class DisplayBackend:
    """GNOME Night Light backend with dry-run isolation and strict exit checking."""

    def __init__(self, *, dry_run: bool = False) -> None:
        self.dry_run = bool(dry_run)

    def get_color_state(self) -> dict[str, Any]:
        if shutil.which("gsettings") is None:
            return {}
        out: dict[str, Any] = {}
        for k in GNOME_COLOR_KEYS:
            rc, val = _run(["gsettings", "get", GNOME_COLOR_SCHEMA, k])
            if rc == 0:
                out[k] = val
        return out

    def apply_night_light(self, temp_k: int) -> dict[str, Any]:
        cmds = [
            ["gsettings", "set", GNOME_COLOR_SCHEMA, "night-light-schedule-automatic", "false"],
            ["gsettings", "set", GNOME_COLOR_SCHEMA, "night-light-schedule-from", "0.0"],
            ["gsettings", "set", GNOME_COLOR_SCHEMA, "night-light-schedule-to", "24.0"],
            ["gsettings", "set", GNOME_COLOR_SCHEMA, "night-light-temperature", str(int(temp_k))],
            ["gsettings", "set", GNOME_COLOR_SCHEMA, "night-light-enabled", "true"],
        ]
        if self.dry_run:
            return {
                "ok": True,
                "simulated": True,
                "actions": [" ".join(c) for c in cmds],
                "errors": [],
            }
        if shutil.which("gsettings") is None:
            return {
                "ok": False,
                "simulated": False,
                "actions": [],
                "errors": ["gsettings binary not found on PATH"],
            }
        errors: list[str] = []
        actions: list[str] = []
        for cmd in cmds:
            rc, out = _run(cmd)
            if rc != 0:
                errors.append(f"{' '.join(cmd)} failed (rc={rc}): {out}")
            else:
                actions.append(" ".join(cmd))
        return {
            "ok": len(errors) == 0,
            "simulated": False,
            "actions": actions,
            "errors": errors,
        }

    def restore_night_light(self, saved_gnome: Any) -> dict[str, Any]:
        cmds: list[list[str]] = []
        if isinstance(saved_gnome, Mapping):
            for k in GNOME_COLOR_KEYS:
                if k in saved_gnome:
                    clean_v = re.sub(r"^uint32\s+", "", str(saved_gnome[k])).strip()
                    if clean_v:
                        cmds.append(["gsettings", "set", GNOME_COLOR_SCHEMA, k, clean_v])
        if not cmds:
            cmds.append(["gsettings", "set", GNOME_COLOR_SCHEMA, "night-light-enabled", "false"])

        if self.dry_run:
            return {
                "ok": True,
                "simulated": True,
                "actions": [" ".join(c) for c in cmds],
                "errors": [],
            }
        if shutil.which("gsettings") is None:
            return {
                "ok": False,
                "simulated": False,
                "actions": [],
                "errors": ["gsettings binary not found on PATH"],
            }
        errors: list[str] = []
        actions: list[str] = []
        for cmd in cmds:
            rc, out = _run(cmd)
            if rc != 0:
                errors.append(f"{' '.join(cmd)} failed (rc={rc}): {out}")
            else:
                actions.append(" ".join(cmd))
        return {
            "ok": len(errors) == 0,
            "simulated": False,
            "actions": actions,
            "errors": errors,
        }


class AudioBackend:
    """PipeWire wpctl volume ceiling and pure-stdlib local chime synthesizer."""

    def __init__(self, *, dry_run: bool = False) -> None:
        self.dry_run = bool(dry_run)

    def get_sink_info(self) -> dict[str, Any]:
        if shutil.which("wpctl") is None:
            return {"available": False, "volume": None, "muted": None}
        rc, out = _run(["wpctl", "get-volume", "@DEFAULT_AUDIO_SINK@"])
        if rc != 0:
            return {"available": False, "volume": None, "muted": None, "error": out}
        m = re.search(r"Volume:\s*([0-9.]+)", out)
        vol = float(m.group(1)) if m else None
        muted = "[MUTED]" in out.upper()
        return {"available": True, "volume": vol, "muted": muted}

    def get_volume(self) -> float | None:
        return self.get_sink_info().get("volume")

    def set_volume(self, vol: float) -> tuple[bool, str | None]:
        validated = validate_float_range(vol, MIN_VOL, MAX_VOL, name="volume")
        if self.dry_run:
            return True, None
        if shutil.which("wpctl") is None:
            return False, "wpctl binary not found on PATH"
        rc, out = _run(["wpctl", "set-volume", "@DEFAULT_AUDIO_SINK@", f"{validated:.2f}"])
        if rc != 0:
            return False, f"wpctl set-volume failed (rc={rc}): {out}"
        return True, None

    def enforce_ceiling(self, max_vol: float) -> dict[str, Any]:
        target = validate_float_range(max_vol, MIN_VOL, MAX_VOL, name="--max-vol")
        cur = self.get_volume()
        if self.dry_run:
            return {
                "enforced": False,
                "simulated": True,
                "current_volume": cur,
                "target_max_vol": target,
                "error": None,
            }
        if cur is not None and cur > target + 0.01:
            ok, err = self.set_volume(target)
            return {
                "enforced": ok,
                "simulated": False,
                "current_volume": cur,
                "target_max_vol": target,
                "error": err,
            }
        return {
            "enforced": False,
            "simulated": False,
            "current_volume": cur,
            "target_max_vol": target,
            "error": None,
        }

    @staticmethod
    def synthesize_chime_wav(
        duration_s: float = 0.45,
        sample_rate: int = 22050,
        peak_amp: float = 0.14,
    ) -> bytes:
        """Synthesize a gentle, migraine-safe 16-bit mono WAV chime in memory."""
        n_samples = max(1, int(round(duration_s * sample_rate)))
        fade_in_n = max(1, int(round(0.06 * sample_rate)))
        capped_amp = max(0.01, min(0.15, float(peak_amp)))
        rng = random.Random(42)
        pink_lp = 0.0
        pcm_samples: list[int] = []

        for i in range(n_samples):
            t = i / sample_rate
            if i < fade_in_n:
                env = 0.5 * (1.0 - math.cos(math.pi * i / fade_in_n))
            else:
                env = math.exp(-5.5 * (t - 0.06))
            tone = 0.72 * math.sin(2.0 * math.pi * 220.0 * t) + 0.28 * math.sin(
                2.0 * math.pi * 330.0 * t
            )
            white = rng.uniform(-1.0, 1.0)
            pink_lp = 0.96 * pink_lp + 0.04 * white
            sample = capped_amp * env * (0.90 * tone + 0.10 * pink_lp)
            sample = max(-capped_amp, min(capped_amp, sample))
            pcm_samples.append(int(round(sample * 32767.0)))

        buf = io.BytesIO()
        with wave.open(buf, "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(sample_rate)
            wf.writeframes(struct.pack(f"<{len(pcm_samples)}h", *pcm_samples))
        return buf.getvalue()

    def play_chime(self) -> dict[str, Any]:
        wav_bytes = self.synthesize_chime_wav()
        player = shutil.which("pw-play") or shutil.which("aplay")
        if self.dry_run:
            return {
                "requested": True,
                "played": False,
                "simulated": True,
                "player": player,
                "wav_bytes": len(wav_bytes),
            }
        if player is None:
            return {
                "requested": True,
                "played": False,
                "simulated": False,
                "player": None,
                "wav_bytes": len(wav_bytes),
                "warning": "Neither pw-play nor aplay found for local chime playback.",
            }
        with tempfile.TemporaryDirectory(prefix="fl41_chime_") as tmpdir:
            wav_path = Path(tmpdir) / "chime.wav"
            wav_path.write_bytes(wav_bytes)
            rc, out = _run([player, str(wav_path)], timeout=5.0)
            return {
                "requested": True,
                "played": rc == 0,
                "simulated": False,
                "player": player,
                "wav_bytes": len(wav_bytes),
                "error": None if rc == 0 else out,
            }


def get_gnome_color_state() -> dict[str, Any]:
    """Read current GNOME Night Light settings (read-only)."""
    return DisplayBackend(dry_run=False).get_color_state()


def get_sink_volume() -> float | None:
    """Read current PipeWire default audio sink volume (read-only)."""
    return AudioBackend(dry_run=False).get_volume()


def set_sink_volume(vol: float) -> None:
    """Set PipeWire default audio sink volume after range validation."""
    ok, err = AudioBackend(dry_run=False).set_volume(vol)
    if not ok:
        raise RuntimeError(err or "Failed to set PipeWire sink volume.")


def _validate_path_arg(
    raw: Path | str | None,
    label: str,
    *,
    reject_dir: bool = True,
) -> Path | None:
    if raw is None:
        return None
    if isinstance(raw, str):
        cleaned = validate_nonempty_str(raw, name=label)
        p = Path(cleaned).expanduser()
    else:
        if not str(raw).strip():
            raise ValidationError(f"{label} must not be empty.")
        p = Path(raw).expanduser()
    if reject_dir and p.exists() and p.is_dir():
        raise ValidationError(f"{label} points to an existing directory: {p}")
    return p


def _backup_corrupt_state(state_path: Path) -> Path:
    ts = int(time.time())
    candidate = state_path.with_name(f"{state_path.name}.corrupt.{ts}")
    idx = 1
    while candidate.exists():
        candidate = state_path.with_name(f"{state_path.name}.corrupt.{ts}.{idx}")
        idx += 1
    try:
        os.replace(state_path, candidate)
    except OSError:
        shutil.copy2(state_path, candidate)
    return candidate


def _load_state_safe(
    state_path: Path,
    *,
    raise_on_corrupt: bool = False,
) -> tuple[dict[str, Any], str | None]:
    if state_path.exists() and state_path.is_dir():
        raise ValidationError(f"state_file points to an existing directory: {state_path}")
    if not state_path.exists():
        return {}, None
    try:
        raw = state_path.read_text(encoding="utf-8")
        data = json.loads(raw)
        if not isinstance(data, dict):
            raise ValueError(f"Expected JSON object in {state_path}, got {type(data).__name__}.")
        return data, None
    except ValidationError:
        raise
    except (UnicodeDecodeError, json.JSONDecodeError, ValueError, OSError) as exc:
        backup = _backup_corrupt_state(state_path)
        msg = (
            f"Corrupt shield state file {state_path} ({exc}); "
            f"backed up to {backup}."
        )
        if raise_on_corrupt:
            raise RuntimeError(msg) from exc
        return {}, msg


def _save_state_atomic(state_path: Path, data: Mapping[str, Any]) -> None:
    state_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = state_path.with_name(f".{state_path.name}.{os.getpid()}.tmp")
    tmp_path.write_text(json.dumps(dict(data), indent=2) + "\n", encoding="utf-8")
    os.replace(tmp_path, state_path)


def _resolve_state_target(
    state_file: Path | str | None,
    *,
    dry_run: bool,
) -> tuple[Path | None, bool]:
    """Return (disk_state_path_or_None, use_memory_state)."""
    if state_file is not None:
        return _validate_path_arg(state_file, "state_file", reject_dir=True), False
    if dry_run:
        return None, True
    return _validate_path_arg(STATE_FILE, "state_file", reject_dir=True), False


def _read_effective_state(
    state_path: Path | None,
    use_memory: bool,
    *,
    raise_on_corrupt: bool = False,
) -> tuple[dict[str, Any], str | None]:
    if use_memory:
        return dict(_DRY_RUN_MEMORY_STATE), None
    assert state_path is not None
    return _load_state_safe(state_path, raise_on_corrupt=raise_on_corrupt)


def _write_effective_state(
    state_path: Path | None,
    use_memory: bool,
    data: Mapping[str, Any],
) -> None:
    if use_memory:
        _DRY_RUN_MEMORY_STATE.clear()
        _DRY_RUN_MEMORY_STATE.update(dict(data))
        return
    assert state_path is not None
    _save_state_atomic(state_path, data)


def _remove_effective_state(state_path: Path | None, use_memory: bool) -> None:
    if use_memory:
        _DRY_RUN_MEMORY_STATE.clear()
        return
    assert state_path is not None
    state_path.unlink(missing_ok=True)


def inspect_pid_file(pid_file: Path | str | None = None) -> dict[str, Any]:
    """Inspect daemon PID file status without mutating state."""
    pf = (
        _validate_path_arg(pid_file, "pid_file", reject_dir=True)
        if pid_file is not None
        else _validate_path_arg(PID_FILE, "pid_file", reject_dir=True)
    )
    assert pf is not None
    if not pf.exists():
        return {"pid_file": str(pf), "exists": False, "pid": None, "running": False, "stale": False}
    try:
        raw = pf.read_text(encoding="utf-8").strip()
        pid = int(raw.splitlines()[0].strip()) if raw else None
    except (OSError, ValueError):
        return {"pid_file": str(pf), "exists": True, "pid": None, "running": False, "stale": True}
    if pid is None or pid <= 0:
        return {"pid_file": str(pf), "exists": True, "pid": pid, "running": False, "stale": True}

    running = False
    try:
        os.kill(pid, 0)
        running = True
    except ProcessLookupError:
        running = False
    except PermissionError:
        running = True

    if running:
        stat_path = Path(f"/proc/{pid}/stat")
        if stat_path.is_file():
            try:
                stat_txt = stat_path.read_text(encoding="utf-8", errors="replace")
                rparen = stat_txt.rfind(")")
                if rparen != -1:
                    after = stat_txt[rparen + 2 :].split()
                    if after and after[0] == "Z":
                        running = False
            except OSError:
                pass

    return {
        "pid_file": str(pf),
        "exists": True,
        "pid": pid,
        "running": running,
        "stale": not running,
    }


def acquire_pid_lock(pid_file: Path | str) -> tuple[int, int | None]:
    """Acquire exclusive non-blocking flock on PID file and write current PID."""
    pf = _validate_path_arg(pid_file, "pid_file", reject_dir=True)
    assert pf is not None
    pf.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(pf, os.O_CREAT | os.O_RDWR, 0o644)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError as exc:
        existing_pid: int | None = None
        if exc.errno in (errno.EAGAIN, errno.EACCES):
            try:
                os.lseek(fd, 0, os.SEEK_SET)
                raw = os.read(fd, 64).decode("utf-8", errors="replace").strip()
                if raw:
                    existing_pid = int(raw.splitlines()[0].strip())
            except Exception:
                existing_pid = None
        os.close(fd)
        raise RuntimeError(
            f"Migraine shield daemon already running (pid={existing_pid}, pid_file={pf})."
        ) from exc

    stale_pid: int | None = None
    try:
        os.lseek(fd, 0, os.SEEK_SET)
        prev = os.read(fd, 64).decode("utf-8", errors="replace").strip()
        if prev:
            stale_pid = int(prev.splitlines()[0].strip())
    except Exception:
        stale_pid = None

    os.ftruncate(fd, 0)
    os.lseek(fd, 0, os.SEEK_SET)
    os.write(fd, f"{os.getpid()}\n".encode("ascii"))
    os.fsync(fd)
    return fd, stale_pid


def release_pid_lock(fd: int, pid_file: Path) -> None:
    """Remove PID file if owned by this process and release flock."""
    pf = Path(pid_file).expanduser()
    try:
        if pf.exists():
            try:
                content = pf.read_text(encoding="utf-8").strip()
                if content == str(os.getpid()):
                    pf.unlink(missing_ok=True)
            except OSError:
                pass
        try:
            fcntl.flock(fd, fcntl.LOCK_UN)
        except OSError:
            pass
    finally:
        try:
            os.close(fd)
        except OSError:
            pass


def _build_status_payload(
    *,
    saved: Mapping[str, Any],
    state_label: str,
    dry_run: bool,
    display_backend: DisplayBackend,
    audio_backend: AudioBackend,
    pid_info: Mapping[str, Any],
    warnings: list[str] | None = None,
    backend_errors: list[str] | None = None,
    chime_info: dict[str, Any] | None = None,
    extra: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    sink_info = audio_backend.get_sink_info()
    payload: dict[str, Any] = {
        "build_id": BUILD_ID,
        "sister": SISTER,
        "coords": list(COORDS),
        "shield_active": bool(saved.get("active", False)),
        "level": saved.get("level", "off") if saved.get("active", False) else "off",
        "target_temp_k": saved.get("target_temp") if saved.get("active", False) else None,
        "target_max_vol": saved.get("target_vol") if saved.get("active", False) else None,
        "live_gnome": display_backend.get_color_state(),
        "live_sink_volume": sink_info.get("volume"),
        "state_file": state_label,
        "state_persisted": state_label != "<dry-run:memory>",
        "dry_run": dry_run,
        "daemon_running": bool(pid_info.get("running", False)),
        "pid": pid_info.get("pid"),
        "pid_file": pid_info.get("pid_file"),
        "display_server": detect_display_server(),
        "chime": chime_info or {"requested": False, "played": False},
        "backend_errors": backend_errors or [],
        "warnings": warnings or [],
    }
    if extra:
        payload.update(dict(extra))
    return build_json_envelope(
        source="neuro_suite.builds.migraine_shield",
        payload=payload,
        retrieved_utc=utc_now_iso(),
    )


def get_status(
    *,
    dry_run: bool = False,
    state_file: Path | str | None = None,
    pid_file: Path | str | None = None,
) -> dict[str, Any]:
    """Return current FL-41 + PipeWire migraine shield status envelope."""
    state_path, use_memory = _resolve_state_target(state_file, dry_run=dry_run)
    eff_pid = (
        _validate_path_arg(pid_file, "pid_file", reject_dir=True)
        if pid_file is not None
        else (None if dry_run else _validate_path_arg(PID_FILE, "pid_file", reject_dir=True))
    )
    saved, warn = _read_effective_state(state_path, use_memory, raise_on_corrupt=True)
    state_label = "<dry-run:memory>" if use_memory else str(state_path)
    display_backend = DisplayBackend(dry_run=dry_run)
    audio_backend = AudioBackend(dry_run=dry_run)
    pid_info = (
        {"pid_file": "<dry-run:none>", "exists": False, "pid": None, "running": False, "stale": False}
        if eff_pid is None
        else inspect_pid_file(eff_pid)
    )
    warnings = [warn] if warn else []
    return _build_status_payload(
        saved=saved,
        state_label=state_label,
        dry_run=dry_run,
        display_backend=display_backend,
        audio_backend=audio_backend,
        pid_info=pid_info,
        warnings=warnings,
    )


def apply_shield_on(
    level: str = "standard",
    max_vol: float | None = None,
    *,
    dry_run: bool = False,
    chime: bool = False,
    state_file: Path | str | None = None,
    pid_file: Path | str | None = None,
) -> dict[str, Any]:
    """Enable GNOME Night Light attenuation + PipeWire volume ceiling."""
    lvl = validate_level(level)
    validated_vol = validate_max_vol(max_vol)
    preset = LEVEL_PRESETS[lvl]
    target_temp = int(preset["temp"])
    target_vol = float(validated_vol if validated_vol is not None else preset["max_vol"])

    state_path, use_memory = _resolve_state_target(state_file, dry_run=dry_run)
    eff_pid = (
        _validate_path_arg(pid_file, "pid_file", reject_dir=True)
        if pid_file is not None
        else (None if dry_run else _validate_path_arg(PID_FILE, "pid_file", reject_dir=True))
    )
    state_label = "<dry-run:memory>" if use_memory else str(state_path)
    display_backend = DisplayBackend(dry_run=dry_run)
    audio_backend = AudioBackend(dry_run=dry_run)

    existing_before = bool(state_path is not None and state_path.exists())
    snap, warn = _read_effective_state(state_path, use_memory, raise_on_corrupt=False)
    warnings: list[str] = [warn] if warn else []

    if not snap:
        snap = {
            "active": False,
            "saved_utc": utc_now_iso(),
            "gnome": display_backend.get_color_state(),
            "sink_volume": audio_backend.get_volume(),
        }
        if not use_memory:
            _write_effective_state(state_path, False, snap)

    disp_res = display_backend.apply_night_light(target_temp)
    errors: list[str] = list(disp_res.get("errors", []))

    cur_vol = audio_backend.get_volume()
    if cur_vol is not None and cur_vol > target_vol:
        ok_vol, vol_err = audio_backend.set_volume(target_vol)
        if not ok_vol and vol_err:
            errors.append(vol_err)

    if not dry_run and errors:
        if not existing_before and not use_memory and state_path is not None:
            state_path.unlink(missing_ok=True)
        raise RuntimeError("; ".join(errors))

    snap["active"] = True
    snap["level"] = lvl
    snap["target_temp"] = target_temp
    snap["target_vol"] = target_vol
    _write_effective_state(state_path, use_memory, snap)

    chime_info = audio_backend.play_chime() if chime else {"requested": False, "played": False}
    if chime_info.get("warning"):
        warnings.append(str(chime_info["warning"]))

    pid_info = (
        {"pid_file": "<dry-run:none>", "exists": False, "pid": None, "running": False, "stale": False}
        if eff_pid is None
        else inspect_pid_file(eff_pid)
    )
    return _build_status_payload(
        saved=snap,
        state_label=state_label,
        dry_run=dry_run,
        display_backend=display_backend,
        audio_backend=audio_backend,
        pid_info=pid_info,
        warnings=warnings,
        backend_errors=errors,
        chime_info=chime_info,
        extra={"display_actions": disp_res.get("actions", [])},
    )


def apply_shield_off(
    *,
    dry_run: bool = False,
    chime: bool = False,
    state_file: Path | str | None = None,
    pid_file: Path | str | None = None,
) -> dict[str, Any]:
    """Disable shield and restore prior GNOME Night Light and PipeWire volume."""
    state_path, use_memory = _resolve_state_target(state_file, dry_run=dry_run)
    eff_pid = (
        _validate_path_arg(pid_file, "pid_file", reject_dir=True)
        if pid_file is not None
        else (None if dry_run else _validate_path_arg(PID_FILE, "pid_file", reject_dir=True))
    )
    state_label = "<dry-run:memory>" if use_memory else str(state_path)
    display_backend = DisplayBackend(dry_run=dry_run)
    audio_backend = AudioBackend(dry_run=dry_run)

    snap, warn = _read_effective_state(state_path, use_memory, raise_on_corrupt=False)
    warnings: list[str] = [warn] if warn else []
    errors: list[str] = []

    if snap:
        saved_gnome = snap.get("gnome")
        if saved_gnome is not None and not isinstance(saved_gnome, Mapping):
            warnings.append(
                f"Ignored non-mapping saved gnome settings ({type(saved_gnome).__name__}); "
                "falling back to default night-light restore."
            )
            saved_gnome = None
        disp_res = display_backend.restore_night_light(saved_gnome)
        errors.extend(disp_res.get("errors", []))
        orig_vol = snap.get("sink_volume")
        if orig_vol is not None:
            try:
                ok_vol, vol_err = audio_backend.set_volume(float(orig_vol))
                if not ok_vol and vol_err:
                    errors.append(vol_err)
            except (ValidationError, TypeError, ValueError) as exc:
                warnings.append(f"Skipped restoring invalid/out-of-range prior volume: {exc}")
        if not dry_run and errors:
            raise RuntimeError("; ".join(errors))
        _remove_effective_state(state_path, use_memory)
    else:
        disp_res = display_backend.restore_night_light(None)
        errors.extend(disp_res.get("errors", []))
        if not dry_run and errors:
            raise RuntimeError("; ".join(errors))

    chime_info = audio_backend.play_chime() if chime else {"requested": False, "played": False}
    if chime_info.get("warning"):
        warnings.append(str(chime_info["warning"]))

    pid_info = (
        {"pid_file": "<dry-run:none>", "exists": False, "pid": None, "running": False, "stale": False}
        if eff_pid is None
        else inspect_pid_file(eff_pid)
    )
    return _build_status_payload(
        saved={"active": False},
        state_label=state_label,
        dry_run=dry_run,
        display_backend=display_backend,
        audio_backend=audio_backend,
        pid_info=pid_info,
        warnings=warnings,
        backend_errors=errors,
        chime_info=chime_info,
        extra={"display_actions": disp_res.get("actions", [])},
    )


def run_daemon(
    level: str = "standard",
    max_vol: float | None = None,
    *,
    dry_run: bool = False,
    chime: bool = False,
    state_file: Path | str | None = None,
    pid_file: Path | str | None = None,
    poll_interval: float = 0.5,
) -> dict[str, Any]:
    """Run headless migraine shield daemon with flock PID file and signal restoration."""
    lvl = validate_level(level)
    validated_vol = validate_max_vol(max_vol)
    preset = LEVEL_PRESETS[lvl]
    target_vol = float(validated_vol if validated_vol is not None else preset["max_vol"])
    validated_state_path, _ = _resolve_state_target(state_file, dry_run=dry_run)

    temp_pid_dir: tempfile.TemporaryDirectory[str] | None = None
    if pid_file is not None:
        eff_pid_file = _validate_path_arg(pid_file, "pid_file", reject_dir=True)
        assert eff_pid_file is not None
    elif dry_run:
        temp_pid_dir = tempfile.TemporaryDirectory(prefix="fl41_daemon_dry_")
        eff_pid_file = Path(temp_pid_dir.name) / "shield.pid"
    else:
        eff_pid_file = _validate_path_arg(PID_FILE, "pid_file", reject_dir=True)
        assert eff_pid_file is not None

    lock_fd, stale_pid = acquire_pid_lock(eff_pid_file)
    stop_event = threading.Event()
    prev_sigterm = signal.getsignal(signal.SIGTERM)
    prev_sigint = signal.getsignal(signal.SIGINT)

    def _on_signal(_signum: int, _frame: Any) -> None:
        stop_event.set()

    signal.signal(signal.SIGTERM, _on_signal)
    signal.signal(signal.SIGINT, _on_signal)

    audio_backend = AudioBackend(dry_run=dry_run)
    try:
        on_status = apply_shield_on(
            lvl,
            validated_vol,
            dry_run=dry_run,
            chime=chime,
            state_file=state_file,
            pid_file=eff_pid_file,
        )
        if stale_pid is not None:
            on_status.setdefault("warnings", []).append(
                f"Recovered stale PID lockfile (prior pid={stale_pid})."
            )
        while not stop_event.is_set():
            audio_backend.enforce_ceiling(target_vol)
            stop_event.wait(timeout=max(0.05, float(poll_interval)))
    finally:
        try:
            signal.signal(signal.SIGTERM, prev_sigterm)
            signal.signal(signal.SIGINT, prev_sigint)
        except Exception:
            pass
        try:
            off_status = apply_shield_off(
                dry_run=dry_run,
                chime=False,
                state_file=state_file,
                pid_file=eff_pid_file,
            )
        finally:
            release_pid_lock(lock_fd, eff_pid_file)
            if temp_pid_dir is not None:
                temp_pid_dir.cleanup()

    off_status["daemon_stopped"] = True
    off_status["daemon_running"] = False
    return off_status


def stop_daemon(
    *,
    pid_file: Path | str | None = None,
    dry_run: bool = False,
    state_file: Path | str | None = None,
    timeout_s: float = 5.0,
) -> dict[str, Any]:
    """Stop a running headless migraine shield daemon via SIGTERM."""
    validated_state = (
        _validate_path_arg(state_file, "state_file", reject_dir=True)
        if state_file is not None
        else None
    )
    if dry_run and pid_file is None:
        return build_json_envelope(
            source="neuro_suite.builds.migraine_shield",
            payload={
                "build_id": BUILD_ID,
                "sister": SISTER,
                "coords": list(COORDS),
                "stopped": False,
                "simulated": True,
                "dry_run": True,
                "daemon_running": False,
                "stale_cleaned": False,
                "pid": None,
                "pid_file": "<dry-run:none>",
                "shield_active": False,
                "level": "off",
                "state_file": str(validated_state) if validated_state is not None else "<dry-run:memory>",
            },
            retrieved_utc=utc_now_iso(),
        )

    eff_pid = _validate_path_arg(
        pid_file if pid_file is not None else PID_FILE,
        "pid_file",
        reject_dir=True,
    )
    assert eff_pid is not None
    info = inspect_pid_file(eff_pid)
    stale_cleaned = False
    stopped = False
    stopped_pid: int | None = info.get("pid")

    if info["exists"] and not info["running"]:
        eff_pid.unlink(missing_ok=True)
        stale_cleaned = True
    elif info["running"] and stopped_pid is not None:
        os.kill(stopped_pid, signal.SIGTERM)
        deadline = time.monotonic() + max(0.2, float(timeout_s))
        while time.monotonic() < deadline:
            cur = inspect_pid_file(eff_pid)
            if not cur["running"]:
                stopped = True
                break
            time.sleep(0.05)
        if not stopped:
            raise RuntimeError(
                f"Timed out waiting for daemon pid={stopped_pid} ({eff_pid}) to exit on SIGTERM."
            )
        if eff_pid.exists():
            eff_pid.unlink(missing_ok=True)

    status = get_status(dry_run=dry_run, state_file=state_file, pid_file=eff_pid)
    status["stopped"] = stopped
    status["stale_cleaned"] = stale_cleaned
    status["stopped_pid"] = stopped_pid if stopped else None
    return status


def render_systemd_unit(
    level: str = "standard",
    max_vol: float | None = None,
) -> str:
    """Render a systemd --user service unit for continuous headless shield operation."""
    lvl = validate_level(level)
    validated_vol = validate_max_vol(max_vol)

    ns_bin = shutil.which("neuro-suite")
    exec_prefix = ns_bin if ns_bin else f"{sys.executable} -m neuro_suite"
    vol_flag = f" --max-vol {validated_vol:.2f}" if validated_vol is not None else ""

    lines = [
        "[Unit]",
        "Description=FL-41 Optical and Acoustic Migraine Shield Daemon (non-clinical research tool)",
        "After=graphical-session.target pipewire.service wireplumber.service",
        "Wants=pipewire.service",
        "",
        "[Service]",
        "Type=simple",
        f"ExecStart={exec_prefix} shield --daemon --level {lvl}{vol_flag}",
        f"ExecStop={exec_prefix} shield --stop-daemon",
        "KillSignal=SIGTERM",
        "TimeoutStopSec=10",
        "Restart=on-failure",
        "RestartSec=3",
        "",
        "[Install]",
        "WantedBy=default.target",
        "",
    ]
    return assert_no_em_dashes("\n".join(lines), context="systemd unit")


def launch_gui(
    level: str = "standard",
    max_vol: float | None = None,
    *,
    dry_run: bool = False,
    state_file: Path | str | None = None,
    pid_file: Path | str | None = None,
) -> int:
    """Launch multi-monitor PyQt6 FL-41 control dock + translucent rose-amber overlay."""
    lvl = validate_level(level)
    validated_vol = validate_max_vol(max_vol)
    if state_file is not None:
        _validate_path_arg(state_file, "state_file", reject_dir=True)
    if pid_file is not None:
        _validate_path_arg(pid_file, "pid_file", reject_dir=True)
    disp_info = detect_display_server()
    if not disp_info["has_display"]:
        sys.stderr.write(
            "Error: No X11 or Wayland display server detected (DISPLAY and WAYLAND_DISPLAY are unset). "
            "Use headless CLI modes (--on, --off, --status, --daemon) instead of --gui.\n"
        )
        return 1

    if disp_info["recommended_qt_platform"] and not os.environ.get("QT_QPA_PLATFORM"):
        os.environ["QT_QPA_PLATFORM"] = str(disp_info["recommended_qt_platform"])

    try:
        from PyQt6.QtCore import Qt, QTimer
        from PyQt6.QtGui import QColor, QFont, QGuiApplication, QPainter
        from PyQt6.QtWidgets import (
            QApplication,
            QHBoxLayout,
            QLabel,
            QPushButton,
            QSlider,
            QVBoxLayout,
            QWidget,
        )
    except ImportError as exc:
        sys.stderr.write(
            strip_em_dashes(f"Error: PyQt6 is required for --gui mode ({exc}).\n")
        )
        return 1

    class FL41TintOverlay(QWidget):
        """Click-through calibrated FL-41 rose-amber optical notch overlay."""

        def __init__(self) -> None:
            super().__init__(
                None,
                Qt.WindowType.FramelessWindowHint
                | Qt.WindowType.WindowStaysOnTopHint
                | Qt.WindowType.Tool
                | Qt.WindowType.WindowTransparentForInput,
            )
            self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
            self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
            self._alpha = 48

        def set_alpha(self, alpha: int) -> None:
            self._alpha = max(0, min(115, int(alpha)))
            self.update()

        def paintEvent(self, _ev: Any) -> None:
            if self._alpha <= 0:
                return
            p = QPainter(self)
            p.fillRect(self.rect(), QColor(228, 128, 124, self._alpha))
            p.end()

    class ShieldDock(QWidget):
        def __init__(self, init_level: str, init_vol: float | None) -> None:
            super().__init__()
            self.setWindowTitle("FL-41 Optical + Acoustic Migraine Shield (Non-Clinical)")
            self.setFixedWidth(420)
            self.setStyleSheet(
                """
                QWidget { background: #140d0c; color: #f4e4dc; font-family: sans-serif; }
                QPushButton {
                    background: #271715; color: #f5cdc4; border: 1px solid #7a4540;
                    border-radius: 7px; padding: 8px 12px; font-weight: 700;
                }
                QPushButton:hover { background: #3b221f; border-color: #f4a498; color: #fff; }
                """
            )
            self.overlays: list[FL41TintOverlay] = []
            self.active = False
            self.level = init_level
            preset = LEVEL_PRESETS[init_level]
            self.max_vol = float(init_vol if init_vol is not None else preset["max_vol"])
            self._audio = AudioBackend(dry_run=dry_run)

            lay = QVBoxLayout(self)
            lay.setContentsMargins(14, 12, 14, 12)
            lay.setSpacing(10)

            self.lbl_title = QLabel("FL-41 MIGRAINE SHIELD : OFF")
            self.lbl_title.setFont(QFont("Monospace", 10, QFont.Weight.Bold))
            self.lbl_title.setStyleSheet("color: #f5cdc4;")
            lay.addWidget(self.lbl_title)

            row_lvl = QHBoxLayout()
            self.btn_toggle = QPushButton("TURN SHIELD ON")
            self.btn_toggle.clicked.connect(self.toggle_shield)
            row_lvl.addWidget(self.btn_toggle, stretch=2)
            for lv in ("mild", "standard", "deep"):
                b = QPushButton(lv.upper())
                b.clicked.connect(lambda _c=False, choice=lv: self.set_level(choice))
                row_lvl.addWidget(b)
            lay.addLayout(row_lvl)

            init_alpha = int(preset["overlay_alpha"])
            self.lbl_tint = QLabel(
                f"FL-41 Rose-Amber Optical Notch Strength: {int(round(init_alpha / 255.0 * 100.0))}%"
            )
            self.sl_tint = QSlider(Qt.Orientation.Horizontal)
            self.sl_tint.setRange(0, 95)
            self.sl_tint.setValue(init_alpha)
            self.sl_tint.valueChanged.connect(self._on_tint)
            lay.addWidget(self.lbl_tint)
            lay.addWidget(self.sl_tint)

            init_vol_pct = int(round(self.max_vol * 100))
            self.lbl_vol = QLabel(f"PipeWire Acoustic Volume Ceiling: {init_vol_pct}%")
            self.sl_vol = QSlider(Qt.Orientation.Horizontal)
            self.sl_vol.setRange(5, 100)
            self.sl_vol.setValue(init_vol_pct)
            self.sl_vol.valueChanged.connect(self._on_vol)
            lay.addWidget(self.lbl_vol)
            lay.addWidget(self.sl_vol)

            self.guard = QTimer(self)
            self.guard.timeout.connect(self._enforce_audio_ceiling)
            self.guard.start(600)

        def _clear_overlays(self) -> None:
            for ov in self.overlays:
                ov.hide()
                ov.close()
                ov.deleteLater()
            self.overlays.clear()

        def _sync_overlays(self, alpha: int) -> None:
            self._clear_overlays()
            screens = QGuiApplication.screens()
            if not screens:
                primary = QApplication.primaryScreen()
                if primary is not None:
                    screens = [primary]
            for scr in screens:
                ov = FL41TintOverlay()
                ov.setGeometry(scr.geometry())
                ov.set_alpha(alpha)
                ov.show()
                self.overlays.append(ov)

        def _on_tint(self, v: int) -> None:
            pct = int(round(v / 255.0 * 100.0))
            self.lbl_tint.setText(f"FL-41 Rose-Amber Optical Notch Strength: {pct}%")
            for ov in self.overlays:
                ov.set_alpha(v)

        def _on_vol(self, v: int) -> None:
            self.max_vol = v / 100.0
            self.lbl_vol.setText(f"PipeWire Acoustic Volume Ceiling: {v}%")
            if self.active:
                self._enforce_audio_ceiling()

        def _enforce_audio_ceiling(self) -> None:
            if not self.active:
                return
            self._audio.enforce_ceiling(self.max_vol)

        def set_level(self, lvl: str) -> None:
            self.level = validate_level(lvl)
            pr = LEVEL_PRESETS[self.level]
            self.sl_tint.setValue(int(pr["overlay_alpha"]))
            self.sl_vol.setValue(int(round(pr["max_vol"] * 100)))
            if self.active:
                apply_shield_on(
                    self.level,
                    self.max_vol,
                    dry_run=dry_run,
                    state_file=state_file,
                    pid_file=pid_file,
                )
                self._update_ui()

        def toggle_shield(self) -> None:
            if not self.active:
                apply_shield_on(
                    self.level,
                    self.max_vol,
                    dry_run=dry_run,
                    state_file=state_file,
                    pid_file=pid_file,
                )
                self._sync_overlays(self.sl_tint.value())
                self.raise_()
                self.active = True
            else:
                self._clear_overlays()
                apply_shield_off(
                    dry_run=dry_run,
                    state_file=state_file,
                    pid_file=pid_file,
                )
                self.active = False
            self._update_ui()

        def _update_ui(self) -> None:
            if self.active:
                pr = LEVEL_PRESETS[self.level]
                self.lbl_title.setText(
                    f"FL-41 SHIELD : ACTIVE ({self.level.upper()} {pr['temp']}K | CAP {int(self.max_vol * 100)}%)"
                )
                self.lbl_title.setStyleSheet("color: #f4a498;")
                self.btn_toggle.setText("TURN SHIELD OFF")
                self.btn_toggle.setStyleSheet(
                    "background:#4c1d24; color:#fecdd3; border:1px solid #fb7185; "
                    "border-radius:7px; padding:8px 12px; font-weight:800;"
                )
            else:
                self.lbl_title.setText("FL-41 MIGRAINE SHIELD : OFF (Restored)")
                self.lbl_title.setStyleSheet("color: #f5cdc4;")
                self.btn_toggle.setText("TURN SHIELD ON")
                self.btn_toggle.setStyleSheet("")

        def closeEvent(self, ev: Any) -> None:
            self._clear_overlays()
            if self.active:
                try:
                    apply_shield_off(
                        dry_run=dry_run,
                        state_file=state_file,
                        pid_file=pid_file,
                    )
                except Exception:
                    pass
            super().closeEvent(ev)

    app = QApplication(sys.argv)
    dock = ShieldDock(lvl, validated_vol)
    app.screenAdded.connect(lambda _s: dock._sync_overlays(dock.sl_tint.value()) if dock.active else None)
    app.screenRemoved.connect(lambda _s: dock._sync_overlays(dock.sl_tint.value()) if dock.active else None)
    dock.show()
    return int(app.exec())


def _add_shield_arguments(parser: argparse.ArgumentParser) -> argparse.ArgumentParser:
    g = parser.add_mutually_exclusive_group(required=True)
    g.add_argument(
        "--on",
        action="store_true",
        help="Enable FL-41 blue-cut and PipeWire audio ceiling immediately.",
    )
    g.add_argument(
        "--off",
        action="store_true",
        help="Disable shield and restore prior display and audio settings.",
    )
    g.add_argument(
        "--status",
        action="store_true",
        help="Print current display, PipeWire, and daemon shield status as JSON.",
    )
    g.add_argument(
        "--gui",
        action="store_true",
        help="Launch desktop control dock and multi-monitor FL-41 rose-amber overlay.",
    )
    g.add_argument(
        "--daemon",
        action="store_true",
        help="Run continuous headless shield daemon with flock PID lockfile and audio watchdog.",
    )
    g.add_argument(
        "--stop-daemon",
        action="store_true",
        help="Send SIGTERM to a running headless migraine shield daemon.",
    )
    g.add_argument(
        "--systemd-unit",
        action="store_true",
        help="Print a systemd --user service unit for the migraine shield daemon.",
    )
    parser.add_argument(
        "--level",
        default="standard",
        choices=tuple(LEVEL_PRESETS.keys()),
        help="Optical and acoustic attenuation preset (default: standard).",
    )
    parser.add_argument(
        "--max-vol",
        type=float,
        default=None,
        help="PipeWire speaker volume ceiling between 0.05 and 1.0.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Simulate display/audio/chime mutations without changing live desktop settings.",
    )
    parser.add_argument(
        "--chime",
        action="store_true",
        help="Play (or simulate in --dry-run) a gentle local migraine-safe audio chime.",
    )
    parser.add_argument(
        "--state-file",
        default=None,
        help="Override state file path (isolates from ~/.cache/fl41_migraine_shield_state.json).",
    )
    parser.add_argument(
        "--pid-file",
        default=None,
        help="Override daemon PID lockfile path.",
    )
    parser.add_argument(
        "--out-json",
        default=None,
        help="Optional file path to write JSON output envelope.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Wrap --systemd-unit output in standardized JSON envelope.",
    )
    return parser


def register_parser(
    subparsers: argparse._SubParsersAction[Any],
) -> argparse.ArgumentParser:
    """Register the `shield` subcommand on the unified neuro_suite parser."""
    parser: argparse.ArgumentParser = subparsers.add_parser(
        SUBCOMMAND,
        help="FL-41 Optical + Acoustic Migraine Shield OS Daemon (GNOME + PipeWire).",
        description=(
            "Offline local desktop light/sound attenuation tool for migraine photophobia "
            "and phonophobia workflow comfort (NOT medical advice)."
        ),
    )
    _add_shield_arguments(parser)
    parser.set_defaults(_handler=run_cli)
    return parser


def _emit_json_result(payload: dict[str, Any], out_json: Path | None) -> None:
    text = dumps_json(payload)
    if out_json is not None:
        if out_json.exists() and out_json.is_dir():
            raise ValidationError(f"--out-json points to an existing directory: {out_json}")
        out_json.parent.mkdir(parents=True, exist_ok=True)
        out_json.write_text(text + "\n", encoding="utf-8")
    sys.stdout.write(text + "\n")


def run_cli(args: argparse.Namespace) -> int:
    """Execute Build 8 (`shield`) CLI logic and return exit code (0/1/2)."""
    level = validate_level(getattr(args, "level", "standard"))
    max_vol = validate_max_vol(getattr(args, "max_vol", None))
    dry_run = bool(getattr(args, "dry_run", False))
    chime = bool(getattr(args, "chime", False))
    state_file = _validate_path_arg(
        getattr(args, "state_file", None), "--state-file", reject_dir=True
    )
    pid_file = _validate_path_arg(
        getattr(args, "pid_file", None), "--pid-file", reject_dir=True
    )
    out_json = _validate_path_arg(
        getattr(args, "out_json", None), "--out-json", reject_dir=True
    )
    as_json = bool(getattr(args, "json", False))

    if getattr(args, "systemd_unit", False):
        unit_text = render_systemd_unit(level=level, max_vol=max_vol)
        if as_json or out_json is not None:
            env_payload = build_json_envelope(
                source="neuro_suite.builds.migraine_shield",
                payload={
                    "build_id": BUILD_ID,
                    "sister": SISTER,
                    "coords": list(COORDS),
                    "level": level,
                    "target_max_vol": max_vol,
                    "systemd_unit": unit_text,
                },
                retrieved_utc=utc_now_iso(),
            )
            if as_json:
                _emit_json_result(env_payload, out_json)
            else:
                if out_json is not None:
                    out_json.parent.mkdir(parents=True, exist_ok=True)
                    out_json.write_text(dumps_json(env_payload) + "\n", encoding="utf-8")
                sys.stdout.write(unit_text)
        else:
            sys.stdout.write(unit_text)
        return 0

    if getattr(args, "on", False):
        res = apply_shield_on(
            level,
            max_vol,
            dry_run=dry_run,
            chime=chime,
            state_file=state_file,
            pid_file=pid_file,
        )
        _emit_json_result(res, out_json)
        return 0

    if getattr(args, "off", False):
        res = apply_shield_off(
            dry_run=dry_run,
            chime=chime,
            state_file=state_file,
            pid_file=pid_file,
        )
        _emit_json_result(res, out_json)
        return 0

    if getattr(args, "status", False):
        res = get_status(dry_run=dry_run, state_file=state_file, pid_file=pid_file)
        _emit_json_result(res, out_json)
        return 0

    if getattr(args, "stop_daemon", False):
        res = stop_daemon(pid_file=pid_file, dry_run=dry_run, state_file=state_file)
        _emit_json_result(res, out_json)
        return 0

    if getattr(args, "daemon", False):
        res = run_daemon(
            level=level,
            max_vol=max_vol,
            dry_run=dry_run,
            chime=chime,
            state_file=state_file,
            pid_file=pid_file,
        )
        _emit_json_result(res, out_json)
        return 0

    if getattr(args, "gui", False):
        return launch_gui(
            level=level,
            max_vol=max_vol,
            dry_run=dry_run,
            state_file=state_file,
            pid_file=pid_file,
        )

    raise ValidationError("No shield action specified.")


class _StandaloneParser(argparse.ArgumentParser):
    def error(self, message: str) -> None:  # type: ignore[override]
        self.print_usage(sys.stderr)
        sys.stderr.write(strip_em_dashes(f"Argument error: {message}\n"))
        self.exit(2)


def build_standalone_parser() -> argparse.ArgumentParser:
    parser = _StandaloneParser(
        prog="fl41_migraine_shield.py",
        description="Real FL-41 Optical + Acoustic Migraine Shield (NOT medical advice).",
    )
    return _add_shield_arguments(parser)


def main(argv: Sequence[str] | None = None) -> int:
    """Standalone entry point with standardized neuro_suite exit codes (0/1/2)."""
    try:
        parser = build_standalone_parser()
        args = parser.parse_args(list(argv) if argv is not None else None)
        return run_cli(args)
    except SystemExit as exc:
        code = exc.code
        if code is None:
            return 0
        return int(code) if isinstance(code, int) else 2
    except (ValidationError, ValueError) as exc:
        sys.stderr.write(strip_em_dashes(f"Validation error: {exc}\n"))
        return 2
    except (RuntimeError, OSError) as exc:
        sys.stderr.write(strip_em_dashes(f"Error: {exc}\n"))
        return 1
    except KeyboardInterrupt:
        sys.stderr.write("Interrupted.\n")
        return 1
    except Exception as exc:
        sys.stderr.write(strip_em_dashes(f"Unexpected error: {exc}\n"))
        return 1


__all__ = [
    "BUILD_ID",
    "SISTER",
    "COORDS",
    "SUBCOMMAND",
    "STATE_FILE",
    "PID_FILE",
    "GNOME_COLOR_SCHEMA",
    "GNOME_COLOR_KEYS",
    "LEVEL_PRESETS",
    "MIN_VOL",
    "MAX_VOL",
    "DisplayBackend",
    "AudioBackend",
    "detect_display_server",
    "validate_level",
    "validate_max_vol",
    "get_gnome_color_state",
    "get_sink_volume",
    "set_sink_volume",
    "inspect_pid_file",
    "acquire_pid_lock",
    "release_pid_lock",
    "get_status",
    "apply_shield_on",
    "apply_shield_off",
    "run_daemon",
    "stop_daemon",
    "render_systemd_unit",
    "launch_gui",
    "register_parser",
    "run_cli",
    "build_standalone_parser",
    "main",
]
