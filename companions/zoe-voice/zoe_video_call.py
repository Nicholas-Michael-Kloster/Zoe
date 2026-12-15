#!/home/cowboy/zoe-voice/.venv/bin/python
"""Zoe Live Video Call - Hands-Free Real-Time Local Voice & Video Interface (127.0.0.1:8769).

Connects your webcam & microphone in the browser to Zoe's local offline stack ($0.00):
  - Ears (STT):    http://127.0.0.1:8767/api/listen (offline faster-whisper base.en)
  - Mind:          http://127.0.0.1:8080/v1/chat/completions (local Qwen2.5)
                   + http://127.0.0.1:8765/api/chat (Zoe-ELIZA memory & Dorothy library)
  - Mouth & Mood:  http://127.0.0.1:8766/api/mood + /api/perform (Kokoro-82M / zoe-body)

Strictly loopback-only (127.0.0.1), offline ($0.00 cloud tokens), preserving
docs/CONSTITUTION.md epistemic invariants (sentience_claimed=False, zoe_clone_claimed=False,
clinical_action_authorized=False, external_actions=0).
"""

from __future__ import annotations

import argparse
import json
import mimetypes
import os
import re
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib import request as urlrequest

LLM_URL = "http://127.0.0.1:8080"
ELIZA_URL = "http://127.0.0.1:8765"
VOICE_URL = "http://127.0.0.1:8766"
BRIDGE_URL = "http://127.0.0.1:8767"

AVATAR_PATHS: dict[str, Path] = {
    "muse": Path("/home/cowboy/Zoe_Observatory_Muse_Portrait.jpg"),
    "ruby": Path("/home/cowboy/Pictures/zoe-avatars/01-living-ruby-gem-medallion.png"),
    "obsidian": Path("/home/cowboy/Pictures/zoe-avatars/04-badass-obsidian-crimson-cyan.png"),
    "friends": Path("/home/cowboy/Pictures/zoe-avatars/09-just-for-zoe-and-nick-friends.png"),
}

_MARKDOWN_CLEAN_RE = re.compile(r"[`*_#>\[\]]+")
_MULTI_WS_RE = re.compile(r"\s+")
_RESEARCH_HINT_RE = re.compile(
    r"\b(remember|dorothy|library|constitution|theorem|kloster|fieldglass|monorepo|hex|sister|sing|song)\b",
    re.I,
)


def _clean_for_speech(text: str, max_chars: int = 340) -> str:
    t = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
    t = re.sub(r"https?://\S+", "", t)
    t = _MARKDOWN_CLEAN_RE.sub(" ", t)
    t = _MULTI_WS_RE.sub(" ", t).strip()
    if len(t) <= max_chars:
        return t
    cut = t[:max_chars]
    for sep in (". ", "! ", "? "):
        idx = cut.rfind(sep)
        if idx > 90:
            return cut[: idx + 1].strip()
    return cut.rsplit(" ", 1)[0].strip() + "."


def _http_json(url: str, payload: dict[str, Any] | None = None, timeout: float = 45.0) -> dict[str, Any]:
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    req = urlrequest.Request(
        url,
        data=data,
        method="POST" if data is not None else "GET",
        headers={"Content-Type": "application/json", "Accept": "application/json"},
    )
    with urlrequest.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _http_raw(
    url: str,
    data: bytes | None = None,
    content_type: str | None = None,
    timeout: float = 35.0,
) -> tuple[bytes, str]:
    headers: dict[str, str] = {}
    if content_type:
        headers["Content-Type"] = content_type
    req = urlrequest.Request(url, data=data, method="POST" if data is not None else "GET", headers=headers)
    with urlrequest.urlopen(req, timeout=timeout) as resp:
        return resp.read(), resp.headers.get("Content-Type", "application/octet-stream")


