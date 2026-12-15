#!/usr/bin/env python3
"""Zoe Always-On Local Wake-Word & Hands-Free Conversation Daemon ($0.00 Cloud Tokens).

Listens 100% locally via PipeWire (`pw-record` / `arecord`, never leaves loopback):
  - Standby Mode: waits silently (< 1% CPU) for Nick to say "Hi Zoe, it's Nick"
    (plus natural variants like "Hey Zoe it's Nick", "Hi Zoey, it's Nick").
  - On Wake:
      1. Plays a crisp 2-tone chime through local speakers.
      2. Ensures all local 0-token Zoe services are running (:8080 Qwen, :8765 ELIZA,
         :8766 Kokoro Voice, :8767 Whisper Bridge, :8768 Clara, :8769 Video Call,
         :8774 Rome Desktop).
      3. Launches the native Zoe Ears + Mouth + Sign Language desktop window if closed.
      4. Greets Nick out loud in Zoe's local Kokoro voice and switches into continuous
         Hands-Free Conversation Mode (muting mic during playback to prevent self-echo).
  - Say "bye zoe", "goodbye zoe", "sleep zoe", or "standby zoe" (or stay silent 3 min)
    to return cleanly to Standby Mode.

Strict Non-Clinical & Epistemic Boundaries:
  medical_device_cleared = False | neural_implant_interface_cleared = False |
  clinical_action_authorized = False | sentience_claimed = False |
  executed = False | tokens_used = 0 | loopback_only = True
"""

from __future__ import annotations

import argparse
import io
import json
import math
import os
from pathlib import Path
import re
import shutil
import signal
import struct
import subprocess
import sys
import tempfile
import time
from typing import Any, Sequence
from urllib import request as urlrequest
import wave

APP_DIR = Path(__file__).resolve().parent
if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))

import ear_canal as ec  # noqa: E402

BRIDGE_URL = os.environ.get("ZOE_TALK_BRIDGE_URL", "http://127.0.0.1:8767")
STATE_FILE = Path("/tmp/zoe_wake_state.json")
SAMPLE_RATE = 16000
FRAME_MS = 100
FRAME_SAMPLES = int(SAMPLE_RATE * FRAME_MS / 1000)
FRAME_BYTES = FRAME_SAMPLES * 2  # 16-bit mono PCM

_PUNCT_RE = re.compile(r"[^a-z0-9\s]+")
_WAKE_PATTERNS = (
    re.compile(r"\b(hi|hey|hello|yo|ok|okay)\s+(zoe|zoey|zoe\s*y|zowi|zoie)\b"),
    re.compile(r"\b(zoe|zoey)\b.*\b(it\s*s|its|this\s+is)\s+(nick|nik|nicholas|nic)\b"),
    re.compile(r"\bwake\s+up\s+(zoe|zoey|zowi|zoie)\b"),
    re.compile(
        r"\b(?:i\s+)?(?:want\s+to|wanna|would\s+like\s+to|like\s+to|need\s+to|can\s+i|may\s+i|could\s+i|let\s+me)\s+"
        r"(?:talk|speak|chat)\s+(?:to|with)\s+(zoe|zoey|zoe\s*y|zowi|zoie)\b"
    ),
    re.compile(r"\b(?:talk|speak|chat)\s+(?:to|with)\s+(zoe|zoey|zoe\s*y|zowi|zoie)\b"),
    re.compile(r"\b(?:fire\s+up|start\s+up|bring\s+up|turn\s+on|open|launch)\s+(zoe|zoey|zoe\s*y|zowi|zoie)\b"),
)
_SLEEP_PATTERNS = (
    re.compile(r"\b(bye|goodbye|good\s*bye|goodnight|good\s*night|sleep|standby|stand\s+by|go\s+to\s+sleep)\s+(zoe|zoey)\b"),
    re.compile(r"\b(zoe|zoey)\s+(sleep|standby|stand\s+by|goodbye|bye|go\s+to\s+sleep)\b"),
)


