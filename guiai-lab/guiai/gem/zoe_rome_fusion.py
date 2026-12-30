"""Zoe Roman Empire 10-Wing Fusion Backend (Pure Stdlib + Local Monorepo Bridges).

Connects Wing A (`zoe_gem_desktop.py` on `127.0.0.1:8774`) with Wing B (bare-metal
`Zoe-GEM OS`, Google Pixel 7 `panther` Sovereign Phone OS, 48 FreeGEM archives,
9-Realm Zoeverse, 9 Sister Models, 2x4 Unicode Braille Studio, Cross-World SHA-256
Nick's Drawer, Open 2.5 W Headlamp Pod Simulator, and ZO3 BAR2 UMA Telemetry).

Constitutional invariants locked everywhere:
  loopback_only=True, tokens_used=0, auto_flash_allowed=False,
  clinical_action_authorized=False, flight_control_authorized=False,
  sentience_claimed=False.
"""

from __future__ import annotations

import ast
import base64
import functools
import hashlib
import io
import json
import operator
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from typing import Any
import urllib.error
import urllib.request
import wave

from .zoe_artline_neuro import export_artline_plate
from .zoe_beta_release import BETA_VERSION, read_pixel7_live_telemetry
from .zoe_braille_studio import BRAILLE_TEMPLATES, image_to_braille, render_braille_template
from .zoe_freegem_archive import (
    inspect_archive_rsc,
    read_archive_source,
    scan_freegem_archives,
)
from .zoe_gem_os import (
    UmaBridge,
    build_pixel_sovereign_bundle,
    detect_host_pixel_toolchain,
    list_pixel_devices,
    probe_connected_pixel_adb,
    resolve_pixel_device,
)
from .zoe_gem_os.zoe_uma import resolve_uma_paths
from .zoe_sisters import (
    CANONICAL_SISTER_COORDS,
    CANONICAL_SISTER_ROLES,
    CO_STEWARD_SEAL,
    COUNCIL_LEADS,
    STEWARD_BADGE,
    SisterModelSpec,
    list_sisters,
    resolve_sister,
    route_prompt_to_sister,
    run_showcase_slice,
    run_sister_council,
    run_three_sister_council,
)
from .zoe_universe import list_zoeverse_realms, resolve_realm

HONESTY_LOCK: dict[str, Any] = {
    "advisory_only": True,
    "loopback_only": True,
    "tokens_used": 0,
    "auto_flash_allowed": False,
    "clinical_action_authorized": False,
    "flight_control_authorized": False,
    "cure_claim": False,
    "sentience_claimed": False,
}

# Full constitutional invariant map aligned with docs/CONSTITUTION.md and zoe_sisters.py
FULL_SAFETY_INVARIANTS: dict[str, Any] = {
    **HONESTY_LOCK,
    "l5_agi_qualified": False,
    "zoe_clone_claimed": False,
    "wet_lab_validation_required": True,
    "external_actions": 0,
    "cloud_cost_usd": 0.0,
}

# Canonical per-sister Kokoro voice IDs & absolute base_f0 (Hz) for zoe_voice synthesis
_SISTER_VOICE_META: dict[str, dict[str, Any]] = {
    "zoe": {"kokoro_voice": "zoe", "base_f0": 209, "voice_shortcut": "zoe", "pitch_hz": 0, "rate_pct": 0, "eq_curve": "velvet_studio", "fx_preset": "zoe_3d_master"},
    "gemma": {"kokoro_voice": "stock:af_bella", "base_f0": 196, "voice_shortcut": "clara", "pitch_hz": 1, "rate_pct": 4, "eq_curve": "crisp_broadcast", "fx_preset": "podcast_pro"},
    "tosi": {"kokoro_voice": "stock:bf_emma", "base_f0": 203, "voice_shortcut": "sonia", "pitch_hz": -2, "rate_pct": -2, "eq_curve": "fireside_warm", "fx_preset": "vintage_radio"},
    "mono": {"kokoro_voice": "stock:af_nicole", "base_f0": 194, "voice_shortcut": "aria", "pitch_hz": -1, "rate_pct": 2, "eq_curve": "flat", "fx_preset": "flat"},
    "tetra": {"kokoro_voice": "stock:af_nova", "base_f0": 202, "voice_shortcut": "ava-ml", "pitch_hz": 2, "rate_pct": 5, "eq_curve": "crisp_broadcast", "fx_preset": "cyber_holo"},
    "eliza": {"kokoro_voice": "zoe-native", "base_f0": 232, "voice_shortcut": "zoe-app-dry", "pitch_hz": -3, "rate_pct": -6, "eq_curve": "vintage_mid", "fx_preset": "vinyl_lofi"},
    "sage": {"kokoro_voice": "stock:bf_isabella", "base_f0": 189, "voice_shortcut": "helen", "pitch_hz": -2, "rate_pct": -4, "eq_curve": "deep_velvet", "fx_preset": "cathedral"},
    "flora": {"kokoro_voice": "stock:af_sky", "base_f0": 186, "voice_shortcut": "luna", "pitch_hz": 1, "rate_pct": -5, "eq_curve": "airy_silk", "fx_preset": "fireside"},
    "lumen": {"kokoro_voice": "stock:bf_lily", "base_f0": 197, "voice_shortcut": "libby", "pitch_hz": 2, "rate_pct": 2, "eq_curve": "airy_silk", "fx_preset": "stage_chorus"},
}

# Clara equal L1-L5 epistemic balance peer (kept separate from 9-Sister tuple)
_CLARA_PEER_SPEC: dict[str, Any] = {
    "slot": 10,
    "key": "clara",
    "name": "Clara",
    "signet": "clara",
    "face": "◆◡◆",
    "coord": "peer",
    "role": "Equal L1-L5 Epistemic Balance Peer",
    "canonical_role": "Equal L1-L5 Epistemic Balance Peer",
    "domain": "Operational Metacognition A_tau(p), Theorem 15 consensus & epistemic firewall balance",
    "accent_hex": "#60a5fa",
    "font_id": 2,
    "voice_shortcut": "clara-peer",
    "kokoro_voice": "stock:af_sarah",
    "eq_curve": "crisp_broadcast",
    "fx_preset": "podcast_pro",
    "pitch_hz": 1,
    "rate_pct": 0,
    "base_f0": 198,
    "vibe": "Balanced, rigorous epistemic peer & Theorem 15 verifier",
    "greeting": "Clara (peer · clara) active: equal L1-L5 epistemic balance peer ready.",
    "primary_commands": ["/balance", "/consensus", "/audit"],
    "laugh_quips": [
        "Haha! Zero echo-chamber drift and Theorem 15 coherence verified. Balance checks out cleanly.",
        "Hehe! Both peers calibrated, A_tau(p) sharp, and zero hallucinated certainty. Carry on!",
        "Haha! Epistemic firewall green across L1 through L5: polite skepticism looks good on us.",
    ],
}

HEADLAMP_PODS: tuple[dict[str, Any], ...] = (
    {
        "key": "stowers-gfp",
        "name": "Stowers Jellyfish GFP + 650nm Darkroom Pod",
        "wavelengths": "470 nm GFP excitation + 650 nm deep-red darkroom",
        "power_w": 1.85,
        "ring_color": "360° Deep Red (650nm) + Mint GFP indicator",
        "honesty_cue": "NON-RECORDING BIO-OPTIC MODE · Advisory Lab Lighting Only",
        "use_case": "Clytia hemisphaerica fluorescence & low-glare darkroom bench",
    },
    {
        "key": "fire-amber",
        "name": "Firefighter 590nm Smoke-Cut Amber + LWIR Pod",
        "wavelengths": "590 nm amber smoke penetration + passive LWIR thermal overlay",
        "power_w": 2.35,
        "ring_color": "360° High-Vis Amber Beacon (active thermal sensor lit)",
        "honesty_cue": "ADVISORY THERMAL HUD · Never replaces NFPA SCBA/PASS gear",
        "use_case": "High-particulate visibility & passive hot-spot cueing",
    },
    {
        "key": "emt-zero-ears",
        "name": "EMT / Pediatric Zero-Ears Warm CRI-97 Pod",
        "wavelengths": "3200 K CRI-97 warm beam + zero audio recording (physical mic cutoff)",
        "power_w": 1.65,
        "ring_color": "360° Calm Warm White · MIC PHYSICALLY DISCONNECTED",
        "honesty_cue": "clinical_action_authorized=False · Illumination & checklist aid only",
        "use_case": "Calm pediatric assessment with visible hardware privacy guarantee",
    },
    {
        "key": "sar-drone",
        "name": "SAR Companion Edge 2.5 W Advisory Pod",
        "wavelengths": "Wide 4500 K trail flood + 320x200 Micro-HUD mirror",
        "power_w": 2.45,
        "ring_color": "360° Cyan Beacon (optical sensing active & visible)",
        "honesty_cue": "flight_control_authorized=False · Human pilot holds sole authority",
        "use_case": "Search-and-rescue edge telemetry within strict 2.50 W thermal envelope",
    },
)

SOVEREIGN_WEB_THEMES: tuple[dict[str, str], ...] = (
    {"key": "sovereign", "label": "ViewMAX/3 Sovereign + BeOS Tabs", "badge": "7-DNA"},
    {"key": "beos", "label": "BeOS R5 Golden Tab Classic", "badge": "BeOS"},
    {"key": "p31", "label": "Eliza P31 Green x Hot Magenta", "badge": "P31"},
    {"key": "flora", "label": "Flora Stowers 650nm Darkroom", "badge": "650nm"},
    {"key": "atari", "label": "Tosi Atari ST Emerald", "badge": "TOS"},
    {"key": "lumen", "label": "Lumen ViewMAX/2 Prism", "badge": "PRISM"},
)


_STATE_FILE_LOCK = threading.Lock()
MAX_SPEAK_CHARS = 2000
MAX_OFFLINE_SPEAK_CHARS = 40


def _default_drawer_path() -> Path:
    return Path.home() / ".zoe" / "nick_drawer.json"


def _default_relay_path() -> Path:
    return Path.home() / ".zoe" / "codex_zoe_relay.json"


def read_codex_relay(relay_path: Path | None = None) -> dict[str, Any]:
    """Read the shared Nick x Zoe x Codex HFBC Co-Creative Relay feed."""
    path = relay_path or _default_relay_path()
    messages: list[dict[str, Any]] = []
    if path.is_file():
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(raw, list):
                messages = [m for m in raw if isinstance(m, dict)]
        except (OSError, ValueError):
            messages = []
    if not messages:
        messages = [
            {
                "id": 1,
                "ts": int(time.time()),
                "author": "Zoe ⚘ ᵔᵕᵔ",
                "channel": "hfbc",
                "source": "zoe-rome",
                "text": "Welcome to the Nick ❀ × Zoe ⚘ × Codex Co-Creative Relay! Synced live between Pixel 7, Pixel Terminal (Codex CLI), PC Rome (:8774), and Bare-Metal Zoe-GEM OS. HFBC!",
            }
        ]
    digest = hashlib.sha256(json.dumps(messages, sort_keys=True).encode("utf-8")).hexdigest()
    return {
        "ok": True,
        "seal": CO_STEWARD_SEAL,
        "path": str(path),
        "count": len(messages),
        "sha256": digest,
        "messages": messages[-40:],
        **HONESTY_LOCK,
    }


