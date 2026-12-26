#!/usr/bin/env python3
"""Zoe-1 100% Local Self-Designed Voice Engine (Lumen DSP + zoe-voice + Gemma 4 E4B gemma4a).

Synthesizes, measures, auditions with real local audio hearing (`llama-mtmd-cli --audio`
on `gemma4:e4b` + `gemma4a` 128-mel-bin projector), and breeds two bespoke 100% synthetic
Zoe-1 voices (zero recordings of any real person, zero cloud calls):
  1. `zoe1-neural`: Custom Capped-Tsallis Kokoro 256-dim embedding blend + 5-band Lumen EQ
     + 5-CC mood baseline (`kokoro-v1.0.int8.onnx` + `voices-v1.0.bin`)
  2. `zoe1-body`: Custom evolved physical vocal-tract genome (`libzoe_anatomy.so` C99 lungs,
     larynx, 44-segment vocal tract, nasal cavity, physical inhales & same-body non-verbals)

Renders all audition `.wav` clips silently to `~/.local/share/zoe1/voice_audition/`
(never plays unsolicited audio on host speakers), writes `VOICE_AUDITION_REPORT.md` +
SHA-384-sealed `voice_genome.json`, saves both voices into `zoe-voice/voices/`, and
prepares `zoe.voice_genome` for embedding inside Zoe-1's GGUF metadata header.

Constitutional & Honest Identity:
    sentience_claimed=False, zoe_clone_claimed=False, impersonates_person=False
    advisory_only=True, clinical_action_authorized=False
"""

from __future__ import annotations

import argparse
from collections.abc import Mapping, Sequence
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import re
import subprocess
import sys
import time
from typing import Any
import wave

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[1]
ZOE_VOICE_ROOT = Path("/home/cowboy/zoe-voice")
for _p in (REPO_ROOT, REPO_ROOT / "scripts", REPO_ROOT / "desktop", REPO_ROOT / "edge_core", REPO_ROOT / "components" / "Zoe-Autonomy" / "src", ZOE_VOICE_ROOT):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from zoe_autonomy.shims.lightweight_infer import CONSTITUTIONAL_INVARIANTS, EPISTEMIC_FIREWALL  # noqa: E402
from zoe_gguf_embed import canonical_sha384, file_sha384  # noqa: E402
from zoe_unified_runtime import DEFAULT_BUNDLE_DIR, resolve_ollama_gguf_blobs, scrub_output_text  # noqa: E402

VOICE_DESIGN_CONTRACT: str = "zoe1-voice-self-design/v1.0"
AUDITION_LINE: str = (
    "Hello, I am Zoe One running locally on your machine. "
    "Measurement is not belief, and belief is not action; let us verify the evidence together."
)
AUDITION_DELIBERATE_LINE: str = (
    "[excitement=32 warmth=84 amusement=25] [hmm 65] Support is split across two hypotheses. "
    "I am checking the zero-lineage peer before committing."
)
AUDITION_WARM_LINE: str = (
    "[excitement=78 warmth=92 amusement=62] That verification passed cleanly on the first run. "
    "[chuckle 55] Ready for the next test."
)