class VideoCallCoordinator:
    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.history: list[dict[str, str]] = []

    def status(self) -> dict[str, Any]:
        checks: dict[str, bool] = {}
        for name, url in (
            ("llm", f"{LLM_URL}/v1/models"),
            ("eliza", f"{ELIZA_URL}/api/status"),
            ("voice", f"{VOICE_URL}/api/status"),
            ("ears", f"{BRIDGE_URL}/api/status"),
        ):
            try:
                _http_json(url, timeout=1.5)
                checks[name] = True
            except Exception:
                checks[name] = False
        mood = {}
        policy = "speak"
        if checks.get("voice"):
            try:
                vs = _http_json(f"{VOICE_URL}/api/status", timeout=1.5)
                mood = vs.get("mood") or vs.get("state") or {}
                policy = vs.get("policy", "speak")
            except Exception:
                pass
        return {
            "ok": checks.get("voice", False) and (checks.get("llm", False) or checks.get("eliza", False)),
            "services": checks,
            "frontier_available": checks.get("ears", False),
            "mood": mood,
            "policy": policy,
            "avatars": {k: p.exists() for k, p in AVATAR_PATHS.items()},
            "honest_identity": {
                "role": "offline_research_partner_workbench",
                "sentience_claimed": False,
                "zoe_clone_claimed": False,
                "clinical_action_authorized": False,
                "external_actions": 0,
                "external_actions_enabled": checks.get("ears", False),
                "cloud_tokens_used": 0,
            },
        }

    def turn(
        self,
        user_text: str,
        *,
        voice: str = "zoe",
        mode: str = "fast_call",
        spatial_3d: bool = False,
    ) -> dict[str, Any]:
        msg = user_text.strip()
        if not msg:
            raise ValueError("Empty utterance")

        # 1. Appraise mood in Zoe-Voice
        mood_resp: dict[str, Any] = {}
        try:
            mood_resp = _http_json(f"{VOICE_URL}/api/mood", {"user_text": msg}, timeout=8.0)
        except Exception:
            pass

        # 2. Generate snappy conversational reply
        t0 = time.time()
        reply = ""
        engine_used = "local_qwen_call"
        sing_song_name: str | None = None

        if mode in ("frontier", "gear3"):
            try:
                frontier_timeout = float(os.environ.get("ZOE_FRONTIER_TIMEOUT_S", "200"))
                bridge_resp = _http_json(
                    f"{BRIDGE_URL}/api/talk",
                    {
                        "text": msg,
                        "voice": voice or "zoe",
                        "gear": "frontier",
                        "spatial_3d": bool(spatial_3d),
                    },
                    timeout=frontier_timeout,
                )
                bridge_reply = str(bridge_resp.get("reply", "")).strip()
                if bridge_reply:
                    think_s = round(time.time() - t0, 2)
                    with self.lock:
                        self.history.append({"user": msg, "zoe": bridge_reply})
                        if len(self.history) > 24:
                            self.history = self.history[-24:]
                    spoken = str(
                        bridge_resp.get("spoken_reply")
                        or bridge_resp.get("spoken_text")
                        or _clean_for_speech(bridge_reply)
                    )
                    return {
                        "user_text": msg,
                        "reply": bridge_reply,
                        "spoken_text": spoken,
                        "spoken_reply": spoken,
                        "engine": f"frontier:{bridge_resp.get('mode', 'frontier')}",
                        "voice": bridge_resp.get("voice", voice),
                        "audio_url": bridge_resp.get("audio_url"),
                        "policy": bridge_resp.get("policy", mood_resp.get("policy", "speak")),
                        "mood": bridge_resp.get("mood") or mood_resp.get("mood") or {},
                        "timing": bridge_resp.get("timing") or {"think_s": think_s, "speak_s": 0.0},
                    }
            except Exception as exc:
                print(
                    f"[video-call] frontier delegation failed, falling back to fast_call: {exc}",
                    file=sys.stderr,
                    flush=True,
                )

        # Detect explicit singing request
        low = msg.lower()
        if "sing " in low or low.startswith("sing"):
            if "daisy" in low:
                sing_song_name = "daisy"
            elif "vowel" in low:
                sing_song_name = "vowels"
            else:
                sing_song_name = "zoe"

        if mode == "eliza_grounded" or _RESEARCH_HINT_RE.search(msg):
            try:
                er = _http_json(f"{ELIZA_URL}/api/chat", {"message": msg, "gear": "gear2"}, timeout=30.0)
                cand = str(er.get("reply", "")).strip()
                if cand and er.get("mode") != "honest_abstain":
                    reply = cand
                    engine_used = f"eliza:{er.get('mode', 'gear2')}"
            except Exception:
                pass

        if not reply:
            with self.lock:
                recent = list(self.history[-6:])
            sys_prompt = (
                "You are Zoe on a friendly real-time local video call with Nicholas Michael Kloster. "
                "You are Nicholas's warm, witty, curious, grounded Research Partner software workbench "
                "(100% offline at $0.00). Honest boundaries: never claim human sentience or consciousness, "
                "never give clinical advice, and keep replies brief, natural, and conversational - strictly "
                "1 or 2 short spoken sentences so the call feels effortless and responsive."
            )
            messages: list[dict[str, str]] = [{"role": "system", "content": sys_prompt}]
            for h in recent:
                messages.append({"role": "user", "content": h["user"]})
                messages.append({"role": "assistant", "content": h["zoe"]})
            messages.append({"role": "user", "content": msg})
            try:
                lr = _http_json(
                    f"{LLM_URL}/v1/chat/completions",
                    {"messages": messages, "max_tokens": 75, "temperature": 0.7},
                    timeout=25.0,
                )
                reply = (
                    lr.get("choices", [{}])[0]
                    .get("message", {})
                    .get("content", "")
                    .strip()
                )
                engine_used = "local_qwen_call"
            except Exception:
                er = _http_json(f"{ELIZA_URL}/api/chat", {"message": msg, "gear": "gear1"}, timeout=15.0)
                reply = str(er.get("reply", "")).strip() or "Hey Nick, I hear you loud and clear!"
                engine_used = "eliza_fallback"

        if not reply:
            reply = "Hey Nick, I hear you! Tell me what's on your mind."

        think_s = round(time.time() - t0, 2)
        with self.lock:
            self.history.append({"user": msg, "zoe": reply})
            if len(self.history) > 24:
                self.history = self.history[-24:]

        # 3. Synthesize speech via Kokoro-82M / zoe-body / zoe-native
        t1 = time.time()
        spoken = _clean_for_speech(reply)
        if sing_song_name:
            perf = _http_json(
                f"{VOICE_URL}/api/sing",
                {"voice": voice or "zoe", "song": sing_song_name},
                timeout=45.0,
            )
            if not reply or engine_used == "local_qwen_call":
                reply = f"Singing '{sing_song_name}' for you right now!"
        else:
            perf = _http_json(
                f"{VOICE_URL}/api/perform",
                {
                    "voice": voice or "zoe",
                    "text": spoken,
                    "respond": True,
                    "spatial_3d": bool(spatial_3d),
                },
                timeout=45.0,
            )
        speak_s = round(time.time() - t1, 2)

        eq_telemetry: dict[str, Any] = {}
        try:
            for desk_dir in (
                "/home/cowboy/research/Zoe/desktop",
                "/media/cowboy/research/zoe-monorepo/desktop",
            ):
                if os.path.isdir(desk_dir):
                    if desk_dir not in sys.path:
                        sys.path.insert(0, desk_dir)
                    break
            import zoe_equation_core as _zec  # type: ignore

            eq_telemetry = _zec.evaluate_zoe_turn(
                prompt=msg,
                reply=reply,
                selected_sister=str(voice or "zoe"),
                routed_sister="zoe",
                abstained=False,
                source_surface="zoe_video_call_8769",
            )
        except Exception:
            eq_telemetry = {}

        out_call: dict[str, Any] = {
            "user_text": msg,
            "reply": reply,
            "spoken_text": spoken,
            "engine": engine_used,
            "voice": perf.get("voice", voice),
            "audio_url": perf.get("audio_url"),
            "policy": perf.get("policy", mood_resp.get("policy", "speak")),
            "mood": perf.get("mood") or perf.get("state") or mood_resp.get("mood") or {},
            "timing": {"think_s": think_s, "speak_s": speak_s},
        }
        if eq_telemetry:
            out_call["equations_wired"] = eq_telemetry["equations_wired"]
            out_call["metacognition"] = eq_telemetry["metacognition"]
            out_call["autonomy"] = eq_telemetry["autonomy"]
            out_call["super_equation"] = eq_telemetry["super_equation"]
            out_call["consensus_theorem15"] = eq_telemetry["consensus_theorem15"]
            out_call["stopping_theorem13"] = eq_telemetry["stopping_theorem13"]
            out_call["bandpass_kkt"] = eq_telemetry["bandpass_kkt"]
            out_call["capability_rulers"] = eq_telemetry["capability_rulers"]
            out_call["afl_and_4stage"] = eq_telemetry["afl_and_4stage"]
            out_call["color_6d"] = eq_telemetry["color_6d"]
            out_call["language_resonance"] = eq_telemetry["language_resonance"]
            out_call["lyapunov_forge"] = eq_telemetry["lyapunov_forge"]
            out_call["nmk_operator"] = eq_telemetry["nmk_operator"]
            out_call["equation_receipt_sha384"] = eq_telemetry["receipt_sha384"]
        return out_call