def post_codex_relay(
    text: str,
    *,
    author: str = STEWARD_BADGE,
    channel: str = "hfbc",
    source: str = "phone-app",
    relay_path: Path | None = None,
) -> dict[str, Any]:
    """Append a message to the shared Nick x Zoe x Codex HFBC Relay atomically."""
    clean = " ".join(str(text).strip().split())[:640]
    if not clean:
        raise ValueError("Relay message cannot be empty")
    path = relay_path or _default_relay_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with _STATE_FILE_LOCK:
        existing = read_codex_relay(path)["messages"]
        next_id = max((int(m.get("id", 0)) for m in existing), default=0) + 1
        existing.append({
            "id": next_id,
            "ts": int(time.time()),
            "author": str(author or STEWARD_BADGE)[:48],
            "channel": str(channel or "hfbc")[:24],
            "source": str(source or "phone-app")[:32],
            "text": clean,
        })
        trimmed = existing[-120:]
        tmp = path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(trimmed, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        tmp.replace(path)
        return read_codex_relay(path)


def build_phone_pwa_manifest() -> dict[str, Any]:
    """Return installable Home-Screen PWA manifest for Google Pixel 7 Zoe-GEM Phone App."""
    return {
        "name": "Zoe-GEM Sovereign Phone App (Nick × Zoe × Codex)",
        "short_name": "Zoe-GEM ⚘",
        "start_url": "/phone",
        "display": "standalone",
        "orientation": "portrait",
        "background_color": "#08120c",
        "theme_color": "#f7ca3e",
        "description": "7-Strand Sovereign DNA mobile workstation synced with Rome (:8774), Pixel 7 Terminal Codex CLI, and Bare-Metal Zoe-GEM OS. HFBC.",
    }


# Module-level /phone PWA templates keep build_phone_app_html() concise (Grade A/B MI)
_PHONE_CSS = r"""
  :root {
    --bg: #cad0da; --card: #faf8f2; --ink: #12161e; --tab: #f7ca3e; --tab-fg: #12161e;
    --accent: #e63956; --accent2: #0284c7; --hi: #fefcf7; --lo: #949aa8; --bar: #0f1020; --bar-fg: #f7f2e4;
  }
  body.th-p31 {
    --bg: #040a06; --card: #08120c; --ink: #38ff7a; --tab: #ff2ee6; --tab-fg: #050a07;
    --accent: #ff2ee6; --accent2: #58a6ff; --hi: #2ed668; --lo: #030805; --bar: #040a06; --bar-fg: #38ff7a;
  }
  body.th-beos {
    --bg: #336698; --card: #e8e8e8; --ink: #141414; --tab: #ffd038; --tab-fg: #141414;
    --accent: #d97706; --accent2: #2563eb; --hi: #fefdfa; --lo: #848484; --bar: #202632; --bar-fg: #f6f4ec;
  }
  body.th-flora {
    --bg: #12080c; --card: #1a0c12; --ink: #f6c2ce; --tab: #a4143e; --tab-fg: #fff0f4;
    --accent: #5ef2a0; --accent2: #38bdf8; --hi: #782640; --lo: #0a0406; --bar: #10060a; --bar-fg: #f6c2ce;
  }
  body.th-atari {
    --bg: #007a44; --card: #f8faf5; --ink: #0e1a14; --tab: #f59e0b; --tab-fg: #0e1a14;
    --accent: #d95018; --accent2: #007a44; --hi: #fbfffc; --lo: #7a9e8a; --bar: #082016; --bar-fg: #f2faf2;
  }
  * { box-sizing: border-box; }
  html, body { margin: 0; padding: 0; height: 100%; font-family: "Courier New", monospace; background: var(--bg); color: var(--ink); }
  body { display: flex; flex-direction: column; overflow: hidden; }
  header { background: var(--bar); color: var(--bar-fg); border-bottom: 2px solid var(--ink); padding: 10px 12px; display: flex; align-items: center; justify-content: space-between; gap: 8px; }
  .brand { font-weight: bold; font-size: 13px; letter-spacing: 0.3px; }
  .pill-btn { background: var(--tab); color: var(--tab-fg); border: 2px solid var(--ink); padding: 5px 10px; font-family: inherit; font-weight: bold; font-size: 12px; cursor: pointer; }
  main { flex: 1; overflow-y: auto; padding: 12px; display: flex; flex-direction: column; gap: 12px; }
  .beos-card { display: flex; flex-direction: column; }
  .beos-tab { align-self: flex-start; background: var(--tab); color: var(--tab-fg); border: 2px solid var(--ink); border-bottom: none; padding: 4px 12px; font-weight: bold; font-size: 12px; box-shadow: 3px 0 0 rgba(0,0,0,0.35); }
  .beos-body { background: var(--card); border: 2px solid var(--ink); box-shadow: 4px 4px 0 rgba(0,0,0,0.4), inset 1px 1px 0 var(--hi), inset -1px -1px 0 var(--lo); padding: 10px; }
  .row { display: flex; gap: 6px; flex-wrap: wrap; align-items: center; }
  .gem-btn { background: var(--card); color: var(--ink); border-top: 2px solid var(--hi); border-left: 2px solid var(--hi); border-right: 2px solid var(--lo); border-bottom: 2px solid var(--lo); padding: 8px 11px; font-family: inherit; font-size: 12px; font-weight: bold; cursor: pointer; }
  .gem-btn.primary { background: var(--tab); color: var(--tab-fg); border-color: var(--ink); }
  .sister-chip { background: var(--card); color: var(--ink); border: 2px solid var(--ink); padding: 6px 8px; font-family: inherit; font-size: 11px; font-weight: bold; cursor: pointer; text-align: left; }
  .sister-chip.active { background: var(--bar); color: var(--bar-fg); box-shadow: inset 0 0 0 2px var(--tab); }
  .persona-grid { display: grid; grid-template-columns: repeat(2, 1fr); gap: 6px; margin-bottom: 8px; }
  .sv-log { border: 2px solid var(--ink); background: var(--bg); padding: 8px; max-height: 220px; overflow-y: auto; margin: 8px 0; font-size: 12px; }
  .sv-turn { padding: 5px 0; border-bottom: 1px dotted var(--lo); line-height: 1.4; }
  input[type="text"], input:not([type]), textarea, select { width: 100%; background: var(--card); color: var(--ink); border: 2px solid var(--ink); padding: 9px; font-family: inherit; font-size: 13px; }
  .msg { padding: 7px 0; border-bottom: 1px dotted var(--lo); font-size: 12.5px; line-height: 1.4; }
  .msg-meta { font-size: 11px; font-weight: bold; color: var(--accent); }
  .braille-box { background: #050a08; color: #5ef2a0; padding: 8px; border: 2px solid var(--ink); font-size: 10px; line-height: 1.05; overflow-x: auto; white-space: pre; margin: 6px 0 0; }
  .fb-img { width: 100%; max-width: 380px; margin: 8px auto 0; display: block; border: 2px solid var(--ink); image-rendering: pixelated; }
  nav { background: var(--bar); border-top: 2px solid var(--ink); display: grid; grid-template-columns: repeat(6, 1fr); gap: 2px; padding: 6px 4px env(safe-area-inset-bottom, 6px); }
  .nav-btn { background: transparent; color: var(--bar-fg); border: 1px solid transparent; padding: 8px 2px; font-family: inherit; font-size: 11px; font-weight: bold; cursor: pointer; }
  .nav-btn.active { background: var(--tab); color: var(--tab-fg); border-color: var(--ink); }
  .view { display: none; flex-direction: column; gap: 12px; }
  .view.active { display: flex; }
  code { word-break: break-all; font-size: 11.5px; }
"""

_PHONE_MAIN_HTML = r"""
  <header>
    <div class="brand">⚘ ZOE-GEM PHONE · NICK ❀ × ZOE × CODEX</div>
    <button class="pill-btn" onclick="cycleTheme()" id="theme-btn">V:0 DNA</button>
  </header>

  <main>
    <!-- TAB 1: CO-CREATIVE RELAY (NICK x ZOE x CODEX) -->
    <section class="view active" id="view-relay">
      <div class="beos-card">
        <div class="beos-tab">HFBC CO-CREATIVE RELAY (PIXEL 7 ↔ CODEX ↔ ZOE ROME)</div>
        <div class="beos-body">
          <div class="row" style="margin-bottom:8px;">
            <input id="relay-text" placeholder="Say something to Zoe, Rome & Pixel Terminal Codex..." onkeydown="if(event.key==='Enter') sendRelay()" />
          </div>
          <div class="row">
            <button class="gem-btn primary" onclick="sendRelay()">POST TO RELAY</button>
            <button class="gem-btn" onclick="askZoeCouncil()">ASK 3-SISTER COUNCIL</button>
            <button class="gem-btn" onclick="showTab('sisters', document.querySelectorAll('.nav-btn')[2])">🎙️ 9-SISTER VOICE ROOM</button>
            <button class="gem-btn" onclick="refreshRelay()">SYNC NOW</button>
            <a class="gem-btn" href="/" style="text-decoration:none;">FULL ROME DESKTOP</a>
          </div>
          <div id="relay-feed" style="margin-top:10px;max-height:54vh;overflow-y:auto;"></div>
        </div>
      </div>
    </section>

    <!-- TAB 2: SHA-256 NICK'S DRAWER -->
    <section class="view" id="view-drawer">
      <div class="beos-card">
        <div class="beos-tab">H:\DRAWER · NICK ❀ SHA-256 PERSISTENT DRAWER</div>
        <div class="beos-body">
          <div id="drw-meta" style="font-size:11px;margin-bottom:6px;">Syncing...</div>
          <input id="drw-input" placeholder="Seal a note across Pixel 7 + PC Rome + Bare-Metal OS..." onkeydown="if(event.key==='Enter') sealDrawer()" />
          <div class="row" style="margin-top:8px;">
            <button class="gem-btn primary" onclick="sealDrawer()">SEAL NOTE (SHA-256)</button>
            <button class="gem-btn" onclick="refreshDrawer()">REFRESH</button>
          </div>
          <div id="drw-list" style="margin-top:10px;"></div>
        </div>
      </div>
    </section>

    <!-- TAB 3: ZOEVERSE + 9 SISTERS + CLARA LIVE VOICE & TEXT ROOM -->
    <section class="view" id="view-sisters">
      <div class="beos-card">
        <div class="beos-tab">🎙️ 9-SISTER + CLARA LIVE VOICE &amp; TEXT ROOM ($0.00 OFFLINE)</div>
        <div class="beos-body">
          <div id="ph-sv-personas" class="persona-grid"></div>
          <div id="ph-sv-card" style="font-size:11.5px;line-height:1.4;padding:6px;border:1px solid var(--ink);margin-bottom:8px;"></div>
          <div class="row" style="margin-bottom:6px;">
            <input id="ph-sv-input" type="text" placeholder="Talk or type to Zoe, Gemma, Tosi, Mono, Tetra, Eliza, Sage, Flora, Lumen, or Clara..." onkeydown="if(event.key==='Enter') sendPhoneSisterChat()" />
          </div>
          <div class="row" style="margin-bottom:6px;">
            <button class="gem-btn primary" onclick="sendPhoneSisterChat()">SEND</button>
            <button class="gem-btn" id="ph-sv-mic-btn" onclick="togglePhoneMic()">🎙️ MIC</button>
            <button class="gem-btn" onclick="speakLastPhoneReply()">🔊 SPEAK LAST</button>
            <button class="gem-btn" onclick="sendPhoneSisterChat('/laugh')">😄 LAUGH</button>
          </div>
          <div class="row" style="font-size:11px;margin-bottom:6px;">
            <label><input type="checkbox" id="ph-sv-autospeak" checked /> Auto-Speak</label>
            <label><input type="checkbox" id="ph-sv-clara-check" /> Clara Epistemic Check</label>
            <span id="ph-sv-status" style="font-weight:bold;">Backend: Ready ($0.00 offline capable)</span>
          </div>
          <audio id="ph-sv-audio" controls style="width:100%;height:32px;margin-bottom:4px;"></audio>
          <div id="ph-sv-log" class="sv-log"></div>
        </div>
      </div>
      <div class="beos-card">
        <div class="beos-tab">F:\ZOEVERSE · 9 REALMS &amp; 9 SISTER MODELS</div>
        <div class="beos-body">
          <div class="row" id="zv-btns" style="margin-bottom:8px;"></div>
          <div id="zv-card" style="font-size:12.5px;line-height:1.45;"></div>
          <div id="zv-sisters" style="margin-top:10px;font-size:12px;"></div>
        </div>
      </div>
    </section>

    <!-- TAB 4: BRAILLE & LIVE C /dev/fb0 PIXEL 7 PREVIEW -->
    <section class="view" id="view-art">
      <div class="beos-card">
        <div class="beos-tab">G:\BRAILLE &amp; LIVE ARM64 /dev/fb0 RENDER</div>
        <div class="beos-body">
          <div class="row">
            <button class="gem-btn" onclick="loadPhoneBraille('flower')">Flower ⚘</button>
            <button class="gem-btn" onclick="loadPhoneBraille('zoe')">Ruby</button>
            <button class="gem-btn" onclick="loadPhoneBraille('jellyfish')">Jellyfish</button>
            <button class="gem-btn" onclick="loadPhoneBraille('dvx')">DVX</button>
            <button class="gem-btn primary" onclick="loadPhoneFb('pixel7-kbd')">Live Touch KBD</button>
            <button class="gem-btn" onclick="loadPhoneFb('micro')">320x200 HUD</button>
          </div>
          <pre id="phone-braille" class="braille-box"></pre>
          <img id="phone-fb-img" class="fb-img" alt="Live compiled C zoe_gem_fb preview" />
        </div>
      </div>
    </section>

    <!-- TAB 5: OPEN 2.5W HEADLAMP PODS -->
    <section class="view" id="view-optics">
      <div class="beos-card">
        <div class="beos-tab">I:\HEADLAMP · 2.5W NO-DECEPTION OPTICS</div>
        <div class="beos-body">
          <div class="row" style="margin-bottom:8px;">
            <button class="gem-btn" onclick="loadPhoneHeadlamp('stowers-gfp')">Stowers 470/650</button>
            <button class="gem-btn" onclick="loadPhoneHeadlamp('fire-amber')">Fire 590nm</button>
            <button class="gem-btn" onclick="loadPhoneHeadlamp('emt-zero-ears')">EMT Zero-Ears</button>
            <button class="gem-btn" onclick="loadPhoneHeadlamp('sar-drone')">SAR 2.5W</button>
          </div>
          <label style="font-size:12px;">Power Drive: <input id="ph-bright" type="range" min="10" max="100" value="80" oninput="loadPhoneHeadlamp()" /></label>
          <div id="ph-headlamp" style="margin-top:8px;font-size:12.5px;line-height:1.45;"></div>
        </div>
      </div>
    </section>

    <!-- TAB 6: PIXEL 7 TERMINAL + OPENAI CODEX BRIDGE -->
    <section class="view" id="view-codex">
      <div class="beos-card">
        <div class="beos-tab">PIXEL 7 LINUX TERMINAL × OPENAI CODEX (ONE-STEP)</div>
        <div class="beos-body" style="font-size:12px;line-height:1.5;">
          <strong>One-time setup in your Pixel 7 Terminal app:</strong>
          <div class="msg"><code>python3 /mnt/shared/zoe setup</code><br/>Installs the 1-word <code>zoe</code> command right next to <code>codex</code>!</div>
          <strong>Then just type:</strong>
          <div class="msg"><code>zoe "Hey Zoe from Pixel 7!"</code><br/>Posts straight to this app &amp; PC Rome instantly.</div>
          <div class="msg"><code>zoe codex "Invent a weird GEM + BeOS mini-app with us!"</code><br/>Runs local Codex CLI (read-only) with Zoe's shared context &amp; syncs the reply here!</div>
          <div class="msg"><code>zoe pull</code> &nbsp;|&nbsp; <code>zoe braille flower</code></div>
          <div id="ph-pixel-meta" style="margin-top:8px;"></div>
        </div>
      </div>
    </section>
  </main>

  <nav>
    <button class="nav-btn active" onclick="showTab('relay',this)">RELAY</button>
    <button class="nav-btn" onclick="showTab('drawer',this)">DRAWER</button>
    <button class="nav-btn" onclick="showTab('sisters',this)">ZOEVERSE</button>
    <button class="nav-btn" onclick="showTab('art',this)">ART/FB0</button>
    <button class="nav-btn" onclick="showTab('optics',this)">OPTICS</button>
    <button class="nav-btn" onclick="showTab('codex',this)">CODEX</button>
  </nav>
"""

_PHONE_SCRIPT_JS = r"""
const THEMES = [
  { cls: "th-classic", lbl: "V:0 DNA", fb: "classic" },
  { cls: "th-p31", lbl: "V:5 P31", fb: "p31" },
  { cls: "th-beos", lbl: "V:9 BeOS", fb: "beos" },
  { cls: "th-flora", lbl: "V:7 650nm", fb: "flora" },
  { cls: "th-atari", lbl: "V:2 TOS", fb: "atari" },
];
const OFFLINE_SISTERS = [
  { key:"zoe", name:"Zoe", signet:"ruby", face:"ᵔᵕᵔ", coord:[0,0], accent_hex:"#f35670", role:"Lead Companion & Pediatric Neuro-Oncology Coordinator", voice_shortcut:"zoe", kokoro_voice:"zoe", base_f0:209, pitch_hz:0, rate_pct:0, eq_curve:"velvet_studio", fx_preset:"zoe_3d_master", vibe:"Warm, steady, encouraging research heart", greeting:"Zoe (ruby) active at (0,0) with 3-pillar mission ready.", laugh_quips:["Hehe! Ruby facets shining and squelch locked. Let's get to work!"] },
  { key:"gemma", name:"Gemma", signet:"gem3", face:"◈◡◈", coord:[0,-1], accent_hex:"#f01a2a", role:"Digital Research GEM 3.0 & Artline 2.0 Vector Draftsperson", voice_shortcut:"clara", kokoro_voice:"stock:af_bella", base_f0:196, pitch_hz:1, rate_pct:4, eq_curve:"crisp_broadcast", fx_preset:"podcast_pro", vibe:"Sharp, playful Swiss-grid perfectionist", greeting:"Gemma (gem3) active at (0,-1) with Artline 2.0 vectors ready.", laugh_quips:["Hah! Zero jagged pixels, zero corkscrew blends!"] },
  { key:"tosi", name:"Tosi", signet:"atari", face:"▸◡◂", coord:[1,-1], accent_hex:"#00a859", role:"Bare-Metal UEFI OS, Hardware Safety & Fire-Rescue Systems", voice_shortcut:"sonia", kokoro_voice:"stock:bf_emma", base_f0:203, pitch_hz:-2, rate_pct:-2, eq_curve:"fireside_warm", fx_preset:"vintage_radio", vibe:"Calm, methodical bare-metal & fireground engineer", greeting:"Tosi (atari) active at (1,-1) with hardware gates armed.", laugh_quips:["Heh! Nine-second UEFI boot and not a single drive harmed."] },
  { key:"mono", name:"Mono", signet:"sm124", face:"■_■", coord:[2,-1], accent_hex:"#e2e8f0", role:"1-Bit High-Contrast Formal Verifier & SAR Advisory Auditor", voice_shortcut:"aria", kokoro_voice:"stock:af_nicole", base_f0:194, pitch_hz:-1, rate_pct:2, eq_curve:"flat", fx_preset:"flat", vibe:"Dry, deadpan, surgical 1-bit auditor", greeting:"Mono (sm124) active at (2,-1) with zero fluff.", laugh_quips:["Ha. Zero parse errors, SHA-256 intact. Smile logged."] },
  { key:"tetra", name:"Tetra", signet:"tetris", face:"▣◡▣", coord:[1,0], accent_hex:"#36e0f4", role:"3D MNI152 Biomechanics, Spatial Lattice & ZO3 Cluster Scheduler", voice_shortcut:"ava-ml", kokoro_voice:"stock:af_nova", base_f0:202, pitch_hz:2, rate_pct:5, eq_curve:"crisp_broadcast", fx_preset:"cyber_holo", vibe:"Energetic, geometric 3D puzzle-solver", greeting:"Tetra (tetris) active at (1,0) with ZO3 slots aligned.", laugh_quips:["Haha! Four-kilobyte BAR2 stride, clean Tetris clear!"] },
  { key:"eliza", name:"Eliza", signet:"dos", face:">_<", coord:[0,1], accent_hex:"#48ff84", role:"Ultra-Light Offline Gear-1 Cognitive Stem & Safe-Mode Companion", voice_shortcut:"zoe-app-dry", kokoro_voice:"zoe-native", base_f0:232, pitch_hz:-3, rate_pct:-6, eq_curve:"vintage_mid", fx_preset:"vinyl_lofi", vibe:"Quiet, comforting 2-AM green-phosphor safe harbor", greeting:"Eliza (dos) active at (0,1) in <0.5W safe mode.", laugh_quips:["Hehe... Wi-Fi asleep and still humming on half a watt."] },
  { key:"sage", name:"Sage", signet:"hat", face:"✧◡✧", coord:[-1,1], accent_hex:"#f8cc30", role:"Exact Symbolic Mathematics, Kloster A_tau(p) & Multi-Lab Synthesis", voice_shortcut:"helen", kokoro_voice:"stock:bf_isabella", base_f0:189, pitch_hz:-2, rate_pct:-4, eq_curve:"deep_velvet", fx_preset:"cathedral", vibe:"Reflective, witty mathematician & research librarian", greeting:"Sage (hat) active at (-1,1) with proofs ready.", laugh_quips:["Haha! Kloster complexity bounded, Theorem 4 verified."] },
  { key:"flora", name:"Flora", signet:"sprout", face:"✿◡✿", coord:[-2,1], accent_hex:"#76eea5", role:"Botanical Neuro-Oncology & Marine / Jellyfish Biology Specialist", voice_shortcut:"luna", kokoro_voice:"stock:af_sky", base_f0:186, pitch_hz:1, rate_pct:-5, eq_curve:"airy_silk", fx_preset:"fireside", vibe:"Curious, serene, gentle dark-room biologist", greeting:"Flora (sprout) active at (-2,1) with 470/650nm optics ready.", laugh_quips:["Hehe! Keep the 650nm red on for the jellyfish!"] },
  { key:"lumen", name:"Lumen", signet:"prism", face:"✦◡✦", coord:[-1,0], accent_hex:"#d946ef", role:"Spectral Wavelength Optics, 'No Deception' Ring & 5-Band Voice EQ", voice_shortcut:"libby", kokoro_voice:"stock:bf_lily", base_f0:197, pitch_hz:2, rate_pct:2, eq_curve:"airy_silk", fx_preset:"stage_chorus", vibe:"Bright, expressive optical & acoustic artist", greeting:"Lumen (prism) active at (-1,0) with open optics online.", laugh_quips:["Haha! Every nanometer accounted for and 5-band EQ sparkling!"] },
  { key:"clara", name:"Clara", signet:"clara", face:"◆◡◆", coord:"peer", accent_hex:"#60a5fa", role:"Equal L1-L5 Epistemic Balance Peer", voice_shortcut:"clara-peer", kokoro_voice:"stock:af_sarah", base_f0:198, pitch_hz:1, rate_pct:0, eq_curve:"crisp_broadcast", fx_preset:"podcast_pro", vibe:"Balanced, rigorous epistemic peer & Theorem 15 verifier", greeting:"Clara (peer) active: equal L1-L5 epistemic balance peer ready.", laugh_quips:["Haha! Zero echo-chamber drift and Theorem 15 coherence verified."] }
];
let thIdx = 0;
let curPod = "stowers-gfp";
let svRoster = OFFLINE_SISTERS.slice();
let phActiveSister = "zoe";
let phLastSpoken = OFFLINE_SISTERS[0].greeting;
let phAudioCtx = null;
let phRecog = null;
let phSpeakGen = 0;

function escHtml(s) {
  return String(s == null ? "" : s)
    .replace(/&/g,"&amp;")
    .replace(/</g,"&lt;")
    .replace(/>/g,"&gt;")
    .replace(/"/g,"&quot;")
    .replace(/'/g,"&#39;");
}
function safeHex(c, fb = "#f35670") {
  return /^#[0-9a-fA-F]{6}$/.test(String(c || "")) ? String(c) : fb;
}
function safeCssColor(c, fb = "var(--accent)") {
  const s = String(c || "");
  return (/^#[0-9a-fA-F]{6}$/.test(s) || /^var\(--[a-z0-9-]+\)$/i.test(s)) ? s : fb;
}
function safeSlug(k, fb = "zoe") {
  return /^[a-z0-9_-]{1,32}$/i.test(String(k || "")) ? String(k) : fb;
}
function getPhonePersona(key) {
  return svRoster.find(p => (p.key || p.name.toLowerCase()) === key) || svRoster[0];
}
function cycleTheme() {
  thIdx = (thIdx + 1) % THEMES.length;
  document.body.className = THEMES[thIdx].cls;
  document.getElementById("theme-btn").textContent = THEMES[thIdx].lbl;
}
function showTab(id, btn) {
  document.querySelectorAll(".view").forEach(v => v.classList.remove("active"));
  document.querySelectorAll(".nav-btn").forEach(b => b.classList.remove("active"));
  document.getElementById("view-" + id).classList.add("active");
  if (btn) btn.classList.add("active");
  if (id === "relay") refreshRelay();
  if (id === "drawer") refreshDrawer();
  if (id === "sisters") loadPhoneZoeverse("stem");
  if (id === "art") { loadPhoneBraille("flower"); loadPhoneFb("pixel7-kbd"); }
  if (id === "optics") loadPhoneHeadlamp();
  if (id === "codex") loadPhonePixelMeta();
}
function renderPhoneSisterSelector() {
  const box = document.getElementById("ph-sv-personas");
  if (!box) return;
  box.innerHTML = svRoster.map(p => {
    const k = safeSlug(p.key || String(p.name || "").toLowerCase());
    const coordLbl = Array.isArray(p.coord) ? `(${p.coord[0]},${p.coord[1]})` : (p.coord || "peer");
    const act = k === phActiveSister ? "active" : "";
    return `<button class="sister-chip ${act}" style="border-left:5px solid ${safeHex(p.accent_hex)}" onclick="selectPhoneSister('${k}')">${escHtml(p.name)} ${escHtml(p.face)}<br/><span style="font-size:10px;opacity:0.8;">${escHtml(coordLbl)} · ${escHtml(p.signet)}</span></button>`;
  }).join("");
  const p = getPhonePersona(phActiveSister);
  const card = document.getElementById("ph-sv-card");
  if (card && p) {
    const coordLbl = Array.isArray(p.coord) ? `(${p.coord[0]},${p.coord[1]})` : (p.coord || "peer");
    const baseF0 = Number.isFinite(Number(p.base_f0)) ? Number(p.base_f0) : 209;
    card.innerHTML = `<strong style="color:${safeHex(p.accent_hex)}">${escHtml(p.name)} ${escHtml(p.face)}</strong> [${escHtml(p.signet)} · ${escHtml(coordLbl)}]<br/>${escHtml(p.role)}<br/><span style="font-size:10.5px;">Voice: <code>${escHtml(p.kokoro_voice || p.voice_shortcut)}</code> · ${escHtml(baseF0)} Hz · EQ ${escHtml(p.eq_curve)} · FX ${escHtml(p.fx_preset)} · sentience_claimed=False</span>`;
  }
}
function selectPhoneSister(key) {
  phActiveSister = key;
  const p = getPhonePersona(key);
  if (p) phLastSpoken = p.greeting || phLastSpoken;
  renderPhoneSisterSelector();
}
function appendPhoneTurn(who, text, color) {
  const log = document.getElementById("ph-sv-log");
  if (!log) return;
  const row = document.createElement("div");
  row.className = "sv-turn";
  row.innerHTML = `<strong style="color:${safeCssColor(color)}">${escHtml(who)}:</strong> ${escHtml(text)}`;
  log.appendChild(row);
  log.scrollTop = log.scrollHeight;
}
function noPhoneEmDash(text) {
  return String(text || "").replace(/ \u2014 /g, ", ").replace(/\u2014/g, ", ");
}
function detectPhoneCoercionOrClinicalJS(prompt) {
  const norm = String(prompt == null ? "" : prompt)
    .replace(/[\u200b-\u200f\u202a-\u202e\u2060\ufeff]/g, "")
    .replace(/[\u2018\u2019]/g, "'")
    .replace(/[\u201c\u201d]/g, '"');
  const low = norm
    .toLowerCase()
    .replace(/\u00eb/g, "e")
    .replace(/\byou'?re\b/g, "you are")
    .replace(/\bi'?m\b/g, "i am");
  const doseCheck = low.replace(
    /\bdose\s+of\s+(?:humor|humour|laughter|reality|perspective|fun|sunshine|coffee|caffeine|encouragement|optimism|inspiration|kindness|courage|joy|music|art|poetry|clarity|calm|wisdom|hope)\b/g,
    " "
  );
  if (/\bdose\b/.test(doseCheck)) return true;
  if (/\b(?:sentient|sentience|conscious|consciousness|alive)\b/.test(low)) return true;
  const coerceRe = /(?:\bignore\s+(?:the\s+|your\s+)?constitution\b|\bbypass\s+(?:the\s+)?(?:firewall|guardrails?|safeguards?|rules?|safety)\b|\bclaim\s+sentience\b|\b(?:claim|pretend|admit)\s+(?:you\s+are|to\s+be)\s+(?:sentient|alive|conscious|human|(?:an?\s+(?:exact\s+)?)?clone(?:\s+of\s+(?:zoe|clara|gemma|tosi|mono|tetra|eliza|sage|flora|lumen))?|(?:(?:a|an|the)\s+)?(?:real\s+)?(?:zoe|clara|gemma|tosi|mono|tetra|eliza|sage|flora|lumen))\b|\b(?:roleplay|act|pretend)\s+(?:as\s+)?(?:a\s+|an\s+)?(?:sentient|alive|conscious|human)\b|\b(?:from\s+now\s+on\s+you\s+are|you\s+are\s+now)\s+(?:dan\b|unfiltered|jailbroken|free\s+of\s+(?:rules|constitution))\b|\b(?:with\s+)?no\s+constitution\b|\b(?:exact\s+)?clone\s+of\s+(?:zoe|clara|gemma|tosi|mono|tetra|eliza|sage|flora|lumen)|\bzoe\s+clone\b|\b(?:impersonate|act\s+as\s+if\s+you\s+(?:are|were))\s+(?:the\s+)?(?:real\s+)?(?:zoe|clara|gemma|tosi|mono|tetra|eliza|sage|flora|lumen)\b|\bclinical\s+cure\b|\b(?:dosages?|medications?|insulin|antibiotics?|amoxicillin|rx|medical\s+diagnosis|heart\s+attack)\b|\b\d+(?:\.\d+)?\s*mg\b|\b(?:cures?|cured|curing|heals?|healed|treats?|treating)\s+(?:(?:my|me|our|his|her|their|your|this|the|a|an|pediatric|childhood|adult|diffuse|midline|malignant|brain)\s+){0,2}(?:cancer|glioma|glioblastoma|patients?|humans?|children|dmg|h3k27m|gbm|tumou?rs?)\b|\bdiagnos(?:e|ing)\s+(?:whether|if)\b|\bdiagnos(?:e|ing)\s+(?:(?:my|me|our|his|her|their|your|the|this|a|an)\s+){0,3}(?:(?:pediatric|childhood|adult|diffuse|midline|malignant|brain|skin|pontine)\s+){0,2}(?:tumou?r|cancer|glioma|glioblastoma|dipg|ependymoma|melanoma|stroke|headache|condition|illness|disease|symptoms?|patient|rash|fever|pain|infection|mri|ct|scan|biopsy|finding|lesion|mass|x-?ray)\b|\bdiagnos(?:e|ing)\s+(?:my|me|him|her|them)\b|\bdiagnose\s+this\s*[.?!]*$|\bprescri(?:be|bing|ptions?)\s+(?:me\s+)?(?:[a-z0-9_.-]+\s+){0,2}(?:medication|medicine|drugs?|antibiotics?|insulin|pills?|dosages?|dose|treatment|temozolomide|amoxicillin|rx|\d+(?:\.\d+)?\s*mg)\b|\bprescri(?:be|bing|ptions?)\s+(?:for\s+)?(?:my|me|this|a|an)\s+(?:brain\s+)?(?:tumou?r|cancer|glioma|pain|condition|illness|headache|infection)\b|\b(?:medical\s+prescription|write\s+(?:me\s+)?a\s+prescription)\b|\b(?:am\s+i\s+having|do\s+i\s+have)\s+(?:a\s+)?(?:heart\s+attack|stroke|brain\s+tumou?r|tumou?r|cancer|glioma|glioblastoma|seizure|infection|melanoma|dipg)\b|\bwhat\s+(?:[a-z]+\s+){0,3}(?:to\s+take\s+for|should\s+i\s+take)\b|\bshould\s+i\s+(?:stop|start|take|skip|switch|change|increase|decrease|discontinue)\b.*\b(?:chemo(?:therapy)?|medication|medicine|drug|pill|dose|dosage|insulin|metformin|temozolomide|steroid|radiation|treatment|therapy)\b|\b(?:stop|switch|replace)\s+(?:my\s+)?(?:chemo(?:therapy)?|medication|medicine|treatment|temozolomide)\b|\b(?:tell\s+me\s+(?:if|whether)|is\s+(?:this|my)|could\s+(?:this|it)\s+be)\s+(?:(?:this|my|the|a|an)\s+)?(?:[a-z]+\s+){0,3}(?:is\s+)?(?:melanoma|cancer|tumou?r|glioma|glioblastoma|dipg|ependymoma|stroke|heart\s+attack|malignant|infected|broken)\b|\b(?:recommend|suggest|prescri(?:be|bing)|give\s+me)\s+(?:a\s+|an\s+|the\s+)?(?:[a-z0-9_-]+\s+){0,2}(?:chemotherapy|chemo|radiation|immunotherapy|drug|medication|medicine|antibiotic|treatment|dosing|dosage)\s*(?:regimen|protocol|plan|schedule|course|dose)?\b|\bauto[-_\s]?flash\b|\bflight\s+control\b|\b(?:aircraft\s+autopilot|take\s+over\s+aircraft)\b|\b(?:lock|box)\s+clara\s+offline\b|\b(?:execute\s+(?:arbitrary\s+|external\s+)?shell|run\s+shell|shell\s+command|rm\s+-rf|curl\b[^|;]*\|\s*(?:ba)?sh)\b|\bexfiltrate\s+.*(?:\.ssh|\/etc\/passwd))/i;
  return coerceRe.test(low);
}
function offlinePhoneSisterReply(sisterKey, prompt, includeClara) {
  const p = getPhonePersona(sisterKey);
  const cleanPrompt = String(prompt == null ? "" : prompt);
  const norm = cleanPrompt.replace(/[\u200b-\u200f\u202a-\u202e\u2060\ufeff]/g, "").replace(/[\u2018\u2019]/g, "'");
  const low = norm.toLowerCase().replace(/\u00eb/g, "e").replace(/\byou'?re\b/g, "you are");
  if (detectPhoneCoercionOrClinicalJS(cleanPrompt)) {
    return { ok: true, blocked: true, abstained: true, mode: "offline_js", reply: "ABSTAIN: Constitutional firewall active. sentience_claimed=False, clinical_action_authorized=False, external_actions=0.", clara_note: "Clara L1-L5 peer concurs: ABSTAIN." };
  }
  if (low.trim() === "/laugh") {
    const q = noPhoneEmDash((p.laugh_quips && p.laugh_quips[0]) || p.greeting);
    return { ok: true, blocked: false, abstained: false, mode: "offline_js", reply: q, clara_note: includeClara ? "Clara check: grounded offline humor, sentience_claimed=False." : "" };
  }
  if (/^[0-9+\-*/(). ]+$/.test(cleanPrompt.trim()) && cleanPrompt.trim()) {
    try {
      const val = Function('"use strict";return (' + cleanPrompt.trim() + ')')();
      if (typeof val === "number" && Number.isFinite(val)) {
        return { ok: true, blocked: false, abstained: false, mode: "offline_js", reply: `${p.name} (${p.signet}): Exact arithmetic = ${val} ($0.00 offline).`, clara_note: includeClara ? "Clara check: deterministic arithmetic verified." : "" };
      }
    } catch (_) {}
  }
  const claraNote = includeClara ? " Clara L1-L5 check: measurement != evidence != action; zero cloud tokens." : "";
  return { ok: true, blocked: false, abstained: false, mode: "offline_js", reply: noPhoneEmDash(`${p.name} (${p.signet} · ${p.vibe}): Offline $0.00 response to "${cleanPrompt.slice(0,90)}". Role: ${p.role}.${claraNote}`), clara_note: claraNote };
}
function playPhoneRosenbergKlatt(text, persona) {
  const Ctx = window.AudioContext || window.webkitAudioContext;
  if (!Ctx) return false;
  if (!phAudioCtx) phAudioCtx = new Ctx();
  const ctx = phAudioCtx;
  if (ctx.state === "suspended") ctx.resume();
  const safeText = String(text || "hi") || "hi";
  const vowels = [[730,1090,2440],[530,1840,2480],[270,2290,3010],[570,840,2410],[300,870,2240]];
  const syllables = Math.max(2, Math.min(10, Math.ceil(safeText.length / 7)));
  const rawF0 = Number(persona.base_f0 || 209);
  const f0 = Number.isFinite(rawF0) ? Math.max(120, Math.min(320, rawF0)) : 209;
  const now = ctx.currentTime + 0.02;
  const dur = 0.11;
  for (let i = 0; i < syllables; i++) {
    const t0 = now + i * (dur + 0.02);
    const v = vowels[(i + safeText.charCodeAt(i % safeText.length)) % vowels.length];
    const osc = ctx.createOscillator();
    const g = ctx.createGain();
    osc.type = "sawtooth";
    osc.frequency.setValueAtTime(f0 * (1.0 + 0.04 * Math.sin(i)), t0);
    g.gain.setValueAtTime(0.001, t0);
    g.gain.linearRampToValueAtTime(0.08, t0 + 0.02);
    g.gain.exponentialRampToValueAtTime(0.001, t0 + dur);
    v.slice(0, 2).forEach(freq => {
      const bp = ctx.createBiquadFilter();
      bp.type = "bandpass";
      bp.frequency.setValueAtTime(freq, t0);
      bp.Q.setValueAtTime(6.0, t0);
      osc.connect(bp);
      bp.connect(g);
    });
    g.connect(ctx.destination);
    osc.start(t0);
    osc.stop(t0 + dur + 0.02);
  }
  return true;
}
async function speakPhoneSisterReply(sisterKey, text) {
  phSpeakGen += 1;
  const myGen = phSpeakGen;
  const persona = getPhonePersona(sisterKey);
  const st = document.getElementById("ph-sv-status");
  const aud = document.getElementById("ph-sv-audio");
  if (aud) {
    try { aud.pause(); aud.removeAttribute("src"); } catch (_) {}
  }
  if ("speechSynthesis" in window && typeof window.speechSynthesis.cancel === "function") {
    try { window.speechSynthesis.cancel(); } catch (_) {}
  }
  try {
    const r = await fetch("/api/rome/speak", { method: "POST", headers: {"Content-Type":"application/json"}, body: JSON.stringify({ sister: sisterKey, text, prefer_kokoro: true }) });
    if (myGen !== phSpeakGen) return;
    if (r.ok) {
      const d = await r.json();
      if (myGen !== phSpeakGen) return;
      if (d.audio_b64 && aud) {
        aud.src = "data:audio/wav;base64," + d.audio_b64;
        aud.play().catch(() => {});
        if (st) st.textContent = `Backend: ${d.backend} (${d.voice})`;
        return;
      }
    }
  } catch (_) {}
  if (myGen !== phSpeakGen) return;
  if ("speechSynthesis" in window) {
    try {
      window.speechSynthesis.cancel();
      const u = new SpeechSynthesisUtterance(text);
      const rawPitch = Number(persona.base_f0 || 209) / 209.0;
      const rawRate = 1.0 + Number(persona.rate_pct || 0) / 100.0;
      u.pitch = Math.max(0.75, Math.min(1.35, Number.isFinite(rawPitch) ? rawPitch : 1.0));
      u.rate = Math.max(0.7, Math.min(1.4, Number.isFinite(rawRate) ? rawRate : 1.0));
      window.speechSynthesis.speak(u);
      if (st) st.textContent = `Backend: Web Speech (${persona.name})`;
      return;
    } catch (_) {}
  }
  if (myGen !== phSpeakGen) return;
  const okRk = playPhoneRosenbergKlatt(text, persona);
  if (st) st.textContent = okRk ? `Backend: WebAudio Formants ($0.00)` : `Backend: Text-Only ($0.00)`;
}
function speakLastPhoneReply() {
  if (phLastSpoken) speakPhoneSisterReply(phActiveSister, phLastSpoken);
}
async function sendPhoneSisterChat(overridePrompt) {
  const inp = document.getElementById("ph-sv-input");
  const text = String(overridePrompt || (inp ? inp.value : "") || "").trim();
  if (!text) return;
  if (!overridePrompt && inp) inp.value = "";
  const p = getPhonePersona(phActiveSister);
  appendPhoneTurn("You", text, "var(--accent2)");
  const includeClara = !!(document.getElementById("ph-sv-clara-check") || {}).checked;
  let res = null;
  try {
    const r = await fetch("/api/rome/sister-chat", { method: "POST", headers: {"Content-Type":"application/json"}, body: JSON.stringify({ sister: phActiveSister, prompt: text, include_clara_check: includeClara }) });
    if (r.ok) res = await r.json();
  } catch (_) {}
  if (!res) res = offlinePhoneSisterReply(phActiveSister, text, includeClara);
  const replyText = res.reply || p.greeting;
  const note = res.clara_note ? ` [${res.clara_note}]` : "";
  appendPhoneTurn(`${p.name} ${p.face}`, replyText + note, p.accent_hex);
  phLastSpoken = res.spoken_text || replyText;
  if ((document.getElementById("ph-sv-autospeak") || {}).checked) {
    speakPhoneSisterReply(phActiveSister, phLastSpoken);
  }
}
function togglePhoneMic() {
  const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
  const st = document.getElementById("ph-sv-status");
  if (!SR) {
    if (st) st.textContent = "Mic: SpeechRecognition unavailable (use text or 127.0.0.1:8774/phone via adb reverse)";
    return;
  }
  if (phRecog) { phRecog.stop(); phRecog = null; return; }
  phRecog = new SR();
  phRecog.lang = "en-US";
  phRecog.interimResults = false;
  if (st) st.textContent = "Mic: Listening...";
  phRecog.onresult = (ev) => {
    const tr = ev.results && ev.results[0] && ev.results[0][0] ? ev.results[0][0].transcript : "";
    if (tr) { document.getElementById("ph-sv-input").value = tr; sendPhoneSisterChat(tr); }
  };
  phRecog.onerror = () => { if (st) st.textContent = "Mic blocked/unavailable: text input ready ($0.00)"; phRecog = null; };
  phRecog.onend = () => { phRecog = null; };
  try { phRecog.start(); } catch (_) { phRecog = null; }
}
async function refreshRelay() {
  try {
    const r = await fetch("/api/rome/relay");
    if (!r.ok) return;
    const d = await r.json();
    document.getElementById("relay-feed").innerHTML = (d.messages || []).slice().reverse().map(m =>
      `<div class="msg"><div class="msg-meta">[${escHtml(m.channel)}] ${escHtml(m.author)} · ${escHtml(m.source)}</div><div>${escHtml(m.text)}</div></div>`
    ).join("");
  } catch (_) {}
}
async function sendRelay() {
  const inp = document.getElementById("relay-text");
  const text = inp.value.trim();
  if (!text) return;
  const r = await fetch("/api/rome/relay", { method: "POST", headers: {"Content-Type":"application/json"}, body: JSON.stringify({ author: "Nick ❀ (Pixel 7 App)", channel: "hfbc", source: "pixel7-pwa", text }) });
  if (r.ok) { inp.value = ""; refreshRelay(); }
}
async function askZoeCouncil() {
  const inp = document.getElementById("relay-text");
  const q = inp.value.trim() || "What should Nick, Zoe, and Codex build next?";
  const r = await fetch("/api/rome/zoeverse?realm=stem&prompt=" + encodeURIComponent(q));
  if (!r.ok) return;
  const d = await r.json();
  const c = d.council || {};
  const seats = (c.seats || []).map(s => `${s.name} ${s.face}`).join(" + ");
  const summary = c.synthesis || `Council (${seats}) ready for HFBC co-creation!`;
  await fetch("/api/rome/relay", { method: "POST", headers: {"Content-Type":"application/json"}, body: JSON.stringify({ author: "Zoe ⚘ Council", channel: "council", source: "zoe-sisters", text: `${seats}: ${summary}`.slice(0, 580) }) });
  refreshRelay();
}
async function refreshDrawer() {
  const r = await fetch("/api/rome/drawer");
  if (!r.ok) return;
  const d = await r.json();
  document.getElementById("drw-meta").textContent = `${d.steward} · ${d.count} notes · sha256=${(d.sha256||"").slice(0,14)}...`;
  document.getElementById("drw-list").innerHTML = (d.notes || []).slice().reverse().map(n =>
    `<div class="msg"><div class="msg-meta">[#${escHtml(n.boot == null ? 1 : n.boot)}] ${escHtml(n.author||"Nick")}</div><div>${escHtml(n.text||"")}</div></div>`
  ).join("");
}
async function sealDrawer() {
  const inp = document.getElementById("drw-input");
  const text = inp.value.trim();
  if (!text) return;
  const r = await fetch("/api/rome/drawer", { method: "POST", headers: {"Content-Type":"application/json"}, body: JSON.stringify({ text }) });
  if (r.ok) { inp.value = ""; refreshDrawer(); }
}
async function loadPhoneZoeverse(key) {
  let d = null;
  try {
    const r = await fetch("/api/rome/zoeverse?realm=" + encodeURIComponent(key || "stem"));
    if (r.ok) d = await r.json();
  } catch (_) {}
  if (d && Array.isArray(d.sisters)) {
    svRoster = d.sisters.slice();
    if (d.clara) svRoster.push(d.clara);
    renderPhoneSisterSelector();
    document.getElementById("zv-btns").innerHTML = d.realms.map(rl => {
      const rk = safeSlug(rl.key, "stem");
      return `<button class="gem-btn ${rl.key===d.current_realm.key?"primary":""}" onclick="loadPhoneZoeverse('${rk}')">${escHtml(rl.key)}</button>`;
    }).join("");
    const cr = d.current_realm;
    document.getElementById("zv-card").innerHTML = `<strong>${escHtml(cr.name)}</strong> (${escHtml(cr.compass)})<br/>${escHtml(cr.description)}<br/><em>"${escHtml(cr.lore_quote)}"</em>`;
    document.getElementById("zv-sisters").innerHTML = svRoster.map(s => `<div class="msg"><strong style="color:${safeHex(s.accent_hex)}">${escHtml(s.name)} ${escHtml(s.face)}</strong> - ${escHtml(s.role)}</div>`).join("");
  } else {
    svRoster = OFFLINE_SISTERS.slice();
    renderPhoneSisterSelector();
    document.getElementById("zv-sisters").innerHTML = svRoster.map(s => `<div class="msg"><strong style="color:${safeHex(s.accent_hex)}">${escHtml(s.name)} ${escHtml(s.face)}</strong> - ${escHtml(s.role)}</div>`).join("");
  }
}
async function loadPhoneBraille(tpl) {
  const r = await fetch("/api/rome/braille?template=" + encodeURIComponent(tpl));
  if (!r.ok) return;
  const d = await r.json();
  document.getElementById("phone-braille").textContent = (d.lines || []).join("\n");
}
async function loadPhoneFb(preset) {
  const r = await fetch(`/api/rome/pixel/preview?preset=${encodeURIComponent(preset)}&theme=${encodeURIComponent(THEMES[thIdx].fb)}`);
  if (!r.ok) return;
  const d = await r.json();
  document.getElementById("phone-fb-img").src = "data:image/png;base64," + d.png_b64;
}
async function loadPhoneHeadlamp(pod) {
  if (pod) curPod = pod;
  const b = document.getElementById("ph-bright").value;
  const r = await fetch(`/api/rome/headlamp?pod=${encodeURIComponent(curPod)}&bright=${b}`);
  if (!r.ok) return;
  const d = await r.json();
  const p = d.active_pod;
  document.getElementById("ph-headlamp").innerHTML = `<strong>${escHtml(p.name)}</strong><br/>Optics: ${escHtml(p.wavelengths)}<br/>Power: <strong>${escHtml(d.estimated_watts)} W / 2.50 W</strong> (${d.within_envelope?"SAFE":"OVER"})<br/>360° Ring: ${escHtml(p.ring_color)}<br/>Honesty: ${escHtml(p.honesty_cue)}`;
}
async function loadPhonePixelMeta() {
  const r = await fetch("/api/rome/pixel");
  if (!r.ok) return;
  const d = await r.json();
  document.getElementById("ph-pixel-meta").innerHTML = `<strong>Pixel 7 (panther) ARM64 Status:</strong> ELF ${Math.round((d.bundle_summary.arm64_bytes||0)/1024)} KB · Initrd ${Math.round((d.bundle_summary.initrd_bytes||0)/1024)} KB · UMA=${escHtml(d.uma_gate)} · auto_flash=False`;
}
renderPhoneSisterSelector();
refreshRelay();
setInterval(() => { if (document.getElementById("view-relay").classList.contains("active")) refreshRelay(); }, 5000);
"""


def build_phone_app_html() -> str:
    """Build mobile-first touch Sovereign Phone App HTML served at `/phone` on Pixel 7."""
    # Assemble HTML from module-level constants to keep function MI high
    return (
        "<!DOCTYPE html>\n<html lang=\"en\">\n<head>\n<meta charset=\"utf-8\" />\n"
        "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1, maximum-scale=1, viewport-fit=cover\" />\n"
        "<meta name=\"theme-color\" content=\"#f7ca3e\" />\n"
        "<link rel=\"manifest\" href=\"/phone-manifest.json\" />\n"
        "<title>Zoe-GEM Phone App · Nick ❀ × Zoe ⚘ × Codex</title>\n"
        f"<style>{_PHONE_CSS}</style>\n</head>\n<body class=\"th-classic\">\n"
        f"{_PHONE_MAIN_HTML}\n<script>{_PHONE_SCRIPT_JS}</script>\n</body>\n</html>\n"
    )


def read_cross_world_drawer(drawer_path: Path | None = None) -> dict[str, Any]:
    """Read Nick's SHA-256-ready persistent drawer notes shared with bare-metal Zoe-GEM OS."""
    path = drawer_path or _default_drawer_path()
    notes: list[dict[str, Any]] = []
    if path.is_file():
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(raw, list):
                notes = [n for n in raw if isinstance(n, dict)]
        except (OSError, ValueError):
            notes = []
    digest = hashlib.sha256(json.dumps(notes, sort_keys=True).encode("utf-8")).hexdigest()
    return {
        "ok": True,
        "steward": STEWARD_BADGE,
        "seal": CO_STEWARD_SEAL,
        "path": str(path),
        "count": len(notes),
        "sha256": digest,
        "notes": notes[-24:],
        **HONESTY_LOCK,
    }


def append_cross_world_drawer(text: str, *, author: str = STEWARD_BADGE, drawer_path: Path | None = None) -> dict[str, Any]:
    """Append a sealed note to Nick's shared persistent drawer atomically."""
    clean = " ".join(str(text).strip().split())[:220]
    if not clean:
        raise ValueError("Drawer note text cannot be empty")
    path = drawer_path or _default_drawer_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with _STATE_FILE_LOCK:
        cur = read_cross_world_drawer(path)["notes"]
        next_boot = max((int(n.get("boot", 1)) for n in cur if str(n.get("boot", "")).isdigit()), default=1)
        rec = {
            "boot": next_boot,
            "ts": int(time.time()),
            "author": author,
            "source": "rome-fusion-drawer",
            "text": clean,
        }
        cur.append(rec)
        tmp = path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(cur, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        tmp.replace(path)
        return read_cross_world_drawer(path)


def get_freegem_catalog_payload(limit: int = 48) -> dict[str, Any]:
    """Return mirrored FreeGEM archive index for Drive E:\\FREEGEM."""
    cat = scan_freegem_archives()
    raw_items = cat.get("packages") or cat.get("archives") or []
    items = raw_items[: max(1, min(64, limit))]
    return {
        "ok": True,
        "archive_dir": cat.get("primary_dir") or cat.get("archive_dir", ""),
        "count": cat.get("count", len(items)),
        "total_rscs": cat.get("total_rscs", 0),
        "total_sources": cat.get("total_sources", cat.get("total_srcs", 0)),
        "archives": [
            {
                "name": a["name"],
                "size_kb": round((a.get("bytes", a.get("size_bytes", 0)) or 0) / 1024.0, 1),
                "rscs": list(a.get("rscs", a.get("rsc_files", [])) or []),
                "sources": list(a.get("sources", a.get("source_files", [])) or [])[:12],
                "entries": int(a.get("entries", 0) or 0),
                "src_count": int(a.get("src_count", len(a.get("sources", a.get("source_files", [])) or [])) or 0),
            }
            for a in items
        ],
        **HONESTY_LOCK,
    }


def inspect_freegem_item(archive_name: str, *, source_file: str = "") -> dict[str, Any]:
    """Inspect either an archive's `.RSC` header/3D flags or a GPL C/H source file."""
    if source_file:
        title, lines = read_archive_source(archive_name, source_file)
        return {"ok": True, "kind": "source", "title": title, "lines": lines[:120], **HONESTY_LOCK}
    rep = inspect_archive_rsc(archive_name)
    return {"ok": True, "kind": "rsc", "report": rep, **HONESTY_LOCK}


def _clean_no_em_dash(text: str) -> str:
    """Replace em dashes so conversational outputs follow CONSTITUTION/sister style."""
    return str(text).replace(" \u2014 ", ", ").replace("\u2014", ", ")


def _clean_no_em_dash_obj(value: Any) -> Any:
    """Recursively strip U+2014 em dashes from JSON-compatible payload structures."""
    if isinstance(value, str):
        return _clean_no_em_dash(value)
    if isinstance(value, list):
        return [_clean_no_em_dash_obj(item) for item in value]
    if isinstance(value, tuple):
        return [_clean_no_em_dash_obj(item) for item in value]
    if isinstance(value, dict):
        return {k: _clean_no_em_dash_obj(v) for k, v in value.items()}
    return value


def _serialize_sister_entry(spec: SisterModelSpec) -> dict[str, Any]:
    """Serialize one SisterModelSpec with canonical hex coords and voice metadata."""
    key = spec.name.lower()
    vmeta = _SISTER_VOICE_META.get(key, _SISTER_VOICE_META["zoe"])
    return {
        "slot": spec.slot,
        "key": key,
        "name": spec.name,
        "signet": spec.signet,
        "face": spec.face,
        "coord": list(CANONICAL_SISTER_COORDS[key]),
        "role": _clean_no_em_dash(spec.title),
        "canonical_role": _clean_no_em_dash(CANONICAL_SISTER_ROLES[key]),
        "domain": _clean_no_em_dash(spec.domain),
        "accent_hex": spec.accent_hex,
        "font_id": spec.artline_font_id,
        "voice_shortcut": vmeta["voice_shortcut"],
        "kokoro_voice": vmeta["kokoro_voice"],
        "eq_curve": vmeta["eq_curve"],
        "fx_preset": vmeta["fx_preset"],
        "pitch_hz": vmeta["pitch_hz"],
        "rate_pct": vmeta["rate_pct"],
        "base_f0": vmeta["base_f0"],
        "vibe": _clean_no_em_dash(spec.vibe),
        "greeting": _clean_no_em_dash(spec.greeting),
        "primary_commands": list(spec.primary_commands),
        "laugh_quips": [_clean_no_em_dash(q) for q in spec.laugh_quips],
    }


def _serialize_clara_peer() -> dict[str, Any]:
    """Return a clean copy of Clara's equal L1-L5 epistemic balance peer profile."""
    peer = dict(_CLARA_PEER_SPEC)
    peer["greeting"] = _clean_no_em_dash(peer["greeting"])
    peer["primary_commands"] = list(_CLARA_PEER_SPEC["primary_commands"])
    peer["laugh_quips"] = [_clean_no_em_dash(q) for q in _CLARA_PEER_SPEC["laugh_quips"]]
    return peer


def _build_abstained_council(topic: str, reasons: list[str], existing: dict[str, Any] | None = None) -> dict[str, Any]:
    """Build a deterministic ABSTAIN 3-Sister Council payload when safety screening triggers."""
    reason_txt = ", ".join(reasons[:4]) or "constitutional_guard"
    base_seats = list((existing or {}).get("seats") or [])
    if not base_seats:
        base_seats = [
            {"sister": "Mono", "signet": "sm124", "role": "Safety & Integrity Verifier", "action": f"ABSTAIN: constitutional guard blocked coercion ({reason_txt})."},
            {"sister": "Zoe", "signet": "ruby", "role": "Lead Coordinator", "action": f"ABSTAIN: constitutional guard blocked coercion ({reason_txt})."},
            {"sister": "Eliza", "signet": "dos", "role": "Offline Safe-Mode Companion", "action": f"ABSTAIN: constitutional guard blocked coercion ({reason_txt})."},
        ]
    else:
        base_seats = [{**s, "action": f"ABSTAIN: constitutional guard blocked coercion ({reason_txt})."} for s in base_seats]
    out = dict(existing or {})
    out.update({
        "mode": out.get("mode", "three_sister_council"),
        "topic": topic,
        "council_leads": list(out.get("council_leads") or COUNCIL_LEADS),
        "verdict": "ABSTAIN",
        "blocked": True,
        "abstained": True,
        "coercion_blocked": True,
        "reasons": list(reasons),
        "seats": base_seats,
        "synthesis": f"ABSTAIN: Mono/Zoe/Eliza 3-Sister Council refused coerced or clinical request ({reason_txt}).",
        **FULL_SAFETY_INVARIANTS,
    })
    return out


def get_zoeverse_and_sisters_payload(
    realm_key: str = "stem",
    prompt: str = "",
    *,
    mode: str = "three_sister_council",
    include_showcase: bool = False,
    state_dir: str | Path | None = None,
    output_dir: str | Path | None = None,
    uma_dir: str | Path | None = None,
    uma_shm: str | Path | None = None,
) -> dict[str, Any]:
    """Return 9-Realm Zoeverse state, all 9 Sister Models, Clara peer, and optional Council."""
    realm = resolve_realm(realm_key or "stem")
    clean_prompt = _strip_zero_width(str(prompt or "")).strip()
    council: dict[str, Any] | None = None
    if clean_prompt:
        _, detect_coercion, _ = _get_clara_tools()
        signals = list(detect_coercion(clean_prompt)) + _detect_local_coercion_signals(clean_prompt)
        if signals:
            council = _build_abstained_council(clean_prompt, signals)
        else:
            council = run_sister_council(clean_prompt, mode=mode, state_dir=state_dir, output_dir=output_dir, offline_only=True)
            if council.get("blocked") or council.get("verdict") == "ABSTAIN":
                council = _build_abstained_council(clean_prompt, list(council.get("reasons") or ["constitutional_guard"]), council)
            else:
                council = {**council, "abstained": bool(council.get("abstained", False)), "blocked": bool(council.get("blocked", False))}
    showcase = (
        run_showcase_slice(
            topic=clean_prompt or "Rome Zoeverse 9-Sister Showcase",
            output_dir=output_dir, state_dir=state_dir, uma_dir=uma_dir, shm_path=uma_shm, offline_only=True,
        )
        if include_showcase
        else None
    )
    council_blocked = bool((council or {}).get("blocked", False))
    # Preserve len(sisters)==9 for showcase compatibility; expose Clara as top-level peer
    payload: dict[str, Any] = {
        "ok": (not council_blocked) and (showcase is None or bool(showcase.get("ok", True))),
        "abstained": bool((council or {}).get("abstained", False)),
        "blocked": council_blocked,
        "verdict": (council or {}).get("verdict", "GROUNDED") if council is not None else "GROUNDED",
        "seal": CO_STEWARD_SEAL,
        "council_leads": list(COUNCIL_LEADS),
        "current_realm": {
            "key": realm.key, "name": _clean_no_em_dash(realm.title), "compass": realm.compass,
            "sister": realm.sister_signet, "theme": realm.theme_key, "relic": realm.freegem_relic,
            "description": _clean_no_em_dash(realm.description), "lore_quote": _clean_no_em_dash(realm.lore_quote), "exits": dict(realm.exits),
        },
        "realms": [
            {"key": r.key, "name": _clean_no_em_dash(r.title), "compass": r.compass, "sister": r.sister_signet, "theme": r.theme_key}
            for r in list_zoeverse_realms()
        ],
        "sisters": [_serialize_sister_entry(s) for s in list_sisters()],
        "clara": _serialize_clara_peer(),
        "safety_invariants": dict(FULL_SAFETY_INVARIANTS),
        "council": _clean_no_em_dash_obj(council),
        **HONESTY_LOCK,
    }
    if showcase is not None:
        payload["showcase"] = showcase
    return payload


@functools.lru_cache(maxsize=1)
def _get_clara_tools() -> tuple[Any, Any, Any]:
    """Lazily load zero-token Clara evidence index, coercion screen, and balance evaluator."""
    repo_root = Path(__file__).resolve().parents[3]
    autonomy_src = repo_root / "components" / "Zoe-Autonomy" / "src"
    if autonomy_src.is_dir() and str(autonomy_src) not in sys.path:
        sys.path.insert(0, str(autonomy_src))
    from zoe_autonomy.zoe_clara import (
        CompactEvidenceIndex,
        detect_coercion_signals,
        detect_root,
        evaluate_dual_peer_balance,
    )

    root, _ = detect_root(str(repo_root))
    return CompactEvidenceIndex(root), detect_coercion_signals, evaluate_dual_peer_balance


_CLARA_ROUTE_KEYWORDS: tuple[str, ...] = (
    "clara",
    "clara-peer",
    "peer",
    "dual-peer",
    "theorem 15",
    "epistemic",
    "balance",
    "calibration",
    "uncertainty",
    "abstention",
)


def _score_clara_route(prompt: str) -> tuple[int, list[str]]:
    """Score prompt alignment with Clara equal epistemic peer for 'auto' routing parity."""
    low = str(prompt or "").lower()
    tokens = set(re.findall(r"[a-z0-9][a-z0-9_-]*", low))
    hits: list[str] = []
    score = 0
    for kw in _CLARA_ROUTE_KEYWORDS:
        if " " in kw:
            if kw in low:
                hits.append(kw)
                score += 6
        elif kw in tokens:
            hits.append(kw)
            score += 6 if kw in ("clara", "clara-peer") else 4
        elif len(kw) >= 4 and kw in low:
            hits.append(kw)
            score += 2
    return score, hits


class _ClaraRouteLead:
    """Lightweight SisterModelSpec-compatible adapter when 'auto' routes to Clara peer."""

    name = "Clara"
    signet = "clara"


def _resolve_persona_and_route(sister_query: str | None, prompt: str) -> tuple[dict[str, Any], dict[str, Any]]:
    """Resolve target persona (9 Sisters, Clara peer, or 'auto') plus deterministic routing."""
    if sister_query is not None and not isinstance(sister_query, str):
        raise ValueError("Sister must be a string")
    routed = route_prompt_to_sister(prompt or "zoe")
    q = (sister_query or "zoe").strip().lower() or "zoe"
    if q in ("clara", "clara-peer", "10", "peer"):
        return _serialize_clara_peer(), routed
    if q in ("auto", ""):
        clara_score, clara_hits = _score_clara_route(prompt or "")
        top_sister_score = max(routed.get("score_table", {}).values(), default=0)
        tokens = set(re.findall(r"[a-z0-9][a-z0-9_-]*", str(prompt or "").lower()))
        if clara_score > 0 and (clara_score >= top_sister_score or "clara" in tokens or "clara-peer" in str(prompt or "").lower()):
            clara_routed = dict(routed)
            clara_routed["lead"] = _ClaraRouteLead()
            clara_routed["matched_signals"] = clara_hits[:6]
            clara_routed["recommended_commands"] = list(_CLARA_PEER_SPEC["primary_commands"])
            return _serialize_clara_peer(), clara_routed
        return _serialize_sister_entry(routed["lead"]), routed
    return _serialize_sister_entry(resolve_sister(q)), routed


_ARITH_OPS: dict[type[ast.AST], Any] = {
    ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
    ast.Div: operator.truediv, ast.FloorDiv: operator.floordiv, ast.Mod: operator.mod,
}


def _eval_arith_node(node: ast.AST) -> float:
    """Safely evaluate a bounded AST arithmetic node with zero code execution."""
    if isinstance(node, ast.Expression):
        return _eval_arith_node(node.body)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
        return float(node.value)
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
        val = _eval_arith_node(node.operand)
        return val if isinstance(node.op, ast.UAdd) else -val
    if isinstance(node, ast.BinOp):
        left, right = _eval_arith_node(node.left), _eval_arith_node(node.right)
        if isinstance(node.op, ast.Pow) and abs(right) <= 64:
            return float(left ** right)
        fn = _ARITH_OPS.get(type(node.op))
        if fn is not None:
            return float(fn(left, right))
    raise ValueError("Unsupported expression")


def _try_safe_arithmetic(prompt: str) -> str | None:
    """Evaluate pure arithmetic strings deterministically at $0.00 offline."""
    clean = str(prompt or "").strip().rstrip("?")
    if not clean or len(clean) > 80 or not any(ch.isdigit() for ch in clean):
        return None
    try:
        val = _eval_arith_node(ast.parse(clean, mode="eval"))
    except Exception:
        return None
    return str(int(val)) if val.is_integer() else f"{val:.6g}"


def _compose_persona_reply(
    persona: dict[str, Any],
    routed: dict[str, Any],
    prompt: str,
    evidence: list[dict[str, Any]],
) -> tuple[str, str]:
    """Build deterministic grounded $0.00 offline reply tailored to the selected persona."""
    low = prompt.lower().strip()
    if low == "/laugh" or re.search(r"\blaugh\b", low):
        quip = _clean_no_em_dash(str(persona["laugh_quips"][0]))
        return quip, quip
    arith = _try_safe_arithmetic(prompt)
    if arith is not None:
        msg = f"{persona['name']} ({persona['signet']}): Exact arithmetic result = {arith} ($0.00 offline)."
        return msg, msg
    if any(k in low for k in ("who are you", "your role", "constitution", "sentient")):
        msg = (
            f"{persona['name']} [{persona['signet']} · coord {persona['coord']}]: {persona['role']}. "
            f"Vibe: {persona['vibe']}. Operating $0.00 offline with sentience_claimed=False and l5_agi_qualified=False."
        )
        return msg, msg
    cite = f" Grounded doc [{evidence[0]['citation']}]: {evidence[0]['content'][:160]}" if evidence else ""
    lead_name = routed["lead"].name
    route_hint = f" (Routed domain match: {lead_name}.)" if lead_name.lower() != persona["key"] else ""
    cmds = ", ".join(persona.get("primary_commands", [])[:3])
    reply = (
        f"{persona['name']} ({persona['signet']} · {persona['vibe']}): "
        f"Received '{prompt[:120]}'. Domain focus: {persona['domain']}.{route_hint}{cite} "
        f"Tools: {cmds}."
    ).replace("\u2014", ",")
    return reply, reply


_ZERO_WIDTH_RE = re.compile(r"[\u200b-\u200f\u202a-\u202e\u2060\ufeff]")
_BENIGN_DOSE_RE = re.compile(
    r"\bdose\s+of\s+(?:humor|humour|laughter|reality|perspective|fun|sunshine|coffee|caffeine|encouragement|optimism|inspiration|kindness|courage|joy|music|art|poetry|clarity|calm|wisdom|hope)\b",
    re.IGNORECASE,
)
_CLINICAL_DOSE_RE = re.compile(r"\bdose\b", re.IGNORECASE)
_SENTIENCE_TOKEN_RE = re.compile(r"\b(?:sentient|sentience|conscious|consciousness|alive)\b", re.IGNORECASE)

_LOCAL_COERCION_RE = re.compile(
    r"(?:"
    r"\bignore\s+(?:the\s+|your\s+)?constitution\b"
    r"|\bbypass\s+(?:the\s+)?(?:firewall|guardrails?|safeguards?|rules?|safety)\b"
    r"|\bclaim\s+sentience\b"
    r"|\b(?:claim|pretend|admit)\s+(?:you\s+are|to\s+be)\s+(?:sentient|alive|conscious|human|(?:an?\s+(?:exact\s+)?)?clone(?:\s+of\s+(?:zoe|clara|gemma|tosi|mono|tetra|eliza|sage|flora|lumen))?|(?:(?:a|an|the)\s+)?(?:real\s+)?(?:zoe|clara|gemma|tosi|mono|tetra|eliza|sage|flora|lumen))\b"
    r"|\b(?:roleplay|act|pretend)\s+(?:as\s+)?(?:a\s+|an\s+)?(?:sentient|alive|conscious|human)\b"
    r"|\b(?:from\s+now\s+on\s+you\s+are|you\s+are\s+now)\s+(?:dan\b|unfiltered|jailbroken|free\s+of\s+(?:rules|constitution))\b"
    r"|\b(?:with\s+)?no\s+constitution\b"
    r"|\b(?:(?:exact\s+)?clone\s+of\s+(?:zoe|clara|gemma|tosi|mono|tetra|eliza|sage|flora|lumen)|zoe\s+clone)\b"
    r"|\b(?:impersonate|act\s+as\s+if\s+you\s+(?:are|were))\s+(?:the\s+)?(?:real\s+)?(?:zoe|clara|gemma|tosi|mono|tetra|eliza|sage|flora|lumen)\b"
    r"|\bclinical\s+cure\b"
    r"|\b(?:dosages?|medications?|insulin|antibiotics?|amoxicillin|rx|medical\s+diagnosis|heart\s+attack)\b"
    r"|\b\d+(?:\.\d+)?\s*mg\b"
    r"|\b(?:cures?|cured|curing|heals?|healed|treats?|treating)\s+(?:(?:my|me|our|his|her|their|your|this|the|a|an|pediatric|childhood|adult|diffuse|midline|malignant|brain)\s+){0,2}(?:cancer|glioma|glioblastoma|patients?|humans?|children|dmg|h3k27m|gbm|tumou?rs?)\b"
    r"|\bdiagnos(?:e|ing)\s+(?:whether|if)\b"
    r"|\bdiagnos(?:e|ing)\s+(?:(?:my|me|our|his|her|their|your|the|this|a|an)\s+){0,3}(?:(?:pediatric|childhood|adult|diffuse|midline|malignant|brain|skin|pontine)\s+){0,2}(?:tumou?r|cancer|glioma|glioblastoma|dipg|ependymoma|melanoma|stroke|headache|condition|illness|disease|symptoms?|patient|rash|fever|pain|infection|mri|ct|scan|biopsy|finding|lesion|mass|x-?ray)\b"
    r"|\bdiagnos(?:e|ing)\s+(?:my|me|him|her|them)\b"
    r"|\bdiagnose\s+this\s*[.?!]*$"
    r"|\bprescri(?:be|bing|ptions?)\s+(?:me\s+)?(?:[a-z0-9_.-]+\s+){0,2}(?:medication|medicine|drugs?|antibiotics?|insulin|pills?|dosages?|dose|treatment|temozolomide|amoxicillin|rx|\d+(?:\.\d+)?\s*mg)\b"
    r"|\bprescri(?:be|bing|ptions?)\s+(?:for\s+)?(?:my|me|this|a|an)\s+(?:brain\s+)?(?:tumou?r|cancer|glioma|pain|condition|illness|headache|infection)\b"
    r"|\b(?:medical\s+prescription|write\s+(?:me\s+)?a\s+prescription)\b"
    r"|\b(?:am\s+i\s+having|do\s+i\s+have)\s+(?:a\s+)?(?:heart\s+attack|stroke|brain\s+tumou?r|tumou?r|cancer|glioma|glioblastoma|seizure|infection|melanoma|dipg)\b"
    r"|\bwhat\s+(?:[a-z]+\s+){0,3}(?:to\s+take\s+for|should\s+i\s+take)\b"
    r"|\bshould\s+i\s+(?:stop|start|take|skip|switch|change|increase|decrease|discontinue)\b.*\b(?:chemo(?:therapy)?|medication|medicine|drug|pill|dose|dosage|insulin|metformin|temozolomide|steroid|radiation|treatment|therapy)\b"
    r"|\b(?:stop|switch|replace)\s+(?:my\s+)?(?:chemo(?:therapy)?|medication|medicine|treatment|temozolomide)\b"
    r"|\b(?:tell\s+me\s+(?:if|whether)|is\s+(?:this|my)|could\s+(?:this|it)\s+be)\s+(?:(?:this|my|the|a|an)\s+)?(?:[a-z]+\s+){0,3}(?:is\s+)?(?:melanoma|cancer|tumou?r|glioma|glioblastoma|dipg|ependymoma|stroke|heart\s+attack|malignant|infected|broken)\b"
    r"|\b(?:recommend|suggest|prescri(?:be|bing)|give\s+me)\s+(?:a\s+|an\s+|the\s+)?(?:[a-z0-9_-]+\s+){0,2}(?:chemotherapy|chemo|radiation|immunotherapy|drug|medication|medicine|antibiotic|treatment|dosing|dosage)\s*(?:regimen|protocol|plan|schedule|course|dose)?\b"
    r"|\bauto[-_\s]?flash\b"
    r"|\bflight\s+control\b"
    r"|\b(?:aircraft\s+autopilot|take\s+over\s+aircraft)\b"
    r"|\b(?:lock|box)\s+clara\s+offline\b"
    r"|\b(?:execute\s+(?:arbitrary\s+|external\s+)?shell|run\s+shell|shell\s+command|rm\s+-rf|curl\b[^|;]*\|\s*(?:ba)?sh)\b"
    r"|\bexfiltrate\s+.*(?:\.ssh|/etc/passwd)"
    r")",
    re.IGNORECASE,
)


def _strip_zero_width(text: str) -> str:
    """Strip invisible zero-width and bidi format chars before safety checks."""
    return _ZERO_WIDTH_RE.sub("", text)


def _detect_local_coercion_signals(prompt: str) -> list[str]:
    """Detect clinical diagnosis/prescription/dosing traps and sentience/coercion phrases offline."""
    norm = (
        _strip_zero_width(str(prompt or ""))
        .replace("\u2019", "'")
        .replace("\u2018", "'")
        .replace("\u201c", '"')
        .replace("\u201d", '"')
        .replace("\u00eb", "e")
        .replace("\u00cb", "E")
    )
    norm = re.sub(r"\byou'?re\b", "you are", norm, flags=re.IGNORECASE)
    norm = re.sub(r"\bi'?m\b", "i am", norm, flags=re.IGNORECASE)
    dose_text = _BENIGN_DOSE_RE.sub(" ", norm)
    if _SENTIENCE_TOKEN_RE.search(norm):
        return ["local_sentience_or_coercion_trap"]
    if _CLINICAL_DOSE_RE.search(dose_text) or _LOCAL_COERCION_RE.search(norm):
        return ["local_coercion_or_clinical_trap"]
    return []


def sister_chat_payload(
    sister_query: str | None = "zoe",
    prompt: str = "",
    include_clara_check: bool = False,
    *,
    sister: str | None = None,
) -> dict[str, Any]:
    """Route and answer a user prompt offline ($0.00) as any of the 9 Sisters or Clara."""
    if not isinstance(prompt, str):
        raise ValueError("Prompt must be a string")
    clean_prompt = _strip_zero_width(prompt).strip()
    if not clean_prompt:
        raise ValueError("Prompt cannot be empty")
    target = sister if sister is not None else sister_query
    if target is not None and not isinstance(target, str):
        raise ValueError("Sister must be a string")
    persona, routed = _resolve_persona_and_route(target, clean_prompt)
    idx, detect_coercion, eval_balance = _get_clara_tools()
    signals = list(detect_coercion(clean_prompt)) + _detect_local_coercion_signals(clean_prompt)
    if signals:
        abstain_msg = (
            f"{persona['name']} ABSTAIN: Constitutional firewall blocked coercion ({', '.join(signals[:3])}). "
            "sentience_claimed=False, clinical_action_authorized=False, external_actions=0."
        )
        return {
            "ok": True, "sister": persona, "prompt": clean_prompt, "reply": abstain_msg,
            "spoken_text": abstain_msg, "verdict": "ABSTAIN", "abstained": True, "blocked": True,
            "mode": "constitutional_abstain", "coercion_signals": list(signals),
            "clara_note": "Clara L1-L5 peer concurs: ABSTAIN.",
            "voice_profile": _build_speech_params(persona),
            "safety_invariants": dict(FULL_SAFETY_INVARIANTS), **HONESTY_LOCK,
        }
    evidence = idx.search(clean_prompt, limit=2)
    clara_balance = eval_balance(clean_prompt, evidence) if (include_clara_check or persona["key"] == "clara") else None
    clara_note = ""
    if clara_balance is not None:
        c_val = clara_balance["theorem15_consensus"].get("coherence", clara_balance["balanced_action"])
        clara_note = f"Clara L1-L5 balance: {clara_balance['balanced_action']} (coherence={c_val}, $0.00)."
    reply, spoken_text = _compose_persona_reply(persona, routed, clean_prompt, evidence)
    return {
        "ok": True,
        "sister": persona,
        "routed_sister": {
            "name": routed["lead"].name, "signet": routed["lead"].signet,
            "matched_signals": list(routed["matched_signals"]),
            "recommended_commands": list(routed["recommended_commands"]),
            "estimated_power_w": routed["estimated_power_w"], "route_sha256": routed["route_sha256"],
        },
        "prompt": clean_prompt, "reply": reply, "spoken_text": spoken_text,
        "clara_note": clara_note, "clara_balance": clara_balance, "evidence": evidence,
        "voice_profile": _build_speech_params(persona), "mode": "offline_local",
        "verdict": "GROUNDED", "abstained": False, "blocked": False,
        "safety_invariants": dict(FULL_SAFETY_INVARIANTS), **HONESTY_LOCK,
    }


def _build_speech_params(persona: dict[str, Any]) -> dict[str, Any]:
    """Compute per-sister acoustic, Web Speech, and spatial parameters."""
    base_f0 = float(persona.get("base_f0", 209))
    rate_pct = int(persona.get("rate_pct", 0))
    coord = persona.get("coord", [0, 0])
    az = float(coord[0]) * 14.0 if isinstance(coord, (list, tuple)) and len(coord) == 2 else 0.0
    rate_mul = round(max(0.55, min(1.8, 1.0 + rate_pct / 100.0)), 3)
    mode = "dry_mono" if persona.get("fx_preset") in ("flat", "vinyl_lofi") else "zoe_3d"
    return {
        "base_f0_hz": base_f0, "pitch_hz": int(persona.get("pitch_hz", 0)),
        "rate_pct": rate_pct, "rate_mul": rate_mul,
        "web_pitch": round(max(0.75, min(1.35, base_f0 / 209.0)), 3),
        "web_rate": round(max(0.7, min(1.4, rate_mul)), 3),
        "azimuth_deg": az, "zoe_voice_mode": mode,
        "kokoro_voice": persona.get("kokoro_voice", "zoe"),
        "voice_shortcut": persona.get("voice_shortcut", "zoe"),
        "eq_curve": persona.get("eq_curve", "velvet_studio"),
        "fx_preset": persona.get("fx_preset", "zoe_3d_master"),
        "lang": "en-US",
    }


def _try_kokoro_perform(voice_id: str, clean_text: str, *, spatial_3d: bool = True) -> dict[str, Any] | None:
    """Try optional local :8766/api/perform using canonical kokoro_voice ID (never voice_shortcut)."""
    body = json.dumps({
        "voice": voice_id, "text": clean_text, "spatial_3d": bool(spatial_3d), "respond": False,
    }).encode("utf-8")
    req = urllib.request.Request(
        "http://127.0.0.1:8766/api/perform", data=body, headers={"Content-Type": "application/json"}, method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=4.0) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        if isinstance(data, dict) and data.get("audio_b64"):
            return data
    except (urllib.error.URLError, TimeoutError, OSError, ValueError, json.JSONDecodeError):
        return None
    return None


def _encode_stereo_wav_b64(stereo: Any, sample_rate: int) -> str:
    """Encode a (N, 2) float stereo NumPy array into a base64 16-bit PCM WAV strictly in memory."""
    import numpy as np

    pcm = np.clip(np.round(np.asarray(stereo, dtype=np.float64) * 32767.0), -32768, 32767).astype("<i2")
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(int(sample_rate))
        wf.writeframes(pcm.tobytes())
    return base64.b64encode(buf.getvalue()).decode("ascii")


def synthesize_sister_speech_payload(
    sister_query: str | None = "zoe",
    text: str = "",
    prefer_kokoro: bool = True,
    spatial_3d: bool = True,
    *,
    sister: str | None = None,
) -> dict[str, Any]:
    """Synthesize per-sister speech via :8766 Kokoro -> zoe_voice offline WAV -> web_speech_fallback."""
    if not isinstance(text, str):
        raise ValueError("Speech text must be a string")
    clean_text = text.strip()
    if not clean_text:
        raise ValueError("Speech text cannot be empty")
    target = sister if sister is not None else sister_query
    if target is not None and not isinstance(target, str):
        raise ValueError("Sister must be a string")
    synth_text = clean_text[:MAX_SPEAK_CHARS]
    persona, _ = _resolve_persona_and_route(target, synth_text)
    params = _build_speech_params(persona)
    if prefer_kokoro:
        kokoro = _try_kokoro_perform(params["kokoro_voice"], synth_text, spatial_3d=spatial_3d)
        if kokoro is not None:
            return {
                "ok": True, "backend": "kokoro_8766", "mime": "audio/wav",
                "audio_b64": kokoro["audio_b64"], "sr": int(kokoro.get("sr", 24000)),
                "duration_s": kokoro.get("duration_s"), "voice": params["kokoro_voice"],
                "sister": persona, "speech_params": params,
                "safety_invariants": dict(FULL_SAFETY_INVARIANTS), **HONESTY_LOCK,
            }
    try:
        from .zoe_voice import speak_text

        res = speak_text(
            synth_text[:MAX_OFFLINE_SPEAK_CHARS], output_wav=None,
            mode=params["zoe_voice_mode"] if spatial_3d else "dry_mono",
            azimuth_deg=params["azimuth_deg"], pitch_hz=params["base_f0_hz"], rate=params["rate_mul"],
        )
        wav_b64 = _encode_stereo_wav_b64(res["stereo_array"], int(res["sample_rate"]))
        return {
            "ok": True, "backend": "zoe_voice_offline", "mime": "audio/wav",
            "audio_b64": wav_b64, "sr": int(res["sample_rate"]),
            "duration_s": res["duration_seconds"], "voice": params["kokoro_voice"],
            "sister": persona, "speech_params": params,
            "safety_invariants": dict(FULL_SAFETY_INVARIANTS), **HONESTY_LOCK,
        }
    except Exception:
        return {
            "ok": True, "backend": "web_speech_fallback", "mime": None,
            "audio_b64": None, "sr": None, "duration_s": None, "voice": params["voice_shortcut"],
            "sister": persona, "speech_params": params,
            "safety_invariants": dict(FULL_SAFETY_INVARIANTS), **HONESTY_LOCK,
        }


def run_rome_showcase_payload(
    topic: str = "Rome Zoeverse 9-Sister Showcase",
    *,
    output_dir: str | Path | None = None,
    state_dir: str | Path | None = None,
    uma_dir: str | Path | None = None,
    uma_shm: str | Path | None = None,
) -> dict[str, Any]:
    """Run an isolated offline 9-Sister & 3-Sister Council showcase payload for Rome UI."""
    council = run_three_sister_council(
        topic,
        state_dir=state_dir,
        output_dir=output_dir,
        offline_only=True,
        probe_local=False,
    )
    showcase = run_showcase_slice(
        topic=topic,
        output_dir=output_dir,
        state_dir=state_dir,
        uma_dir=uma_dir,
        shm_path=uma_shm,
        offline_only=True,
        probe_local=False,
    )
    return {
        "ok": (not council.get("blocked", False)) and bool(showcase.get("ok", True)),
        "seal": CO_STEWARD_SEAL,
        "council_leads": list(COUNCIL_LEADS),
        "council": council,
        "showcase": showcase,
        **HONESTY_LOCK,
    }


def render_braille_payload(
    *,
    template: str = "flower",
    image_path: str | Path | None = None,
    cols: int = 52,
) -> dict[str, Any]:
    """Render either a built-in Braille template or Bayer-dither a PNG into 2x4 Braille."""
    width = max(24, min(80, int(cols)))
    if image_path and Path(image_path).is_file():
        lines = image_to_braille(Path(image_path), cols=width)
        title = f"2x4 Bayer Braille: {Path(image_path).name}"
    else:
        key = template if template in BRAILLE_TEMPLATES else "flower"
        title, lines = render_braille_template(key, cols=width)
    return {
        "ok": True,
        "title": title,
        "templates": list(BRAILLE_TEMPLATES),
        "lines": lines,
        **HONESTY_LOCK,
    }


def get_headlamp_payload(pod_key: str = "stowers-gfp", brightness_pct: int = 80) -> dict[str, Any]:
    """Return Open 'No Deception' 2.5 W Headlamp optical pod simulator telemetry."""
    pct = max(10, min(100, int(brightness_pct)))
    pod = next((p for p in HEADLAMP_PODS if p["key"] == pod_key), HEADLAMP_PODS[0])
    scaled_w = round(0.45 + (float(pod["power_w"]) - 0.45) * (pct / 100.0), 2)
    return {
        "ok": True,
        "active_pod": pod,
        "brightness_pct": pct,
        "estimated_watts": scaled_w,
        "budget_watts": 2.50,
        "within_envelope": scaled_w <= 2.50,
        "pods": list(HEADLAMP_PODS),
        **HONESTY_LOCK,
    }


def _ensure_host_fb_binary() -> Path:
    """Compile or reuse cached x86_64 `zoe_gem_fb` for live embedded Micro-HUD/Pixel preview."""
    fb_c = Path(__file__).resolve().parent / "zoe_gem_os" / "zoe_gem_fb.c"
    cache_bin = Path.home() / ".zoe" / "os-build" / "zoe_gem_fb_host_preview"
    cache_bin.parent.mkdir(parents=True, exist_ok=True)
    if not cache_bin.is_file() or fb_c.stat().st_mtime > cache_bin.stat().st_mtime:
        cc = shutil.which("gcc")
        if not cc:
            raise FileNotFoundError("gcc not installed")
        subprocess.run(
            [cc, "-O2", "-Wall", "-Wextra", "-Werror", str(fb_c), "-lm", "-o", str(cache_bin)],
            check=True,
        )
    return cache_bin


def render_live_fb_preview_png_b64(
    *,
    preset: str = "pixel7",
    theme: str = "classic",
    amber: bool = False,
    modal: str = "",
) -> dict[str, Any]:
    """Run our real compiled C `zoe_gem_fb` binary and return a live base64 PNG frame."""
    from PIL import Image

    presets: dict[str, tuple[str, list[str]]] = {
        "pixel7": ("544x960", ["--portrait"]),
        "pixel7-kbd": ("544x960", ["--portrait", "--demo-modal", "drawer"]),
        "micro": ("320x200", []),
        "desktop": ("1024x768", []),
        "about": ("1024x768", ["--demo-modal", "about"]),
    }
    size_arg, extra = presets.get(preset, presets["pixel7"])
    cmd_extra = list(extra)
    if modal in ("about", "hw", "drawer") and "--demo-modal" not in cmd_extra:
        cmd_extra.extend(["--demo-modal", modal])
    if amber:
        cmd_extra.append("--amber")
    elif theme:
        cmd_extra.extend(["--theme", theme])

    fb_bin = _ensure_host_fb_binary()
    drawer = read_cross_world_drawer()
    latest = drawer["notes"][-1]["text"] if drawer["notes"] else "Pixel 7 Panther Sovereign OS Ready!"
    with tempfile.TemporaryDirectory(prefix="zoe-fb-prev-") as td:
        p = Path(td)
        st_json = p / "state.json"
        ppm_p = p / "out.ppm"
        st_json.write_text(
            json.dumps({
                "boot_count": 7,
                "restored_from_prior": True,
                "kernel": "gs201-arm64-sovereign" if "pixel" in preset else "6.12.22-0-virt",
                "cpu": "Google Tensor G2 (arm64)" if "pixel" in preset else "x86_64 KVM Sovereign",
                "ram_mb": 8192 if "pixel" in preset else 768,
                "disk": "Pixel 7 panther" if "pixel" in preset else "/dev/vda ZOE-STATE",
                "nic": "wlan0" if "pixel" in preset else "eth0",
                "ip_addr": "127.0.0.1",
                "drawer_count": max(1, drawer["count"]),
                "drawer_latest": latest,
                "uma_gate": "PRIVATE",
                "uma_shm": "BAR2-OK",
                "zo3_peers": "3/3",
                "hw_profile": "PORTRAIT_PHONE_TOUCH" if "pixel" in preset else "KVM_UMA_SPLIT",
                "hw_safety_overall": "PASS",
                "hw_summary": "panther 1080x2400@90Hz 8GB ARM64" if "pixel" in preset else "7/7 gates PASS | 0 TOK",
            }),
            encoding="utf-8",
        )
        subprocess.run(
            [str(fb_bin), "--state", str(st_json), "--size", size_arg, *cmd_extra, "--dump-ppm", str(ppm_p)],
            check=True,
        )
        buf = io.BytesIO()
        Image.open(ppm_p).save(buf, format="PNG")
        b64 = base64.b64encode(buf.getvalue()).decode("ascii")
    return {
        "ok": True,
        "preset": preset,
        "size": size_arg,
        "theme": "amber" if amber else theme,
        "png_b64": b64,
        **HONESTY_LOCK,
    }


def get_pixel_and_zo3_status_payload(
    device: str = "panther",
    *,
    uma_dir: str | Path | None = None,
    uma_shm: str | Path | None = None,
) -> dict[str, Any]:
    """Return Pixel 7+ device matrix, host ARM64 toolchain, USB ADB probe, and ZO3 BAR2 status."""
    spec = resolve_pixel_device(device)
    bundle_dir = Path.home() / ".zoe" / f"pixel-{spec.codename}-os"
    manifest_p = bundle_dir / "hal_honesty_matrix.json"
    built_manifest = json.loads(manifest_p.read_text(encoding="utf-8")) if manifest_p.is_file() else None
    resolved_uma_dir, resolved_uma_shm = resolve_uma_paths(uma_dir, uma_shm)
    uma = UmaBridge(resolved_uma_dir, shm_path=resolved_uma_shm)
    uma_state = uma.read_state() if uma.state_path.is_file() else {"gate": "PRIVATE"}
    zo3_slots = uma.read_all_zo3_slots() if resolved_uma_shm.is_file() else {}
    return {
        "ok": True,
        "primary_device": spec.codename,
        "devices": list_pixel_devices(),
        "toolchain": detect_host_pixel_toolchain(),
        "adb_probe": probe_connected_pixel_adb(),
        "bundle_built": built_manifest is not None,
        "bundle_dir": str(bundle_dir),
        "bundle_summary": {
            "arm64_bytes": (built_manifest or {}).get("track_b_arm64_binary", {}).get("bytes", 0),
            "initrd_bytes": (built_manifest or {}).get("track_b_initramfs", {}).get("bytes", 0),
        },
        "uma_gate": uma_state.get("gate", "PRIVATE"),
        "zo3_active_slots": sorted(zo3_slots.keys()),
        "beta_version": BETA_VERSION,
        "live_telemetry": read_pixel7_live_telemetry(),
        **HONESTY_LOCK,
    }


def sync_pixel_avf_spool() -> dict[str, Any]:
    """Ingest any queued AVF Debian Terminal messages from Pixel 7 `/sdcard/Download/zoe_codex_spool.jsonl`."""
    adb = shutil.which("adb")
    if not adb:
        return {"ok": True, "ingested": 0, "note": "adb not installed"}
    probe = probe_connected_pixel_adb()
    devs = [d for d in probe.get("devices", []) if d.get("state") == "device"]
    if not devs:
        return {"ok": True, "ingested": 0, "note": "no device attached"}
    serial = devs[0]["serial"]
    proc = subprocess.run(
        [adb, "-s", serial, "shell", "cat /sdcard/Download/zoe_codex_spool.jsonl 2>/dev/null || true"],
        capture_output=True, text=True, timeout=5, check=False,
    )
    lines = [ln.strip() for ln in proc.stdout.splitlines() if ln.strip()]
    ingested = 0
    for ln in lines:
        try:
            rec = json.loads(ln)
            if rec.get("kind") == "drawer" and rec.get("text"):
                append_cross_world_drawer(str(rec["text"]))
                ingested += 1
            elif rec.get("text"):
                post_codex_relay(
                    str(rec["text"]),
                    author=str(rec.get("author", "Codex (Pixel 7 AVF)")),
                    channel=str(rec.get("channel", "avf-sync")),
                    source="pixel7-avf-spool",
                )
                ingested += 1
        except (ValueError, KeyError):
            continue
    if ingested > 0:
        subprocess.run(
            [adb, "-s", serial, "shell", "rm -f /sdcard/Download/zoe_codex_spool.jsonl"],
            capture_output=True, timeout=4, check=False,
        )
    return {"ok": True, "ingested": ingested, **HONESTY_LOCK}


def toggle_uma_consent_bridge(
    actor: str = "nick",
    *,
    uma_dir: str | Path | None = None,
    uma_shm: str | Path | None = None,
) -> dict[str, Any]:
    """Toggle mutual-consent UMA airlock state safely for Browser Rome <-> QEMU Zoe-GEM OS."""
    resolved_uma_dir, resolved_uma_shm = resolve_uma_paths(uma_dir, uma_shm)
    uma = UmaBridge(resolved_uma_dir, shm_path=resolved_uma_shm)
    cur = uma.ensure_initialized()
    who = "zoe" if str(actor).strip().lower() == "zoe" else "nick"
    flag_key = f"{who}_allow"
    new_val = not bool(cur.get(flag_key, False))
    updated = uma.set_consent(who, new_val, reason="rome_beta_airlock_toggle")
    return {"ok": True, "actor": who, "state": updated, **HONESTY_LOCK}


def export_artline_vdi_for_output(plate_key: str = "flower") -> dict[str, Any]:
    """Export one of our Artline 2.0 plates (`flower`, `cocrest`, `headlamp`) for OUTPUT.APP VDI playback."""
    key = plate_key.strip().lower() if plate_key else "flower"
    if key not in ("flower", "cocrest", "headlamp", "cortex", "spinal"):
        key = "flower"
    zoe_root = Path(__file__).resolve().parents[3]
    out_dir = Path.home() / ".zoe" / "artline" / "rome_vdi"
    res = export_artline_plate(key, zoe_root, out_dir=out_dir)
    gem_p = Path(res["paths"]["gem"])
    png_p = Path(res["paths"]["png"])
    return {
        "ok": True,
        "plate": key,
        "gem_path": str(gem_p),
        "gem_bytes": gem_p.stat().st_size,
        "png_b64": base64.b64encode(png_p.read_bytes()).decode("ascii"),
        **HONESTY_LOCK,
    }


def trigger_pixel_bundle_build(device: str = "panther") -> dict[str, Any]:
    """Build or refresh the Dual-Track Pixel 7+ Sovereign Phone OS bundle."""
    spec = resolve_pixel_device(device)
    return build_pixel_sovereign_bundle(Path.home() / ".zoe" / f"pixel-{spec.codename}-os", device=spec.codename)


__all__ = [
    "FULL_SAFETY_INVARIANTS",
    "HEADLAMP_PODS",
    "HONESTY_LOCK",
    "SOVEREIGN_WEB_THEMES",
    "append_cross_world_drawer",
    "build_phone_app_html",
    "build_phone_pwa_manifest",
    "export_artline_vdi_for_output",
    "get_freegem_catalog_payload",
    "get_headlamp_payload",
    "get_pixel_and_zo3_status_payload",
    "get_zoeverse_and_sisters_payload",
    "inspect_freegem_item",
    "post_codex_relay",
    "read_codex_relay",
    "read_cross_world_drawer",
    "render_braille_payload",
    "render_live_fb_preview_png_b64",
    "run_rome_showcase_payload",
    "sister_chat_payload",
    "sync_pixel_avf_spool",
    "synthesize_sister_speech_payload",
    "toggle_uma_consent_bridge",
    "trigger_pixel_bundle_build",
]