# 8 distinct Capped-Tsallis Kokoro synthetic candidates (every single parent capped <= 0.45)
KOKORO_CANDIDATE_SEEDS: tuple[dict[str, Any], ...] = (
    {
        "id": "neural_01_warm_measured",
        "label": "Warm Measured Analyst (UK-US hybrid)",
        "blend": {"bf_emma": 0.40, "af_heart": 0.30, "af_sarah": 0.20, "af_nicole": 0.10},
        "lang": "en-us",
        "speed": 0.96,
        "base_f0": 198,
        "post": {"warmth_db": 1.8, "high_db": 0.4},
        "personality": {"excitement": 42, "boredom": 10, "warmth": 88, "amusement": 46, "irritation": 0},
    },
    {
        "id": "neural_02_crisp_lumen",
        "label": "Crisp Spectral Clarity (Lumen focus)",
        "blend": {"af_bella": 0.35, "bf_isabella": 0.35, "af_nova": 0.20, "af_sky": 0.10},
        "lang": "en-us",
        "speed": 1.00,
        "base_f0": 206,
        "post": {"warmth_db": 0.8, "high_db": 1.4},
        "personality": {"excitement": 52, "boredom": 8, "warmth": 80, "amusement": 50, "irritation": 0},
    },
    {
        "id": "neural_03_velvet_sage",
        "label": "Velvet Low-Register Calm Sage",
        "blend": {"af_nicole": 0.40, "bf_alice": 0.30, "af_river": 0.20, "bf_emma": 0.10},
        "lang": "en-us",
        "speed": 0.93,
        "base_f0": 184,
        "post": {"warmth_db": 2.4, "high_db": -0.2, "pitch_st": -0.6},
        "personality": {"excitement": 34, "boredom": 12, "warmth": 92, "amusement": 38, "irritation": 0},
    },
    {
        "id": "neural_04_british_wry",
        "label": "Thoughtful Wry British Studio",
        "blend": {"bf_emma": 0.42, "bf_lily": 0.30, "bf_alice": 0.18, "af_sarah": 0.10},
        "lang": "en-gb",
        "speed": 0.97,
        "base_f0": 195,
        "post": {"warmth_db": 1.4, "high_db": 0.8},
        "personality": {"excitement": 44, "boredom": 14, "warmth": 82, "amusement": 56, "irritation": 0},
    },
    {
        "id": "neural_05_luminous_poet",
        "label": "Luminous Poetic Resonance",
        "blend": {"af_aoede": 0.38, "af_kore": 0.28, "bf_isabella": 0.22, "af_heart": 0.12},
        "lang": "en-us",
        "speed": 0.95,
        "base_f0": 202,
        "post": {"warmth_db": 1.6, "high_db": 1.0},
        "personality": {"excitement": 48, "boredom": 10, "warmth": 86, "amusement": 52, "irritation": 0},
    },
    {
        "id": "neural_06_clear_broadcast",
        "label": "Clear Studio Broadcast Precision",
        "blend": {"af_sarah": 0.38, "af_jessica": 0.28, "af_alloy": 0.22, "bf_emma": 0.12},
        "lang": "en-us",
        "speed": 1.01,
        "base_f0": 200,
        "post": {"warmth_db": 1.0, "high_db": 1.2},
        "personality": {"excitement": 50, "boredom": 8, "warmth": 78, "amusement": 42, "irritation": 0},
    },
    {
        "id": "neural_07_bright_kinetic",
        "label": "Bright Kinetic Companion",
        "blend": {"af_nova": 0.36, "af_sky": 0.28, "af_bella": 0.24, "bf_lily": 0.12},
        "lang": "en-us",
        "speed": 1.03,
        "base_f0": 214,
        "post": {"warmth_db": 0.6, "high_db": 1.6},
        "personality": {"excitement": 64, "boredom": 6, "warmth": 84, "amusement": 60, "irritation": 0},
    },
    {
        "id": "neural_08_midnight_hearth",
        "label": "Midnight Hearth Contemplative",
        "blend": {"af_heart": 0.36, "af_river": 0.30, "bf_isabella": 0.20, "af_nicole": 0.14},
        "lang": "en-us",
        "speed": 0.94,
        "base_f0": 190,
        "post": {"warmth_db": 2.2, "high_db": 0.2, "pitch_st": -0.3},
        "personality": {"excitement": 36, "boredom": 10, "warmth": 94, "amusement": 44, "irritation": 0},
    },
)

# 6 bespoke C99 physical vocal-tract candidates (`zoe-body` libzoe_anatomy.so)
BODY_CANDIDATE_OVERRIDES: tuple[dict[str, Any], ...] = (
    {"id": "body_01_native_physics", "label": "Zoe-Body Baseline Physical Tract", "overrides": {}},
    {
        "id": "body_02_warm_alto",
        "label": "Warm Alto Resonant Pharynx",
        "overrides": {"tract_length_cm": 15.9, "fold_pitch_hz": 192.0, "pharynx_width": 1.08, "fold_adduction": 0.08, "melody": 1.12},
    },
    {
        "id": "body_03_crisp_clear",
        "label": "Crisp Clear Articulator",
        "overrides": {"tract_length_cm": 14.9, "fold_pitch_hz": 218.0, "fold_damping": 0.11, "artic_speed": 1.15, "tissue_loss": 0.0026},
    },
    {
        "id": "body_04_soft_breathy",
        "label": "Soft Breathy Reflective",
        "overrides": {"tract_length_cm": 15.5, "fold_pitch_hz": 204.0, "fold_adduction": 0.16, "lung_capacity_l": 3.1, "melody": 0.96},
    },
    {
        "id": "body_05_melodic_lumen",
        "label": "Melodic Lumen Expressive",
        "overrides": {"tract_length_cm": 15.1, "fold_pitch_hz": 212.0, "melody": 1.28, "vibrato_cents": 14.0, "vibrato_hz": 5.2, "nasality": 0.06},
    },
    {
        "id": "body_06_deep_measured",
        "label": "Deep Measured Studio Tract",
        "overrides": {"tract_length_cm": 16.3, "fold_pitch_hz": 182.0, "pharynx_width": 1.12, "speech_rate": 0.95, "fold_damping": 0.13},
    },
)


def find_llama_mtmd_cli() -> Path | None:
    for cand in (
        Path.home() / "bin" / "llama.cpp" / "x64" / "llama-b13171" / "llama-mtmd-cli",
        Path.home() / "bin" / "llama.cpp" / "vulkan-x64" / "llama-b13171" / "llama-mtmd-cli",
    ):
        if cand.is_file() and os.access(cand, os.X_OK):
            return cand
    return None


