"""Interactive Web Atelier, Terminal REPL, and CLI entrypoint for Zoe-ELIZA x GEM."""

from __future__ import annotations

import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import threading
from typing import Any, Callable, Dict, Tuple
from urllib.parse import urlparse

from ._eliza_routes import _ServerContext, dispatch_get, dispatch_head, dispatch_post
from .autonomy_view import configure_autonomy

# Allowed loopback bind hosts enforced by CONSTITUTION.md
ALLOWED_BIND_HOSTS = {"127.0.0.1", "localhost", "::1"}


# Ensure Zoe-Autonomy src is importable on sys.path
def _ensure_autonomy() -> Path:
    root = configure_autonomy()
    src_dir = str(root / "components" / "Zoe-Autonomy" / "src")
    if src_dir not in sys.path:
        sys.path.insert(0, src_dir)
    return root


# Resolve optional avatar asset path from local profile or repo branding
def _resolve_avatar_path(zoe_root: Path) -> Path | None:
    candidates = [
        Path.home() / "Pictures" / "zoe-avatars" / "04-badass-obsidian-crimson-cyan.png",
        zoe_root / "assets" / "branding" / "zoe-gem.png",
    ]
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    return None


# Synthesize offline 44.1 kHz WAV bytes via Zoe's native phoneme voice engine
def synthesize_wav_bytes(text: str, action: str = "speak") -> bytes:
    """Synthesize stereo 44.1 kHz WAV bytes offline via Zoe's native 44-phoneme voice engine."""
    from .zoe_voice import BUILT_IN_SONGS, sing_song, speak_text

    clean = " ".join(str(text or "").split()).strip() or "Hello, I am Zoe. Zero cloud tokens."
    with tempfile.TemporaryDirectory(prefix="zoe_eliza_wav_") as tmp:
        out_wav = Path(tmp) / "reply.wav"
        if action == "sing" and clean.lower() in BUILT_IN_SONGS:
            sing_song(clean.lower(), out_wav)
        elif action == "sing":
            sing_song(clean[:240], out_wav)
        else:
            speak_text(clean[:360], out_wav)
        return out_wav.read_bytes()