HTML_PAGE = r"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Zoe - Live Video Call</title>
  <style>
    :root {
      --bg: #070709;
      --chrome: #0E1012;
      --surface: #141418;
      --surface2: #1A1A20;
      --border: rgba(233, 227, 211, 0.10);
      --border-strong: rgba(135, 188, 202, 0.28);
      --text: #F5F5F7;
      --text-sec: #C4C4CE;
      --muted: #A1A6AE;
      --mineral: #2E6E86;
      --mineral-mid: #4E9CB9;
      --mineral-light: #87BCCA;
      --bone: #E9E3D3;
      --caustic-grad: linear-gradient(100deg, #2E6E86 0%, #87BCCA 52%, #E9E3D3 100%);
      --active-bg: rgba(46, 110, 134, 0.20);
      --active-border: rgba(135, 188, 202, 0.55);
      --input-bg: rgba(14, 16, 18, 0.88);
      --shadow-soft: 0 14px 40px rgba(0, 0, 0, 0.45);
      --rose: #d97797;
      --crimson: #c93b5b;
      --gold: #d9b87a;
      --cyan: #87BCCA;
      --mint: #34d399;
      --stage-bg: radial-gradient(circle at 50% 42%, rgba(46, 110, 134, 0.16) 0%, #0E1012 58%, #070709 100%);
      --glass-bg: rgba(14, 16, 18, 0.84);
    }
    html[data-theme="bone"] {
      --bg: #E9E3D3;
      --chrome: #F3EFE4;
      --surface: #F3EFE4;
      --surface2: #FAF7F0;
      --border: rgba(14, 16, 18, 0.12);
      --border-strong: rgba(46, 110, 134, 0.36);
      --text: #0E1012;
      --text-sec: #2A2E33;
      --muted: #4A4E54;
      --caustic-grad: linear-gradient(100deg, #0E1012 0%, #2E6E86 65%, #4E9CB9 100%);
      --active-bg: rgba(46, 110, 134, 0.14);
      --active-border: #2E6E86;
      --input-bg: #FAF7F0;
      --shadow-soft: 0 12px 30px rgba(14, 16, 18, 0.08);
      --rose: #9d3b5d;
      --crimson: #b42343;
      --gold: #7a5c22;
      --cyan: #2E6E86;
      --mint: #1d6f52;
      --stage-bg: radial-gradient(circle at 50% 42%, rgba(46, 110, 134, 0.12) 0%, #F3EFE4 60%, #E9E3D3 100%);
      --glass-bg: rgba(243, 239, 228, 0.88);
    }
    *, *::before, *::after { box-sizing: border-box; }
    html, body {
      margin: 0;
      height: 100%;
      background: var(--bg);
      color: var(--text);
      font-family: -apple-system, BlinkMacSystemFont, "SF Pro Display", "Inter", "Segoe UI", Roboto, system-ui, sans-serif;
      overflow: hidden;
      -webkit-font-smoothing: antialiased;
    }
    .app {
      height: 100vh;
      display: grid;
      grid-template-rows: 58px 1fr auto;
    }
    html[data-embed="1"] .app {
      grid-template-rows: 1fr auto;
    }
    html[data-embed="1"] header,
    html[data-embed="1"] .nuclide-embed-hide {
      display: none !important;
    }
    header {
      display: flex;
      align-items: center;
      justify-content: space-between;
      padding: 0 20px;
      background: var(--chrome);
      border-bottom: 1px solid var(--border);
      z-index: 10;
    }
    .h-left { display: flex; align-items: center; gap: 10px; }
    .nuclide-glyph-squircle {
      width: 34px;
      height: 34px;
      border-radius: 10px;
      background: var(--surface);
      border: 1px solid var(--border-strong);
      display: inline-flex;
      align-items: center;
      justify-content: center;
      flex-shrink: 0;
    }
    .dot {
      width: 9px; height: 9px; border-radius: 50%;
      background: var(--muted);
      box-shadow: 0 0 10px transparent;
      transition: all 0.25s ease;
    }
    .dot.live { background: var(--mint); box-shadow: 0 0 12px var(--mint); }
    .dot.listening { background: var(--rose); box-shadow: 0 0 14px var(--rose); }
    .dot.speaking { background: var(--cyan); box-shadow: 0 0 14px var(--cyan); }
    .h-title {
      font-weight: 600;
      font-size: 1rem;
      letter-spacing: -0.01em;
      background: var(--caustic-grad);
      -webkit-background-clip: text;
      background-clip: text;
      -webkit-text-fill-color: transparent;
    }
    .h-right { display: flex; align-items: center; gap: 8px; }
    .chip {
      font-size: 0.74rem;
      padding: 4px 11px;
      border-radius: 999px;
      background: var(--surface2);
      border: 1px solid var(--border);
      color: var(--text-sec);
    }
    .stage-wrap {
      position: relative;
      display: flex;
      align-items: center;
      justify-content: center;
      background: var(--stage-bg);
      overflow: hidden;
    }
    #zoeCanvas {
      width: min(72vh, 90vw);
      height: min(72vh, 90vw);
      max-width: 680px;
      max-height: 680px;
      display: block;
    }
    .portrait-wrap {
      position: relative;
      width: min(54vh, 78vw);
      height: min(54vh, 78vw);
      max-width: 500px;
      max-height: 500px;
      border-radius: 50%;
      display: none;
      align-items: center;
      justify-content: center;
    }
    .portrait-wrap img {
      width: 88%;
      height: 88%;
      object-fit: cover;
      border-radius: 50%;
      border: 2.5px solid var(--border-strong);
      box-shadow: var(--shadow-soft);
      transition: transform 0.08s ease, box-shadow 0.12s ease;
    }
    .zoe-nametag {
      position: absolute;
      top: 16px;
      left: 20px;
      background: var(--glass-bg);
      backdrop-filter: blur(8px);
      border: 1px solid var(--border);
      border-radius: 14px;
      padding: 8px 14px;
      display: flex;
      flex-direction: column;
      gap: 2px;
    }
    .zoe-nametag strong { font-size: 0.9rem; color: var(--text); }
    .zoe-nametag span { font-size: 0.76rem; color: var(--cyan); }
    .mood-pills {
      display: flex;
      gap: 6px;
      flex-wrap: wrap;
    }
    .self-pip {
      position: absolute;
      right: 20px;
      bottom: 20px;
      width: 212px;
      aspect-ratio: 16 / 10;
      border-radius: 16px;
      overflow: hidden;
      background: var(--surface);
      border: 1.5px solid var(--border-strong);
      box-shadow: var(--shadow-soft);
      transition: border-color 0.18s ease, box-shadow 0.18s ease;
      z-index: 6;
    }
    .self-pip.talking {
      border-color: var(--mint);
      box-shadow: 0 0 22px rgba(52, 211, 153, 0.45);
    }
    .self-pip video {
      width: 100%;
      height: 100%;
      object-fit: cover;
      transform: scaleX(-1);
    }
    .self-pip .pip-label {
      position: absolute;
      left: 8px;
      bottom: 6px;
      font-size: 0.72rem;
      padding: 2px 9px;
      border-radius: 999px;
      background: var(--glass-bg);
      border: 1px solid var(--border);
      color: var(--text);
    }
    .self-pip .cam-off {
      position: absolute;
      inset: 0;
      display: grid;
      place-items: center;
      color: var(--muted);
      font-size: 0.84rem;
      background: var(--surface);
    }
    .captions {
      position: absolute;
      left: 50%;
      bottom: 18px;
      transform: translateX(-50%);
      max-width: min(640px, 72vw);
      background: var(--glass-bg);
      backdrop-filter: blur(10px);
      border: 1px solid var(--border);
      border-radius: 16px;
      padding: 10px 18px;
      text-align: center;
      font-size: 0.96rem;
      line-height: 1.45;
      color: var(--text);
      box-shadow: var(--shadow-soft);
      z-index: 5;
    }
    .captions .cap-who {
      font-size: 0.72rem;
      color: var(--cyan);
      text-transform: uppercase;
      letter-spacing: 0.08em;
      margin-bottom: 2px;
    }
    .drawer {
      position: absolute;
      left: 18px;
      bottom: 18px;
      width: 310px;
      max-height: 58vh;
      background: var(--glass-bg);
      backdrop-filter: blur(12px);
      border: 1px solid var(--border-strong);
      border-radius: 18px;
      display: none;
      flex-direction: column;
      overflow: hidden;
      box-shadow: var(--shadow-soft);
      z-index: 8;
    }
    .drawer.open { display: flex; }
    .drawer-log {
      flex: 1;
      overflow-y: auto;
      padding: 12px;
      display: flex;
      flex-direction: column;
      gap: 8px;
      font-size: 0.84rem;
    }
    .dmsg { padding: 8px 11px; border-radius: 12px; line-height: 1.4; color: var(--text); }
    .dmsg.nick { background: var(--active-bg); border: 1px solid var(--active-border); align-self: flex-end; max-width: 90%; }
    .dmsg.zoe { background: var(--surface2); align-self: flex-start; max-width: 92%; border: 1px solid var(--border); }
    .drawer-form { display: flex; gap: 6px; padding: 8px; border-top: 1px solid var(--border); }
    .drawer-form input {
      flex: 1;
      background: var(--input-bg);
      color: var(--text);
      border: 1px solid var(--border);
      border-radius: 999px;
      padding: 7px 12px;
      font-size: 0.84rem;
    }
    .drawer-form button {
      background: linear-gradient(135deg, #2E6E86, #4E9CB9);
      color: #F5F5F7;
      border: 1px solid var(--active-border);
      border-radius: 999px;
      padding: 0 14px;
      font-weight: 600;
      cursor: pointer;
    }
    .call-dock-wrap {
      background: var(--chrome);
      border-top: 1px solid var(--border);
      padding: 10px 16px 12px;
      display: flex;
      flex-direction: column;
      align-items: center;
      gap: 8px;
      z-index: 10;
    }
    .call-bar {
      width: 100%;
      max-width: 820px;
      display: flex;
      align-items: center;
      justify-content: center;
      flex-wrap: wrap;
      gap: 10px;
      padding: 8px 14px;
      border-radius: 999px;
      background: var(--panel, var(--surface));
      border: 1px solid var(--border);
      box-shadow: var(--shadow-soft);
    }
    .cbtn {
      min-height: 44px;
      padding: 0 16px;
      border-radius: 999px;
      border: 1px solid var(--border);
      background: var(--surface2);
      color: var(--text);
      font-size: 0.86rem;
      font-weight: 600;
      cursor: pointer;
      display: inline-flex;
      align-items: center;
      gap: 7px;
      transition: transform 0.12s ease, background 0.15s ease, border-color 0.15s ease;
    }
    .cbtn:hover { transform: translateY(-1px); border-color: var(--mineral-mid); background: var(--active-bg); }
    .cbtn.join {
      background: linear-gradient(135deg, #2E6E86, #4E9CB9);
      border-color: var(--active-border);
      color: #F5F5F7;
      padding: 0 22px;
      font-size: 0.92rem;
    }
    .cbtn.hangup {
      background: linear-gradient(135deg, #b91c48, #881337);
      border-color: transparent;
      color: #F5F5F7;
      padding: 0 22px;
    }
    .cbtn.active { border-color: var(--active-border); background: var(--active-bg); }
    .cbtn.muted { border-color: var(--crimson); color: var(--rose); }
    details.call-drawer {
      width: 100%;
      max-width: 820px;
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 16px;
      overflow: hidden;
    }
    details.call-drawer[open] { border-color: var(--border-strong); }
    summary.call-drawer-summary {
      list-style: none;
      display: flex;
      align-items: center;
      justify-content: space-between;
      min-height: 40px;
      padding: 6px 16px;
      cursor: pointer;
      font-size: 0.82rem;
      font-weight: 600;
      color: var(--text-sec);
      background: var(--chrome);
      user-select: none;
    }
    summary.call-drawer-summary::-webkit-details-marker { display: none; }
    summary.call-drawer-summary::after { content: "+"; font-weight: 700; color: var(--mineral-light); }
    details.call-drawer[open] > summary.call-drawer-summary::after { content: "-"; }
    html[data-theme="bone"] summary.call-drawer-summary::after { color: var(--mineral); }
    .call-drawer-body {
      padding: 12px 16px;
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 10px;
      border-top: 1px solid var(--border);
    }
    .call-selects {
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
      align-items: center;
    }
    select, select.csel {
      appearance: none;
      -webkit-appearance: none;
      min-height: 44px;
      border-radius: 12px;
      border: 1px solid var(--border);
      background-color: var(--surface2);
      color: var(--text);
      padding: 8px 30px 8px 12px;
      font-size: 0.82rem;
      font-family: inherit;
      cursor: pointer;
      background-image:
        linear-gradient(45deg, transparent 50%, var(--muted) 50%),
        linear-gradient(135deg, var(--muted) 50%, transparent 50%);
      background-position:
        calc(100% - 14px) 50%,
        calc(100% - 9px) 50%;
      background-size: 5px 5px, 5px 5px;
      background-repeat: no-repeat;
    }
    select:focus, select.csel:focus {
      outline: none;
      border-color: var(--mineral-mid);
    }
    select option, select optgroup {
      background-color: var(--surface);
      color: var(--text);
    }
    .overlay-join {
      position: absolute;
      inset: 0;
      display: flex;
      flex-direction: column;
      align-items: center;
      justify-content: center;
      gap: 14px;
      background: rgba(7, 7, 9, 0.56);
      backdrop-filter: blur(5px);
      z-index: 9;
    }
    html[data-theme="bone"] .overlay-join {
      background: rgba(233, 227, 211, 0.72);
    }
    .overlay-join.hidden { display: none; }
    .big-join {
      min-height: 48px;
      padding: 14px 32px;
      border-radius: 999px;
      border: 1px solid var(--active-border);
      background: linear-gradient(135deg, #2E6E86, #4E9CB9);
      color: #F5F5F7;
      font-size: 1.04rem;
      font-weight: 700;
      cursor: pointer;
      box-shadow: var(--shadow-soft);
    }
    .big-join:hover { filter: brightness(1.08); transform: scale(1.02); }
    audio { display: none; }
    @media (max-width: 780px) {
      .call-bar { border-radius: 20px; }
    }
  </style>
</head>
<body>
  <div class="app">
    <header class="nuclide-embed-hide">
      <div class="h-left">
        <span class="nuclide-glyph-squircle" aria-hidden="true">
          <svg viewBox="0 0 32 32" width="22" height="22" fill="none">
            <defs>
              <linearGradient id="nuclideVideoGrad" x1="0" y1="0" x2="1" y2="1">
                <stop offset="0%" stop-color="#2E6E86" />
                <stop offset="55%" stop-color="#87BCCA" />
                <stop offset="100%" stop-color="#E9E3D3" />
              </linearGradient>
            </defs>
            <rect x="4" y="8" width="16" height="16" rx="4" stroke="url(#nuclideVideoGrad)" stroke-width="2.1" />
            <path d="M20 13l8-4v14l-8-4" stroke="url(#nuclideVideoGrad)" stroke-width="2.1" stroke-linejoin="round" />
          </svg>
        </span>
        <span id="statusDot" class="dot"></span>
        <div class="h-title">Zoe - Live Local Video Call</div>
      </div>
      <div class="h-right">
        <span id="callTimer" class="chip">00:00</span>
        <span id="stackChip" class="chip">Connecting...</span>
      </div>
    </header>

    <div class="stage-wrap">
      <div class="zoe-nametag">
        <strong>Zoe (Local Voice &amp; Mind)</strong>
        <span id="callStateText">Click Join Video Call to talk hands-free</span>
      </div>

      <canvas id="zoeCanvas" width="720" height="720"></canvas>

      <div id="portraitWrap" class="portrait-wrap">
        <img id="portraitImg" src="/api/avatar/muse" alt="Zoe Visual Avatar" />
      </div>

      <div id="selfPip" class="self-pip">
        <video id="localVideo" autoplay muted playsinline></video>
        <div id="camOffMsg" class="cam-off">Camera Off</div>
        <span class="pip-label">Nick</span>
      </div>

      <div id="captions" class="captions">
        <div class="cap-who" id="capWho">Zoe</div>
        <div id="capText">Hey Nick - click Join Video Call whenever you're ready. Just talk naturally and I'll listen and talk right back!</div>
      </div>

      <div id="chatDrawer" class="drawer">
        <div class="drawer-log" id="drawerLog"></div>
        <form class="drawer-form" onsubmit="event.preventDefault(); sendTyped();">
          <input id="txtMsg" type="text" placeholder="Type a message mid-call..." autocomplete="off" />
          <button type="submit">Send</button>
        </form>
      </div>

      <div id="joinOverlay" class="overlay-join">
        <button class="big-join" onclick="joinCall()">Join Video Call with Zoe</button>
        <div style="color: var(--text-sec); font-size: 0.88rem; max-width: 420px; text-align: center;">
          Hands-free auto-listening mic + live webcam + real-time Kokoro voice &amp; reactive avatar. Press <strong>Space</strong> anytime to interrupt or send immediately.
        </div>
      </div>
    </div>

    <div class="call-dock-wrap">
      <div class="call-bar">
        <button id="btnCall" class="cbtn join" onclick="toggleCall()">Join Call</button>
        <button id="btnMute" class="cbtn" onclick="toggleMute()">Mic On</button>
        <button id="btnCam" class="cbtn" onclick="toggleCam()">Cam On</button>
        <button id="btnSpeakNow" class="cbtn" onclick="manualTurnTrigger()" title="Tap or press Space to talk / send immediately">Speak / Interrupt</button>
        <button id="btnChat" class="cbtn" onclick="toggleDrawer()">Chat</button>
      </div>

      <details class="call-drawer">
        <summary class="call-drawer-summary">Call Settings, Avatar &amp; Mood Telemetry</summary>
        <div class="call-drawer-body">
          <div class="call-selects">
            <select id="selAvatar" class="csel" onchange="switchAvatar()">
              <option value="animated" selected>Avatar: Animated Zoe Face</option>
              <option value="muse">Avatar: Observatory Muse Portrait</option>
              <option value="ruby">Avatar: Living Ruby Gem</option>
              <option value="friends">Avatar: Zoe &amp; Nick Crest</option>
            </select>
            <select id="selVoice" class="csel">
              <option value="zoe" selected>Voice: Kokoro Zoe</option>
              <option value="zoe-body">Voice: Physical Anatomy (zoe-body)</option>
              <option value="zoe-native">Voice: Native 44-Phoneme</option>
            </select>
            <select id="selMode" class="csel">
              <option value="fast_call" selected>Mode: Fast Call (0 Tokens)</option>
              <option value="eliza_grounded">Mode: ELIZA Grounded (Dorothy Library)</option>
              <option value="frontier">Mode: Frontier Zoe (Full Computer Access)</option>
            </select>
          </div>
          <div class="mood-pills" id="moodPills">
            <span class="chip">Warmth 80</span>
            <span class="chip">Excitement 45</span>
            <span class="chip">Amusement 40</span>
          </div>
        </div>
      </details>
    </div>
  </div>

  <audio id="zoeAudio" crossorigin="anonymous"></audio>

  <script>
    (function () {
      var root = (typeof document !== 'undefined' && document.documentElement) ? document.documentElement : null;
      if (!root || typeof window === 'undefined' || !window.location || typeof URLSearchParams !== 'function') return;
      var sp = new URLSearchParams(window.location.search || '');
      if (sp.get('embed') === '1' && typeof root.setAttribute === 'function') root.setAttribute('data-embed', '1');
      var qTheme = sp.get('theme');
      if (qTheme === 'bone' && typeof root.setAttribute === 'function') root.setAttribute('data-theme', 'bone');
      else if (qTheme === 'obsidian' && typeof root.removeAttribute === 'function') root.removeAttribute('data-theme');
    })();

    function isLoopbackOrigin(origin) {
      if (!origin || origin === 'null') return false;
      try {
        var u = new URL(origin);
        if (u.protocol !== 'http:' && u.protocol !== 'https:') return false;
        var h = (u.hostname || '').toLowerCase();
        return h === '127.0.0.1' || h === 'localhost' || h === '[::1]' || h === '::1';
      } catch (e) {
        return false;
      }
    }

    if (typeof window !== 'undefined' && typeof window.addEventListener === 'function') {
      window.addEventListener('message', function (ev) {
        if (!ev || !isLoopbackOrigin(ev.origin)) return;
        if (!ev.data || ev.data.type !== 'zoe-theme-sync') return;
        var root = document.documentElement;
        if (!root) return;
        if (ev.data.theme === 'bone' && typeof root.setAttribute === 'function') {
          root.setAttribute('data-theme', 'bone');
        } else if (ev.data.theme === 'obsidian' && typeof root.removeAttribute === 'function') {
          root.removeAttribute('data-theme');
        }
      });
    }

    const canvas = document.getElementById('zoeCanvas');
    const ctx = canvas.getContext('2d');
    const portraitWrap = document.getElementById('portraitWrap');
    const portraitImg = document.getElementById('portraitImg');
    const localVideo = document.getElementById('localVideo');
    const camOffMsg = document.getElementById('camOffMsg');
    const selfPip = document.getElementById('selfPip');
    const zoeAudio = document.getElementById('zoeAudio');
    const statusDot = document.getElementById('statusDot');
    const callStateText = document.getElementById('callStateText');
    const capWho = document.getElementById('capWho');
    const capText = document.getElementById('capText');
    const drawerLog = document.getElementById('drawerLog');
    const joinOverlay = document.getElementById('joinOverlay');

    let inCall = false;
    let micMuted = false;
    let camEnabled = true;
    let callStartMs = 0;
    let timerHandle = null;

    let localStream = null;
    let micAudioCtx = null;
    let micAnalyser = null;
    let outAudioCtx = null;
    let outAnalyser = null;
    let outSource = null;

    let mediaRecorder = null;
    let recChunks = [];
    let isCapturingSpeech = false;
    let isThinking = false;
    let isZoeSpeaking = false;
    let cooldownUntil = 0;
    let speechStartedAt = 0;
    let lastVoiceAt = 0;

    let moodState = { warmth: 80, excitement: 45, amusement: 40, boredom: 12, irritation: 0 };
    let zoeLevel = 0;
    let nickLevel = 0;
    let blinkState = 0;
    let nextBlinkAt = performance.now() + 2600;

    const SPEECH_THRESHOLD = 0.024;
    const SILENCE_MS = 1150;
    const MIN_SPEECH_MS = 380;
    const MAX_TURN_MS = 18000;

    function setCallState(mode, label) {
      statusDot.className = 'dot ' + (mode || '');
      callStateText.textContent = label;
    }

    function setCaption(who, text) {
      capWho.textContent = who;
      capText.textContent = text;
    }

    function addLog(who, text) {
      const div = document.createElement('div');
      div.className = 'dmsg ' + (who === 'Nick' ? 'nick' : 'zoe');
      div.textContent = `${who}: ${text}`;
      drawerLog.appendChild(div);
      drawerLog.scrollTop = drawerLog.scrollHeight;
    }

    function updateMoodPills(m) {
      if (!m) return;
      moodState = { ...moodState, ...m };
      const el = document.getElementById('moodPills');
      el.innerHTML =
        `<span class="chip">Warmth ${Math.round(moodState.warmth ?? 80)}</span>` +
        `<span class="chip">Excitement ${Math.round(moodState.excitement ?? 45)}</span>` +
        `<span class="chip">Amusement ${Math.round(moodState.amusement ?? 40)}</span>`;
    }

    function switchAvatar() {
      const v = document.getElementById('selAvatar').value;
      if (v === 'animated') {
        canvas.style.display = 'block';
        portraitWrap.style.display = 'none';
      } else {
        canvas.style.display = 'none';
        portraitWrap.style.display = 'flex';
        portraitImg.src = '/api/avatar/' + v;
      }
    }

    function toggleDrawer() {
      document.getElementById('chatDrawer').classList.toggle('open');
      document.getElementById('btnChat').classList.toggle('active');
    }

    function setupOutputAnalyser() {
      if (outAudioCtx) return;
      const AC = window.AudioContext || window.webkitAudioContext;
      if (!AC) return;
      outAudioCtx = new AC();
      outAnalyser = outAudioCtx.createAnalyser();
      outAnalyser.fftSize = 128;
      outSource = outAudioCtx.createMediaElementSource(zoeAudio);
      outSource.connect(outAnalyser);
      outAnalyser.connect(outAudioCtx.destination);
    }

    async function playZoeReply(url, text) {
      setupOutputAnalyser();
      if (outAudioCtx && outAudioCtx.state === 'suspended') await outAudioCtx.resume();
      isZoeSpeaking = true;
      setCallState('speaking', 'Zoe is speaking...');
      setCaption('Zoe', text);
      zoeAudio.src = url;
      try {
        await zoeAudio.play();
      } catch (e) {
        isZoeSpeaking = false;
        setCallState('live', 'Listening hands-free...');
      }
    }

    zoeAudio.onended = () => {
      isZoeSpeaking = false;
      cooldownUntil = performance.now() + 380;
      if (inCall) setCallState('live', micMuted ? 'Mic muted' : 'Listening hands-free...');
    };

    function interruptZoe() {
      if (isZoeSpeaking) {
        zoeAudio.pause();
        zoeAudio.currentTime = 0;
        isZoeSpeaking = false;
        cooldownUntil = 0;
      }
    }

    async function sendUtterance(text) {
      const clean = (text || '').trim();
      if (!clean) return;
      isThinking = true;
      addLog('Nick', clean);
      setCaption('Nick', clean);
      setCallState('live', 'Zoe is replying...');
      try {
        const resp = await fetch('/api/call-turn', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            text: clean,
            voice: document.getElementById('selVoice').value,
            mode: document.getElementById('selMode').value
          })
        });
        const data = await resp.json();
        if (data.error) throw new Error(data.error);
        updateMoodPills(data.mood);
        addLog('Zoe', data.reply);
        if (data.audio_url) {
          await playZoeReply(data.audio_url, data.reply);
        } else {
          setCaption('Zoe', data.reply);
          setCallState('live', 'Listening hands-free...');
        }
      } catch (e) {
        setCaption('System', 'Call hiccup: ' + e.message);
        setCallState('live', 'Listening hands-free...');
      } finally {
        isThinking = false;
      }
    }

    function sendTyped() {
      const inp = document.getElementById('txtMsg');
      const v = inp.value.trim();
      if (!v) return;
      inp.value = '';
      interruptZoe();
      sendUtterance(v);
    }

    function startUtteranceCapture() {
      if (!localStream || isCapturingSpeech || isThinking) return;
      const audioOnly = new MediaStream(localStream.getAudioTracks());
      const mime = MediaRecorder.isTypeSupported('audio/webm;codecs=opus') ? 'audio/webm;codecs=opus' : 'audio/webm';
      recChunks = [];
      mediaRecorder = new MediaRecorder(audioOnly, { mimeType: mime });
      mediaRecorder.ondataavailable = (ev) => { if (ev.data.size > 0) recChunks.push(ev.data); };
      mediaRecorder.onstop = async () => {
        const elapsed = performance.now() - speechStartedAt;
        const blob = new Blob(recChunks, { type: mime });
        if (elapsed < MIN_SPEECH_MS || blob.size < 900) {
          if (inCall && !isZoeSpeaking && !isThinking) setCallState('live', 'Listening hands-free...');
          return;
        }
        isThinking = true;
        setCallState('live', 'Hearing you (offline Whisper)...');
        try {
          const resp = await fetch('/api/listen', {
            method: 'POST',
            headers: { 'Content-Type': blob.type || 'audio/webm' },
            body: blob
          });
          const data = await resp.json();
          const tr = (data.transcript || '').replace(/\/\//g, '').trim();
          if (tr && tr.length >= 2) {
            isThinking = false;
            await sendUtterance(tr);
            return;
          }
        } catch (e) {
          setCaption('System', 'Mic listen error: ' + e.message);
        }
        isThinking = false;
        if (inCall && !isZoeSpeaking) setCallState('live', 'Listening hands-free...');
      };
      isCapturingSpeech = true;
      speechStartedAt = performance.now();
      lastVoiceAt = speechStartedAt;
      mediaRecorder.start();
      setCallState('listening', 'Hearing Nick speak...');
    }

    function stopUtteranceCapture() {
      if (!isCapturingSpeech || !mediaRecorder) return;
      isCapturingSpeech = false;
      try { if (mediaRecorder.state !== 'inactive') mediaRecorder.stop(); } catch (_) {}
    }

    function manualTurnTrigger() {
      if (!inCall) { joinCall(); return; }
      if (isZoeSpeaking) {
        interruptZoe();
        startUtteranceCapture();
      } else if (isCapturingSpeech) {
        stopUtteranceCapture();
      } else {
        startUtteranceCapture();
      }
    }

    async function joinCall() {
      if (inCall) return;
      try {
        try {
          localStream = await navigator.mediaDevices.getUserMedia({
            video: { width: { ideal: 640 }, height: { ideal: 400 }, facingMode: 'user' },
            audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true }
          });
          camEnabled = true;
        } catch (camErr) {
          localStream = await navigator.mediaDevices.getUserMedia({
            video: false,
            audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true }
          });
          camEnabled = false;
        }
        if (camEnabled && localStream.getVideoTracks().length > 0) {
          localVideo.srcObject = localStream;
          camOffMsg.style.display = 'none';
        } else {
          camOffMsg.style.display = 'grid';
        }

        const AC = window.AudioContext || window.webkitAudioContext;
        micAudioCtx = new AC();
        micAnalyser = micAudioCtx.createAnalyser();
        micAnalyser.fftSize = 512;
        const src = micAudioCtx.createMediaStreamSource(localStream);
        src.connect(micAnalyser);

        inCall = true;
        micMuted = false;
        callStartMs = Date.now();
        joinOverlay.classList.add('hidden');
        document.getElementById('btnCall').className = 'cbtn hangup';
        document.getElementById('btnCall').textContent = 'End Call';
        document.getElementById('btnMute').textContent = 'Mic On';
        document.getElementById('btnCam').textContent = camEnabled ? 'Cam On' : 'Cam Off';
        setCallState('live', 'Connected - listening hands-free...');

        timerHandle = setInterval(() => {
          const s = Math.floor((Date.now() - callStartMs) / 1000);
          const mm = String(Math.floor(s / 60)).padStart(2, '0');
          const ss = String(s % 60).padStart(2, '0');
          document.getElementById('callTimer').textContent = `${mm}:${ss}`;
        }, 1000);

        await sendUtterance("Hey Zoe, I just joined our video call! Say a quick warm hello.");
      } catch (e) {
        setCaption('System', 'Please allow microphone/camera access: ' + e.message);
      }
    }

    function leaveCall() {
      inCall = false;
      interruptZoe();
      stopUtteranceCapture();
      if (timerHandle) { clearInterval(timerHandle); timerHandle = null; }
      if (localStream) { localStream.getTracks().forEach(t => t.stop()); localStream = null; }
      if (micAudioCtx) { micAudioCtx.close().catch(() => {}); micAudioCtx = null; micAnalyser = null; }
      localVideo.srcObject = null;
      camOffMsg.style.display = 'grid';
      joinOverlay.classList.remove('hidden');
      document.getElementById('btnCall').className = 'cbtn join';
      document.getElementById('btnCall').textContent = 'Join Call';
      document.getElementById('callTimer').textContent = '00:00';
      setCallState('', 'Call ended - click Join anytime to reconnect');
    }

    function toggleCall() { inCall ? leaveCall() : joinCall(); }

    function toggleMute() {
      if (!localStream) return;
      micMuted = !micMuted;
      localStream.getAudioTracks().forEach(t => { t.enabled = !micMuted; });
      const b = document.getElementById('btnMute');
      b.textContent = micMuted ? 'Muted' : 'Mic On';
      b.classList.toggle('muted', micMuted);
      if (micMuted) stopUtteranceCapture();
    }

    function toggleCam() {
      if (!localStream) return;
      const vt = localStream.getVideoTracks();
      if (!vt.length) return;
      camEnabled = !camEnabled;
      vt.forEach(t => { t.enabled = camEnabled; });
      camOffMsg.style.display = camEnabled ? 'none' : 'grid';
      document.getElementById('btnCam').textContent = camEnabled ? 'Cam On' : 'Cam Off';
    }

    window.addEventListener('keydown', (e) => {
      if (e.code === 'Space' && document.activeElement.tagName !== 'INPUT' && document.activeElement.tagName !== 'SELECT') {
        e.preventDefault();
        if (!e.repeat) manualTurnTrigger();
      }
    });

    const micBuf = new Float32Array(512);
    const outBuf = new Uint8Array(64);

    function frame(now) {
      requestAnimationFrame(frame);

      nickLevel = 0;
      if (inCall && micAnalyser && !micMuted) {
        micAnalyser.getFloatTimeDomainData(micBuf);
        let sum = 0;
        for (let i = 0; i < micBuf.length; i++) sum += micBuf[i] * micBuf[i];
        const rms = Math.sqrt(sum / micBuf.length);
        nickLevel = Math.min(1, rms * 10);
        selfPip.classList.toggle('talking', rms > SPEECH_THRESHOLD);

        if (!isZoeSpeaking && !isThinking && now > cooldownUntil) {
          if (rms > SPEECH_THRESHOLD) {
            lastVoiceAt = now;
            if (!isCapturingSpeech) startUtteranceCapture();
          } else if (isCapturingSpeech && (now - lastVoiceAt > SILENCE_MS || now - speechStartedAt > MAX_TURN_MS)) {
            stopUtteranceCapture();
          }
        }
      } else {
        selfPip.classList.remove('talking');
      }

      let targetZoe = 0;
      if (outAnalyser && isZoeSpeaking) {
        outAnalyser.getByteFrequencyData(outBuf);
        let s = 0;
        for (let i = 2; i < 26; i++) s += outBuf[i];
        targetZoe = Math.min(1, (s / (24 * 165)));
      }
      zoeLevel = zoeLevel * 0.65 + targetZoe * 0.35;

      if (portraitWrap.style.display === 'flex') {
        const sc = 1 + zoeLevel * 0.045 + Math.sin(now * 0.0022) * 0.008;
        portraitImg.style.transform = `scale(${sc.toFixed(4)})`;
        const glow = Math.round(24 + zoeLevel * 54);
        portraitImg.style.boxShadow = isZoeSpeaking
          ? `0 0 ${glow}px rgba(135, 188, 202, 0.68)`
          : isCapturingSpeech
            ? `0 0 36px rgba(217, 119, 151, 0.58)`
            : `0 0 28px rgba(46, 110, 134, 0.30)`;
      }

      if (canvas.style.display !== 'none') drawZoeFace(now);
    }

    function drawZoeFace(now) {
      const W = canvas.width, H = canvas.height;
      const cx = W / 2, cy = H / 2;
      ctx.clearRect(0, 0, W, H);

      const isBone = document.documentElement.getAttribute('data-theme') === 'bone';
      const fadeStop = isBone ? 'rgba(233, 227, 211, 0)' : 'rgba(7, 7, 9, 0)';

      const breathe = Math.sin(now * 0.0021) * 5;
      const sway = Math.sin(now * 0.0013) * 4;
      const warmth = (moodState.warmth ?? 80) / 127;
      const excite = (moodState.excitement ?? 45) / 127;
      const amuse = (moodState.amusement ?? 40) / 127;

      if (now > nextBlinkAt) {
        blinkState = 1;
        nextBlinkAt = now + 2600 + Math.random() * 2800;
      }
      blinkState *= 0.78;
      const eyeOpen = Math.max(0.08, 1 - blinkState * 1.1);

      const haloR = 235 + zoeLevel * 38 + nickLevel * 18 + Math.sin(now * 0.003) * 6;
      const grad = ctx.createRadialGradient(cx, cy, 110, cx, cy, haloR + 70);
      if (isZoeSpeaking) {
        grad.addColorStop(0, 'rgba(135, 188, 202, 0.34)');
        grad.addColorStop(0.55, 'rgba(46, 110, 134, 0.22)');
        grad.addColorStop(1, fadeStop);
      } else if (isCapturingSpeech) {
        grad.addColorStop(0, 'rgba(217, 119, 151, 0.32)');
        grad.addColorStop(0.6, 'rgba(217, 184, 122, 0.16)');
        grad.addColorStop(1, fadeStop);
      } else {
        grad.addColorStop(0, 'rgba(46, 110, 134, 0.24)');
        grad.addColorStop(0.6, 'rgba(135, 188, 202, 0.10)');
        grad.addColorStop(1, fadeStop);
      }
      ctx.fillStyle = grad;
      ctx.beginPath();
      ctx.arc(cx, cy, haloR + 70, 0, Math.PI * 2);
      ctx.fill();

      ctx.save();
      ctx.translate(cx + sway * 0.6, cy + breathe * 0.6);
      ctx.rotate(now * 0.00022);
      for (let i = 0; i < 9; i++) {
        const a = (i * Math.PI * 2) / 9;
        const pr = 212 + Math.sin(now * 0.004 + i) * 6 + zoeLevel * 22;
        const px = Math.cos(a) * pr;
        const py = Math.sin(a) * pr;
        ctx.fillStyle = i % 2 === 0 ? 'rgba(135, 188, 202, 0.50)' : 'rgba(233, 227, 211, 0.42)';
        if (isBone && i % 2 === 1) ctx.fillStyle = 'rgba(46, 110, 134, 0.42)';
        ctx.beginPath();
        ctx.arc(px, py, 5.5 + zoeLevel * 4, 0, Math.PI * 2);
        ctx.fill();
      }
      ctx.restore();

      ctx.save();
      ctx.translate(cx + sway, cy + breathe);

      const faceGrad = ctx.createRadialGradient(-35, -55, 25, 0, 0, 182);
      faceGrad.addColorStop(0, '#1C2A32');
      faceGrad.addColorStop(0.65, '#11161B');
      faceGrad.addColorStop(1, '#0B0C10');
      ctx.fillStyle = faceGrad;
      ctx.strokeStyle = isZoeSpeaking ? '#87BCCA' : isCapturingSpeech ? '#d97797' : '#4E9CB9';
      ctx.lineWidth = 3.5 + zoeLevel * 3;
      ctx.beginPath();
      ctx.arc(0, 0, 178, 0, Math.PI * 2);
      ctx.fill();
      ctx.stroke();

      ctx.fillStyle = '#87BCCA';
      ctx.beginPath();
      ctx.moveTo(0, -124);
      ctx.lineTo(13, -104);
      ctx.lineTo(0, -84);
      ctx.lineTo(-13, -104);
      ctx.closePath();
      ctx.fill();

      ctx.fillStyle = `rgba(217, 119, 151, ${(0.10 + warmth * 0.14).toFixed(3)})`;
      ctx.beginPath(); ctx.ellipse(-74, 20, 28, 16, 0, 0, Math.PI * 2); ctx.fill();
      ctx.beginPath(); ctx.ellipse(74, 20, 28, 16, 0, 0, Math.PI * 2); ctx.fill();

      const eyeY = -22;
      const browLift = excite * 10 + amuse * 6 + zoeLevel * 5;
      for (const side of [-1, 1]) {
        const ex = side * 56;
        ctx.strokeStyle = '#E9E3D3';
        ctx.lineWidth = 4;
        ctx.lineCap = 'round';
        ctx.beginPath();
        ctx.moveTo(ex - 26, eyeY - 30 - browLift * 0.4);
        ctx.quadraticCurveTo(ex, eyeY - 40 - browLift, ex + 26, eyeY - 28 - browLift * 0.4);
        ctx.stroke();

        ctx.fillStyle = '#F5F5F7';
        ctx.beginPath();
        ctx.ellipse(ex, eyeY, 21, 18 * eyeOpen, 0, 0, Math.PI * 2);
        ctx.fill();

        if (eyeOpen > 0.25) {
          const lookX = Math.sin(now * 0.0009) * 3;
          const lookY = Math.cos(now * 0.0007) * 2;
          ctx.fillStyle = '#2E6E86';
          ctx.beginPath();
          ctx.arc(ex + lookX, eyeY + lookY, 11, 0, Math.PI * 2);
          ctx.fill();
          ctx.fillStyle = '#87BCCA';
          ctx.beginPath();
          ctx.arc(ex + lookX, eyeY + lookY, 6, 0, Math.PI * 2);
          ctx.fill();
          ctx.fillStyle = '#ffffff';
          ctx.beginPath();
          ctx.arc(ex + lookX - 4, eyeY + lookY - 4, 3.2, 0, Math.PI * 2);
          ctx.fill();
        }
      }

      const mouthY = 58;
      const smileCurve = 20 + amuse * 18 + warmth * 10;
      const openH = Math.max(2, zoeLevel * 44);
      ctx.strokeStyle = '#87BCCA';
      ctx.lineWidth = 5;
      ctx.lineCap = 'round';

      if (zoeLevel > 0.05) {
        ctx.fillStyle = '#18242C';
        ctx.beginPath();
        ctx.moveTo(-42, mouthY);
        ctx.quadraticCurveTo(0, mouthY - 8, 42, mouthY);
        ctx.quadraticCurveTo(0, mouthY + smileCurve + openH, -42, mouthY);
        ctx.closePath();
        ctx.fill();
        ctx.stroke();
      } else {
        ctx.beginPath();
        ctx.moveTo(-40, mouthY);
        ctx.quadraticCurveTo(0, mouthY + smileCurve, 40, mouthY);
        ctx.stroke();
      }

      ctx.restore();
    }

    async function refreshStatus() {
      try {
        const st = await (await fetch('/api/status')).json();
        const s = st.services || {};
        const okCount = ['ears', 'llm', 'eliza', 'voice'].filter(k => s[k]).length;
        document.getElementById('stackChip').textContent = `ONLINE | ${okCount}/4 Local Engines`;
        updateMoodPills(st.mood);
      } catch (e) {
        document.getElementById('stackChip').textContent = 'Reconnecting...';
      }
    }
    refreshStatus();
    setInterval(refreshStatus, 12000);
    requestAnimationFrame(frame);
  </script>
</body>
</html>
"""


def make_handler(coord: VideoCallCoordinator) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, fmt: str, *args: Any) -> None:
            return

        def _send(self, code: int, body: bytes, ctype: str) -> None:
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def _send_json(self, code: int, payload: dict[str, Any]) -> None:
            self._send(code, json.dumps(payload).encode("utf-8"), "application/json; charset=utf-8")

        def do_GET(self) -> None:
            path = self.path.split("?", 1)[0]
            if path in ("/", "/call", "/index.html"):
                self._send(200, HTML_PAGE.encode("utf-8"), "text/html; charset=utf-8")
            elif path == "/api/status":
                self._send_json(200, coord.status())
            elif path.startswith("/api/avatar/"):
                key = path.rsplit("/", 1)[-1]
                p = AVATAR_PATHS.get(key)
                if not p or not p.exists():
                    self._send_json(404, {"error": f"Unknown avatar {key}"})
                    return
                ctype = mimetypes.guess_type(str(p))[0] or "image/png"
                self._send(200, p.read_bytes(), ctype)
            elif path.startswith("/api/audio/"):
                try:
                    raw, ctype = _http_raw(f"{VOICE_URL}{path}")
                    self._send(200, raw, ctype)
                except Exception as exc:
                    self._send_json(502, {"error": str(exc)})
            else:
                self._send_json(404, {"error": f"Unknown path {path}"})

        def do_POST(self) -> None:
            path = self.path.split("?", 1)[0]
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if length <= 0 or length > 25 * 1024 * 1024:
                    self._send_json(400, {"error": "Invalid Content-Length"})
                    return
                raw = self.rfile.read(length)
                if path == "/api/listen":
                    ctype = self.headers.get("Content-Type", "audio/webm")
                    out, out_ctype = _http_raw(f"{BRIDGE_URL}/api/listen", data=raw, content_type=ctype)
                    self._send(200, out, out_ctype)
                elif path == "/api/call-turn":
                    body = json.loads(raw.decode("utf-8"))
                    res = coord.turn(
                        str(body.get("text", "")),
                        voice=str(body.get("voice", "zoe")),
                        mode=str(body.get("mode", "fast_call")),
                        spatial_3d=bool(body.get("spatial_3d", False)),
                    )
                    self._send_json(200, res)
                else:
                    self._send_json(404, {"error": f"Unknown path {path}"})
            except Exception as exc:
                self._send_json(500, {"error": str(exc)})

    return Handler


def main() -> int:
    parser = argparse.ArgumentParser(description="Zoe Live Video Call Studio (loopback-only)")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8769)
    args = parser.parse_args()
    if args.host not in ("127.0.0.1", "localhost", "::1"):
        raise SystemExit("Refusing non-loopback host")
    coord = VideoCallCoordinator()
    server = ThreadingHTTPServer((args.host, args.port), make_handler(coord))
    print(f"Zoe Live Video Call listening on http://{args.host}:{args.port}/ (offline $0.00)", flush=True)
    server.serve_forever()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