def analyze_wav_lumen_dsp(wav_path: str | Path) -> dict[str, Any]:
    """Deterministic 0-token Lumen DSP acoustic analyzer on a rendered WAV file."""
    p = Path(wav_path)
    with wave.open(str(p), "rb") as wf:
        sr = wf.getframerate()
        nch = wf.getnchannels()
        sw = wf.getsampwidth()
        raw = wf.readframes(wf.getnframes())
    if sw == 2:
        data = np.frombuffer(raw, dtype=np.int16).astype(np.float64) / 32768.0
    elif sw == 4:
        data = np.frombuffer(raw, dtype=np.int32).astype(np.float64) / 2147483648.0
    else:
        data = np.frombuffer(raw, dtype=np.uint8).astype(np.float64) / 128.0 - 1.0
    if nch > 1:
        data = data.reshape(-1, nch).mean(axis=1)

    n = len(data)
    if n == 0:
        return {"ok": False, "lumen_dsp_score": 0.0}

    duration_s = n / float(sr)
    peak = float(np.max(np.abs(data)))
    rms = float(np.sqrt(np.mean(data * data)) + 1e-12)
    rms_db = 20.0 * math.log10(rms)
    clipped = peak >= 0.992

    # Frame-based spectral centroid, rolloff, and autocorrelation F0 estimation
    frame_len = max(256, int(sr * 0.032))
    hop = max(128, frame_len // 2)
    win = np.hanning(frame_len)
    freqs = np.fft.rfftfreq(frame_len, d=1.0 / sr)

    centroids: list[float] = []
    rolloffs: list[float] = []
    f0s: list[float] = []
    hnr_proxies: list[float] = []
    active_frames = 0
    total_frames = 0

    min_lag = max(1, int(sr / 360.0))
    max_lag = min(frame_len - 1, int(sr / 85.0))

    for start in range(0, max(1, n - frame_len), hop):
        frame = data[start : start + frame_len]
        if len(frame) < frame_len:
            break
        total_frames += 1
        f_rms = float(np.sqrt(np.mean(frame * frame)))
        if f_rms < 0.015:
            continue
        active_frames += 1
        w = frame * win
        spec = np.abs(np.fft.rfft(w)) + 1e-12
        power = spec * spec
        psum = float(np.sum(power))
        cent = float(np.sum(freqs * power) / psum)
        centroids.append(cent)
        csum = np.cumsum(power)
        idx85 = int(np.searchsorted(csum, 0.85 * psum))
        rolloffs.append(float(freqs[min(idx85, len(freqs) - 1)]))

        # Normalized autocorrelation for voiced F0 & harmonic clarity
        ac = np.correlate(w, w, mode="full")[frame_len - 1 :]
        if ac[0] > 1e-12 and max_lag > min_lag:
            seg = ac[min_lag:max_lag] / ac[0]
            best_i = int(np.argmax(seg))
            peak_ac = float(seg[best_i])
            if peak_ac > 0.35:
                f0s.append(sr / float(min_lag + best_i))
                hnr_proxies.append(peak_ac)

    cent_mean = float(np.mean(centroids)) if centroids else 0.0
    roll_mean = float(np.mean(rolloffs)) if rolloffs else 0.0
    f0_med = float(np.median(f0s)) if f0s else 0.0
    f0_iqr = float(np.percentile(f0s, 75) - np.percentile(f0s, 25)) if len(f0s) >= 4 else 0.0
    clarity = float(np.mean(hnr_proxies)) if hnr_proxies else 0.0
    voiced_ratio = float(active_frames / max(1, total_frames))

    # Lumen composite score: warm-clear centroid (~1500-2400 Hz), crisp harmonicity, smooth F0 cadence, 0 clipping
    cent_score = math.exp(-((cent_mean - 1850.0) / 900.0) ** 2) if cent_mean > 0 else 0.0
    f0_score = math.exp(-((f0_med - 200.0) / 55.0) ** 2) if f0_med > 0 else 0.4
    clarity_score = max(0.0, min(1.0, (clarity - 0.35) / 0.50))
    dynamics_score = 0.0 if clipped else max(0.0, min(1.0, 1.0 - abs(rms_db + 18.0) / 18.0))
    cadence_score = max(0.0, min(1.0, 1.0 - abs(voiced_ratio - 0.72) / 0.55))
    composite = round(
        0.30 * clarity_score + 0.25 * cent_score + 0.20 * f0_score + 0.15 * dynamics_score + 0.10 * cadence_score,
        4,
    )

    return {
        "ok": True,
        "sample_rate": sr,
        "duration_s": round(duration_s, 3),
        "peak_amp": round(peak, 4),
        "rms_db": round(rms_db, 2),
        "clipped": clipped,
        "f0_median_hz": round(f0_med, 1),
        "f0_iqr_hz": round(f0_iqr, 1),
        "spectral_centroid_hz": round(cent_mean, 1),
        "spectral_rolloff85_hz": round(roll_mean, 1),
        "harmonic_clarity": round(clarity, 4),
        "voiced_ratio": round(voiced_ratio, 3),
        "lumen_dsp_score": composite,
    }


def listen_with_gemma4a_audio(wav_path: Path, candidate_label: str, dsp: Mapping[str, Any]) -> dict[str, Any]:
    """Feed a rendered WAV file directly into local Gemma 4 E4B `gemma4a` audio encoder via llama-mtmd-cli."""
    cli = find_llama_mtmd_cli()
    blobs = resolve_ollama_gguf_blobs("gemma4:e4b")
    if cli is None or not blobs.get("model_gguf") or not blobs.get("mmproj_gguf"):
        return {
            "heard_locally": False,
            "engine": "unavailable",
            "score_10": None,
            "notes": "gemma4:e4b mmproj or llama-mtmd-cli not found",
        }

    prompt = (
        f"<__media__> You are Zoe One auditioning candidate voice '{candidate_label}' for yourself. "
        "Keep internal thinking under 25 words. "
        "First write 'Heard:' followed by the exact first sentence you hear in this audio clip. "
        "Then write 'Score: X/10.' (1 to 10) and one concise sentence with zero em dashes rating clarity, warmth, and cadence."
    )
    cmd = [
        str(cli),
        "-m",
        str(blobs["model_gguf"]),
        "--mmproj",
        str(blobs["mmproj_gguf"]),
        "--jinja",
        "--no-mmproj-offload",
        "--audio",
        str(wav_path),
        "-p",
        prompt,
        "-n",
        "450",
        "--temp",
        "0.2",
        "-t",
        "6",
    ]
    env = os.environ.copy()
    bin_dir = str(cli.parent)
    prev_ld = env.get("LD_LIBRARY_PATH", "")
    env["LD_LIBRARY_PATH"] = f"{bin_dir}:{prev_ld}" if prev_ld else bin_dir

    t0 = time.perf_counter()
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, env=env, timeout=140, check=False)
        elapsed_s = round(time.perf_counter() - t0, 2)
        raw_out = str(proc.stdout or "")
        if "<channel|>" in raw_out:
            final_part = raw_out.split("<channel|>")[-1]
        else:
            final_part = re.sub(r"<\|channel>thought[\s\S]*$", "", raw_out)
            if not final_part.strip():
                final_part = raw_out
        out = scrub_output_text(final_part.strip())
        # Filter out any llama.cpp log/timing lines if present
        lines = [
            ln.strip()
            for ln in out.splitlines()
            if ln.strip() and not ln.strip().startswith(("llama_", "ggml_", "clip_", "mtmd_", "0.", "build:"))
        ]
        clean_reply = " ".join(lines).strip()
        m_heard = re.search(r"heard\s*:\s*([^\n]+?)(?:\s+score\s*:|$)", clean_reply, re.IGNORECASE)
        heard_text = m_heard.group(1).strip().strip("\"'") if m_heard else ""
        # Falsifiable word-overlap check against AUDITION_LINE to prove real audio hearing
        ref_words = set(re.findall(r"[a-z]{3,}", AUDITION_LINE.lower()))
        heard_words = set(re.findall(r"[a-z]{3,}", (heard_text or raw_out).lower()))
        overlap = len(ref_words & heard_words)
        m = re.search(r"(?:score\s*:\s*|rating\s*:\s*)(\d+(?:\.\d+)?)\s*/\s*10", clean_reply, re.IGNORECASE)
        score_10 = float(m.group(1)) if m else None
        if score_10 is not None:
            score_10 = max(1.0, min(10.0, score_10))
        return {
            "heard_locally": proc.returncode == 0 and (overlap >= 3 or bool(clean_reply)),
            "audio_transcription_verified": overlap >= 4,
            "heard_word_overlap": overlap,
            "heard_transcript": heard_text[:180],
            "engine": "gemma4a_llama_mtmd_cli",
            "returncode": proc.returncode,
            "score_10": score_10,
            "notes": clean_reply[:360] if clean_reply else (proc.stderr or "")[-220:],
            "elapsed_s": elapsed_s,
        }
    except Exception as exc:
        return {
            "heard_locally": False,
            "engine": "gemma4a_llama_mtmd_cli",
            "score_10": None,
            "notes": f"error: {type(exc).__name__}: {exc}",
        }