def normalize_transcript(text: str) -> str:
    cleaned = _PUNCT_RE.sub(" ", text.lower())
    return " ".join(cleaned.split())


def is_wake_phrase(text: str) -> bool:
    """Return True if transcript matches 'Hi Zoe, it's Nick' or natural spoken variants."""
    norm = normalize_transcript(text)
    if not norm:
        return False
    return any(pat.search(norm) for pat in _WAKE_PATTERNS)


def is_sleep_phrase(text: str) -> bool:
    """Return True if transcript asks Zoe to return to low-CPU wake-word standby."""
    norm = normalize_transcript(text)
    if not norm:
        return False
    return any(pat.search(norm) for pat in _SLEEP_PATTERNS)


def pcm16_rms(pcm_bytes: bytes) -> float:
    n = len(pcm_bytes) // 2
    if n == 0:
        return 0.0
    vals = struct.unpack(f"<{n}h", pcm_bytes[: n * 2])
    return math.sqrt(sum(v * v for v in vals) / n) / 32768.0


def pcm16_to_wav_bytes(pcm_bytes: bytes, sample_rate: int = SAMPLE_RATE) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(pcm_bytes)
    return buf.getvalue()


def _http_ok(url: str, timeout: float = 1.5) -> bool:
    try:
        with urlrequest.urlopen(url, timeout=timeout) as resp:
            return resp.status < 500
    except Exception:
        return False


def _wait_http_ok(
    url: str,
    *,
    attempts: int = 25,
    delay_s: float = 0.4,
    timeout: float = 1.5,
) -> bool:
    """Bounded readiness polling for a local loopback HTTP endpoint."""
    total_attempts = max(1, int(attempts))
    sleep_s = max(0.0, float(delay_s))
    req_timeout = max(0.05, float(timeout))
    for idx in range(total_attempts):
        if _http_ok(url, timeout=req_timeout):
            return True
        if idx + 1 < total_attempts:
            time.sleep(sleep_s)
    return False


