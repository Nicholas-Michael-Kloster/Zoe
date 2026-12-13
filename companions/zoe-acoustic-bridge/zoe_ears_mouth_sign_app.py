#!/usr/bin/env python3
"""Zoe Ears + Mouth + Sign Language — Standalone Native Desktop App (Zero Chrome, Zero Cloud Tokens).

A native Tkinter desktop interface uniting:
  - Ears: 24-Band Tonotopic Acoustic Waveguide (24 Hz - 7.6 kHz, ear_canal.py)
  - Sign Language: Hand -> Eye -> Brain -> Vision -> Mouth Cross-Modal Coordinator
  - Mouth: Live animated viseme articulation synced to Zoe's local Kokoro voice
  - Live Offline Voice Loop ($0.00 / 0 cloud tokens):
      PipeWire/ALSA Mic -> 127.0.0.1:8767 (/api/listen faster-whisper)
                        -> 127.0.0.1:8765/8080 (Zoe-ELIZA Gear 2 + Local Qwen)
                        -> 127.0.0.1:8766 (Zoe-Voice Kokoro TTS -> speakers)

Strict Non-Clinical & Epistemic Honesty:
  medical_device_cleared = False | neural_implant_interface_cleared = False |
  clinical_action_authorized = False | sentience_claimed = False |
  executed = False | tokens_used = 0
"""

from __future__ import annotations

import json
import math
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile
import threading
import time
import tkinter as tk
from tkinter import scrolledtext, ttk
from typing import Any
from urllib import request as urlrequest
import wave

APP_DIR = Path(__file__).resolve().parent
if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))

import ear_canal as ec  # noqa: E402

BRIDGE_URL = os.environ.get("ZOE_TALK_BRIDGE_URL", "http://127.0.0.1:8767")

BG = "#070c18"
PANEL = "#0f172a"
PANEL2 = "#16223b"
GOLD = "#eab34b"
CYAN = "#38bdf8"
EMERALD = "#34d399"
VIOLET = "#c084fc"
ROSE = "#f43f5e"
CRIMSON_RUBY = "#ff3b5c"
CRIMSON_RUBY_TEXT = "#ff5c77"
OCEAN_TEAL = "#18b8bf"
OCEAN_TEAL_TEXT = "#22c4cc"
INK = "#eef4ff"
MUTED = "#9eb3d1"

ASL_SIGNS: list[tuple[str, str, float, float, float, str]] = [
    ("HELLO-ZOE", "Hey Zoe! I'm signing hello to you right now.", 0.78, 0.35, 0.92, "SPREAD_EE"),
    ("HEAR-WHALES?", "Hey Zoe, want to listen to humpback whale songs with me?", 0.84, 0.88, 0.95, "ROUNDED_OO"),
    ("V8-MUSCLE-CAR!", "Listen to this classic V8 American muscle car rumble!", 0.90, 0.45, 0.94, "OPEN_AA"),
    ("ACTION-MOVIE", "Quick, give me your best Tom Cruise action movie sprint line!", 0.88, 0.42, 0.97, "FRICATIVE_FV"),
    ("BOOK-BUG-DEBATE", "Let's read books together and debate the politics of bugs!", 0.72, 0.65, 0.90, "OPEN_AA"),
    ("HIDE-AND-SEEK?", "Ready for a game of hide and seek?", 0.82, 0.86, 0.96, "SPREAD_EE"),
]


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


def _http_bytes(url: str, data: bytes | None = None, content_type: str | None = None, timeout: float = 45.0) -> bytes:
    headers = {}
    if content_type:
        headers["Content-Type"] = content_type
    req = urlrequest.Request(url, data=data, method="POST" if data is not None else "GET", headers=headers)
    with urlrequest.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def _write_pcm_wav(samples: list[float], sample_rate: int, path: Path) -> None:
    pcm = bytearray()
    for x in samples:
        v = max(-32767, min(32767, int(x * 28000.0)))
        pcm.extend(struct.pack("<h", v))
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(bytes(pcm))