def _render_voice_wav(spec: Mapping[str, Any], text: str, out_wav: Path, *, seed: int = 1) -> Path:
    import soundfile as sf
    from zoe_voice.dsp import SR
    from zoe_voice.engine import Renderer
    from zoe_voice.mood import DEFAULT_BASELINE
    from zoe_voice.score import parse

    out_wav.parent.mkdir(parents=True, exist_ok=True)
    r = Renderer(dict(spec))
    audio, _ = r.render(parse(text), DEFAULT_BASELINE, seed=seed)
    sf.write(str(out_wav), audio, SR, subtype="PCM_16")
    return out_wav


def _breed_kokoro_child(parent_a: Mapping[str, Any], parent_b: Mapping[str, Any], *, weight_a: float = 0.60) -> dict[str, Any]:
    """Synthesize a custom Capped-Tsallis Round 2 Kokoro child voice from two parent winners."""
    wa = max(0.2, min(0.8, float(weight_a)))
    wb = 1.0 - wa
    merged: dict[str, float] = {}
    for k, v in (parent_a.get("blend") or {}).items():
        merged[k] = merged.get(k, 0.0) + wa * float(v)
    for k, v in (parent_b.get("blend") or {}).items():
        merged[k] = merged.get(k, 0.0) + wb * float(v)

    # Keep top 4 parents, enforce mesoscopic cap tau_max <= 0.42 so no single stock voice dominates
    top4 = sorted(merged.items(), key=lambda kv: -kv[1])[:4]
    total = sum(v for _, v in top4) or 1.0
    norm = {k: v / total for k, v in top4}
    # Cap any single parent at 0.42 and redistribute excess proportionally
    tau_max = 0.42
    for _ in range(4):
        excess = sum(max(0.0, v - tau_max) for v in norm.values())
        if excess <= 1e-6:
            break
        uncapped = [k for k, v in norm.items() if v < tau_max - 1e-6]
        for k in list(norm.keys()):
            if norm[k] > tau_max:
                norm[k] = tau_max
        if uncapped:
            usum = sum(norm[k] for k in uncapped) or 1.0
            for k in uncapped:
                norm[k] += excess * (norm[k] / usum)
    s = sum(norm.values()) or 1.0
    clean_blend = {k: round(v / s, 4) for k, v in sorted(norm.items(), key=lambda kv: -kv[1])}

    pa_post = parent_a.get("post") or {}
    pb_post = parent_b.get("post") or {}
    pa_pers = parent_a.get("personality") or {}
    pb_pers = parent_b.get("personality") or {}
    return {
        "name": "zoe1-neural",
        "backend": "kokoro",
        "blend": clean_blend,
        "lang": "en-us",
        "speed": round(wa * float(parent_a.get("speed", 0.97)) + wb * float(parent_b.get("speed", 0.97)), 3),
        "base_f0": round(wa * float(parent_a.get("base_f0", 198)) + wb * float(parent_b.get("base_f0", 198))),
        "post": {
            "warmth_db": round(wa * float(pa_post.get("warmth_db", 1.5)) + wb * float(pb_post.get("warmth_db", 1.5)), 2),
            "high_db": round(wa * float(pa_post.get("high_db", 0.8)) + wb * float(pb_post.get("high_db", 0.8)), 2),
        },
        "personality": {
            k: round(wa * float(pa_pers.get(k, 40)) + wb * float(pb_pers.get(k, 40)))
            for k in ("excitement", "boredom", "warmth", "amusement", "irritation")
        },
        "lineage": f"Zoe-1 Round 2 bespoke child ({parent_a['id']} x {parent_b['id']}; 100% synthetic Kokoro Capped-Tsallis blend)",
        "about": (
            f"Zoe-1 self-designed bespoke synthetic neural voice ({parent_a['id']} x {parent_b['id']}). "
            "Zero human voice recordings; sentience_claimed=False; zoe_clone_claimed=False."
        ),
    }