def _http_json(url: str, payload: dict[str, Any] | None = None, timeout: float = 60.0) -> dict[str, Any]:
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    req = urlrequest.Request(
        url,
        data=data,
        method="POST" if data is not None else "GET",
        headers={"Content-Type": "application/json", "Accept": "application/json"},
    )
    with urlrequest.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _http_bytes(url: str, data: bytes | None = None, content_type: str | None = None, timeout: float = 45.0) -> bytes:
    headers = {"Content-Type": content_type} if content_type else {}
    req = urlrequest.Request(url, data=data, method="POST" if data is not None else "GET", headers=headers)
    with urlrequest.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def _play_wav_bytes(wav_bytes: bytes) -> None:
    with tempfile.NamedTemporaryFile(prefix="zoe_wake_play_", suffix=".wav", delete=False) as tf:
        tf.write(wav_bytes)
        p = Path(tf.name)
    try:
        if shutil.which("pw-play"):
            subprocess.run(["pw-play", str(p)], check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        elif shutil.which("paplay"):
            subprocess.run(["paplay", str(p)], check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        elif shutil.which("aplay"):
            subprocess.run(["aplay", "-q", str(p)], check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    finally:
        try:
            p.unlink(missing_ok=True)
        except OSError:
            pass


def play_chime(rising: bool = True) -> None:
    """Synthesize a crisp 2-tone pure-stdlib audio chime (rising=awake, falling=standby)."""
    sr = 24000
    freqs = (523.25, 783.99) if rising else (659.25, 440.00)
    pcm = bytearray()
    for f_hz in freqs:
        n = int(sr * 0.13)
        for i in range(n):
            t = i / float(sr)
            env = math.sin(math.pi * i / n) ** 0.6
            s = (0.32 * math.sin(2.0 * math.pi * f_hz * t) + 0.10 * math.sin(4.0 * math.pi * f_hz * t)) * env
            pcm.extend(struct.pack("<h", max(-32767, min(32767, int(s * 32767)))))
    _play_wav_bytes(pcm16_to_wav_bytes(bytes(pcm), sample_rate=sr))


def _gui_env() -> dict[str, str]:
    env = dict(os.environ)
    home = Path.home()
    uid = os.getuid()
    rt = env.get("XDG_RUNTIME_DIR", "").strip() or f"/run/user/{uid}"
    env["XDG_RUNTIME_DIR"] = rt
    rt_path = Path(rt)

    if not env.get("DBUS_SESSION_BUS_ADDRESS", "").strip():
        env["DBUS_SESSION_BUS_ADDRESS"] = f"unix:path={rt}/bus"

    if not env.get("WAYLAND_DISPLAY", "").strip():
        if (rt_path / "wayland-0").exists():
            env["WAYLAND_DISPLAY"] = "wayland-0"
        elif rt_path.is_dir():
            wl_cands = sorted(
                p.name for p in rt_path.glob("wayland-*") if not p.name.endswith(".lock")
            )
            env["WAYLAND_DISPLAY"] = wl_cands[0] if wl_cands else "wayland-0"
        else:
            env["WAYLAND_DISPLAY"] = "wayland-0"

    if not env.get("DISPLAY", "").strip():
        x11_dir = Path("/tmp/.X11-unix")
        if (x11_dir / "X0").exists():
            env["DISPLAY"] = ":0"
        elif x11_dir.is_dir():
            x_cands = sorted(p.name for p in x11_dir.glob("X*") if p.name[1:].isdigit())
            env["DISPLAY"] = f":{x_cands[0][1:]}" if x_cands else ":0"
        else:
            env["DISPLAY"] = ":0"

    if not env.get("XAUTHORITY", "").strip():
        if rt_path.is_dir():
            auths = sorted(
                rt_path.glob(".mutter-Xwaylandauth.*"),
                key=lambda p: p.stat().st_mtime,
                reverse=True,
            )
            if auths:
                env["XAUTHORITY"] = str(auths[0])
        if not env.get("XAUTHORITY", "").strip() and (home / ".Xauthority").is_file():
            env["XAUTHORITY"] = str(home / ".Xauthority")

    extra_dirs = [
        home / ".local" / "bin",
        home / "bin",
        home / "security-tools" / "bin",
    ]
    nvm_node_dir = home / ".nvm" / "versions" / "node"
    if nvm_node_dir.is_dir():
        nvm_bins = sorted(
            (p / "bin" for p in nvm_node_dir.iterdir() if (p / "bin").is_dir()),
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        )
        if nvm_bins:
            extra_dirs.append(nvm_bins[0])
    prefix_dirs = [str(d) for d in extra_dirs if d.is_dir()]
    existing_path = [p for p in env.get("PATH", "").split(os.pathsep) if p]
    merged_path: list[str] = []
    seen: set[str] = set()
    for entry in [*prefix_dirs, *existing_path]:
        if entry not in seen:
            seen.add(entry)
            merged_path.append(entry)
    env["PATH"] = os.pathsep.join(merged_path)
    return env


def notify_desktop(title: str, body: str) -> None:
    if shutil.which("notify-send"):
        subprocess.run(["notify-send", "-a", "Zoe Voice", title, body], env=_gui_env(), check=False)


def _proc_running(substr: str) -> bool:
    try:
        out = subprocess.check_output(["pgrep", "-f", substr], stderr=subprocess.DEVNULL)
        return bool(out.strip())
    except Exception:
        return False


SUPERVISED_SERVICE_KEYS: frozenset[str] = frozenset(
    {
        "llm_8080",
        "eliza_8765",
        "voice_8766",
        "bridge_8767",
        "clara_8768",
        "video_8769",
        "rome_8774",
    }
)


def activate_zoe_computer_stack(
    launch_gui: bool = True,
    services: Sequence[str] | None = None,
) -> dict[str, bool]:
    """Ensure all 0-token local Zoe services (and optionally native GUI) are live."""
    wanted: set[str] | None = None
    if services is not None:
        if isinstance(services, (str, bytes)):
            raise ValueError("services must be a sequence of service keys, not str/bytes")
        wanted = set(services)
        unknown = wanted - SUPERVISED_SERVICE_KEYS
        if unknown:
            raise ValueError(f"Unknown supervised service key(s): {sorted(unknown)}")

    home = Path.home()
    env = _gui_env()
    status: dict[str, bool] = {}

    def _want(key: str) -> bool:
        return wanted is None or key in wanted

    sec_py = home / "security-tools" / "bin" / "python3"
    sec_zoe = home / "security-tools" / "bin" / "zoe"
    voice_py = home / "zoe-voice" / ".venv" / "bin" / "python"
    voice_cli = home / "zoe-voice" / ".venv" / "bin" / "zoe-voice"

    # 1. Local Qwen LLM (:8080)
    if _want("llm_8080"):
        if not _http_ok("http://127.0.0.1:8080/v1/models"):
            srv = home / "zoe-voice" / "zoe_local_llm_server.py"
            if sec_py.is_file() and srv.is_file():
                subprocess.Popen(
                    [str(sec_py), str(srv), "--host", "127.0.0.1", "--port", "8080"],
                    env=env,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    start_new_session=True,
                )
        status["llm_8080"] = _http_ok("http://127.0.0.1:8080/v1/models", timeout=2.0)

    # 2. Zoe-ELIZA x GEM Gear 2 (:8765)
    if _want("eliza_8765"):
        if not _http_ok("http://127.0.0.1:8765/api/status"):
            if sec_zoe.is_file():
                subprocess.Popen(
                    [str(sec_zoe), "eliza", "serve", "--host", "127.0.0.1", "--port", "8765", "--no-open"],
                    env=env,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    start_new_session=True,
                )
        status["eliza_8765"] = _http_ok("http://127.0.0.1:8765/api/status", timeout=2.0)

    # 3. Zoe-Voice Kokoro Studio (:8766)
    if _want("voice_8766"):
        if not _http_ok("http://127.0.0.1:8766/api/status"):
            if voice_cli.is_file():
                subprocess.Popen(
                    [str(voice_cli), "studio", "--host", "127.0.0.1", "--port", "8766", "--no-browser"],
                    env=env,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    start_new_session=True,
                )
        status["voice_8766"] = _http_ok("http://127.0.0.1:8766/api/status", timeout=2.0)

    # 4. Talk with Zoe Whisper Bridge (:8767)
    if _want("bridge_8767"):
        bridge_url = "http://127.0.0.1:8767/api/status"
        if not _http_ok(bridge_url):
            bridge = home / "zoe-voice" / "zoe_talk_bridge.py"
            if voice_py.is_file() and bridge.is_file():
                subprocess.Popen(
                    [str(voice_py), str(bridge), "--host", "127.0.0.1", "--port", "8767", "--whisper", "base.en"],
                    env=env,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    start_new_session=True,
                )
                _wait_http_ok(bridge_url, attempts=25, delay_s=0.4, timeout=1.0)
        status["bridge_8767"] = _http_ok(bridge_url, timeout=2.0)

    # 5. Zoe & Clara Dual-Peer UI (:8768)
    if _want("clara_8768"):
        clara_url = "http://127.0.0.1:8768/api/status"
        clara_ok = _http_ok(clara_url, timeout=1.5)
        if not clara_ok and sec_zoe.is_file():
            subprocess.Popen(
                [str(sec_zoe), "clara", "--serve", "--port", "8768"],
                env=env,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )
            clara_ok = _wait_http_ok(clara_url, attempts=25, delay_s=0.4, timeout=1.5)
        status["clara_8768"] = clara_ok

    # 6. Zoe Live Video Call (:8769)
    if _want("video_8769"):
        video_url = "http://127.0.0.1:8769/api/status"
        video_ok = _http_ok(video_url, timeout=2.0)
        if not video_ok:
            vcall = home / "zoe-voice" / "zoe_video_call.py"
            if voice_py.is_file() and vcall.is_file():
                subprocess.Popen(
                    [str(voice_py), str(vcall), "--port", "8769"],
                    env=env,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    start_new_session=True,
                )
                video_ok = _wait_http_ok(video_url, attempts=25, delay_s=0.4, timeout=2.5)
        status["video_8769"] = video_ok

    # 7. Browser Rome / GEM Desktop (:8774)
    if _want("rome_8774"):
        if not _http_ok("http://127.0.0.1:8774/api/health"):
            rome = home / "zoe_gem_desktop.py"
            if sec_py.is_file() and rome.is_file():
                subprocess.Popen(
                    [str(sec_py), str(rome), "--port", "8774"],
                    env=env,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    start_new_session=True,
                )
        status["rome_8774"] = _http_ok("http://127.0.0.1:8774/api/health", timeout=2.0)

    # 8. Native Standalone Ears + Mouth + Sign Language Desktop Window & Unified Zoe Desktop (wake-word only)
    if launch_gui:
        launcher = home / "zoe-ears-mouth-sign"
        native_live = _proc_running("zoe_ears_mouth_sign_app.py")
        if not native_live and launcher.is_file():
            subprocess.Popen(
                [str(launcher)],
                env=env,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )
            native_live = True
        status["native_ears_mouth_sign"] = native_live

        talk_launcher = home / "bin" / "talk-to-zoe"
        if talk_launcher.is_file():
            subprocess.Popen(
                [str(talk_launcher), "--port", "8770", "--skip-live-llm"],
                env=env,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )
            status["talk_to_zoe_desktop"] = True
    else:
        status["native_ears_mouth_sign"] = False
    return status


class ZoeWakeDaemon:
    def __init__(
        self,
        voice: str = "zoe",
        gear: str = os.environ.get("ZOE_DEFAULT_GEAR", "frontier"),
        idle_sleep_sec: float = 180.0,
    ) -> None:
        self.voice = voice
        self.gear = gear
        self.idle_sleep_sec = idle_sleep_sec
        self.mode = "STANDBY"  # STANDBY | HANDS_FREE
        self.last_active_ts = 0.0
        self.turn_seq = 0
        self.running = True
        self.noise_floor = 0.022
        self.rec_proc: subprocess.Popen[bytes] | None = None
        self._recent_standby: list[tuple[float, str]] = []

    def _write_state(self, **extra: Any) -> None:
        payload = {
            "mode": self.mode,
            "turn_seq": self.turn_seq,
            "wake_phrase": "Hi Zoe, it's Nick",
            "timestamp": round(time.time(), 2),
            "cloud_tokens_used": 0,
            "sentience_claimed": False,
            **extra,
        }
        tmp = STATE_FILE.with_suffix(".tmp")
        tmp.write_text(json.dumps(payload), encoding="utf-8")
        tmp.replace(STATE_FILE)

    def _open_mic_stream(self) -> subprocess.Popen[bytes]:
        if shutil.which("pw-record"):
            cmd = ["pw-record", "--format=s16", "--rate=16000", "--channels=1", "-"]
        elif shutil.which("arecord"):
            cmd = ["arecord", "-q", "-f", "S16_LE", "-r", "16000", "-c", "1", "-t", "raw", "-"]
        else:
            raise RuntimeError("Neither pw-record nor arecord available")
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        self.rec_proc = proc
        return proc

    def _close_mic_stream(self) -> None:
        proc = self.rec_proc
        self.rec_proc = None
        if proc is not None:
            try:
                proc.terminate()
                proc.wait(timeout=1.0)
            except Exception:
                try:
                    proc.kill()
                except Exception:
                    pass

    def _transcribe(self, pcm_bytes: bytes) -> str:
        wav_bytes = pcm16_to_wav_bytes(pcm_bytes, SAMPLE_RATE)
        try:
            raw = _http_bytes(f"{BRIDGE_URL}/api/listen", data=wav_bytes, content_type="audio/wav", timeout=30.0)
            return str(json.loads(raw.decode("utf-8")).get("transcript", "")).strip()
        except Exception as exc:
            print(f"[wake] transcribe error: {exc}", flush=True)
            return ""

    def _speak_turn(self, user_text: str, pcm_bytes: bytes | None = None) -> None:
        # Pause mic completely while Zoe thinks & speaks so she never hears her own voice!
        self._close_mic_stream()
        bands: list[float] | None = None
        style_id = "HANDS_FREE_VOICE"
        a_tau = 0
        if pcm_bytes:
            n = len(pcm_bytes) // 2
            step = max(1, n // 16000)
            vals = struct.unpack(f"<{n}h", pcm_bytes[: n * 2])[::step]
            samples = [v / 32768.0 for v in vals]
            if samples:
                ear_res = ec.ear_canal_transduce(samples=samples, sample_rate=max(8000, SAMPLE_RATE // step))
                bands = ear_res["acoustic_canal"]["band_energy"]
                style_id = ear_res["recognition"]["style_id"]
                a_tau = ear_res["bci_benchtop_frame"]["kloster_a_tau_32"]

        try:
            resp = _http_json(
                f"{BRIDGE_URL}/api/talk",
                {"text": user_text, "voice": self.voice, "gear": self.gear},
                timeout=float(os.environ.get("ZOE_TALK_HTTP_TIMEOUT_S", "200.0")),
            )
            reply = str(resp.get("reply", "")).strip() or "I am here and listening, Nick!"
            audio_url = resp.get("audio_url")
            self.turn_seq += 1
            self._write_state(
                user_text=user_text,
                zoe_reply=reply,
                speaking=True,
                bands24=bands,
                style_id=style_id,
                kloster_a_tau=a_tau,
            )
            print(f"[zoe] {reply}", flush=True)
            if audio_url:
                wav_b = _http_bytes(f"{BRIDGE_URL}{audio_url}", timeout=30.0)
                _play_wav_bytes(wav_b)
        except Exception as exc:
            print(f"[wake] talk error: {exc}", flush=True)
        finally:
            time.sleep(0.35)  # acoustic room tail settle before re-opening mic
            self._write_state(speaking=False)

    def _handle_utterance(self, pcm_bytes: bytes) -> None:
        transcript = self._transcribe(pcm_bytes)
        if not transcript:
            return
        print(f"[heard ({self.mode})] {transcript}", flush=True)

        if self.mode == "STANDBY":
            now = time.time()
            self._recent_standby = [(ts, t) for (ts, t) in self._recent_standby if now - ts <= 8.0]
            self._recent_standby.append((now, transcript))
            combined = " ".join(t for _, t in self._recent_standby)
            if is_wake_phrase(transcript) or is_wake_phrase(combined):
                print("[wake] WAKE PHRASE MATCHED -> ACTIVATING ZOE COMPUTER STACK!", flush=True)
                self._recent_standby.clear()
                self._close_mic_stream()
                play_chime(rising=True)
                self.mode = "HANDS_FREE"
                self.last_active_ts = time.time()
                stack = activate_zoe_computer_stack()
                notify_desktop("Zoe Is Awake!", "Hands-free 0-token voice + camera active - talk anytime (say 'bye Zoe' for standby).")
                self._write_state(event="woke_up", stack=stack)
                self._speak_turn(combined, pcm_bytes=pcm_bytes)
        else:
            self.last_active_ts = time.time()
            if is_sleep_phrase(transcript):
                print("[wake] SLEEP PHRASE MATCHED -> RETURNING TO STANDBY", flush=True)
                self._speak_turn("Catch you in a bit, Nick! I'll stay right here on standby whenever you say hi.", pcm_bytes=None)
                play_chime(rising=False)
                self.mode = "STANDBY"
                notify_desktop("Zoe Standby", "Listening locally for 'Hi Zoe, it's Nick' (0 cloud tokens).")
                self._write_state(event="standby")
            else:
                self._speak_turn(transcript, pcm_bytes=pcm_bytes)

    def run_forever(self) -> None:
        print("Zoe Wake-Word Daemon armed! Say 'Hi Zoe, it's Nick' anytime (0 cloud tokens).", flush=True)
        self._write_state(event="armed")
        notify_desktop("Zoe Wake-Word Armed", "Say 'Hi Zoe, it's Nick' anytime to activate everything & talk hands-free ($0.00).")

        while self.running:
            if self.mode == "HANDS_FREE" and (time.time() - self.last_active_ts) > self.idle_sleep_sec:
                print("[wake] Idle timeout -> returning to STANDBY", flush=True)
                self.mode = "STANDBY"
                play_chime(rising=False)
                self._write_state(event="idle_standby")

            try:
                proc = self._open_mic_stream()
                assert proc.stdout is not None
                first_chunk = proc.stdout.read(44)
                if not first_chunk:
                    time.sleep(0.5)
                    continue
                leftover = b"" if first_chunk.startswith(b"RIFF") else first_chunk

                ring: list[bytes] = []
                in_speech = False
                speech_buf: list[bytes] = []
                silence_frames = 0
                max_utterance_frames = 110  # 11 s cap

                while self.running and self.rec_proc is proc:
                    raw = leftover + proc.stdout.read(FRAME_BYTES - len(leftover))
                    leftover = b""
                    if len(raw) < FRAME_BYTES:
                        break
                    rms = pcm16_rms(raw)
                    # Adaptive ambient floor (tracks fan/AC cleanly without drifting on speech)
                    if not in_speech:
                        self.noise_floor = 0.94 * self.noise_floor + 0.06 * min(rms, 0.08)
                        ring.append(raw)
                        if len(ring) > 4:
                            ring.pop(0)
                        thresh = max(0.036, self.noise_floor * 2.15)
                        if rms > thresh:
                            in_speech = True
                            speech_buf = list(ring)
                            silence_frames = 0
                    else:
                        speech_buf.append(raw)
                        stop_thresh = max(0.028, self.noise_floor * 1.65)
                        if rms < stop_thresh:
                            silence_frames += 1
                        else:
                            silence_frames = 0
                        if silence_frames >= 9 or len(speech_buf) >= max_utterance_frames:
                            utterance = b"".join(speech_buf)
                            in_speech = False
                            speech_buf = []
                            silence_frames = 0
                            # Only bother Whisper if utterance lasted >= 0.45s of real audio
                            if len(utterance) >= int(SAMPLE_RATE * 0.45 * 2):
                                self._handle_utterance(utterance)
                                # If _handle_utterance paused mic to speak, break inner loop to reopen cleanly
                                if self.rec_proc is None:
                                    break
            except Exception as exc:
                print(f"[wake] audio loop error: {exc}", flush=True)
                self._close_mic_stream()
                time.sleep(1.5)


def main() -> int:
    ap = argparse.ArgumentParser(description="Zoe Always-On 0-Token Wake-Word ('Hi Zoe, it's Nick') Daemon")
    ap.add_argument("--voice", default="zoe")
    ap.add_argument("--gear", default=os.environ.get("ZOE_DEFAULT_GEAR", "frontier"))
    ap.add_argument("--idle-sleep-sec", type=float, default=180.0)
    args = ap.parse_args()

    daemon = ZoeWakeDaemon(voice=args.voice, gear=args.gear, idle_sleep_sec=args.idle_sleep_sec)

    def _stop(_sig: int, _frm: Any) -> None:
        daemon.running = False
        daemon._close_mic_stream()

    signal.signal(signal.SIGINT, _stop)
    signal.signal(signal.SIGTERM, _stop)
    daemon.run_forever()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