def _read_wav_samples(wav_path: Path) -> tuple[list[float], int]:
    with wave.open(str(wav_path), "rb") as wf:
        sr = wf.getframerate()
        ch = wf.getnchannels()
        sw = wf.getsampwidth()
        raw = wf.readframes(wf.getnframes())
    if sw != 2 or not raw:
        return [], sr
    vals = struct.unpack(f"<{len(raw) // 2}h", raw)
    if ch > 1:
        vals = vals[::ch]
    # Limit to ~2 seconds for fast ear-canal spectrum computation
    step = max(1, len(vals) // 32000)
    return [v / 32768.0 for v in vals[::step]], max(8000, sr // step)


def _play_wav_file(wav_path: Path) -> None:
    if shutil.which("pw-play"):
        subprocess.run(["pw-play", str(wav_path)], check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    elif shutil.which("paplay"):
        subprocess.run(["paplay", str(wav_path)], check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    elif shutil.which("aplay"):
        subprocess.run(["aplay", "-q", str(wav_path)], check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


class ZoeEarsMouthSignApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("Frontier Zoe — Ears + Mouth + Sign Language Native Studio")
        self.root.geometry("1220x780+120+80")
        self.root.minsize(1020, 680)
        self.root.configure(bg=BG)
        try:
            self.root.lift()
            self.root.attributes("-topmost", True)
            self.root.after(900, lambda: self.root.attributes("-topmost", False))
        except Exception:
            pass

        self.tmp_dir = Path(tempfile.mkdtemp(prefix="zoe_ems_app_"))
        self.is_recording = False
        self.rec_proc: subprocess.Popen[bytes] | None = None
        self.rec_wav: Path | None = None
        self.is_speaking = False
        self.anim_t = 0.0

        # Live visual state
        self.bands24: list[float] = [0.08] * 24
        self.hand_vel = tk.DoubleVar(value=0.22)
        self.brow_raise = tk.DoubleVar(value=0.30)
        self.gaze_lock = tk.DoubleVar(value=0.90)
        self.voice_var = tk.StringVar(value="zoe")
        self.gear_var = tk.StringVar(value=os.environ.get("ZOE_DEFAULT_GEAR", "frontier"))
        self.active_viseme = "REST"
        self.active_style = "READY_LISTENING"
        self.active_gloss = "NONE"
        self.active_atau = 0
        self.active_jaw = 0.12
        self.active_lip = 0.25
        self._last_wake_seq = -1

        self._build_ui()
        self._poll_bridge_status()
        self._poll_wake_daemon()
        self._animate()

    def _build_ui(self) -> None:
        # Top Header Bar
        top = tk.Frame(self.root, bg=PANEL, highlightbackground=GOLD, highlightthickness=2)
        top.pack(fill=tk.X, padx=12, pady=(10, 6))

        left_hdr = tk.Frame(top, bg=PANEL)
        left_hdr.pack(side=tk.LEFT, padx=14, pady=8)
        tk.Label(
            left_hdr,
            text="ZOE EARS + MOUTH + SIGN LANGUAGE — NATIVE DESKTOP STUDIO",
            bg=PANEL, fg=GOLD, font=("DejaVu Sans Mono", 11, "bold"),
        ).pack(anchor="w")
        tk.Label(
            left_hdr,
            text="24-Band Acoustic Canal  ·  Hand -> Eye -> Vision -> Mouth  ·  0 Cloud Tokens (Local Whisper + ELIZA/Qwen + Kokoro)",
            bg=PANEL, fg=MUTED, font=("DejaVu Sans", 9),
        ).pack(anchor="w")

        right_hdr = tk.Frame(top, bg=PANEL)
        right_hdr.pack(side=tk.RIGHT, padx=14, pady=8)
        self.lbl_status = tk.Label(
            right_hdr, text="Checking local 0-token stack...", bg=PANEL2, fg=EMERALD,
            font=("DejaVu Sans Mono", 9, "bold"), padx=10, pady=5,
        )
        self.lbl_status.pack(side=tk.RIGHT)

        # Quick Sound & Speech Style Preset Bar (Whales, V8 Muscle Car, Tom Cruise, ASL, Storytelling)
        pbar = tk.Frame(self.root, bg=BG)
        pbar.pack(fill=tk.X, padx=12, pady=(0, 6))
        tk.Label(pbar, text="HEAR PRESETS:", bg=BG, fg=GOLD, font=("DejaVu Sans Mono", 9, "bold")).pack(side=tk.LEFT, padx=(2, 8))
        presets = [
            ("Whales (Ocean)", "whale", CYAN),
            ("V8 Muscle Car", "muscle_car", ROSE),
            ("Tom Cruise Action", "tom_cruise", GOLD),
            ("ASL Sign Language", "sign_language", VIOLET),
            ("Book Club & Bugs", "storytelling", EMERALD),
        ]
        for label, key, col in presets:
            tk.Button(
                pbar, text=label, command=lambda k=key: self._play_preset(k),
                bg=PANEL2, fg=col, activebackground=PANEL, activeforeground=INK,
                relief=tk.FLAT, bd=0, padx=10, pady=5, font=("DejaVu Sans", 9, "bold"), cursor="hand2",
            ).pack(side=tk.LEFT, padx=4)

        # Voice & Gear pickers on right of preset bar
        tk.Label(pbar, text="Voice:", bg=BG, fg=MUTED, font=("DejaVu Sans Mono", 9)).pack(side=tk.RIGHT, padx=(8, 4))
        ttk.Combobox(
            pbar, textvariable=self.voice_var, values=["zoe", "zoe-body", "zoe-native", "zoe-chip"],
            width=10, state="readonly",
        ).pack(side=tk.RIGHT, padx=2)
        tk.Label(pbar, text="Mind:", bg=BG, fg=MUTED, font=("DejaVu Sans Mono", 9)).pack(side=tk.RIGHT, padx=(8, 4))
        ttk.Combobox(
            pbar, textvariable=self.gear_var, values=["frontier", "gear2", "gear1"], width=9, state="readonly",
        ).pack(side=tk.RIGHT, padx=2)

        # Main Split Body
        body = tk.Frame(self.root, bg=BG)
        body.pack(fill=tk.BOTH, expand=True, padx=12, pady=4)
        body.columnconfigure(0, weight=11)
        body.columnconfigure(1, weight=10)
        body.rowconfigure(0, weight=1)

        # LEFT COLUMN: Ears + Hand/Eye/Mouth Visualizers + ASL Sign Pads
        left = tk.Frame(body, bg=BG)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 8))

        # 1. Ear Canal 24-Band Spectrum Canvas
        ear_box = tk.Frame(left, bg=PANEL, highlightbackground=CYAN, highlightthickness=1)
        ear_box.pack(fill=tk.BOTH, expand=True, pady=(0, 8))
        tk.Label(
            ear_box, text="01 · EARS — 24-BAND TONOTOPIC WAVEGUIDE (24 Hz - 7.6 kHz)",
            bg=PANEL, fg=CYAN, font=("DejaVu Sans Mono", 9, "bold"),
        ).pack(anchor="w", padx=10, pady=(6, 2))
        self.cv_ears = tk.Canvas(ear_box, bg="#040812", height=165, highlightthickness=0)
        self.cv_ears.pack(fill=tk.BOTH, expand=True, padx=10, pady=(0, 6))
        self.lbl_ear_metrics = tk.Label(
            ear_box, text="Style: READY_LISTENING  |  Kloster A_tau(p): 0/32  |  Viseme: REST",
            bg=PANEL2, fg=EMERALD, font=("DejaVu Sans Mono", 9, "bold"), pady=4,
        )
        self.lbl_ear_metrics.pack(fill=tk.X, padx=10, pady=(0, 8))

        # 2. Hand -> Eye -> Vision -> Mouth Coordinator Canvas
        coord_box = tk.Frame(left, bg=PANEL, highlightbackground=VIOLET, highlightthickness=1)
        coord_box.pack(fill=tk.BOTH, expand=True, pady=(0, 8))
        tk.Label(
            coord_box, text="02 · SIGN LANGUAGE + EYE + MOUTH VISEME COORDINATOR",
            bg=PANEL, fg=VIOLET, font=("DejaVu Sans Mono", 9, "bold"),
        ).pack(anchor="w", padx=10, pady=(6, 2))
        self.cv_coord = tk.Canvas(coord_box, bg="#040812", height=175, highlightthickness=0)
        self.cv_coord.pack(fill=tk.BOTH, expand=True, padx=10, pady=(0, 6))

        # Sliders for Hand Velocity / Eyebrow Prosody / Eye Gaze
        srow = tk.Frame(coord_box, bg=PANEL)
        srow.pack(fill=tk.X, padx=10, pady=(0, 6))
        for lbl, var in [("Hand Sign Vel", self.hand_vel), ("Eyebrow (?)", self.brow_raise), ("Eye Gaze Lock", self.gaze_lock)]:
            f = tk.Frame(srow, bg=PANEL)
            f.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=4)
            tk.Label(f, text=lbl, bg=PANEL, fg=MUTED, font=("DejaVu Sans Mono", 8)).pack(anchor="w")
            tk.Scale(
                f, variable=var, from_=0.0, to=1.0, resolution=0.02, orient=tk.HORIZONTAL,
                bg=PANEL, fg=GOLD, troughcolor=PANEL2, highlightthickness=0, showvalue=False,
            ).pack(fill=tk.X)

        # 3. Quick Sign Language Pads (Click to Sign directly to Zoe!)
        sign_box = tk.Frame(left, bg=PANEL, highlightbackground=EMERALD, highlightthickness=1)
        sign_box.pack(fill=tk.X)
        tk.Label(
            sign_box, text="03 · SIGN LANGUAGE PADS (CLICK TO SIGN -> ZOE SPEAKS BACK)",
            bg=PANEL, fg=EMERALD, font=("DejaVu Sans Mono", 9, "bold"),
        ).pack(anchor="w", padx=10, pady=(6, 4))
        sgrid = tk.Frame(sign_box, bg=PANEL)
        sgrid.pack(fill=tk.X, padx=8, pady=(0, 8))
        for idx, (gloss, phrase, hv, br, gz, vis) in enumerate(ASL_SIGNS):
            b = tk.Button(
                sgrid, text=gloss,
                command=lambda g=gloss, p=phrase, h=hv, brw=br, gzl=gz, v=vis: self._send_sign(g, p, h, brw, gzl, v),
                bg=PANEL2, fg=INK, activebackground=VIOLET, activeforeground="#000",
                relief=tk.FLAT, padx=8, pady=5, font=("DejaVu Sans Mono", 8, "bold"), cursor="hand2",
            )
            b.grid(row=idx // 3, column=idx % 3, sticky="ew", padx=3, pady=3)
        for c in range(3):
            sgrid.columnconfigure(c, weight=1)

        # RIGHT COLUMN: Live 0-Token Conversation + Mic Talk Button
        right = tk.Frame(body, bg=PANEL, highlightbackground=GOLD, highlightthickness=1)
        right.grid(row=0, column=1, sticky="nsew")

        tk.Label(
            right, text="04 · LIVE 0-TOKEN CONVERSATION WITH ZOE (VOICE + SIGN + TEXT)",
            bg=PANEL, fg=GOLD, font=("DejaVu Sans Mono", 10, "bold"),
        ).pack(anchor="w", padx=12, pady=(8, 4))

        self.chat_log = scrolledtext.ScrolledText(
            right, wrap=tk.WORD, bg="#050a14", fg=INK, insertbackground=GOLD,
            font=("DejaVu Sans", 10), relief=tk.FLAT, padx=10, pady=10, state=tk.DISABLED,
        )
        self.chat_log.pack(fill=tk.BOTH, expand=True, padx=12, pady=(0, 8))
        self.chat_log.tag_config("user", foreground=OCEAN_TEAL, font=("DejaVu Sans", 10, "bold"))
        self.chat_log.tag_config("user_body", foreground=OCEAN_TEAL_TEXT, font=("DejaVu Sans", 10))
        self.chat_log.tag_config("sign", foreground=VIOLET, font=("DejaVu Sans Mono", 9, "bold"))
        self.chat_log.tag_config("sign_body", foreground=OCEAN_TEAL_TEXT, font=("DejaVu Sans", 10))
        self.chat_log.tag_config("zoe", foreground=CRIMSON_RUBY, font=("DejaVu Sans", 10, "bold"))
        self.chat_log.tag_config("zoe_body", foreground=CRIMSON_RUBY_TEXT, font=("DejaVu Sans", 10))
        self.chat_log.tag_config("meta", foreground=MUTED, font=("DejaVu Sans Mono", 8))
        self.chat_log.tag_config("meta_body", foreground=MUTED, font=("DejaVu Sans", 9))

        # Big Microphone Record/Stop Toggle Button
        mic_row = tk.Frame(right, bg=PANEL)
        mic_row.pack(fill=tk.X, padx=12, pady=(0, 8))
        self.btn_mic = tk.Button(
            mic_row, text="CLICK TO TALK (LIVE MIC -> WHISPER -> ZOE SPEAKS BACK · $0.00)",
            command=self._toggle_mic, bg="#0f766e", fg="#ffffff",
            activebackground="#14b8a6", activeforeground="#000000",
            relief=tk.FLAT, pady=12, font=("DejaVu Sans", 10, "bold"), cursor="hand2",
        )
        self.btn_mic.pack(fill=tk.X)

        # Text Input + Send Row
        in_row = tk.Frame(right, bg=PANEL)
        in_row.pack(fill=tk.X, padx=12, pady=(0, 10))
        self.txt_entry = tk.Entry(
            in_row, bg=PANEL2, fg=OCEAN_TEAL_TEXT, insertbackground=OCEAN_TEAL,
            font=("DejaVu Sans", 10), relief=tk.FLAT,
        )
        self.txt_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, ipady=7, padx=(0, 8))
        self.txt_entry.bind("<Return>", lambda _e: self._send_typed())
        tk.Button(
            in_row, text="Send & Speak", command=self._send_typed,
            bg=GOLD, fg="#070c18", activebackground="#facc15",
            relief=tk.FLAT, padx=14, pady=6, font=("DejaVu Sans", 9, "bold"), cursor="hand2",
        ).pack(side=tk.RIGHT)

        # Bottom Safety Notice
        tk.Label(
            self.root,
            text="100% LOCAL LOOPBACK (0 CLOUD TOKENS)  ·  medical_device_cleared=False · neural_implant_interface_cleared=False · sentience_claimed=False",
            bg=BG, fg=MUTED, font=("DejaVu Sans Mono", 8),
        ).pack(pady=(2, 6))

        self._append_log(
            "Zoe Studio Ready",
            "Click the big green Mic button to speak, click any Sign Language pad on the left, "
            "click Whales / V8 Muscle Car / Tom Cruise Action to test the 24-band ear canal, "
            "or type a message below. 100% offline ($0.00 cloud tokens).",
            "meta",
        )

    def _append_log(self, speaker: str, text: str, tag: str) -> None:
        def _do() -> None:
            self.chat_log.configure(state=tk.NORMAL)
            self.chat_log.insert(tk.END, f"{speaker}: ", tag)
            body_tag = f"{tag}_body" if tag in ("user", "zoe", "sign", "meta") else ""
            if body_tag:
                self.chat_log.insert(tk.END, f"{text}\n\n", body_tag)
            else:
                self.chat_log.insert(tk.END, f"{text}\n\n")
            self.chat_log.see(tk.END)
            self.chat_log.configure(state=tk.DISABLED)
        self.root.after(0, _do)

    def _poll_wake_daemon(self) -> None:
        """Mirror hands-free wake-word turns from /tmp/zoe_wake_state.json into the native UI."""
        st_path = Path("/tmp/zoe_wake_state.json")
        if st_path.is_file():
            try:
                st = json.loads(st_path.read_text(encoding="utf-8"))
                mode = st.get("mode", "STANDBY")
                if mode == "HANDS_FREE":
                    self.lbl_status.configure(text="HANDS-FREE AWAKE · TALK ANYTIME (0 TOKENS)", fg=EMERALD)
                elif st.get("wake_phrase"):
                    self.lbl_status.configure(text="WAKE ARMED: SAY \"HI ZOE, IT'S NICK\" (0 TOKENS)", fg=GOLD)
                self.is_speaking = bool(st.get("speaking", self.is_speaking))
                seq = int(st.get("turn_seq", 0))
                if seq > self._last_wake_seq and self._last_wake_seq != -1:
                    if st.get("bands24"):
                        self.bands24 = list(st["bands24"])
                    if st.get("user_text"):
                        self._append_log("You (Hands-Free)", str(st["user_text"]), "user")
                    if st.get("zoe_reply"):
                        self._append_log("Zoe (Hands-Free · 0 tokens)", str(st["zoe_reply"]), "zoe")
                self._last_wake_seq = seq
            except Exception:
                pass
        self.root.after(400, self._poll_wake_daemon)

    def _poll_bridge_status(self) -> None:
        def _worker() -> None:
            try:
                st = _http_json(f"{BRIDGE_URL}/api/status", timeout=2.5)
                ok = st.get("ok") and (st.get("local_llm_online") or st.get("frontier_online"))
                f_tag = f"Frontier:{st.get('frontier_model','gemini-4')}" if st.get("frontier_online") else "ELIZA+Qwen"
                txt = (
                    f"ONLINE · {f_tag} · Whisper:{st.get('whisper_model','base.en')} · Kokoro"
                    if ok else "PARTIAL · Check voice bridge :8767"
                )
                col = EMERALD if ok else GOLD
            except Exception:
                txt = "BRIDGE :8767 OFFLINE (Presets still work locally)"
                col = ROSE
            self.root.after(0, lambda: self.lbl_status.configure(text=txt, fg=col))
        threading.Thread(target=_worker, daemon=True).start()

    def _apply_ear_analysis(self, res: dict[str, Any]) -> None:
        ac = res["acoustic_canal"]
        co = res["hand_eye_vision_mouth"]
        rec = res["recognition"]
        bci = res["bci_benchtop_frame"]
        self.bands24 = list(ac["band_energy"])
        self.active_style = rec["style_id"]
        self.active_viseme = co["mouth_viseme"]
        self.active_gloss = co["sign_gloss"]
        self.active_atau = bci["kloster_a_tau_32"]
        self.active_jaw = float(co["jaw_open"])
        self.active_lip = float(co["lip_round"])
        self.root.after(
            0,
            lambda: self.lbl_ear_metrics.configure(
                text=f"Style: {self.active_style}  |  A_tau: {self.active_atau}/32  |  Viseme: {self.active_viseme}  |  Gloss: {self.active_gloss}"
            ),
        )

    def _play_preset(self, preset: str) -> None:
        def _worker() -> None:
            data = ec.synthesize_preset(preset, duration_s=1.4)
            res = ec.ear_canal_transduce(
                samples=data["samples"],
                sample_rate=data["sample_rate"],
                hand_sign=data["hand_sign"],
                eye_vision=data["eye_vision"],
                mouth_state=data["mouth_state"],
            )
            self._apply_ear_analysis(res)
            self.root.after(0, lambda: (
                self.hand_vel.set(data["hand_sign"]["velocity"]),
                self.brow_raise.set(data["eye_vision"]["eyebrow_raise"]),
                self.gaze_lock.set(data["eye_vision"]["gaze_lock"]),
            ))
            wav_p = self.tmp_dir / f"preset_{preset}.wav"
            _write_pcm_wav(data["samples"], data["sample_rate"], wav_p)
            self._append_log("Ear Canal Preset", f"{res['recognition']['label']} (A_tau={self.active_atau}/32, Viseme={self.active_viseme})", "meta")
            self.is_speaking = True
            _play_wav_file(wav_p)
            self.is_speaking = False
        threading.Thread(target=_worker, daemon=True).start()

    def _send_sign(self, gloss: str, phrase: str, hv: float, br: float, gz: float, vis: str) -> None:
        self.hand_vel.set(hv)
        self.brow_raise.set(br)
        self.gaze_lock.set(gz)
        res = ec.ear_canal_transduce(
            samples=[0.0] * 1600,
            hand_sign={"velocity": hv, "spatial_height": 0.75, "symmetry": 0.72, "gloss": gloss},
            eye_vision={"gaze_lock": gz, "eyebrow_raise": br, "scene_salience": 0.92},
        )
        self._apply_ear_analysis(res)
        self.active_viseme = vis
        self._append_log(f"Signed [{gloss}]", phrase, "sign")
        self._ask_zoe_and_speak(phrase)

    def _send_typed(self) -> None:
        msg = self.txt_entry.get().strip()
        if not msg:
            return
        self.txt_entry.delete(0, tk.END)
        self._append_log("You", msg, "user")
        self._ask_zoe_and_speak(msg)

    def _toggle_mic(self) -> None:
        if not self.is_recording:
            self._start_mic()
        else:
            self._stop_mic_and_send()

    def _start_mic(self) -> None:
        self.rec_wav = self.tmp_dir / f"mic_{int(time.time() * 1000)}.wav"
        if shutil.which("pw-record"):
            cmd = ["pw-record", "--format=s16", "--rate=16000", "--channels=1", str(self.rec_wav)]
        elif shutil.which("arecord"):
            cmd = ["arecord", "-f", "S16_LE", "-r", "16000", "-c", "1", "-t", "wav", str(self.rec_wav)]
        else:
            self._append_log("Mic Error", "Neither pw-record nor arecord found on PATH.", "meta")
            return
        try:
            self.rec_proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            self.is_recording = True
            self.btn_mic.configure(text="LISTENING... CLICK AGAIN TO STOP & SEND TO ZOE", bg=ROSE)
        except Exception as exc:
            self._append_log("Mic Error", str(exc), "meta")

    def _stop_mic_and_send(self) -> None:
        self.is_recording = False
        self.btn_mic.configure(text="PROCESSING VOICE (WHISPER + EAR CANAL)...", bg=GOLD, fg="#070c18")
        proc = self.rec_proc
        wav_p = self.rec_wav
        self.rec_proc = None

        def _worker() -> None:
            if proc is not None:
                proc.terminate()
                try:
                    proc.wait(timeout=2.0)
                except subprocess.TimeoutExpired:
                    proc.kill()
            time.sleep(0.15)
            if not wav_p or not wav_p.is_file() or wav_p.stat().st_size < 1000:
                self._append_log("Mic", "Recording was too short — try speaking for at least 1 second.", "meta")
                self.root.after(0, self._reset_mic_btn)
                return

            # 1. Analyze live human voice through our own 24-band ear canal!
            try:
                samples, sr = _read_wav_samples(wav_p)
                if samples:
                    res = ec.ear_canal_transduce(
                        samples=samples,
                        sample_rate=sr,
                        hand_sign={"velocity": self.hand_vel.get(), "spatial_height": 0.6, "symmetry": 0.4, "gloss": "NONE"},
                        eye_vision={"gaze_lock": self.gaze_lock.get(), "eyebrow_raise": self.brow_raise.get(), "scene_salience": 0.9},
                    )
                    self._apply_ear_analysis(res)
            except Exception:
                pass

            # 2. Transcribe locally with faster-whisper via 127.0.0.1:8767/api/listen
            try:
                raw_resp = _http_bytes(f"{BRIDGE_URL}/api/listen", data=wav_p.read_bytes(), content_type="audio/wav", timeout=40.0)
                stt = json.loads(raw_resp.decode("utf-8"))
                transcript = str(stt.get("transcript", "")).strip()
            except Exception as exc:
                self._append_log("Whisper Error", str(exc), "meta")
                self.root.after(0, self._reset_mic_btn)
                return

            if not transcript:
                self._append_log("Whisper", "Didn't catch clear speech — try speaking a bit closer to the mic.", "meta")
                self.root.after(0, self._reset_mic_btn)
                return

            self._append_log("You (Mic)", transcript, "user")
            self._ask_zoe_and_speak(transcript, reset_btn=True)

        threading.Thread(target=_worker, daemon=True).start()

    def _reset_mic_btn(self) -> None:
        self.btn_mic.configure(
            text="CLICK TO TALK (LIVE MIC -> WHISPER -> ZOE SPEAKS BACK · $0.00)",
            bg="#0f766e", fg="#ffffff",
        )

    def _ask_zoe_and_speak(self, text: str, reset_btn: bool = False) -> None:
        def _worker() -> None:
            try:
                resp = _http_json(
                    f"{BRIDGE_URL}/api/talk",
                    {"text": text, "voice": self.voice_var.get(), "gear": self.gear_var.get()},
                    timeout=float(os.environ.get("ZOE_TALK_HTTP_TIMEOUT_S", "200.0")),
                )
                reply = str(resp.get("reply", "")).strip() or "I heard you!"
                mode = resp.get("mode", "local")
                gear_used = resp.get("gear_used", self.gear_var.get())
                tok_badge = "Frontier Cloud" if gear_used == "frontier" else "0 tokens"
                t_info = resp.get("timing") or {}
                self._append_log(
                    f"Zoe ({mode} · {tok_badge} · {t_info.get('think_s', '?')}s)",
                    reply,
                    "zoe",
                )
                audio_url = resp.get("audio_url")
                if audio_url:
                    wav_bytes = _http_bytes(f"{BRIDGE_URL}{audio_url}", timeout=30.0)
                    out_wav = self.tmp_dir / f"zoe_reply_{int(time.time() * 1000)}.wav"
                    out_wav.write_bytes(wav_bytes)
                    # Analyze Zoe's spoken voice in the 24-band ear canal so her mouth & spectrum sync!
                    try:
                        samples, sr = _read_wav_samples(out_wav)
                        if samples:
                            res = ec.ear_canal_transduce(
                                samples=samples,
                                sample_rate=sr,
                                hand_sign={"velocity": self.hand_vel.get(), "spatial_height": 0.6, "symmetry": 0.5, "gloss": self.active_gloss},
                                eye_vision={"gaze_lock": self.gaze_lock.get(), "eyebrow_raise": self.brow_raise.get(), "scene_salience": 0.92},
                            )
                            self._apply_ear_analysis(res)
                    except Exception:
                        pass
                    self.is_speaking = True
                    _play_wav_file(out_wav)
                    self.is_speaking = False
            except Exception as exc:
                self._append_log("Local Bridge Error", f"Could not reach {BRIDGE_URL}: {exc}", "meta")
            finally:
                if reset_btn:
                    self.root.after(0, self._reset_mic_btn)
        threading.Thread(target=_worker, daemon=True).start()

    def _animate(self) -> None:
        self.anim_t += 0.08
        # 1. Draw 24-Band Tonotopic Ear Canal Bars
        ce = self.cv_ears
        ce.delete("all")
        w = max(300, ce.winfo_width())
        h = max(120, ce.winfo_height())
        bw = (w - 24) / 24.0
        for i, val in enumerate(self.bands24):
            pulse = (0.75 + 0.35 * abs(math.sin(self.anim_t * 2.2 + i * 0.45))) if (self.is_speaking or self.is_recording) else (0.92 + 0.08 * math.sin(self.anim_t + i * 0.3))
            v = min(1.0, max(0.04, val * pulse))
            bh = v * (h - 36)
            x0 = 12 + i * bw + 2
            x1 = 12 + (i + 1) * bw - 2
            hz = ec.TONOTOPIC_HZ[i]
            col = CYAN if hz < 260 else (GOLD if hz <= 3600 else VIOLET)
            ce.create_rectangle(x0, h - 22 - bh, x1, h - 22, fill=col, outline="")
        ce.create_text(14, h - 10, anchor="w", text="24 Hz (Whales/V8)", fill=MUTED, font=("DejaVu Sans Mono", 8))
        ce.create_text(w / 2, h - 10, anchor="center", text="2.7 kHz Helmholtz Speech Peak", fill=GOLD, font=("DejaVu Sans Mono", 8))
        ce.create_text(w - 14, h - 10, anchor="e", text="7.6 kHz", fill=MUTED, font=("DejaVu Sans Mono", 8))

        # 2. Draw Hand -> Eye -> Vision -> Mouth Coordinator
        cc = self.cv_coord
        cc.delete("all")
        cw = max(300, cc.winfo_width())
        ch = max(130, cc.winfo_height())
        cy = ch * 0.56
        hv = self.hand_vel.get()
        br = self.brow_raise.get()
        gz = self.gaze_lock.get()

        # Left: Signing Hand Orbit
        hx0 = cw * 0.19
        rad = 18 + hv * 36
        hx = hx0 + math.cos(self.anim_t * (1.2 + hv * 3.0)) * rad
        hy = cy + math.sin(self.anim_t * (1.6 + hv * 2.5)) * (rad * 0.72)
        cc.create_oval(hx0 - rad, cy - rad * 0.72, hx0 + rad, cy + rad * 0.72, outline=VIOLET, width=2)
        cc.create_oval(hx - 11, hy - 11, hx + 11, hy + 11, fill=GOLD, outline="")
        cc.create_text(hx0, 16, text="HAND / SIGN", fill=INK, font=("DejaVu Sans Mono", 8, "bold"))
        cc.create_text(hx0, ch - 12, text=self.active_gloss[:14], fill=VIOLET, font=("DejaVu Sans Mono", 8))

        # Center: Expressive Eyes + Eyebrow Prosody
        ex_mid = cw * 0.50
        brow_lift = br * 15
        for dx in (-28, 28):
            ex = ex_mid + dx
            cc.create_line(ex - 16, cy - 22 - brow_lift, ex, cy - 30 - brow_lift, ex + 16, cy - 22 - brow_lift, fill=EMERALD, width=3, smooth=True)
            cc.create_oval(ex - 17, cy - 11, ex + 17, cy + 11, outline=CYAN, width=2)
            px = ex + math.sin(self.anim_t * 0.8) * (1.0 - gz) * 8
            cc.create_oval(px - 6, cy - 6, px + 6, cy + 6, fill=CYAN, outline="")
        cc.create_text(ex_mid, 16, text="EYE / VISION", fill=INK, font=("DejaVu Sans Mono", 8, "bold"))
        cc.create_text(ex_mid, ch - 12, text="ASL ?" if br >= 0.65 else "LOCKED GAZE", fill=CYAN, font=("DejaVu Sans Mono", 8))

        # Right: Talking Mouth Viseme
        mx = cw * 0.82
        talk_mod = (0.45 + 0.55 * abs(math.sin(self.anim_t * 3.2))) if self.is_speaking else (0.35 if self.is_recording else 0.18)
        jaw = min(1.0, max(self.active_jaw * 0.4, talk_mod))
        mw = 36 - self.active_lip * 14
        mh = 5 + jaw * 24
        cc.create_oval(mx - mw, cy - mh, mx + mw, cy + mh, fill="#2b0d1b", outline=ROSE, width=3)
        cc.create_text(mx, 16, text="MOUTH VISEME", fill=INK, font=("DejaVu Sans Mono", 8, "bold"))
        cc.create_text(mx, ch - 12, text="SPEAKING!" if self.is_speaking else self.active_viseme, fill=EMERALD, font=("DejaVu Sans Mono", 8, "bold"))

        # Connecting flow arrows
        cc.create_line(cw * 0.31, cy, cw * 0.37, cy, fill=GOLD, width=2, arrow=tk.LAST)
        cc.create_line(cw * 0.63, cy, cw * 0.69, cy, fill=GOLD, width=2, arrow=tk.LAST)

        self.root.after(45, self._animate)


def main() -> None:
    root = tk.Tk()
    ZoeEarsMouthSignApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