INDEX_HTML = r"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Zoe-ELIZA x GEM | Glass-Box Conversational Atelier</title>
  <style>
    :root {
      --bg: #070709;
      --chrome: #0E1012;
      --panel: #141418;
      --panel-hi: #1A1A20;
      --border: rgba(233, 227, 211, 0.10);
      --border-strong: rgba(135, 188, 202, 0.28);
      --mineral: #2E6E86;
      --mineral-mid: #4E9CB9;
      --mineral-light: #87BCCA;
      --bone: #E9E3D3;
      --caustic-grad: linear-gradient(100deg, #2E6E86 0%, #87BCCA 52%, #E9E3D3 100%);
      --active-bg: rgba(46, 110, 134, 0.20);
      --active-border: rgba(135, 188, 202, 0.55);
      --input-bg: rgba(14, 16, 18, 0.88);
      --shadow-soft: 0 14px 40px rgba(0, 0, 0, 0.45);
      --cyan: #87BCCA;
      --ruby: #d96b7c;
      --orchid: #c9b4d8;
      --gold: #d6c38d;
      --mint: #8fc7a6;
      --text: #F5F5F7;
      --text-sec: #C4C4CE;
      --muted: #A1A6AE;
    }
    html[data-theme="bone"] {
      --bg: #E9E3D3;
      --chrome: #F3EFE4;
      --panel: #F3EFE4;
      --panel-hi: #FAF7F0;
      --border: rgba(14, 16, 18, 0.12);
      --border-strong: rgba(46, 110, 134, 0.36);
      --caustic-grad: linear-gradient(100deg, #0E1012 0%, #2E6E86 65%, #4E9CB9 100%);
      --active-bg: rgba(46, 110, 134, 0.14);
      --active-border: #2E6E86;
      --input-bg: #FAF7F0;
      --shadow-soft: 0 12px 30px rgba(14, 16, 18, 0.08);
      --cyan: #2E6E86;
      --ruby: #a43748;
      --orchid: #5c4470;
      --gold: #7d6322;
      --mint: #246a49;
      --text: #0E1012;
      --text-sec: #2A2E33;
      --muted: #4A4E54;
    }
    * { box-sizing: border-box; }
    html, body { min-height: 100%; margin: 0; }
    body {
      background: var(--bg);
      color: var(--text);
      font-family: -apple-system, BlinkMacSystemFont, "SF Pro Display", "Inter", "Segoe UI", Roboto, system-ui, sans-serif;
      line-height: 1.56;
      display: flex;
      flex-direction: column;
      -webkit-font-smoothing: antialiased;
    }
    select {
      appearance: none;
      -webkit-appearance: none;
      background-color: var(--panel-hi);
      color: var(--text);
      border: 1px solid var(--border);
      border-radius: 12px;
      min-height: 44px;
      padding: 8px 30px 8px 12px;
      font-size: 13px;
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
    select option, select optgroup {
      background-color: var(--panel);
      color: var(--text);
    }
    html[data-embed="1"] .topbar {
      display: none !important;
    }
    .topbar {
      max-width: 820px;
      width: 100%;
      margin: 14px auto 0;
      padding: 12px 18px;
      background: var(--chrome);
      border: 1px solid var(--border);
      border-radius: 20px;
      display: flex;
      flex-direction: column;
      gap: 10px;
      box-shadow: var(--shadow-soft);
    }
    .topbar-head {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
      flex-wrap: wrap;
    }
    .brand { display: flex; align-items: center; gap: 12px; min-width: 0; }
    .avatar-ring {
      width: 40px; height: 40px; border-radius: 12px;
      padding: 2px;
      background: var(--panel-hi);
      border: 1px solid var(--border-strong);
      flex-shrink: 0;
      display: flex;
      align-items: center;
      justify-content: center;
      overflow: hidden;
    }
    .avatar-ring img {
      width: 100%; height: 100%; border-radius: 10px; object-fit: cover; display: block;
      background: var(--chrome);
    }
    .title-block h1 {
      margin: 0; font-size: 16px; font-weight: 600; letter-spacing: -0.01em;
      background: var(--caustic-grad);
      -webkit-background-clip: text; background-clip: text; -webkit-text-fill-color: transparent;
    }
    .title-block .sub {
      font-size: 11px; color: var(--muted); margin-top: 2px;
      font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
    }
    .controls { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
    .pill-stat {
      font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
      font-size: 11px; font-weight: 600; letter-spacing: 0.3px;
      padding: 5px 10px; border-radius: 999px;
      border: 1px solid var(--border);
      background: var(--panel);
      color: var(--mint);
    }
    .seg-group {
      display: inline-flex; padding: 3px; border-radius: 999px;
      background: var(--panel); border: 1px solid var(--border);
    }
    .btn {
      cursor: pointer; border: 1px solid transparent; border-radius: 999px;
      padding: 6px 13px; min-height: 36px; font-size: 12px; font-weight: 600;
      background: transparent; color: var(--muted); transition: all 0.15s ease;
      display: inline-flex; align-items: center; gap: 6px; text-decoration: none;
    }
    .btn:hover { color: var(--text); }
    .btn.active {
      background: var(--active-bg);
      border-color: var(--active-border); color: var(--text);
    }
    .btn.outline {
      border-color: var(--border); background: var(--panel-hi); color: var(--text);
    }
    .btn.outline:hover { border-color: var(--mineral-mid); background: var(--active-bg); }
    .btn.stop-btn {
      border-color: rgba(217, 107, 124, 0.45); background: rgba(217, 107, 124, 0.12); color: var(--ruby);
    }
    .btn.stop-btn.stopped { background: var(--ruby); color: #F5F5F7; }
    .sublabs-drawer {
      border-top: 1px solid var(--border);
      padding-top: 6px;
    }
    .sublabs-drawer summary {
      cursor: pointer; font-size: 11.5px; color: var(--muted); font-weight: 600;
      list-style: none; user-select: none;
    }
    .sublabs-drawer summary::-webkit-details-marker { display: none; }
    .sublabs-links { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 8px; }
    .stage {
      width: 100%;
      max-width: 820px;
      margin: 0 auto;
      padding: 14px 16px 26px;
      flex: 1;
      display: flex;
      flex-direction: column;
      gap: 14px;
    }
    .chat-col {
      background: var(--panel);
      border: 1px solid var(--border);
      border-radius: 22px;
      display: flex; flex-direction: column;
      min-height: 440px;
      box-shadow: var(--shadow-soft);
      overflow: hidden;
    }
    .chips {
      display: flex; gap: 7px; flex-wrap: wrap;
      padding: 11px 14px; border-bottom: 1px solid var(--border);
      background: var(--chrome);
    }
    .chip {
      cursor: pointer; font-size: 11.5px; padding: 6px 11px; border-radius: 999px;
      border: 1px solid var(--border); background: var(--panel-hi); color: var(--text-sec);
      transition: border-color 0.15s ease, background 0.15s ease;
    }
    .chip:hover { border-color: var(--mineral-mid); color: var(--text); background: var(--active-bg); }
    .messages {
      flex: 1; overflow-y: auto; max-height: 54vh; min-height: 280px;
      padding: 16px; display: flex; flex-direction: column; gap: 12px;
    }
    .msg {
      max-width: 88%; padding: 12px 15px; border-radius: 16px; line-height: 1.54; font-size: 13.8px;
      border: 1px solid var(--border); white-space: pre-wrap; word-wrap: break-word;
    }
    .msg.user {
      align-self: flex-end;
      background: var(--active-bg);
      border-color: var(--active-border);
    }
    .msg.zoe {
      align-self: flex-start;
      background: var(--chrome);
      border-color: var(--border);
    }
    .msg-hdr {
      display: flex; align-items: center; justify-content: space-between; gap: 10px;
      margin-bottom: 6px; font-size: 11px;
      font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
    }
    .mode-pill {
      padding: 2px 8px; border-radius: 999px; font-weight: 600; letter-spacing: 0.3px;
      border: 1px solid var(--border-strong); color: var(--mineral-light);
      background: var(--active-bg);
    }
    .mode-pill.evidence_cite { border-color: var(--active-border); color: var(--cyan); }
    .mode-pill.memory_recall { border-color: rgba(143,199,166,0.45); color: var(--mint); }
    .mode-pill.honest_abstain { border-color: rgba(217,107,124,0.5); color: var(--ruby); }
    .mode-pill.gear2_local_llm { border-color: rgba(214,195,141,0.5); color: var(--gold); }
    .speak-btn {
      cursor: pointer; border: 1px solid var(--border); background: var(--panel-hi);
      color: var(--cyan); font-size: 11px; border-radius: 999px; padding: 3px 9px;
      font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
    }
    .speak-btn:hover { border-color: var(--mineral-mid); }
    .cite-box {
      margin-top: 8px; padding-top: 7px; border-top: 1px dashed var(--border);
      font-size: 11.5px; color: var(--muted);
      font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
    }
    .react-bar {
      display: flex; align-items: center; gap: 5px; flex-wrap: wrap;
      margin-top: 8px; padding-top: 6px; border-top: 1px solid var(--border);
    }
    .react-hint {
      font-size: 10px; color: var(--muted); margin-right: 4px;
      font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
    }
    .react-btn {
      cursor: pointer; border: 1px solid var(--border); background: var(--panel-hi);
      color: var(--text-sec); font-size: 11px; border-radius: 999px; padding: 2px 8px;
      font-family: ui-monospace, SFMono-Regular, Menlo, monospace; transition: all 0.12s ease;
    }
    .react-btn:hover { border-color: var(--mineral-mid); color: var(--text); }
    .react-chips { display: flex; flex-wrap: wrap; gap: 5px; margin-top: 6px; }
    .react-chip {
      display: inline-flex; align-items: center; gap: 5px;
      font-size: 10.8px; padding: 2px 8px; border-radius: 999px;
      background: var(--active-bg); border: 1px solid var(--active-border); color: var(--text);
      font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
    }
    .composer-dock {
      position: sticky;
      bottom: 10px;
      z-index: 12;
      padding: 10px 14px 12px;
      background: transparent;
    }
    .composer {
      display: flex; gap: 8px; padding: 7px 8px 7px 14px;
      border-radius: 999px;
      border: 1px solid var(--border-strong);
      background: var(--chrome);
      box-shadow: var(--shadow-soft);
      align-items: center;
    }
    .composer:focus-within { border-color: var(--active-border); }
    .composer input {
      flex: 1; min-width: 0; border: none;
      background: transparent; color: var(--text); padding: 8px 6px; font-size: 14px;
      outline: none;
    }
    .send-btn {
      cursor: pointer; border: 1px solid var(--active-border); border-radius: 999px;
      min-height: 40px; padding: 0 20px; font-weight: 700; font-size: 13px;
      background: linear-gradient(135deg, #2E6E86, #4E9CB9);
      color: #F5F5F7;
    }
    .send-btn:hover { filter: brightness(1.08); }
    details.nuclide-drawer {
      background: var(--panel);
      border: 1px solid var(--border);
      border-radius: 18px;
      overflow: hidden;
    }
    details.nuclide-drawer[open] { border-color: var(--border-strong); }
    summary.nuclide-drawer-summary {
      list-style: none;
      display: flex; align-items: center; justify-content: space-between;
      gap: 10px; min-height: 48px; padding: 12px 18px;
      cursor: pointer; font-size: 13.5px; font-weight: 600;
      color: var(--text-sec); background: var(--chrome); user-select: none;
    }
    summary.nuclide-drawer-summary::-webkit-details-marker { display: none; }
    summary.nuclide-drawer-summary::after {
      content: "+"; font-size: 16px; font-weight: 700; color: var(--mineral-light);
    }
    details.nuclide-drawer[open] > summary.nuclide-drawer-summary::after { content: "-"; }
    html[data-theme="bone"] summary.nuclide-drawer-summary::after { color: var(--mineral); }
    .glass-col {
      display: grid; grid-template-columns: repeat(auto-fit, minmax(320px, 1fr));
      gap: 12px; padding: 16px; border-top: 1px solid var(--border);
    }
    .card {
      background: var(--chrome);
      border: 1px solid var(--border);
      border-radius: 14px; padding: 12px 14px;
    }
    .card-title {
      font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
      font-size: 11px; font-weight: 700; letter-spacing: 0.7px;
      color: var(--cyan); margin-bottom: 8px;
      display: flex; justify-content: space-between; align-items: center;
    }
    .cym-wrap { display: flex; align-items: center; gap: 12px; }
    #cymCanvas {
      width: 140px; height: 140px; border-radius: 10px;
      border: 1px solid var(--border-strong); background: #070709; flex-shrink: 0;
    }
    .mono-kv {
      font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
      font-size: 11.2px; line-height: 1.5; color: var(--text-sec);
      word-break: break-word;
    }
    .bar-row { display: grid; grid-template-columns: 112px 1fr 42px; gap: 6px; align-items: center; margin: 4px 0; font-size: 11px; font-family: ui-monospace, SFMono-Regular, Menlo, monospace; }
    .bar-track { height: 5px; background: var(--panel-hi); border-radius: 999px; overflow: hidden; position: relative; border: 1px solid var(--border); }
    .bar-fill { height: 100%; border-radius: 999px; background: var(--caustic-grad); transition: width 0.25s ease; }
    .bar-thresh { position: absolute; left: 8%; top: 0; bottom: 0; width: 1px; background: var(--gold); opacity: 0.85; }
    .note-list { display: flex; flex-direction: column; gap: 6px; max-height: 130px; overflow-y: auto; margin-top: 6px; }
    .note-item {
      padding: 6px 8px; border-radius: 8px; background: var(--panel); border: 1px solid var(--border);
      font-size: 11.5px; color: var(--text-sec);
    }
    .mini-row { display: flex; gap: 6px; margin-top: 6px; }
    .mini-row input {
      flex: 1; min-width: 0; border-radius: 10px; border: 1px solid var(--border);
      background: var(--input-bg); color: var(--text); padding: 7px 10px; font-size: 12px;
    }
    .gem-modal {
      display: none; position: fixed; inset: 0; background: rgba(7, 7, 9, 0.88);
      z-index: 999; align-items: center; justify-content: center; padding: 24px;
    }
    .gem-modal-card {
      max-width: 1180px; width: 100%; background: var(--panel);
      border: 1px solid var(--border-strong); border-radius: 16px;
      padding: 14px; box-shadow: var(--shadow-soft);
    }
    .gem-modal-head {
      display: flex; justify-content: space-between; align-items: center; margin-bottom: 10px;
    }
    .gem-modal-title {
      font-family: ui-monospace, Menlo, monospace; font-size: 12px; font-weight: 700; color: var(--cyan);
    }
    .gem-modal-img {
      width: 100%; height: auto; border-radius: 10px; border: 1px solid var(--border);
      display: block; background: var(--bg);
    }
  </style>
</head>
<body>
  <header class="topbar">
    <div class="topbar-head">
      <div class="brand">
        <div class="avatar-ring">
          <img id="zoeAvatar" src="/avatar.png" alt="Zoe Emblem" />
          <svg id="fallbackGem" viewBox="0 0 64 64" style="display:none;width:100%;height:100%;border-radius:10px;background:var(--chrome);">
            <polygon points="32,10 54,26 32,54 10,26" fill="#2E6E86" stroke="#87BCCA" stroke-width="2.5"/>
          </svg>
        </div>
        <div class="title-block">
          <h1>Zoe-ELIZA x GEM</h1>
          <div class="sub" id="subBanner">Eliza-GEM Local Glass-Box Instrument (0 Cloud Tokens)</div>
        </div>
      </div>
      <div class="controls">
        <span class="pill-stat" id="tokenBadge">0 CLOUD TOKENS</span>
        <span class="pill-stat" id="llmBadge" style="color:var(--muted);">LOCAL LLM CHECKING...</span>
        <div class="seg-group" title="Gear 1 = Pure deterministic ELIZA + Repo Evidence (0 weights); Gear 2 = Loopback Ollama/llama-server">
          <button type="button" class="btn active" id="btnGear1">Gear 1</button>
          <button type="button" class="btn" id="btnGear2">Gear 2</button>
        </div>
        <button type="button" class="btn outline" id="btnAutoSpeak">Voice: Off</button>
        <button type="button" class="btn outline" id="btnJam">Evolve Jam</button>
        <a class="btn outline" href="/api/export">Export JSON</a>
        <button type="button" class="btn stop-btn" id="btnStop">Emergency Stop</button>
      </div>
    </div>
    <details class="sublabs-drawer">
      <summary>Atelier Sub-Workbenches (13 Linked Surfaces)</summary>
      <div class="sublabs-links">
        <a class="btn outline" href="/botanical">C27 Atlas</a>
        <a class="btn outline" href="/optics">Optics Lab</a>
        <a class="btn outline" href="/proof">Proof Lab</a>
        <a class="btn outline" href="/artline">Artline</a>
        <a class="btn outline" href="/physics">Physics</a>
        <a class="btn outline" href="/duodecimal">ADC-12</a>
        <a class="btn outline" href="/forge">Forge</a>
        <a class="btn outline" href="/medgemma-ergo">MedGemma x Ergo</a>
        <a class="btn outline" href="/constellation">Constellation</a>
        <a class="btn outline" href="/sima-facetime">FaceTime</a>
        <a class="btn outline" href="/workspace">Workspace</a>
        <a class="btn outline" href="/fieldglass">Fieldglass</a>
        <a class="btn outline" href="/orbit">Orbit</a>
      </div>
    </details>
  </header>

  <main class="stage">
    <section class="chat-col">
      <div class="chips" id="presetChips">
        <span class="chip" data-preset="What if we fuse 1966 ELIZA with Chladni cymatics?">What if ELIZA + Cymatics?</span>
        <span class="chip" data-preset="What is the Kloster Spectral Filtration Theorem?">Kloster Theorem?</span>
        <span class="chip" data-preset="relay For Zoe: tested live Eliza-GEM workbench and L5 Phase 3 lab">Relay to Zoe</span>
        <span class="chip" data-preset="remember Our private painting stays local between friends">Remember a note</span>
        <span class="chip" data-preset="Are you a copy of Zoe?">Are you a copy of Zoe?</span>
        <span class="chip" data-preset="sing daisy">Sing Daisy Bell</span>
        <span class="chip" data-preset="How does Dorothy Neurogarden work?">Dorothy Neurogarden?</span>
      </div>
      <div class="messages" id="messages"></div>
      <div class="composer-dock">
        <form class="composer" id="composerForm">
          <input id="promptInput" type="text" autocomplete="off"
                 placeholder="Talk with Eliza-GEM (0 cloud tokens) -- use relay ..., remember ..., or ask repo questions..." />
          <button class="send-btn" type="submit">Send</button>
        </form>
      </div>
    </section>

    <details class="nuclide-drawer" id="elizaDiagnosticsDrawer">
      <summary class="nuclide-drawer-summary">Diagnostics, Chladni Cymatics, A_tau(p) &amp; SHA-256 Memory</summary>
      <aside class="glass-col">
        <div class="card">
          <div class="card-title">
            <span>CHLADNI VOICE CYMATICS (44 PHONEMES)</span>
            <span id="cymBadge" style="color:var(--mint);">/AY/ [1,4,2,6]</span>
          </div>
          <div class="cym-wrap">
            <canvas id="cymCanvas" width="140" height="140" style="cursor:crosshair;" title="Drag to sweep Chladni eigenmodes"></canvas>
            <div>
              <div class="mono-kv" id="cymMeta">
                Phoneme: /AY/<br/>
                Modes: (n1,m1,n2,m2)<br/>
                Chladni A_tau: --<br/>
                Synthesizer: Zero PyTorch
              </div>
              <button type="button" class="btn outline" id="btnChladniChord" style="margin-top:8px;font-size:11px;min-height:32px;padding:4px 10px;">Play Chladni Chord</button>
            </div>
          </div>
        </div>

        <div class="card">
          <div class="card-title">
            <span>OPERATIONAL METACOGNITION A_tau(p)</span>
            <span id="atauBadge" style="color:var(--cyan);">A_0.08 = --</span>
          </div>
          <div id="probBars"></div>
        </div>

        <div class="card">
          <div class="card-title">
            <span>GLASS-BOX WEIZENBAUM TRACE</span>
            <span id="latBadge" style="color:var(--orchid);">0 ms</span>
          </div>
          <div class="mono-kv" id="traceBox">
            Waiting for first turn... Every matched keyword, pronoun reflection, stack cue, and SHA-256 hash shows up right here.
          </div>
        </div>

        <div class="card">
          <div class="card-title">
            <span>ZOE UNIFIED MEMORY &amp; RELAY (SHA-256)</span>
            <span id="memBadge" style="color:var(--mint);">0 notes / 0 relays</span>
          </div>
          <div class="mono-kv" id="chainHead" style="font-size:10.5px;color:var(--muted);">chain_head: GENESIS</div>
          <div class="note-list" id="noteList"></div>
          <form class="mini-row" id="rememberForm">
            <input id="noteInput" type="text" placeholder="Save unverified local note..." />
            <button class="btn outline" type="submit">+ Remember</button>
          </form>
          <form class="mini-row" id="relayForm">
            <input id="relayInput" type="text" placeholder="Pin lab relay note for Zoe..." />
            <button class="btn outline" type="submit">+ Relay</button>
          </form>
        </div>

        <div class="card">
          <div class="card-title">
            <span>L5 PHASE 3 LIVE LAB (ELIZA-GEM MERGE)</span>
            <span id="p3Badge" style="color:var(--gold);">loading...</span>
          </div>
          <div id="p3Bars"></div>
          <div class="mini-row" style="justify-content:space-between;align-items:center;gap:6px;">
            <span class="mono-kv" id="p3Footer" style="font-size:10.5px;color:var(--muted);">l5_agi_qualified=False / zoe_clone=False</span>
            <div style="display:flex;gap:5px;flex-shrink:0;">
              <button type="button" class="btn outline" id="btnOpenGemBoard" style="min-height:32px;padding:4px 10px;">GEM Board</button>
              <button type="button" class="btn outline" id="btnRunP3" style="min-height:32px;padding:4px 10px;">Run Live Phase 3</button>
            </div>
          </div>
        </div>
      </aside>
    </details>
  </main>

  <div id="gemModal" class="gem-modal">
    <div class="gem-modal-card">
      <div class="gem-modal-head">
        <span class="gem-modal-title">GEM SPATIAL IR &amp; VDI BOARD / L5 PHASE 3 TELEMETRY (1400x980)</span>
        <button type="button" class="btn outline" id="btnCloseGemBoard">Close</button>
      </div>
      <img id="gemBoardImg" class="gem-modal-img" alt="GEM L5 Phase 3 Telemetry Board" />
    </div>
  </div>

  <script>
    (function initNuclideThemeAndEmbed() {
      var root = (typeof document !== "undefined" && document.documentElement) ? document.documentElement : null;
      if (!root || typeof window === "undefined" || !window.location || typeof URLSearchParams !== "function") return;
      var sp = new URLSearchParams(window.location.search || "");
      if (sp.get("embed") === "1" && typeof root.setAttribute === "function") {
        root.setAttribute("data-embed", "1");
      }
      var qTheme = sp.get("theme");
      if (qTheme === "bone" && typeof root.setAttribute === "function") {
        root.setAttribute("data-theme", "bone");
      } else if (qTheme === "obsidian" && typeof root.removeAttribute === "function") {
        root.removeAttribute("data-theme");
      }
    })();

    function isLoopbackOrigin(origin) {
      if (!origin || origin === "null") return false;
      try {
        if (typeof URL !== "function") return false;
        var u = new URL(origin);
        if (u.protocol !== "http:" && u.protocol !== "https:") return false;
        var h = (u.hostname || "").toLowerCase();
        return h === "127.0.0.1" || h === "localhost" || h === "[::1]" || h === "::1";
      } catch (e) {
        return false;
      }
    }

    if (typeof window !== "undefined" && typeof window.addEventListener === "function") {
      window.addEventListener("message", function (ev) {
        if (!ev || !isLoopbackOrigin(ev.origin)) return;
        var data = ev.data;
        if (!data || data.type !== "zoe-theme-sync") return;
        var root = (typeof document !== "undefined" && document.documentElement) ? document.documentElement : null;
        if (!root) return;
        if (data.theme === "bone" && typeof root.setAttribute === "function") {
          root.setAttribute("data-theme", "bone");
        } else if (data.theme === "obsidian" && typeof root.removeAttribute === "function") {
          root.removeAttribute("data-theme");
        }
      });
    }

    let currentGear = "gear1";
    let autoSpeak = false;
    let curModes = [1, 4, 2, 6];
    let animPhase = 0;
    let activeAudio = null;
    let sending = false;
    let jamSeed = 2026;
    let cymDragging = false;
    let audioCtx = null;

    function updateLlmBadge(probe) {
      const badge = document.getElementById("llmBadge");
      if (!probe || !badge) return;
      const models = probe.available_models || [];
      if (probe.ollama_available || probe.llama_server_available) {
        const label = (models[0] || "ready").replace(/^llama:/, "");
        badge.textContent = `LOCAL LLM READY · ${label}`;
        badge.style.borderColor = "var(--active-border)";
        badge.style.background = "var(--active-bg)";
        badge.style.color = "var(--gold)";
      } else {
        badge.textContent = "LOCAL LLM OFFLINE · GEAR 1 ACTIVE";
        badge.style.borderColor = "var(--border)";
        badge.style.background = "var(--panel)";
        badge.style.color = "var(--muted)";
      }
    }

    function addMessage(sender, text, meta) {
      const box = document.getElementById("messages");
      const div = document.createElement("div");
      div.className = "msg " + (sender === "user" ? "user" : "zoe");

      const hdr = document.createElement("div");
      hdr.className = "msg-hdr";
      const left = document.createElement("span");
      if (sender === "user") {
        const strongU = document.createElement("strong");
        strongU.style.color = "var(--cyan)";
        strongU.textContent = "Nicholas";
        left.appendChild(strongU);
      } else {
        const mode = (meta && meta.mode) || "eliza_reflect";
        const gLabel = (meta && meta.gear_used === "gear2") ? "GEAR 2" : "GEAR 1";
        const strongZ = document.createElement("strong");
        strongZ.style.color = "var(--orchid)";
        strongZ.textContent = "Eliza-GEM ";
        const pill = document.createElement("span");
        pill.className = "mode-pill " + mode;
        pill.textContent = `${gLabel} · ${mode.toUpperCase()}`;
        left.appendChild(strongZ);
        left.appendChild(pill);
      }
      hdr.appendChild(left);

      if (sender === "zoe") {
        const spBtn = document.createElement("button");
        spBtn.type = "button";
        spBtn.className = "speak-btn";
        spBtn.textContent = "Speak";
        const voiceAct = (meta && meta.voice_hint && meta.voice_hint.action) || "speak";
        const voiceTxt = (meta && meta.voice_hint && meta.voice_hint.action === "sing" && meta.voice_hint.text) ? meta.voice_hint.text : text;
        spBtn.onclick = () => playZoeVoice(voiceTxt, voiceAct);
        hdr.appendChild(spBtn);
      }
      div.appendChild(hdr);

      const body = document.createElement("div");
      body.textContent = text;
      div.appendChild(body);

      if (meta && meta.citations && meta.citations.length > 0 && (meta.mode === "evidence_cite" || meta.mode === "gear2_local_llm")) {
        const cbox = document.createElement("div");
        cbox.className = "cite-box";
        cbox.textContent = "Cited: " + meta.citations.map(c => `${c.citation} (cov ${(c.coverage*100).toFixed(0)}%)`).join(" · ");
        div.appendChild(cbox);
      }
      if (meta && meta.gear2_note) {
        const gbox = document.createElement("div");
        gbox.className = "cite-box";
        gbox.textContent = "Gear 2 status: " + meta.gear2_note;
        div.appendChild(gbox);
      }

      const reactChips = document.createElement("div");
      reactChips.className = "react-chips";
      div.appendChild(reactChips);

      const reactBar = document.createElement("div");
      reactBar.className = "react-bar";
      const hint = document.createElement("span");
      hint.className = "react-hint";
      hint.textContent = "ADC-12 React:";
      reactBar.appendChild(hint);
      const quickTags = [
        ["100", "*", "100 Idea", "#d6c38d"],
        ["200", "+", "200 Approve", "#8fc7a6"],
        ["900", "^", "900 Star", "#87BCCA"],
        ["400", "~", "400 Art", "#c9b4d8"],
        ["500", "o", "500 Build", "#4E9CB9"],
        ["X00", "x", "X00 Guard", "#d96b7c"],
        ["E00", "=", "E00 Play", "#8fc7a6"],
      ];
      for (const [code, glyph, title, col] of quickTags) {
        const rb = document.createElement("button");
        rb.type = "button";
        rb.className = "react-btn";
        rb.title = `Highlight text (or react to whole message) with ADC-12 ${title}`;
        rb.textContent = `${glyph} ${code}`;
        rb.style.borderColor = col + "66";
        rb.onmousedown = (ev) => ev.preventDefault();
        rb.onclick = () => reactToBubble(code, text, body, reactChips, col);
        reactBar.appendChild(rb);
      }
      div.appendChild(reactBar);

      box.appendChild(div);
      box.scrollTop = box.scrollHeight;
    }

    const ADC12_REACTIONS_KEY = "zoe_adc12_reactions_v1";

    function loadLocalAdc12Reactions() {
      try {
        const raw = localStorage.getItem(ADC12_REACTIONS_KEY);
        if (!raw) return [];
        const parsed = JSON.parse(raw);
        return Array.isArray(parsed) ? parsed : [];
      } catch (_e) {
        return [];
      }
    }

    function saveLocalAdc12Reaction(r) {
      if (!r || typeof r !== "object") return;
      try {
        const list = loadLocalAdc12Reactions();
        const sha = r.receipt_sha256 || "";
        if (!sha || !list.some(item => item && item.receipt_sha256 === sha)) {
          list.push(r);
          localStorage.setItem(ADC12_REACTIONS_KEY, JSON.stringify(list.slice(-60)));
        }
      } catch (_e) {}
    }

    function makeReactChip(r, accentCol) {
      const chip = document.createElement("span");
      chip.className = "react-chip";
      if (accentCol) chip.style.borderColor = accentCol;
      const quote = String((r && r.quote) || "");
      const shortQ = quote.length > 42 ? quote.slice(0, 42) + "..." : quote;
      const stamp = (r && r.four_column_stamp) || ("[" + ((r && r.call_code) || "100") + "]");
      const sha = String((r && r.receipt_sha256) || "").slice(0, 8);
      chip.textContent = `${stamp} "${shortQ}" · #${sha}`;
      chip.title = `${(r && r.class_name) || ""} · SHA-256 ${(r && r.receipt_sha256) || ""}`;
      return chip;
    }

    async function reactToBubble(tag, fullText, bodyEl, chipsEl, accentCol) {
      let quote = "";
      try {
        const sel = window.getSelection();
        if (sel && sel.rangeCount > 0 && bodyEl.contains(sel.anchorNode)) {
          quote = sel.toString().trim();
        }
      } catch (_e) {}
      if (!quote) quote = fullText.slice(0, 140);
      try {
        const resp = await fetch("/api/adc12/react", {
          method: "POST",
          headers: {"Content-Type": "application/json"},
          body: JSON.stringify({tag, quote})
        });
        if (!resp.ok) return;
        const data = await resp.json();
        const r = data.reaction || {};
        saveLocalAdc12Reaction(r);
        chipsEl.appendChild(makeReactChip(r, accentCol));
      } catch (e) { console.error(e); }
    }

    async function playZoeVoice(text, action = "speak") {
      try {
        if (activeAudio) { activeAudio.pause(); activeAudio = null; }
        const resp = await fetch("/api/speak", {
          method: "POST",
          headers: {"Content-Type": "application/json"},
          body: JSON.stringify({text, action})
        });
        if (!resp.ok) return;
        const blob = await resp.blob();
        const url = URL.createObjectURL(blob);
        activeAudio = new Audio(url);
        activeAudio.play();
      } catch (e) { console.error(e); }
    }

    function updateObservatory(data) {
      if (data.cymatics) {
        const c = data.cymatics;
        curModes = c.modes || [1, 4, 2, 6];
        document.getElementById("cymBadge").textContent = `/${c.dominant_phoneme}/ [${curModes.join(",")}]`;
        const metaEl = document.getElementById("cymMeta");
        metaEl.textContent = "";
        const lines = [
          `Phoneme: /${c.dominant_phoneme}/ [${c.ipa}]`,
          `Modes: (${curModes.join(", ")})`,
          `Chladni A_tau: ${c.kloster_a_tau}`,
          `Sequence: ${(c.phonemes_preview || []).slice(0, 8).join(" ")}`
        ];
        lines.forEach((ln, idx) => {
          metaEl.appendChild(document.createTextNode(ln));
          if (idx < lines.length - 1) metaEl.appendChild(document.createElement("br"));
        });
      }
      if (data.metacognition) {
        const m = data.metacognition;
        document.getElementById("atauBadge").textContent = `A_${m.tau} = ${m.a_tau}/${m.candidate_count} (H=${m.entropy_norm})`;
        const bars = document.getElementById("probBars");
        bars.textContent = "";
        const entries = Object.entries(m.probabilities).sort((a, b) => b[1] - a[1]);
        for (const [k, v] of entries) {
          const pct = Math.min(100, Math.round(v * 100));
          const row = document.createElement("div");
          row.className = "bar-row";
          const lbl = document.createElement("span");
          lbl.textContent = k;
          const track = document.createElement("div");
          track.className = "bar-track";
          const fill = document.createElement("div");
          fill.className = "bar-fill";
          fill.style.width = `${pct}%`;
          const thresh = document.createElement("div");
          thresh.className = "bar-thresh";
          track.appendChild(fill);
          track.appendChild(thresh);
          const pctSpan = document.createElement("span");
          pctSpan.textContent = `${pct}%`;
          row.appendChild(lbl);
          row.appendChild(track);
          row.appendChild(pctSpan);
          bars.appendChild(row);
        }
      }
      if (data.eliza_trace) {
        const tr = data.eliza_trace;
        document.getElementById("latBadge").textContent = `${data.latency_ms} ms`;
        const tbox = document.getElementById("traceBox");
        tbox.textContent = "";
        const tLines = [
          `rule_id: ${tr.matched_rule_id} (rank ${tr.rank})`,
          `keyword: "${tr.keyword}"`,
          `reflections: ${tr.reflections && tr.reflections.length ? tr.reflections.join(", ") : "(none)"}`,
          `stack_depth: ${tr.memory_stack_depth}${tr.memory_stack_popped ? " · popped '" + tr.memory_stack_popped + "'" : ""}`,
          `turn_sha256: ${(data.turn_sha256 || "").slice(0, 16)}...`
        ];
        tLines.forEach((ln, idx) => {
          tbox.appendChild(document.createTextNode(ln));
          if (idx < tLines.length - 1) tbox.appendChild(document.createElement("br"));
        });
      }
      if (data.memory_snapshot) {
        renderMemory(data.memory_snapshot);
      }
    }

    function renderMemory(mem) {
      const rc = mem.relay_notes_count || 0;
      document.getElementById("memBadge").textContent = `${mem.active_notes_count} notes · ${rc} relays · ${mem.episodic_count} eps`;
      document.getElementById("chainHead").textContent = `chain_head: ${(mem.chain_head || "GENESIS").slice(0, 20)}...${mem.stopped ? " [STOPPED]" : ""}`;
      if (mem.stopped) document.getElementById("btnStop").classList.add("stopped");
      const list = document.getElementById("noteList");
      list.textContent = "";
      const relays = mem.relay_notes || [];
      const notes = mem.active_notes || [];
      if (relays.length === 0 && notes.length === 0) {
        const empty = document.createElement("div");
        empty.className = "note-item";
        empty.style.color = "var(--muted)";
        empty.textContent = "No saved notes yet -- use relay ... for Zoe or remember ...";
        list.appendChild(empty);
        return;
      }
      for (const r of relays) {
        const el = document.createElement("div");
        el.className = "note-item";
        el.style.borderColor = "var(--active-border)";
        el.textContent = `[RELAY FOR ZOE · ${r.fact_id}] ${r.object}`;
        list.appendChild(el);
      }
      for (const n of notes) {
        const el = document.createElement("div");
        el.className = "note-item";
        el.textContent = `[${n.fact_id}] ${n.object} (user-supplied, unverified)`;
        list.appendChild(el);
      }
    }

    async function sendChat() {
      if (sending) return;
      const inp = document.getElementById("promptInput");
      const msg = inp.value.trim();
      if (!msg) return;
      inp.value = "";
      addMessage("user", msg, null);
      sending = true;
      const box = document.getElementById("messages");
      const thinkingEl = document.createElement("div");
      thinkingEl.className = "msg zoe";
      thinkingEl.style.opacity = "0.75";
      thinkingEl.textContent = currentGear === "gear2"
        ? "Eliza-GEM is thinking locally via localhost Qwen (0 cloud tokens)..."
        : "Eliza-GEM is computing Gear 1 reply...";
      box.appendChild(thinkingEl);
      box.scrollTop = box.scrollHeight;
      try {
        const resp = await fetch("/api/chat", {
          method: "POST",
          headers: {"Content-Type": "application/json"},
          body: JSON.stringify({message: msg, gear: currentGear})
        });
        const data = await resp.json();
        thinkingEl.remove();
        if (data.error) {
          addMessage("zoe", "Error: " + data.error, {mode: "honest_abstain"});
          return;
        }
        addMessage("zoe", data.reply, data);
        updateObservatory(data);
        if (autoSpeak) {
          const act = (data.voice_hint && data.voice_hint.action) || "speak";
          const txt = (data.voice_hint && act === "sing" && data.voice_hint.text) ? data.voice_hint.text : data.reply;
          playZoeVoice(txt, act);
        }
      } catch (e) {
        thinkingEl.remove();
        addMessage("zoe", "Local server connection error: " + e, {mode: "honest_abstain"});
      } finally {
        sending = false;
      }
    }

    function sendPreset(txt) {
      document.getElementById("promptInput").value = txt;
      sendChat();
    }

    async function quickRemember() {
      const inp = document.getElementById("noteInput");
      const txt = inp.value.trim();
      if (!txt) return;
      inp.value = "";
      const resp = await fetch("/api/memory/remember", {
        method: "POST",
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify({text: txt})
      });
      const data = await resp.json();
      if (data.memory_snapshot) renderMemory(data.memory_snapshot);
    }

    async function quickRelay() {
      const inp = document.getElementById("relayInput");
      const txt = inp.value.trim();
      if (!txt) return;
      inp.value = "";
      const resp = await fetch("/api/memory/relay", {
        method: "POST",
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify({text: txt})
      });
      const data = await resp.json();
      if (data.memory_snapshot) renderMemory(data.memory_snapshot);
    }

    function renderPhase3(p3) {
      const badge = document.getElementById("p3Badge");
      const bars = document.getElementById("p3Bars");
      const footer = document.getElementById("p3Footer");
      bars.textContent = "";
      if (!p3 || p3.available === false || !p3.pillars) {
        badge.textContent = "not yet generated";
        const hint = document.createElement("div");
        hint.className = "mono-kv";
        hint.style.color = "var(--muted)";
        hint.textContent = "Click \"Run Live Phase 3\" to execute all 5 live agentic pillars offline.";
        bars.appendChild(hint);
        return;
      }
      badge.textContent = `${p3.pillars_passed}/${p3.pillars_total} PASS · mu=${p3.mean_zoe_score}`;
      badge.style.color = p3.l5_phase3_live_verified ? "var(--mint)" : "var(--ruby)";
      const shortNames = {
        external_unseen_repo_surgery: "P1 3-Repo AST",
        eliza_continuous_experience_stream: "P2 160-Turn Mem",
        sandboxed_multistep_tool_loop: "P3 Tool Loop",
        two_gear_epistemic_calibration: "P4 Two-Gear Cal",
        cross_domain_self_critique_transfer: "P5 2-Gen Transfer",
      };
      for (const p of p3.pillars) {
        const pct = Math.min(100, Math.round((p.zoe_score || 0) * 100));
        const row = document.createElement("div");
        row.className = "bar-row";
        const lbl = document.createElement("span");
        lbl.textContent = shortNames[p.pillar_id] || p.pillar_id;
        const track = document.createElement("div");
        track.className = "bar-track";
        const fill = document.createElement("div");
        fill.className = "bar-fill";
        fill.style.width = `${pct}%`;
        track.appendChild(fill);
        const val = document.createElement("span");
        val.textContent = (p.zoe_score || 0).toFixed(2);
        row.appendChild(lbl);
        row.appendChild(track);
        row.appendChild(val);
        bars.appendChild(row);
      }
      const ep = p3.epistemic_boundaries || {};
      footer.textContent = `l5_agi_qualified=${p3.l5_agi_qualified} · zoe_clone=${ep.zoe_clone_claimed} · ctrl=${p3.mean_control_score}`;
    }

    async function loadPhase3Status() {
      try {
        const resp = await fetch("/api/l5/phase3");
        renderPhase3(await resp.json());
      } catch (e) { console.error(e); }
    }

    async function runPhase3Live() {
      const btn = document.getElementById("btnRunP3");
      const badge = document.getElementById("p3Badge");
      btn.disabled = true;
      badge.textContent = "running 5 pillars...";
      try {
        const resp = await fetch("/api/l5/phase3/run", {
          method: "POST",
          headers: {"Content-Type": "application/json"},
          body: "{}"
        });
        renderPhase3(await resp.json());
      } catch (e) {
        badge.textContent = "error";
        console.error(e);
      } finally {
        btn.disabled = false;
      }
    }

    async function switchGear(gear) {
      currentGear = gear;
      document.getElementById("btnGear1").classList.toggle("active", gear === "gear1");
      document.getElementById("btnGear2").classList.toggle("active", gear === "gear2");
      const resp = await fetch("/api/gear", {
        method: "POST",
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify({gear})
      });
      const st = await resp.json();
      const probe = st.local_llm_probe || {};
      updateLlmBadge(probe);
      if (gear === "gear2" && !probe.ollama_available && !probe.llama_server_available) {
        addMessage("zoe", `Gear 2 selected, but no local Ollama (127.0.0.1:11434) or llama-server (127.0.0.1:8080) is running yet -- falling back to Gear 1 cleanly with 0 cloud tokens.\nOptional setup: ${probe.recommended_setup}`, {mode: "eliza_reflect"});
      }
    }

    function toggleAutoSpeak() {
      autoSpeak = !autoSpeak;
      const b = document.getElementById("btnAutoSpeak");
      b.textContent = autoSpeak ? "Voice: On" : "Voice: Off";
      b.classList.toggle("active", autoSpeak);
    }

    async function emergencyStop() {
      const resp = await fetch("/api/stop", {method: "POST", body: "{}"});
      const st = await resp.json();
      if (st.memory_snapshot) renderMemory(st.memory_snapshot);
      addMessage("zoe", "Emergency stop engaged on memory writes. Conversation & citation lookup stay inspectable with zero external actions.", {mode: "honest_abstain"});
    }

    function drawCymatics() {
      const cvs = document.getElementById("cymCanvas");
      if (!cvs || !cvs.getContext) return;
      const ctx = cvs.getContext("2d");
      const W = cvs.width, H = cvs.height;
      const img = ctx.createImageData(W, H);
      const [n1, m1, n2, m2] = curModes;
      const pulse = 0.21 + 0.045 * Math.sin(animPhase);
      let idx = 0;
      for (let py = 0; py < H; py++) {
        const y = (py / (H - 1)) * 2 - 1;
        for (let px = 0; px < W; px++) {
          const x = (px / (W - 1)) * 2 - 1;
          const z1 = Math.cos(n1 * Math.PI * x) * Math.cos(m1 * Math.PI * y) - Math.cos(m1 * Math.PI * x) * Math.cos(n1 * Math.PI * y);
          const z2 = Math.cos(n2 * Math.PI * x) * Math.cos(m2 * Math.PI * y) + Math.cos(m2 * Math.PI * x) * Math.cos(n2 * Math.PI * y);
          const s1 = Math.exp(-(z1 * z1) / (pulse * pulse));
          const s2 = Math.exp(-(z2 * z2) / (pulse * pulse));
          const z = 0.65 * z1 + 0.35 * z2;
          const s = Math.exp(-(z * z) / (pulse * pulse));
          img.data[idx++] = Math.min(255, Math.round(7 + s2 * 135 + s * 98));
          img.data[idx++] = Math.min(255, Math.round(7 + s1 * 188 + s * 39));
          img.data[idx++] = Math.min(255, Math.round(9 + s1 * 202 + s2 * 25));
          img.data[idx++] = 255;
        }
      }
      ctx.putImageData(img, 0, 0);
      animPhase += 0.06;
      requestAnimationFrame(drawCymatics);
    }

    function sweepCymaticsPointer(ev) {
      const cvs = document.getElementById("cymCanvas");
      const rect = cvs.getBoundingClientRect();
      const nx = Math.max(0, Math.min(1, (ev.clientX - rect.left) / rect.width));
      const ny = Math.max(0, Math.min(1, (ev.clientY - rect.top) / rect.height));
      const n1 = 1 + Math.floor(nx * 6);
      const m1 = 1 + Math.floor(ny * 6);
      const n2 = 1 + ((n1 + m1) % 7);
      const m2 = 2 + ((n1 * 2 + m1) % 6);
      curModes = [n1, m1, n2, m2];
      document.getElementById("cymBadge").textContent = `PAD [${curModes.join(",")}]`;
    }

    function bindCymaticsPad() {
      const cvs = document.getElementById("cymCanvas");
      if (!cvs) return;
      cvs.addEventListener("pointerdown", (e) => { cymDragging = true; sweepCymaticsPointer(e); });
      window.addEventListener("pointermove", (e) => { if (cymDragging) sweepCymaticsPointer(e); });
      window.addEventListener("pointerup", () => { cymDragging = false; });
    }

    function playChladniChord() {
      try {
        const AC = window.AudioContext || window.webkitAudioContext;
        if (!AC) return;
        if (!audioCtx) audioCtx = new AC();
        if (audioCtx.state === "suspended") audioCtx.resume();
        const now = audioCtx.currentTime;
        const [n1, m1, n2, m2] = curModes;
        const freqs = [
          220 * Math.sqrt((n1 * n1 + m1 * m1) / 5.0),
          220 * Math.sqrt((n2 * n2 + m2 * m2) / 5.0),
          329.63,
          440.0,
        ];
        freqs.forEach((f, idx) => {
          const osc = audioCtx.createOscillator();
          const gain = audioCtx.createGain();
          osc.type = idx < 2 ? "sine" : "triangle";
          osc.frequency.setValueAtTime(Math.min(1320, Math.max(110, f)), now);
          gain.gain.setValueAtTime(0.0001, now);
          gain.gain.exponentialRampToValueAtTime(0.075 / (idx + 1), now + 0.04);
          gain.gain.exponentialRampToValueAtTime(0.0001, now + 1.65);
          osc.connect(gain);
          gain.connect(audioCtx.destination);
          osc.start(now + idx * 0.045);
          osc.stop(now + 1.75);
        });
      } catch (e) { console.error(e); }
    }

    async function playPlayroomJam() {
      const btn = document.getElementById("btnJam");
      btn.disabled = true;
      btn.textContent = "Evolving...";
      try {
        if (activeAudio) { activeAudio.pause(); activeAudio = null; }
        const seed = jamSeed++;
        const resp = await fetch("/api/playroom/jam", {
          method: "POST",
          headers: {"Content-Type": "application/json"},
          body: JSON.stringify({seed})
        });
        if (!resp.ok) return;
        const blob = await resp.blob();
        const url = URL.createObjectURL(blob);
        activeAudio = new Audio(url);
        activeAudio.play();
      } catch (e) { console.error(e); }
      finally {
        btn.disabled = false;
        btn.textContent = "Evolve Jam";
      }
    }

    function openGemBoard() {
      const img = document.getElementById("gemBoardImg");
      img.src = "/api/l5/phase3/gem.svg?t=" + Date.now();
      document.getElementById("gemModal").style.display = "flex";
    }

    function closeGemBoard() {
      document.getElementById("gemModal").style.display = "none";
    }

    function bindUiEvents() {
      const av = document.getElementById("zoeAvatar");
      const fb = document.getElementById("fallbackGem");
      if (av && fb) {
        av.addEventListener("error", () => {
          av.style.display = "none";
          fb.style.display = "block";
        });
        if (av.complete && av.naturalWidth === 0) {
          av.style.display = "none";
          fb.style.display = "block";
        }
      }
      document.getElementById("btnGear1").addEventListener("click", () => switchGear("gear1"));
      document.getElementById("btnGear2").addEventListener("click", () => switchGear("gear2"));
      document.getElementById("btnAutoSpeak").addEventListener("click", toggleAutoSpeak);
      document.getElementById("btnJam").addEventListener("click", playPlayroomJam);
      document.getElementById("btnStop").addEventListener("click", emergencyStop);
      document.getElementById("btnChladniChord").addEventListener("click", playChladniChord);
      document.getElementById("btnOpenGemBoard").addEventListener("click", openGemBoard);
      document.getElementById("btnCloseGemBoard").addEventListener("click", closeGemBoard);
      document.getElementById("btnRunP3").addEventListener("click", runPhase3Live);
      document.getElementById("gemModal").addEventListener("click", (ev) => {
        if (ev.target === document.getElementById("gemModal")) closeGemBoard();
      });
      document.getElementById("composerForm").addEventListener("submit", (ev) => {
        ev.preventDefault();
        sendChat();
      });
      document.getElementById("rememberForm").addEventListener("submit", (ev) => {
        ev.preventDefault();
        quickRemember();
      });
      document.getElementById("relayForm").addEventListener("submit", (ev) => {
        ev.preventDefault();
        quickRelay();
      });
      document.querySelectorAll("#presetChips .chip[data-preset]").forEach((chip) => {
        chip.addEventListener("click", () => sendPreset(chip.getAttribute("data-preset") || ""));
      });
    }

    async function boot() {
      bindUiEvents();
      const resp = await fetch("/api/status");
      const st = await resp.json();
      currentGear = st.default_gear || "gear1";
      document.getElementById("btnGear1").classList.toggle("active", currentGear === "gear1");
      document.getElementById("btnGear2").classList.toggle("active", currentGear === "gear2");
      document.getElementById("subBanner").textContent =
        `Eliza-GEM (${st.rule_count} Rules · ${st.indexed_sources} Docs · ${st.default_gear.toUpperCase()}) · Not a Clone of Zoe · sentience_claimed=False`;
      updateLlmBadge(st.local_llm_probe);
      if (st.memory_snapshot) renderMemory(st.memory_snapshot);
      loadPhase3Status();
      bindCymaticsPad();
      addMessage(
        "zoe",
        "Hey Nicholas! Welcome to Eliza-GEM -- our local offline Glass-Box Workbench & Shared Lab Notebook (NOT a copy of Zoe, 0 cloud tokens).\nTalk freely, ask about anything in the Zoe monorepo, say `relay <note>` to pin thoughts for Zoe, drag the Chladni plate or click Evolve Jam, or inspect diagnostics below.",
        {mode: "eliza_reflect", gear_used: currentGear}
      );
      let savedReactions = Array.isArray(st.adc12_reactions) ? st.adc12_reactions : [];
      if (savedReactions.length === 0) {
        try {
          const rResp = await fetch("/api/adc12/react");
          if (rResp.ok) {
            const rDoc = await rResp.json();
            if (Array.isArray(rDoc.reactions)) savedReactions = rDoc.reactions;
          }
        } catch (_e) {}
      }
      if (savedReactions.length === 0) {
        savedReactions = loadLocalAdc12Reactions();
      } else {
        for (const r of savedReactions) saveLocalAdc12Reaction(r);
      }
      if (savedReactions.length > 0) {
        const lastChipsEl = document.querySelector("#messages .msg:last-child .react-chips");
        if (lastChipsEl) {
          for (const r of savedReactions.slice(-12)) {
            lastChipsEl.appendChild(makeReactChip(r, "var(--gold)"));
          }
        }
      }
      drawCymatics();
    }
    boot();
  </script>
</body>
</html>
"""


# Enforce CONSTITUTION.md loopback-only binding for the local studio server
def _assert_loopback_host(host: str) -> str:
    clean = str(host or "127.0.0.1").strip()
    if clean not in ALLOWED_BIND_HOSTS:
        raise ValueError(f"CONSTITUTION.md boundary: Zoe-ELIZA HTTP studio only binds loopback hosts, got {clean!r}")
    return clean


# ThreadingHTTPServer carrying immutable server context for module-level ElizaHandler
class _ElizaHTTPServer(ThreadingHTTPServer):
    def __init__(
        self,
        server_address: Tuple[str, int],
        handler_cls: type[BaseHTTPRequestHandler],
        context: _ServerContext,
    ) -> None:
        # Attach shared context before socket binding begins
        self.context = context
        super().__init__(server_address, handler_cls)


# Module-level HTTP request handler delegating routes to _eliza_routes
class ElizaHandler(BaseHTTPRequestHandler):
    server: _ElizaHTTPServer

    # Suppress default stderr HTTP access logging during interactive/test runs
    def log_message(self, format: str, *args: object) -> None:
        return

    # Send raw bytes with Content-Type, Content-Length, and optional headers
    def send_bytes(
        self,
        code: int,
        content_type: str,
        payload: bytes,
        *,
        no_store: bool = True,
        extra_headers: Dict[str, str] | None = None,
    ) -> None:
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        # Emit optional route-specific headers such as Content-Disposition or X-Zoe-*
        if extra_headers:
            for key, val in extra_headers.items():
                self.send_header(key, val)
        self.send_header("Content-Length", str(len(payload)))
        # Disable caching for dynamic JSON, SVG, and interactive workbench pages
        if no_store:
            self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(payload)

    # Serialize payload as strict UTF-8 JSON without NaN/Infinity
    def send_json(
        self,
        code: int,
        payload: Dict[str, Any],
        *,
        extra_headers: Dict[str, str] | None = None,
    ) -> None:
        raw = json.dumps(payload, ensure_ascii=False, allow_nan=False).encode("utf-8")
        self.send_bytes(code, "application/json; charset=utf-8", raw, no_store=True, extra_headers=extra_headers)

    # Stream a file with Accept-Ranges and HTTP 206 Partial Content support (supports HEAD)
    def send_file_range(
        self,
        file_path: Path,
        content_type: str,
        *,
        head_only: bool = False,
    ) -> None:
        range_hdr = str(self.headers.get("Range") or "").strip()
        with file_path.open("rb") as fh:
            size = os.fstat(fh.fileno()).st_size
            start = 0
            end = size - 1
            status = 200
            if range_hdr:
                m = re.match(r"^bytes=(\d*)-(\d*)$", range_hdr)
                if not m or (not m.group(1) and not m.group(2)) or size == 0:
                    self.send_response(416)
                    self.send_header("Accept-Ranges", "bytes")
                    self.send_header("Content-Range", f"bytes */{size}")
                    self.send_header("Content-Length", "0")
                    self.send_header("Cache-Control", "no-store")
                    self.end_headers()
                    return
                if m.group(1) and m.group(2):
                    start = int(m.group(1))
                    end = min(int(m.group(2)), size - 1)
                elif m.group(1):
                    start = int(m.group(1))
                    end = size - 1
                else:
                    suffix = int(m.group(2))
                    if suffix <= 0:
                        self.send_response(416)
                        self.send_header("Accept-Ranges", "bytes")
                        self.send_header("Content-Range", f"bytes */{size}")
                        self.send_header("Content-Length", "0")
                        self.send_header("Cache-Control", "no-store")
                        self.end_headers()
                        return
                    start = max(0, size - suffix)
                    end = size - 1
                if start < 0 or start >= size or start > end:
                    self.send_response(416)
                    self.send_header("Accept-Ranges", "bytes")
                    self.send_header("Content-Range", f"bytes */{size}")
                    self.send_header("Content-Length", "0")
                    self.send_header("Cache-Control", "no-store")
                    self.end_headers()
                    return
                status = 206

            length = max(0, (end - start + 1) if size > 0 else 0)
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Accept-Ranges", "bytes")
            if status == 206:
                self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
            self.send_header("Content-Length", str(length))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            if head_only or length == 0:
                return
            fh.seek(start)
            remaining = length
            while remaining > 0:
                chunk = fh.read(min(65536, remaining))
                if not chunk:
                    break
                self.wfile.write(chunk)
                remaining -= len(chunk)

    # Begin an HTTP Server-Sent Events (SSE) response stream
    def begin_sse(self, code: int = 200) -> None:
        self.send_response(code)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.flush()

    # Emit one formatted SSE event frame with strict UTF-8 JSON payload
    def send_sse_event(self, event: str, payload: Dict[str, Any]) -> None:
        data = json.dumps(payload, ensure_ascii=False, allow_nan=False)
        frame = f"event: {event}\ndata: {data}\n\n".encode("utf-8")
        self.wfile.write(frame)
        self.wfile.flush()

    # Parse bounded JSON object request body (default max 512 KiB)
    def read_json(self, *, max_bytes: int = 524_288) -> Dict[str, Any]:
        length = int(self.headers.get("Content-Length", "0") or "0")
        if length < 0:
            raise ValueError("invalid Content-Length")
        # Enforce strict request payload limit (default 512 KiB)
        if length > max_bytes:
            raise ValueError("request body too large")
        raw = self.rfile.read(length) if length > 0 else b"{}"
        doc = json.loads(raw.decode("utf-8"))
        if not isinstance(doc, dict):
            raise ValueError("JSON body must be an object")
        return doc

    # Dispatch GET requests through declarative _eliza_routes tables
    def do_GET(self) -> None:
        dispatch_get(self, self.server.context, urlparse(self.path).path)

    # Dispatch HEAD requests through declarative _eliza_routes tables
    def do_HEAD(self) -> None:
        dispatch_head(self, self.server.context, urlparse(self.path).path)

    # Dispatch POST requests through declarative _eliza_routes tables
    def do_POST(self) -> None:
        dispatch_post(self, self.server.context, urlparse(self.path).path)


# Build the loopback ThreadingHTTPServer bound to a single ZoeElizaEngine instance
def create_server(
    zoe_root: str | Path | None = None,
    state_dir: str | Path | None = None,
    *,
    host: str = "127.0.0.1",
    port: int = 8765,
    default_gear: str | None = None,
) -> Tuple[ThreadingHTTPServer, Any, threading.RLock]:
    """Create the loopback ThreadingHTTPServer bound to a single ZoeElizaEngine instance."""
    root = _ensure_autonomy()
    resolved_root = Path(zoe_root or root).expanduser().resolve()
    from zoe_autonomy.zoe_eliza import ZoeElizaEngine

    # Validate loopback binding before instantiating engine or socket
    bind_host = _assert_loopback_host(host)
    engine = ZoeElizaEngine(resolved_root, state_dir=state_dir, default_gear=default_gear)
    lock = threading.RLock()
    avatar_path = _resolve_avatar_path(resolved_root)
    # Package dependencies into an immutable context passed to _ElizaHTTPServer
    ctx = _ServerContext(
        zoe_root=resolved_root,
        engine=engine,
        lock=lock,
        avatar_path=avatar_path,
        index_html=INDEX_HTML,
        synthesize_wav_fn=synthesize_wav_bytes,
    )
    server = _ElizaHTTPServer((bind_host, int(port)), ElizaHandler, ctx)
    return server, engine, lock


# Attempt to launch local browser tab without blocking server startup
def _maybe_open_browser(url: str) -> None:
    for cmd in (["/snap/bin/brave", url], ["xdg-open", url]):
        if Path(cmd[0]).exists() or subprocess.run(["which", cmd[0]], capture_output=True).returncode == 0:
            try:
                subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
                return
            except OSError:
                continue


# Play synthesized WAV reply over the first available local ALSA/Pulse/PipeWire player
def _speak_local(text: str, action: str = "speak") -> None:
    wav_bytes = synthesize_wav_bytes(text, action=action)
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tf:
        tf.write(wav_bytes)
        wav_path = tf.name
    try:
        for player in ("pw-play", "paplay", "aplay"):
            if subprocess.run(["which", player], capture_output=True).returncode == 0:
                subprocess.run([player, wav_path], check=False)
                break
    finally:
        # Always remove temporary WAV artifact after playback
        Path(wav_path).unlink(missing_ok=True)


# Configure subcommand-specific CLI options on an argparse subparser
def _configure_subparser(name: str, sp: argparse.ArgumentParser) -> None:
    sp.add_argument("--zoe-root", help="Zoe monorepo root; default ZOE_ROOT")
    sp.add_argument("--state", help="Persistent state directory; default ~/.zoe/eliza")
    if name == "serve":
        sp.add_argument("--host", default="127.0.0.1")
        sp.add_argument("--port", type=int, default=8765)
        sp.add_argument("--gear", choices=("gear1", "gear2"), default=None)
        sp.add_argument("--no-open", action="store_true")
    elif name == "cli":
        sp.add_argument("--gear", choices=("gear1", "gear2"), default="gear1")
        sp.add_argument("--speak", action="store_true")
    elif name == "ask":
        sp.add_argument("prompt", nargs="+")
        sp.add_argument("--gear", choices=("gear1", "gear2"), default="gear1")
        sp.add_argument("--json", action="store_true")


# Build CLI argument parser supporting serve, cli, ask, and status subcommands
def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="zoe eliza",
        description="Zoe-ELIZA x GEM: Two-Gear Zero-Token Glass-Box Conversational Atelier",
    )
    sub = p.add_subparsers(dest="subcommand")
    for name in ("serve", "cli", "ask", "status"):
        _configure_subparser(name, sub.add_parser(name))

    # Root-level flags so bare `zoe eliza` launches serve cleanly
    p.add_argument("--zoe-root", help=argparse.SUPPRESS)
    p.add_argument("--state", help=argparse.SUPPRESS)
    p.add_argument("--host", default="127.0.0.1", help=argparse.SUPPRESS)
    p.add_argument("--port", type=int, default=8765, help=argparse.SUPPRESS)
    p.add_argument("--gear", choices=("gear1", "gear2"), default=None, help=argparse.SUPPRESS)
    p.add_argument("--no-open", action="store_true", help=argparse.SUPPRESS)
    return p


# Execute the `status` CLI subcommand
def _cmd_status(args: argparse.Namespace, zoe_root: Path) -> int:
    from zoe_autonomy.zoe_eliza import ZoeElizaEngine

    engine = ZoeElizaEngine(zoe_root, state_dir=args.state)
    print(json.dumps(engine.status(), indent=2, sort_keys=True))
    return 0


# Execute the `ask` CLI subcommand for a single prompt
def _cmd_ask(args: argparse.Namespace, zoe_root: Path) -> int:
    from zoe_autonomy.zoe_eliza import ZoeElizaEngine

    engine = ZoeElizaEngine(zoe_root, state_dir=args.state, default_gear=args.gear)
    res = engine.respond(" ".join(args.prompt), gear=args.gear)
    if args.json:
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return 0
    tr = res["eliza_trace"]
    mc = res["metacognition"]
    print(f"Zoe [{res['gear_used']} · {res['mode']} · rule={tr['matched_rule_id']} · A_tau={mc['a_tau']} · 0 tokens]:")
    print(res["reply"])
    return 0


# Run and display one interactive REPL turn with optional voice playback
def _print_cli_turn(engine: Any, line: str, *, gear: str | None, speak: bool) -> None:
    res = engine.respond(line, gear=gear)
    tr = res["eliza_trace"]
    mc = res["metacognition"]
    cym = res["cymatics"]
    print(f"Zoe [{res['mode']} | rule={tr['matched_rule_id']} | A_0.08={mc['a_tau']} | /{cym['dominant_phoneme']}/{tuple(cym['modes'])}]:")
    print(res["reply"])
    if speak:
        hint = res.get("voice_hint") or {"action": "speak", "text": res["reply"]}
        _speak_local(hint.get("text", res["reply"]), action=hint.get("action", "speak"))


# Execute the interactive `cli` REPL subcommand
def _cmd_cli(args: argparse.Namespace, zoe_root: Path) -> int:
    from zoe_autonomy.zoe_eliza import ZoeElizaEngine

    engine = ZoeElizaEngine(zoe_root, state_dir=args.state, default_gear=args.gear)
    print("Zoe-ELIZA x GEM (0 cloud tokens · Glass-Box mode). Type 'quit' to exit.")
    while True:
        try:
            line = input("you> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if not line:
            continue
        if line.lower() in {"quit", "exit", "bye"}:
            print("Zoe: Session saved cleanly to SHA-256 memory. See you soon, Research Partner.")
            break
        _print_cli_turn(engine, line, gear=args.gear, speak=bool(args.speak))
    return 0


# Execute the `serve` HTTP atelier subcommand
def _cmd_serve(args: argparse.Namespace, zoe_root: Path) -> int:
    server, _engine, _lock = create_server(
        zoe_root,
        state_dir=args.state,
        host=args.host,
        port=args.port,
        default_gear=args.gear,
    )
    actual_port = server.server_address[1]
    url = f"http://{args.host}:{actual_port}"
    print(f"Zoe-ELIZA x GEM Atelier serving at {url} (0 cloud tokens · Ctrl+C to stop)")
    if not args.no_open:
        _maybe_open_browser(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


# Declarative CLI subcommand dispatch table
_CLI_HANDLERS: Dict[str, Callable[[argparse.Namespace, Path], int]] = {
    "status": _cmd_status,
    "ask": _cmd_ask,
    "cli": _cmd_cli,
    "serve": _cmd_serve,
}


# CLI entrypoint dispatching serve, cli, ask, or status
def main(argv=None) -> int:
    root = _ensure_autonomy()
    args = build_parser().parse_args(argv)
    zoe_root = Path(args.zoe_root or os.environ.get("ZOE_ROOT") or root).expanduser().resolve()
    cmd = args.subcommand or "serve"
    handler_fn = _CLI_HANDLERS.get(cmd, _cmd_serve)
    return handler_fn(args, zoe_root)


if __name__ == "__main__":
    raise SystemExit(main())