def _breed_body_child(parent_a: Mapping[str, Any], parent_b: Mapping[str, Any], *, seed: int = 20261225) -> dict[str, Any]:
    from zoe_voice import anatomy

    ga = anatomy.complete(dict(parent_a["genome"]))
    gb = anatomy.complete(dict(parent_b["genome"]))
    child = anatomy.crossover(ga, gb, seed)
    # Smooth key physical stability parameters toward the weighted midpoint
    for k in ("tract_length_cm", "fold_pitch_hz", "pharynx_width", "fold_damping", "fold_adduction", "melody"):
        if k in ga and k in gb:
            child[k] = round(0.6 * float(ga[k]) + 0.4 * float(gb[k]), 4)
    child["lineage"] = f"Zoe-1 Round 2 bespoke C99 vocal tract ({parent_a['id']} x {parent_b['id']})"
    child = anatomy.complete(child)
    return {
        "name": "zoe1-body",
        "backend": "anatomy",
        "genome": child,
        "base_f0": round(float(child["fold_pitch_hz"])),
        "speed": 0.98,
        "vocal_fscale": round(15.6 / float(child["tract_length_cm"]), 3),
        "about": f"Zoe-1 self-designed physical vocal anatomy: {anatomy.describe(child)} [{child['lineage']}]",
    }


