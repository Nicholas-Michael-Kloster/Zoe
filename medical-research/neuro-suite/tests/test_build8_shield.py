"""Tests for Build 8 (Lumen -1,0: FL-41 Optical + Acoustic Migraine Shield)."""

from __future__ import annotations

import io
import json
import os
import signal
import struct
import subprocess
import sys
import time
import wave
from pathlib import Path
from typing import Any

import pytest

WORKSPACE_ROOT = Path(__file__).resolve().parents[1]
if str(WORKSPACE_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSPACE_ROOT))

import fl41_migraine_shield  # noqa: E402
from neuro_suite import cli
from neuro_suite.builds import migraine_shield
from neuro_suite.core.formatting import EM_DASH

REPO_ROOT = WORKSPACE_ROOT


def _assert_envelope(data: dict[str, Any]) -> None:
    assert data["source"] == "neuro_suite.builds.migraine_shield"
    assert isinstance(data["retrieved_utc"], str) and data["retrieved_utc"].endswith("Z")
    assert "not medical advice" in data["disclaimer"].lower()
    assert data["advisory_only"] is True
    assert data["clinical_action_authorized"] is False
    assert data["sentience_claimed"] is False


def test_shield_cli_dry_run_lifecycle_and_default_cache_isolation(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert cli.main(["shield", "--help"]) == 0
    help_out = capsys.readouterr().out
    assert "--daemon" in help_out
    assert "--dry-run" in help_out
    assert EM_DASH not in help_out

    default_cache = Path.home() / ".cache" / "fl41_migraine_shield_state.json"
    existed_before = default_cache.exists()
    mtime_before = default_cache.stat().st_mtime_ns if existed_before else None

    # --on --dry-run without --state-file must stay strictly in-memory
    assert cli.main(["shield", "--on", "--dry-run", "--level", "mild"]) == 0
    mem_out = json.loads(capsys.readouterr().out)
    _assert_envelope(mem_out)
    assert mem_out["shield_active"] is True
    assert mem_out["state_persisted"] is False
    assert mem_out["state_file"] == "<dry-run:memory>"

    assert default_cache.exists() == existed_before
    if existed_before:
        assert default_cache.stat().st_mtime_ns == mtime_before

    # Explicit --state-file persists dry-run lifecycle cleanly
    sf = tmp_path / "shield_state.json"
    pf = tmp_path / "shield.pid"
    out_json = tmp_path / "out.json"

    assert (
        cli.main(
            [
                "shield",
                "--on",
                "--level",
                "deep",
                "--max-vol",
                "0.35",
                "--dry-run",
                "--chime",
                "--state-file",
                str(sf),
                "--pid-file",
                str(pf),
                "--out-json",
                str(out_json),
            ]
        )
        == 0
    )
    on_data = json.loads(capsys.readouterr().out)
    _assert_envelope(on_data)
    assert on_data["shield_active"] is True
    assert on_data["level"] == "deep"
    assert on_data["target_temp_k"] == 1850
    assert on_data["target_max_vol"] == pytest.approx(0.35)
    assert on_data["chime"]["simulated"] is True
    assert sf.exists()
    assert out_json.exists()

    assert cli.main(["shield", "--status", "--dry-run", "--state-file", str(sf), "--pid-file", str(pf)]) == 0
    st_data = json.loads(capsys.readouterr().out)
    _assert_envelope(st_data)
    assert st_data["shield_active"] is True
    assert st_data["level"] == "deep"

    assert cli.main(["shield", "--off", "--dry-run", "--state-file", str(sf), "--pid-file", str(pf)]) == 0
    off_data = json.loads(capsys.readouterr().out)
    _assert_envelope(off_data)
    assert off_data["shield_active"] is False
    assert off_data["level"] == "off"
    assert not sf.exists()


@pytest.mark.parametrize("bad_vol", ["0.04", "1.01", "-1", "nan", "inf", "bad"])
def test_shield_validation_exit_2_on_invalid_max_vol_and_flags(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    bad_vol: str,
) -> None:
    sf = tmp_path / "s.json"
    rc = cli.main(["shield", "--on", "--max-vol", bad_vol, "--dry-run", "--state-file", str(sf)])
    assert rc == 2
    err = capsys.readouterr().err
    assert "Traceback" not in err
    assert EM_DASH not in err

    # Boundary values 0.05 and 1.0 must succeed
    assert cli.main(["shield", "--on", "--max-vol", "0.05", "--dry-run", "--state-file", str(sf)]) == 0
    capsys.readouterr()
    assert cli.main(["shield", "--on", "--max-vol", "1.0", "--dry-run", "--state-file", str(sf)]) == 0
    capsys.readouterr()

    assert cli.main(["shield", "--on", "--level", "ultra", "--dry-run"]) == 2
    assert cli.main(["shield", "--on", "--off", "--dry-run"]) == 2
    assert cli.main(["shield"]) == 2


@pytest.mark.parametrize("bad_content", ["{bad json", "[1, 2, 3]"])
def test_shield_corrupt_state_recovery_and_status_error(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    bad_content: str,
) -> None:
    sf = tmp_path / "corrupt_state.json"
    sf.write_text(bad_content, encoding="utf-8")

    # --status on corrupt state backs up .corrupt.* and exits 1 cleanly
    rc_st = cli.main(["shield", "--status", "--dry-run", "--state-file", str(sf)])
    assert rc_st == 1
    err_st = capsys.readouterr().err
    assert "Traceback" not in err_st
    assert list(tmp_path.glob("corrupt_state.json.corrupt.*"))

    # --on and --off recover corrupt state file cleanly with exit 0
    sf.write_text(bad_content, encoding="utf-8")
    rc_on = cli.main(["shield", "--on", "--dry-run", "--state-file", str(sf)])
    assert rc_on == 0
    on_data = json.loads(capsys.readouterr().out)
    assert on_data["shield_active"] is True
    assert any("Corrupt shield state file" in w for w in on_data["warnings"])

    sf.write_text(bad_content, encoding="utf-8")
    rc_off = cli.main(["shield", "--off", "--dry-run", "--state-file", str(sf)])
    assert rc_off == 0
    off_data = json.loads(capsys.readouterr().out)
    assert off_data["shield_active"] is False
    assert any("Corrupt shield state file" in w for w in off_data["warnings"])


def test_shield_real_backend_failure_propagates_exit_1(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    sf = tmp_path / "fail_state.json"
    monkeypatch.setattr(migraine_shield.shutil, "which", lambda name: f"/usr/bin/{name}")

    def _fail_run(cmd: list[str], *, timeout: float = 3.0) -> tuple[int, str]:
        if len(cmd) >= 2 and cmd[1] == "set":
            return 1, "simulated gsettings error"
        if len(cmd) >= 2 and cmd[1] == "get":
            return 0, "false"
        if len(cmd) >= 2 and cmd[1] == "get-volume":
            return 0, "Volume: 0.80"
        return 1, "simulated failure"

    monkeypatch.setattr(migraine_shield, "_run", _fail_run)
    rc = cli.main(["shield", "--on", "--state-file", str(sf)])
    assert rc == 1
    err = capsys.readouterr().err
    assert "Error:" in err
    assert "Traceback" not in err
    if sf.exists():
        saved = json.loads(sf.read_text(encoding="utf-8"))
        assert saved.get("active") is not True


def test_display_server_detection_and_headless_gui_guard(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    w_info = migraine_shield.detect_display_server({"WAYLAND_DISPLAY": "wayland-0", "DISPLAY": ":0"})
    assert w_info["has_display"] is True
    assert w_info["session_type"] == "wayland"
    assert w_info["recommended_qt_platform"] == "wayland"

    x_info = migraine_shield.detect_display_server({"DISPLAY": ":0"})
    assert x_info["has_display"] is True
    assert x_info["session_type"] == "x11"
    assert x_info["recommended_qt_platform"] == "xcb"

    h_info = migraine_shield.detect_display_server({})
    assert h_info["has_display"] is False
    assert h_info["recommended_qt_platform"] is None

    # Subprocess with no DISPLAY / WAYLAND_DISPLAY / QT_QPA_PLATFORM must exit 1 without Qt SIGABRT
    env = dict(os.environ)
    env["DISPLAY"] = ""
    env["WAYLAND_DISPLAY"] = ""
    env.pop("QT_QPA_PLATFORM", None)
    env["PYTHONPATH"] = str(REPO_ROOT)
    proc = subprocess.run(
        [sys.executable, "-m", "neuro_suite", "shield", "--gui", "--state-file", str(tmp_path / "g.json")],
        env=env,
        capture_output=True,
        text=True,
        timeout=15,
        check=False,
    )
    assert proc.returncode == 1
    assert "Traceback" not in proc.stderr
    assert "No X11 or Wayland display server detected" in proc.stderr

    # Offscreen multi-monitor Qt overlay smoke test in subprocess
    script = """
import os
os.environ["QT_QPA_PLATFORM"] = "offscreen"
from PyQt6.QtCore import QRect
from PyQt6.QtGui import QGuiApplication
from PyQt6.QtWidgets import QApplication
from neuro_suite.builds import migraine_shield

class _Screen:
    def __init__(self, x): self._r = QRect(x, 0, 800, 600)
    def geometry(self): return self._r

QGuiApplication.screens = staticmethod(lambda: [_Screen(0), _Screen(800)])

def _fake_exec(self):
    docks = [w for w in QApplication.topLevelWidgets() if hasattr(w, "overlays") and hasattr(w, "toggle_shield")]
    assert len(docks) == 1
    dock = docks[0]
    dock.toggle_shield()
    assert dock.active is True
    assert len(dock.overlays) == 2
    assert dock.overlays[0].geometry() == QRect(0, 0, 800, 600)
    assert dock.overlays[1].geometry() == QRect(800, 0, 800, 600)
    dock.toggle_shield()
    assert dock.active is False
    assert len(dock.overlays) == 0
    dock.close()
    return 0

QApplication.exec = _fake_exec
rc = migraine_shield.launch_gui(dry_run=True)
assert rc == 0
"""
    qt_proc = subprocess.run(
        [sys.executable, "-c", script],
        env={**os.environ, "QT_QPA_PLATFORM": "offscreen", "PYTHONPATH": str(REPO_ROOT)},
        capture_output=True,
        text=True,
        timeout=15,
        check=False,
    )
    assert qt_proc.returncode == 0, qt_proc.stderr


def test_audio_chime_synthesis_and_ceiling_enforcement(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    wav_bytes = migraine_shield.AudioBackend.synthesize_chime_wav()
    assert wav_bytes[:4] == b"RIFF"
    with wave.open(io.BytesIO(wav_bytes), "rb") as wf:
        assert wf.getnchannels() == 1
        assert wf.getsampwidth() == 2
        frames = wf.readframes(wf.getnframes())
    samples = struct.unpack(f"<{len(frames) // 2}h", frames)
    peak = max(abs(s) for s in samples) / 32767.0
    assert 0.01 < peak <= 0.16

    # Mocked wpctl verifies ceiling clamping when current volume > max_vol + 0.01
    calls: list[list[str]] = []
    monkeypatch.setattr(migraine_shield.shutil, "which", lambda name: f"/usr/bin/{name}")

    def _mock_wpctl(cmd: list[str], *, timeout: float = 3.0) -> tuple[int, str]:
        calls.append(cmd)
        if cmd[1] == "get-volume":
            return 0, "Volume: 0.80"
        return 0, ""

    monkeypatch.setattr(migraine_shield, "_run", _mock_wpctl)
    ab = migraine_shield.AudioBackend(dry_run=False)
    res_high = ab.enforce_ceiling(0.45)
    assert res_high["enforced"] is True
    assert any(c[:2] == ["wpctl", "set-volume"] and c[-1] == "0.45" for c in calls)

    calls.clear()
    monkeypatch.setattr(
        migraine_shield,
        "_run",
        lambda cmd, *, timeout=3.0: (0, "Volume: 0.40") if cmd[1] == "get-volume" else (0, ""),
    )
    res_ok = ab.enforce_ceiling(0.45)
    assert res_ok["enforced"] is False


def test_shield_daemon_flock_double_start_sigterm_stop_and_systemd_unit(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    # --systemd-unit raw and --json
    assert cli.main(["shield", "--systemd-unit", "--level", "deep", "--max-vol", "0.35"]) == 0
    unit_txt = capsys.readouterr().out
    assert "[Unit]" in unit_txt
    assert "[Service]" in unit_txt
    assert "[Install]" in unit_txt
    assert "--daemon --level deep --max-vol 0.35" in unit_txt
    assert "KillSignal=SIGTERM" in unit_txt
    assert EM_DASH not in unit_txt

    assert cli.main(["shield", "--systemd-unit", "--json"]) == 0
    unit_json = json.loads(capsys.readouterr().out)
    _assert_envelope(unit_json)
    assert "[Service]" in unit_json["systemd_unit"]

    sf = tmp_path / "daemon_state.json"
    pf = tmp_path / "daemon.pid"
    env = {**os.environ, "PYTHONPATH": str(REPO_ROOT)}

    proc = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "neuro_suite",
            "shield",
            "--daemon",
            "--dry-run",
            "--chime",
            "--state-file",
            str(sf),
            "--pid-file",
            str(pf),
        ],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        env=env,
    )
    try:
        for _ in range(50):
            if pf.exists() and sf.exists():
                break
            time.sleep(0.1)
        assert pf.exists()
        assert sf.exists()
        pid = int(pf.read_text(encoding="utf-8").strip())
        assert pid == proc.pid

        # Double-start must be blocked cleanly with exit 1
        dup = subprocess.run(
            [
                sys.executable,
                "-m",
                "neuro_suite",
                "shield",
                "--daemon",
                "--dry-run",
                "--state-file",
                str(sf),
                "--pid-file",
                str(pf),
            ],
            capture_output=True,
            text=True,
            timeout=10,
            env=env,
            check=False,
        )
        assert dup.returncode == 1
        assert "already running" in dup.stderr
        assert "Traceback" not in dup.stderr

        # Stop cleanly via --stop-daemon
        stop_proc = subprocess.run(
            [
                sys.executable,
                "-m",
                "neuro_suite",
                "shield",
                "--stop-daemon",
                "--dry-run",
                "--state-file",
                str(sf),
                "--pid-file",
                str(pf),
            ],
            capture_output=True,
            text=True,
            timeout=10,
            env=env,
            check=False,
        )
        assert stop_proc.returncode == 0, stop_proc.stderr
        stop_data = json.loads(stop_proc.stdout)
        _assert_envelope(stop_data)
        assert stop_data["stopped"] is True

        out, err = proc.communicate(timeout=10)
        assert proc.returncode == 0, err or out
        assert not pf.exists()
        assert not sf.exists()
    finally:
        if proc.poll() is None:
            proc.terminate()
            proc.communicate(timeout=5)

    # Stale PID recovery on --stop-daemon and --daemon
    pf.write_text("999999\n", encoding="utf-8")
    assert cli.main(["shield", "--stop-daemon", "--dry-run", "--state-file", str(sf), "--pid-file", str(pf)]) == 0
    stale_out = json.loads(capsys.readouterr().out)
    assert stale_out["stale_cleaned"] is True
    assert not pf.exists()

    # Direct SIGTERM restoration on daemon
    pf.write_text("999999\n", encoding="utf-8")
    proc2 = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "neuro_suite",
            "shield",
            "--daemon",
            "--dry-run",
            "--state-file",
            str(sf),
            "--pid-file",
            str(pf),
        ],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        env=env,
    )
    try:
        for _ in range(50):
            if pf.exists() and pf.read_text(encoding="utf-8").strip() == str(proc2.pid):
                break
            time.sleep(0.1)
        os.kill(proc2.pid, signal.SIGTERM)
        out2, err2 = proc2.communicate(timeout=10)
        assert proc2.returncode == 0, err2 or out2
        assert not pf.exists()
        assert not sf.exists()
    finally:
        if proc2.poll() is None:
            proc2.kill()
            proc2.communicate(timeout=5)


def test_fl41_standalone_shim_symbols_monkeypatch_and_cli_parity(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    required_symbols = (
        "LEVEL_PRESETS",
        "STATE_FILE",
        "GNOME_COLOR_SCHEMA",
        "apply_shield_on",
        "apply_shield_off",
        "get_status",
        "get_gnome_color_state",
        "get_sink_volume",
        "set_sink_volume",
        "launch_gui",
        "main",
    )
    for sym in required_symbols:
        assert hasattr(fl41_migraine_shield, sym), f"Missing legacy symbol: {sym}"

    custom_sf = tmp_path / "legacy_monkeypatched.json"
    monkeypatch.setattr(fl41_migraine_shield, "STATE_FILE", custom_sf)

    on_res = fl41_migraine_shield.apply_shield_on(level="mild", dry_run=True)
    assert on_res["shield_active"] is True
    assert on_res["state_file"] == str(custom_sf)
    assert custom_sf.exists()

    st_res = fl41_migraine_shield.get_status(dry_run=True)
    assert st_res["shield_active"] is True

    off_res = fl41_migraine_shield.apply_shield_off(dry_run=True)
    assert off_res["shield_active"] is False
    assert not custom_sf.exists()

    shim_sf = tmp_path / "shim_cli.json"
    proc = subprocess.run(
        [
            sys.executable,
            str(REPO_ROOT / "fl41_migraine_shield.py"),
            "--status",
            "--dry-run",
            "--state-file",
            str(shim_sf),
        ],
        capture_output=True,
        text=True,
        timeout=10,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    assert EM_DASH not in proc.stdout
    shim_data = json.loads(proc.stdout)
    _assert_envelope(shim_data)
    assert shim_data["dry_run"] is True


def test_shim_equals_state_file_and_pid_file_override_monkeypatch(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    patched_sf = tmp_path / "patched_state.json"
    patched_pf = tmp_path / "patched.pid"
    explicit_sf = tmp_path / "explicit_eq_state.json"
    explicit_pf = tmp_path / "explicit_eq.pid"

    monkeypatch.setattr(fl41_migraine_shield, "STATE_FILE", patched_sf)
    monkeypatch.setattr(fl41_migraine_shield, "PID_FILE", patched_pf)

    rc_on = fl41_migraine_shield.main(
        [
            "--on",
            "--level",
            "mild",
            "--dry-run",
            f"--state-file={explicit_sf}",
            f"--pid-file={explicit_pf}",
        ]
    )
    assert rc_on == 0
    on_data = json.loads(capsys.readouterr().out)
    assert on_data["state_file"] == str(explicit_sf)
    assert explicit_sf.is_file()
    assert not patched_sf.exists()

    rc_st = fl41_migraine_shield.main(
        [
            "--status",
            "--dry-run",
            f"--state-file={explicit_sf}",
            f"--pid-file={explicit_pf}",
        ]
    )
    assert rc_st == 0
    st_data = json.loads(capsys.readouterr().out)
    assert st_data["shield_active"] is True
    assert st_data["state_file"] == str(explicit_sf)
    assert st_data["pid_file"] == str(explicit_pf)

    rc_off = fl41_migraine_shield.main(
        [
            "--off",
            "--dry-run",
            f"--state-file={explicit_sf}",
            f"--pid-file={explicit_pf}",
        ]
    )
    assert rc_off == 0
    capsys.readouterr()
    assert not explicit_sf.exists()
    assert not patched_sf.exists()