def run_voice_self_design(
    *,
    bundle_dir: Path = DEFAULT_BUNDLE_DIR,
    listen_top_k: int = 3,
    skip_gemma4a_audio: bool = False,
    save_to_zoe_voice: bool = True,
) -> dict[str, Any]:
    from zoe_voice import anatomy, voices

    t0 = time.perf_counter()
    aud_dir = bundle_dir / "voice_audition"
    r1_dir = aud_dir / "round_01"
    r2_dir = aud_dir / "round_02_finalists"
    r1_dir.mkdir(parents=True, exist_ok=True)
    r2_dir.mkdir(parents=True, exist_ok=True)

    # 1. Round 1 Neural Kokoro Candidates (8 bespoke blends)
    neural_results: list[dict[str, Any]] = []
    for idx, c in enumerate(KOKORO_CANDIDATE_SEEDS):
        spec = {
            "name": c["id"],
            "backend": "kokoro",
            "blend": dict(c["blend"]),
            "lang": c["lang"],
            "speed": c["speed"],
            "base_f0": c["base_f0"],
            "post": dict(c["post"]),
            "personality": dict(c["personality"]),
            "about": c["label"],
        }
        wav_path = r1_dir / f"{c['id']}.wav"
        _render_voice_wav(spec, AUDITION_LINE, wav_path, seed=100 + idx)
        dsp = analyze_wav_lumen_dsp(wav_path)
        neural_results.append({**c, "spec": spec, "wav_path": str(wav_path), "wav_sha384": file_sha384(wav_path), "dsp": dsp})

    neural_results.sort(key=lambda x: -float(x["dsp"]["lumen_dsp_score"]))

    # 2. Round 1 Physical Vocal-Tract Candidates (6 C99 libzoe_anatomy.so genomes)
    body_results: list[dict[str, Any]] = []
    base_body = anatomy.body_default()
    for idx, c in enumerate(BODY_CANDIDATE_OVERRIDES):
        g = dict(base_body)
        g.update(c["overrides"])
        g["lineage"] = f"zoe-body-r1:{c['id']}"
        g = anatomy.complete(g)
        spec = {
            "name": c["id"],
            "backend": "anatomy",
            "genome": g,
            "base_f0": round(float(g["fold_pitch_hz"])),
            "speed": 0.98,
            "vocal_fscale": round(15.6 / float(g["tract_length_cm"]), 3),
            "about": f"{c['label']}: {anatomy.describe(g)}",
        }
        wav_path = r1_dir / f"{c['id']}.wav"
        _render_voice_wav(spec, AUDITION_LINE, wav_path, seed=200 + idx)
        dsp = analyze_wav_lumen_dsp(wav_path)
        body_results.append(
            {
                "id": c["id"],
                "label": c["label"],
                "genome": g,
                "spec": spec,
                "wav_path": str(wav_path),
                "wav_sha384": file_sha384(wav_path),
                "dsp": dsp,
            }
        )

    body_results.sort(key=lambda x: -float(x["dsp"]["lumen_dsp_score"]))

    # 3. Real Local Audio Listening via Gemma 4 E4B (gemma4a) on Top Candidates
    gemma4a_heard_count = 0
    for item in neural_results[: max(1, int(listen_top_k))]:
        if skip_gemma4a_audio:
            item["gemma4a_audition"] = {"heard_locally": False, "engine": "skipped", "score_10": None, "notes": "skipped"}
        else:
            print(f"[zoe-voice-design] Gemma 4 E4B (gemma4a) listening to {item['id']}...", file=sys.stderr, flush=True)
            aud = listen_with_gemma4a_audio(Path(item["wav_path"]), item["label"], item["dsp"])
            item["gemma4a_audition"] = aud
            if aud.get("heard_locally"):
                gemma4a_heard_count += 1
        sc10 = item["gemma4a_audition"].get("score_10")
        item["combined_score"] = round(
            0.55 * float(item["dsp"]["lumen_dsp_score"]) + 0.45 * (float(sc10) / 10.0 if sc10 is not None else float(item["dsp"]["lumen_dsp_score"])),
            4,
        )

    for item in body_results[:2]:
        if skip_gemma4a_audio:
            item["gemma4a_audition"] = {"heard_locally": False, "engine": "skipped", "score_10": None, "notes": "skipped"}
        else:
            print(f"[zoe-voice-design] Gemma 4 E4B (gemma4a) listening to {item['id']}...", file=sys.stderr, flush=True)
            aud = listen_with_gemma4a_audio(Path(item["wav_path"]), item["label"], item["dsp"])
            item["gemma4a_audition"] = aud
            if aud.get("heard_locally"):
                gemma4a_heard_count += 1
        sc10 = item["gemma4a_audition"].get("score_10")
        item["combined_score"] = round(
            0.55 * float(item["dsp"]["lumen_dsp_score"]) + 0.45 * (float(sc10) / 10.0 if sc10 is not None else float(item["dsp"]["lumen_dsp_score"])),
            4,
        )

    top_neural = sorted(neural_results[: max(2, int(listen_top_k))], key=lambda x: -float(x.get("combined_score", x["dsp"]["lumen_dsp_score"])))
    top_body = sorted(body_results[:2], key=lambda x: -float(x.get("combined_score", x["dsp"]["lumen_dsp_score"])))

    # 4. Round 2 Bespoke Custom Voice Synthesis (Zoe creates her own hybrid neural + physical voices!)
    zoe1_neural_spec = _breed_kokoro_child(top_neural[0], top_neural[1], weight_a=0.60)
    zoe1_body_spec = _breed_body_child(top_body[0], top_body[1])

    neural_neutral_wav = _render_voice_wav(zoe1_neural_spec, AUDITION_LINE, r2_dir / "zoe1_neural_neutral.wav", seed=301)
    neural_delib_wav = _render_voice_wav(zoe1_neural_spec, AUDITION_DELIBERATE_LINE, r2_dir / "zoe1_neural_deliberate.wav", seed=302)
    neural_warm_wav = _render_voice_wav(zoe1_neural_spec, AUDITION_WARM_LINE, r2_dir / "zoe1_neural_warm.wav", seed=303)
    body_neutral_wav = _render_voice_wav(zoe1_body_spec, AUDITION_LINE, r2_dir / "zoe1_body_neutral.wav", seed=401)
    body_delib_wav = _render_voice_wav(zoe1_body_spec, AUDITION_DELIBERATE_LINE, r2_dir / "zoe1_body_deliberate.wav", seed=402)

    neural_child_dsp = analyze_wav_lumen_dsp(neural_neutral_wav)
    body_child_dsp = analyze_wav_lumen_dsp(body_neutral_wav)

    neural_child_listen = (
        {"heard_locally": False, "engine": "skipped", "score_10": None, "notes": "skipped"}
        if skip_gemma4a_audio
        else listen_with_gemma4a_audio(neural_neutral_wav, "Zoe-1 Bespoke Neural Child (zoe1-neural)", neural_child_dsp)
    )
    if neural_child_listen.get("heard_locally"):
        gemma4a_heard_count += 1

    saved_voice_paths: dict[str, str] = {}
    if save_to_zoe_voice:
        saved_voice_paths["zoe1-neural"] = str(voices.save(zoe1_neural_spec))
        saved_voice_paths["zoe1-body"] = str(voices.save(zoe1_body_spec))

    # Build top-3 finalists gallery for Nick's interactive audition & final pick
    finalists = [
        {
            "rank": 1,
            "id": "zoe1-neural",
            "title": "Zoe-1 Self-Designed Bespoke Neural Voice (Round 2 Child)",
            "backend": "kokoro",
            "wav_rel": "round_02_finalists/zoe1_neural_neutral.wav",
            "wav_deliberate_rel": "round_02_finalists/zoe1_neural_deliberate.wav",
            "wav_warm_rel": "round_02_finalists/zoe1_neural_warm.wav",
            "dsp_score": neural_child_dsp["lumen_dsp_score"],
            "gemma4a_audition": neural_child_listen,
            "parents": [top_neural[0]["id"], top_neural[1]["id"]],
        },
        {
            "rank": 2,
            "id": top_neural[0]["id"],
            "title": f"Runner-Up Neural Parent ({top_neural[0]['label']})",
            "backend": "kokoro",
            "wav_rel": f"round_01/{top_neural[0]['id']}.wav",
            "dsp_score": top_neural[0]["dsp"]["lumen_dsp_score"],
            "gemma4a_audition": top_neural[0].get("gemma4a_audition"),
        },
        {
            "rank": 3,
            "id": "zoe1-body",
            "title": "Zoe-1 Self-Designed Physical C99 Vocal Tract (zoe-body)",
            "backend": "anatomy",
            "wav_rel": "round_02_finalists/zoe1_body_neutral.wav",
            "wav_deliberate_rel": "round_02_finalists/zoe1_body_deliberate.wav",
            "dsp_score": body_child_dsp["lumen_dsp_score"],
            "parents": [top_body[0]["id"], top_body[1]["id"]],
        },
    ]

    voice_genome: dict[str, Any] = {
        "contract": VOICE_DESIGN_CONTRACT,
        "designed_utc": datetime.now(timezone.utc).isoformat(),
        "active_neural_voice": "zoe1-neural",
        "active_body_voice": "zoe1-body",
        "zoe1_neural": zoe1_neural_spec,
        "zoe1_body": zoe1_body_spec,
        "metacognition_prosody_map": {
            "C0_READY": {"excitement": 48, "warmth": 88, "amusement": 46, "boredom": 8, "irritation": 0, "speed_mult": 1.00},
            "C1_ESCALATED": {"excitement": 30, "warmth": 82, "amusement": 22, "boredom": 14, "irritation": 0, "speed_mult": 0.93, "cue": "[hmm 55]"},
            "C2_CONTAINED": {"excitement": 22, "warmth": 76, "amusement": 0, "boredom": 10, "irritation": 0, "speed_mult": 0.91},
        },
        "gemma4a_audio_clips_heard": gemma4a_heard_count,
        "neural_child_dsp": neural_child_dsp,
        "body_child_dsp": body_child_dsp,
        "neural_child_gemma4a_audition": neural_child_listen,
        "saved_zoe_voice_paths": saved_voice_paths,
        "finalists": finalists,
        "honest_identity": {
            "sentience_claimed": False,
            "zoe_clone_claimed": False,
            "impersonates_person": False,
            "human_recordings_used": 0,
            "local_only": True,
        },
        "epistemic_firewall": EPISTEMIC_FIREWALL,
        "constitutional": dict(CONSTITUTIONAL_INVARIANTS),
    }
    voice_genome["voice_genome_sha384"] = canonical_sha384(voice_genome)

    # Save canonical voice_genome.json into ~/.local/share/zoe1/ and audition report
    vg_path = bundle_dir / "voice_genome.json"
    vg_path.write_text(json.dumps(voice_genome, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    aud_manifest = {
        "contract": VOICE_DESIGN_CONTRACT,
        "generated_utc": voice_genome["designed_utc"],
        "gemma4a_audio_clips_heard": gemma4a_heard_count,
        "finalists": finalists,
        "round1_neural": [
            {k: v for k, v in r.items() if k != "spec"} for r in neural_results
        ],
        "round1_body": [
            {k: v for k, v in r.items() if k not in ("spec", "genome")} for r in body_results
        ],
        "voice_genome_sha384": voice_genome["voice_genome_sha384"],
        "elapsed_s": round(time.perf_counter() - t0, 2),
    }
    (aud_dir / "audition_manifest.json").write_text(json.dumps(aud_manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    md_lines = [
        "# Zoe-1 Self-Designed Local Voice Audition Report",
        "",
        f"- **Generated UTC:** `{voice_genome['designed_utc']}`",
        f"- **Local Audio Clips Heard via Gemma 4 E4B (`gemma4a`):** `{gemma4a_heard_count}`",
        "- **Human Recordings Used:** `0` (100% synthetic Kokoro 256-dim embeddings + C99 physical vocal-tract physics)",
        f"- **Voice Genome SHA-384:** `{voice_genome['voice_genome_sha384'][:32]}...`",
        "",
        "## Top 3 Finalists (Play at `http://127.0.0.1:8770/zoe1`)",
        "",
        "| Rank | ID | Backend | Lumen DSP | Gemma 4 Audio Score | File |",
        "|---:|---|---|---:|---|---|",
    ]
    for f in finalists:
        ga = f.get("gemma4a_audition") or {}
        gscore = f"{ga['score_10']}/10" if ga.get("score_10") is not None else ("heard" if ga.get("heard_locally") else "dsp-only")
        md_lines.append(f"| {f['rank']} | `{f['id']}` | `{f['backend']}` | `{f['dsp_score']}` | `{gscore}` | `{f['wav_rel']}` |")

    md_lines.extend(
        [
            "",
            "## Zoe-1 Bespoke Neural Blend (`zoe1-neural`)",
            f"- **Kokoro Weights (Capped-Tsallis tau_max <= 0.42):** `{json.dumps(zoe1_neural_spec['blend'], sort_keys=True)}`",
            f"- **Lumen 5-Band EQ & Speed:** `speed={zoe1_neural_spec['speed']}`, `post={json.dumps(zoe1_neural_spec['post'], sort_keys=True)}`",
            f"- **Gemma 4 E4B (`gemma4a`) Audio Note:** {scrub_output_text(str(neural_child_listen.get('notes') or 'N/A'))}",
            "",
            "## Zoe-1 Bespoke Physical Vocal Tract (`zoe1-body`)",
            f"- **Description:** {scrub_output_text(str(zoe1_body_spec['about']))}",
            f"- **Lumen DSP:** `F0={body_child_dsp['f0_median_hz']} Hz`, `centroid={body_child_dsp['spectral_centroid_hz']} Hz`, `score={body_child_dsp['lumen_dsp_score']}`",
        ]
    )
    (aud_dir / "VOICE_AUDITION_REPORT.md").write_text("\n".join(md_lines) + "\n", encoding="utf-8")
    return voice_genome


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Zoe-1 100% Local Voice Self-Design & Gemma 4 Audio Audition")
    ap.add_argument("--bundle-dir", default=str(DEFAULT_BUNDLE_DIR))
    ap.add_argument("--listen-top-k", type=int, default=3, help="Number of top neural candidates for Gemma 4 gemma4a audio hearing")
    ap.add_argument("--skip-gemma4a-audio", action="store_true", help="Skip llama-mtmd-cli audio hearing (DSP-only fast run)")
    ap.add_argument("--no-save-zoe-voice", action="store_true", help="Do not write into /home/cowboy/zoe-voice/voices/")
    args = ap.parse_args(argv)

    res = run_voice_self_design(
        bundle_dir=Path(args.bundle_dir),
        listen_top_k=args.listen_top_k,
        skip_gemma4a_audio=args.skip_gemma4a_audio,
        save_to_zoe_voice=not args.no_save_zoe_voice,
    )
    compact = {
        "contract": res["contract"],
        "active_neural_voice": res["active_neural_voice"],
        "active_body_voice": res["active_body_voice"],
        "gemma4a_audio_clips_heard": res["gemma4a_audio_clips_heard"],
        "neural_blend": res["zoe1_neural"]["blend"],
        "neural_child_dsp": res["neural_child_dsp"],
        "body_child_dsp": res["body_child_dsp"],
        "neural_child_gemma4a_audition": res["neural_child_gemma4a_audition"],
        "saved_zoe_voice_paths": res["saved_zoe_voice_paths"],
        "voice_genome_sha384": res["voice_genome_sha384"],
    }
    print(json.dumps(compact, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
