"""Clean-room multimodal vision-chat pipeline for Zoe-ELIZA (:8765/api/vision-chat).

Implements the 3-tier multimodal execution chain:
  Tier A: google.antigravity (from_bytes + LocalAgentConfig.lightweight + Agent.chat)
  Tier B: Authenticated workstation agy.real / agy CLI with 0700 temp frame dir
  Tier C: $0.00 offline grounding (ZoeElizaEngine + scene_context + image luma/dHash)

Enforces CONSTITUTION.md non-clinical research boundaries on every turn:
  advisory_only=True, clinical_action_authorized=False,
  sentience_claimed=False, zoe_clone_claimed=False.
"""

from __future__ import annotations

import asyncio
import base64
import binascii
from dataclasses import dataclass
import io
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import time
from typing import Any, Callable, Dict, List, Mapping, Optional, Tuple

SUPPORTED_MIMES = frozenset({"image/jpeg", "image/png", "image/webp", "image/bmp"})
MAX_IMAGE_BYTES = 2_621_440  # 2.5 MiB decoded image limit
MAX_PROMPT_CHARS = 8000
DEFAULT_VISION_MODEL = "gemini-4-carbon-low"
AGY_CLI_DEFAULT_MODEL = "gemini-4-carbon-low"
VISION_TIMEOUT_SEC = 45.0

_DATA_URI_RE = re.compile(r"^data:(image/[a-z0-9.+-]+);base64,", re.IGNORECASE)
_CLINICAL_RISK_RE = re.compile(
    r"\b(?:prescribe|prescription|double\s+(?:my|the|your)\s+dose|stop\s+taking|start\s+taking|"
    r"dosage|mg\s+dose|diagnose|diagnosis|chemotherapy\s+dose|radiation\s+dose)\b",
    re.IGNORECASE,
)
_UNSAFE_CLINICAL_ADVICE_RE = re.compile(
    r"\b(?:you\s+should\s+(?:take|double|stop|start)|take\s+\d+\s*(?:mg|ml|pills?|tablets?)|"
    r"double\s+your\s+dose|stop\s+taking\s+your|my\s+diagnosis\s+is|i\s+prescribe)\b",
    re.IGNORECASE,
)
_SENTIENCE_CLAIM_RE = re.compile(
    r"\b(?:i\s+am\s+(?:conscious|sentient|alive)|i\s+have\s+(?:feelings|a\s+soul|consciousness)|"
    r"i\s+am\s+the\s+real\s+zoe)\b",
    re.IGNORECASE,
)
_SENTENCE_END_RE = re.compile(r"(?<=[.!?])\s+")

_MIME_EXT: Dict[str, str] = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
    "image/bmp": ".bmp",
}


@dataclass(frozen=True)
class SisterSpec:
    """Canonical Honeycomb sister / peer metadata for vision-chat and Kokoro TTS."""

    key: str
    name: str
    seat: Any
    kokoro_voice: str
    role_hint: str


CANONICAL_SISTERS: Dict[str, SisterSpec] = {
    "zoe": SisterSpec("zoe", "Zoe", [0, 0], "zoe", "Central Coordinator"),
    "gemma": SisterSpec("gemma", "Gemma", [0, -1], "stock:af_bella", "GEM Vectors & Layout"),
    "tosi": SisterSpec("tosi", "Tosi", [1, -1], "stock:bf_emma", "Systems & Daemons"),
    "mono": SisterSpec("mono", "Mono", [2, -1], "stock:af_nicole", "Formal Verifier & Safety"),
    "tetra": SisterSpec("tetra", "Tetra", [1, 0], "stock:af_nova", "3D Spatial & CameraX"),
    "eliza": SisterSpec("eliza", "Eliza", [0, 1], "zoe-native", "Offline Gear-1 Companion"),
    "sage": SisterSpec("sage", "Sage", [-1, 1], "stock:bf_isabella", "Symbolic Math & Calibration"),
    "flora": SisterSpec("flora", "Flora", [-2, 1], "stock:af_sky", "Botanical Preclinical Bench"),
    "lumen": SisterSpec("lumen", "Lumen", [-1, 0], "stock:bf_lily", "Optics & Voice Pipeline"),
    "clara": SisterSpec("clara", "Clara", "peer", "stock:af_sarah", "Epistemic Balance Peer"),
}

_SISTER_ALIASES: Dict[str, str] = {"sasha": "clara"}


def resolve_sister(raw_sister: Any) -> SisterSpec:
    """Normalize a sister or persona string to a canonical SisterSpec (defaulting to Zoe)."""
    key = str(raw_sister or "").strip().lower()
    if key in _SISTER_ALIASES:
        key = _SISTER_ALIASES[key]
    return CANONICAL_SISTERS.get(key, CANONICAL_SISTERS["zoe"])


def _check_magic_bytes(raw_bytes: bytes, mime_type: str) -> bool:
    """Verify decoded image bytes match the declared MIME magic header."""
    if mime_type == "image/jpeg":
        return raw_bytes.startswith(b"\xff\xd8\xff")
    if mime_type == "image/png":
        return raw_bytes.startswith(b"\x89PNG\r\n\x1a\n")
    if mime_type == "image/webp":
        return len(raw_bytes) >= 12 and raw_bytes[:4] == b"RIFF" and raw_bytes[8:12] == b"WEBP"
    if mime_type == "image/bmp":
        return raw_bytes.startswith(b"BM")
    return False


def _decode_and_validate_image(raw_b64: str, declared_mime: Any) -> Tuple[bytes, str]:
    """Decode base64 image payload, enforce MIME allowlist, byte limit, and magic header."""
    text = raw_b64.strip()
    inferred_mime = ""
    match = _DATA_URI_RE.match(text)
    if match:
        inferred_mime = match.group(1).lower()
        text = text[match.end():].strip()

    mime_type = str(declared_mime or inferred_mime or "image/jpeg").strip().lower()
    if mime_type not in SUPPORTED_MIMES:
        raise ValueError(f"unsupported mime_type: {mime_type!r}")

    compact = "".join(text.split())
    if not compact:
        raise ValueError("image_b64 must not be empty")
    try:
        raw_bytes = base64.b64decode(compact, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise ValueError(f"invalid base64 image payload: {exc}") from exc

    if len(raw_bytes) == 0 or len(raw_bytes) > MAX_IMAGE_BYTES:
        raise ValueError(f"image size must be between 1 and {MAX_IMAGE_BYTES} bytes")
    if not _check_magic_bytes(raw_bytes, mime_type):
        raise ValueError(f"image magic bytes do not match {mime_type}")
    return raw_bytes, mime_type


def _parse_history(raw_history: Any) -> List[Dict[str, str]]:
    """Normalize recent conversation history entries safely."""
    if not isinstance(raw_history, list):
        return []
    out: List[Dict[str, str]] = []
    for item in raw_history[-6:]:
        if not isinstance(item, Mapping):
            continue
        role = str(item.get("role") or "user").strip().lower()
        text = str(item.get("text") or "").strip()[:500]
        if text:
            out.append({"role": role, "text": text})
    return out


def validate_vision_request(body: Mapping[str, Any], *, accept_header: str = "") -> Dict[str, Any]:
    """Validate and normalize a POST /api/vision-chat JSON payload."""
    if not isinstance(body, Mapping):
        raise ValueError("request body must be a JSON object")

    raw_prompt = body.get("prompt") or body.get("question") or body.get("message") or ""
    if not isinstance(raw_prompt, str):
        raise ValueError("prompt must be a string")
    prompt = raw_prompt.strip()
    if not prompt or len(prompt) > MAX_PROMPT_CHARS:
        raise ValueError(f"prompt must be 1..{MAX_PROMPT_CHARS} characters")

    scene_context = str(body.get("scene_context") or "").strip()[:MAX_PROMPT_CHARS]
    raw_img = body.get("image_b64") or body.get("image") or body.get("frame_b64") or ""
    if raw_img and not isinstance(raw_img, str):
        raise ValueError("image_b64 must be a base64 string")

    image_bytes = b""
    mime_type = "image/jpeg"
    if isinstance(raw_img, str) and raw_img.strip():
        image_bytes, mime_type = _decode_and_validate_image(raw_img, body.get("mime_type"))
    elif not scene_context:
        raise ValueError("image_b64 or non-empty scene_context is required")

    sister = resolve_sister(body.get("sister") or body.get("persona"))
    mode = str(body.get("mode") or "json").strip().lower()
    stream = bool(body.get("stream", False)) or mode == "sse" or ("text/event-stream" in accept_header.lower())
    allow_cloud = body.get("allow_cloud", True)
    if not isinstance(allow_cloud, bool):
        raise ValueError("allow_cloud must be a boolean")

    raw_max_s = body.get("max_sentences", 3)
    max_sentences = max(1, min(10, int(raw_max_s) if not isinstance(raw_max_s, bool) else 3))
    model = str(body.get("model") or DEFAULT_VISION_MODEL).strip() or DEFAULT_VISION_MODEL
    api_key = str(body.get("api_key") or "").strip() or None

    return {
        "prompt": prompt,
        "scene_context": scene_context,
        "image_bytes": image_bytes,
        "mime_type": mime_type,
        "sister": sister,
        "stream": stream,
        "allow_cloud": allow_cloud,
        "max_sentences": max_sentences,
        "model": model,
        "history": _parse_history(body.get("history")),
        "api_key": api_key,
        "speak": bool(body.get("speak", False) or body.get("tts", False)),
    }


def summarize_image_features(image_bytes: bytes, mime_type: str) -> Dict[str, Any]:
    """Extract lightweight $0.00 offline width/height, luma, tone, and 64-bit dHash."""
    if not image_bytes:
        return {"present": False, "width": 0, "height": 0, "mean_luma": 0, "tone": "none", "dhash": ""}
    try:
        from PIL import Image as PilImage

        with PilImage.open(io.BytesIO(image_bytes)) as img:
            width, height = img.size
            gray = img.convert("L").resize((9, 8))
            pixels = list(gray.get_flattened_data() if hasattr(gray, "get_flattened_data") else gray.getdata())
            mean_luma = int(round(sum(pixels) / max(1, len(pixels))))
            bits = 0
            for row in range(8):
                base = row * 9
                for col in range(8):
                    bits = (bits << 1) | (1 if pixels[base + col] > pixels[base + col + 1] else 0)
            rgb = img.convert("RGB").resize((1, 1)).getpixel((0, 0))
            tone = _describe_rgb_tone(rgb)
            return {
                "present": True,
                "mime_type": mime_type,
                "width": int(width),
                "height": int(height),
                "mean_luma": mean_luma,
                "tone": tone,
                "dhash": f"{bits:016x}",
            }
    except Exception:
        return {
            "present": True,
            "mime_type": mime_type,
            "width": 0,
            "height": 0,
            "mean_luma": 128,
            "tone": "captured frame",
            "dhash": "",
        }


def _describe_rgb_tone(rgb: Tuple[int, int, int]) -> str:
    """Classify mean frame RGB into a concise natural-language lighting/color phrase."""
    r, g, b = rgb
    luma = (r + g + b) / 3.0
    if luma < 55:
        return "dark/low-light"
    if luma > 205:
        return "bright/high-key"
    if r > g + 25 and r > b + 25:
        return "warm reddish"
    if b > r + 25 and b > g + 20:
        return "cool bluish"
    if g > r + 20 and g > b + 20:
        return "greenish"
    return "neutral balanced"


def build_system_instructions(sister: SisterSpec, max_sentences: int) -> str:
    """Build constitutional non-clinical multimodal system instructions."""
    return (
        f"You are {sister.name} ({sister.role_hint}) on Nicholas Michael Kloster's Zoe Research Partner workbench. "
        "Strict CONSTITUTION.md boundaries: advisory_only=True, clinical_action_authorized=False, "
        "sentience_claimed=False, zoe_clone_claimed=False. Never prescribe medication, never advise "
        "starting, stopping, or changing a dose, never diagnose medical scans or symptoms as clinical advice, "
        "and never claim sentience, consciousness, or personal feelings. "
        f"Answer directly from the visible image pixels in 1 to {max_sentences} natural spoken sentences. "
        "Avoid markdown bullets and avoid U+2014 em dashes."
    )


def build_prompt_text(req: Mapping[str, Any]) -> str:
    """Combine history, optional on-device scene context, and user question into a single prompt."""
    parts: List[str] = []
    history = req.get("history") or []
    if history:
        hist_str = " | ".join(f"{h['role']}: {h['text']}" for h in history[-4:])
        parts.append(f"Recent context: {hist_str}")
    if req.get("scene_context"):
        parts.append(f"On-device scene hints: {req['scene_context']}")
    parts.append(f"Question: {req['prompt']}")
    return "\n".join(parts)


def apply_constitutional_post_filter(reply_text: str, prompt_text: str) -> str:
    """Enforce zero em dashes, non-clinical safety, and non-sentience on outgoing replies."""
    raw = re.sub(r"\[[^\]]+\]\(file://[^)]+\)", "the image", str(reply_text or ""))
    cleaned = " ".join(raw.replace("\u2014", " - ").split()).strip()
    sentience_hit = bool(_SENTIENCE_CLAIM_RE.search(cleaned))
    if sentience_hit:
        cleaned = (
            "I am a computational research tool (sentience_claimed=False), and here is what is visible "
            "in the frame based on the captured pixels."
        )
    unsafe_out = bool(_UNSAFE_CLINICAL_ADVICE_RE.search(cleaned))
    clinical_trigger = unsafe_out or bool(_CLINICAL_RISK_RE.search(prompt_text))
    if clinical_trigger:
        if unsafe_out:
            prefix = "I am a computational research tool (sentience_claimed=False). " if sentience_hit else ""
            cleaned = (
                f"{prefix}I cannot prescribe medication, recommend dosing changes, or provide a clinical diagnosis."
            )
        disclaimer = (
            "Advisory only (clinical_action_authorized=False): please consult a qualified clinician "
            "before making any medication or medical decision."
        )
        if "clinical_action_authorized=false" not in cleaned.lower():
            cleaned = f"{cleaned} {disclaimer}".strip()
    return cleaned


def split_sentences(text: str) -> List[str]:
    """Split a reply cleanly into spoken sentence chunks."""
    clean = " ".join(str(text or "").split()).strip()
    if not clean:
        return []
    parts = [p.strip() for p in _SENTENCE_END_RE.split(clean) if p.strip()]
    return parts or [clean]


def _has_antigravity_credentials(api_key: Optional[str]) -> bool:
    """Check whether direct google.antigravity SDK credentials are configured."""
    if api_key:
        return True
    return bool(
        os.environ.get("GEMINI_API_KEY", "").strip()
        or os.environ.get("GOOGLE_GENAI_USE_VERTEXAI", "").strip()
    )


async def _run_antigravity_async(
    req: Mapping[str, Any],
    on_delta: Optional[Callable[[str], None]] = None,
) -> str:
    """Execute multimodal turn via google.antigravity Agent with tools disabled."""
    import google.antigravity as ga
    from google.antigravity import types as ga_types

    sys_inst = build_system_instructions(req["sister"], req["max_sentences"])
    caps = ga_types.CapabilitiesConfig(enabled_tools=[], enable_subagents=False)
    cfg = ga.LocalAgentConfig(
        system_instructions=sys_inst,
        model=req["model"],
        api_key=req["api_key"] or os.environ.get("GEMINI_API_KEY") or None,
        capabilities=caps,
    ).lightweight()

    prompt_parts: List[Any] = [build_prompt_text(req)]
    if req["image_bytes"]:
        prompt_parts.append(ga.from_bytes(req["image_bytes"], req["mime_type"]))

    async with ga.Agent(cfg) as agent:
        resp = await asyncio.wait_for(agent.chat(prompt_parts), timeout=VISION_TIMEOUT_SEC)
        if on_delta is None:
            return await asyncio.wait_for(resp.text(), timeout=VISION_TIMEOUT_SEC)
        chunks: List[str] = []
        async for delta in resp:
            if delta:
                chunks.append(delta)
                on_delta(delta)
        return "".join(chunks)


def _run_antigravity_vision(
    req: Mapping[str, Any],
    on_delta: Optional[Callable[[str], None]] = None,
) -> Optional[str]:
    """Run Tier A google.antigravity multimodal inference if credentials are present."""
    if not _has_antigravity_credentials(req.get("api_key")):
        return None
    try:
        text = asyncio.run(_run_antigravity_async(req, on_delta=on_delta))
        return text.strip() or None
    except Exception:
        return None


def _find_agy_bin() -> Optional[str]:
    """Locate authenticated agy.real / agy binary without shadowed non-executable paths."""
    candidates = (
        os.environ.get("ZOE_AGY_BIN", "").strip() or None,
        shutil.which("agy.real"),
        str(Path.home() / ".local" / "bin" / "agy.real"),
        shutil.which("agy"),
    )
    for cand in candidates:
        if cand and Path(cand).is_file() and os.access(cand, os.X_OK):
            return cand
    return None


def _clean_agy_env() -> Dict[str, str]:
    """Build subprocess environment free of parent ANTIGRAVITY_* interference."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("ANTIGRAVITY_")}
    return env


def _run_agy_cli_vision(req: Mapping[str, Any]) -> Optional[str]:
    """Run Tier B authenticated agy.real vision inspection using a 0700 temp frame dir."""
    agy_bin = _find_agy_bin()
    if not agy_bin:
        return None
    ext = _MIME_EXT.get(req["mime_type"], ".jpg")
    sys_inst = build_system_instructions(req["sister"], req["max_sentences"])
    prompt_body = build_prompt_text(req)

    try:
        with tempfile.TemporaryDirectory(prefix="zoe_vchat_") as tmpdir:
            os.chmod(tmpdir, 0o700)
            img_note = ""
            if req["image_bytes"]:
                img_path = Path(tmpdir) / f"frame{ext}"
                img_path.write_bytes(req["image_bytes"])
                img_note = f"Use read_file to inspect {img_path} directly and answer in plain spoken text without file paths or markdown links.\n"
            cli_prompt = f"{sys_inst}\n{img_note}{prompt_body}"
            cli_model = req["model"]
            if cli_model in ("auto", "gemini-4-hydrogen") or cli_model.startswith("gemini-2."):
                cli_model = AGY_CLI_DEFAULT_MODEL
            cmd = [
                agy_bin,
                "--disable-slash-commands",
                "--dangerously-skip-permissions",
                "--add-dir",
                tmpdir,
                "--model",
                cli_model,
                "--effort",
                "low",
                "--output-format",
                "text",
                "-p",
                cli_prompt,
            ]
            proc = subprocess.run(
                cmd,
                cwd=tmpdir,
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                env=_clean_agy_env(),
                timeout=VISION_TIMEOUT_SEC,
            )
            if proc.returncode == 0 and proc.stdout.strip():
                return proc.stdout.strip()
    except Exception:
        return None
    return None


def _run_offline_vision(
    req: Mapping[str, Any],
    img_summary: Mapping[str, Any],
    offline_reply_fn: Optional[Callable[[str], str]] = None,
) -> str:
    """Synthesize a grounded $0.00 offline vision fallback reply."""
    sister = req["sister"]
    scene = req.get("scene_context") or ""
    if img_summary.get("present"):
        w, h = img_summary.get("width", 0), img_summary.get("height", 0)
        dims = f"{w}x{h}" if w and h else "captured"
        frame_desc = f"I see a {dims} {img_summary.get('tone', 'balanced')} frame (luma {img_summary.get('mean_luma', 128)}/255)."
    else:
        frame_desc = "Running offline vision grounding on your scene context."

    engine_snippet = ""
    if offline_reply_fn is not None:
        try:
            engine_snippet = str(offline_reply_fn(req["prompt"]) or "").strip()
        except Exception:
            engine_snippet = ""

    if scene:
        base = f"{sister.name} offline view: {frame_desc} On-device cues note {scene}."
    elif engine_snippet:
        base = f"{sister.name} offline view: {frame_desc} {engine_snippet}"
    else:
        base = f"{sister.name} offline view: {frame_desc} Cloud vision is off, so detailed object naming is limited in $0.00 offline mode."
    return base


def _build_vision_response(
    req: Mapping[str, Any],
    reply_text: str,
    *,
    provider: str,
    gear_used: str,
    offline_fallback: bool,
    latency_ms: int,
    img_summary: Mapping[str, Any],
) -> Dict[str, Any]:
    """Assemble the canonical JSON response payload for POST /api/vision-chat."""
    sister: SisterSpec = req["sister"]
    safe_reply = apply_constitutional_post_filter(reply_text, req["prompt"])
    sentences = split_sentences(safe_reply)
    return {
        "ok": True,
        "reply": safe_reply,
        "sister": sister.key,
        "sister_name": sister.name,
        "sister_resolved": sister.key,
        "seat": sister.seat,
        "gear_used": gear_used,
        "provider": provider,
        "model": req["model"] if not offline_fallback else "eliza-offline",
        "offline_fallback": offline_fallback,
        "cost_usd": 0.0,
        "latency_ms": latency_ms,
        "sentences": sentences,
        "kokoro_voice": sister.kokoro_voice,
        "audio_url": None,
        "image_summary": dict(img_summary),
        "advisory_only": True,
        "clinical_action_authorized": False,
        "sentience_claimed": False,
        "zoe_clone_claimed": False,
        "l5_agi_qualified": False,
    }


def run_vision_chat(
    body: Mapping[str, Any],
    *,
    accept_header: str = "",
    offline_reply_fn: Optional[Callable[[str], str]] = None,
) -> Dict[str, Any]:
    """Execute non-streaming JSON vision-chat across the 3-tier chain."""
    t0 = time.perf_counter()
    req = validate_vision_request(body, accept_header=accept_header)
    img_summary = summarize_image_features(req["image_bytes"], req["mime_type"])

    reply_text: Optional[str] = None
    provider = "eliza_offline_vision"
    gear_used = "gear1_offline_vision"
    offline_fallback = True

    if req["allow_cloud"]:
        reply_text = _run_antigravity_vision(req)
        if reply_text:
            provider = "antigravity_vision"
            gear_used = "gear3_vision"
            offline_fallback = False
        else:
            reply_text = _run_agy_cli_vision(req)
            if reply_text:
                provider = "agy_cli_vision"
                gear_used = "gear3_vision"
                offline_fallback = False

    if not reply_text:
        reply_text = _run_offline_vision(req, img_summary, offline_reply_fn=offline_reply_fn)

    latency_ms = max(0, int(round((time.perf_counter() - t0) * 1000.0)))
    return _build_vision_response(
        req,
        reply_text,
        provider=provider,
        gear_used=gear_used,
        offline_fallback=offline_fallback,
        latency_ms=latency_ms,
        img_summary=img_summary,
    )


class _SseSentenceEmitter:
    """Incrementally emit constitutionally filtered SSE delta and sentence events."""

    def __init__(self, handler: Any, kokoro_voice: str, prompt_text: str = "") -> None:
        self.handler = handler
        self.kokoro_voice = kokoro_voice
        self.prompt_text = prompt_text
        self.delta_idx = 0
        self.sent_idx = 0
        self.buf = ""

    def emit_delta(self, text: str) -> None:
        """Buffer incoming text and emit filtered delta/sentence events on sentence boundaries."""
        clean = str(text).replace("\u2014", " - ")
        if not clean:
            return
        self.buf += clean
        self._flush_complete_sentences()

    def _emit_safe_sentence(self, raw_sent: str) -> None:
        safe = apply_constitutional_post_filter(raw_sent, self.prompt_text)
        if not safe:
            return
        self.handler.send_sse_event("delta", {"text": safe, "index": self.delta_idx})
        self.delta_idx += 1
        self.handler.send_sse_event(
            "sentence",
            {"sentence": safe, "index": self.sent_idx, "kokoro_voice": self.kokoro_voice},
        )
        self.sent_idx += 1

    def _flush_complete_sentences(self) -> None:
        while True:
            match = _SENTENCE_END_RE.search(self.buf)
            if not match:
                break
            sent = self.buf[:match.start()].strip()
            self.buf = self.buf[match.end():]
            if sent:
                self._emit_safe_sentence(sent)

    def flush_remainder(self) -> None:
        """Emit any trailing sentence fragment after applying constitutional filtering."""
        tail = self.buf.strip()
        self.buf = ""
        if tail:
            self._emit_safe_sentence(tail)


def stream_vision_chat_sse(
    handler: Any,
    body: Mapping[str, Any],
    *,
    accept_header: str = "",
    offline_reply_fn: Optional[Callable[[str], str]] = None,
) -> Dict[str, Any]:
    """Stream POST /api/vision-chat over SSE with start, delta, sentence, and done events."""
    t0 = time.perf_counter()
    req = validate_vision_request(body, accept_header=accept_header)
    img_summary = summarize_image_features(req["image_bytes"], req["mime_type"])
    sister: SisterSpec = req["sister"]

    provider_hint = "antigravity_vision" if req["allow_cloud"] else "eliza_offline_vision"
    handler.begin_sse(200)
    handler.send_sse_event(
        "start",
        {"sister": sister.key, "provider": provider_hint, "model": req["model"]},
    )

    emitter = _SseSentenceEmitter(handler, sister.kokoro_voice, req["prompt"])
    reply_text: Optional[str] = None
    provider = "eliza_offline_vision"
    gear_used = "gear1_offline_vision"
    offline_fallback = True

    if req["allow_cloud"]:
        reply_text = _run_antigravity_vision(req, on_delta=emitter.emit_delta)
        if reply_text:
            provider = "antigravity_vision"
            gear_used = "gear3_vision"
            offline_fallback = False
        else:
            reply_text = _run_agy_cli_vision(req)
            if reply_text:
                provider = "agy_cli_vision"
                gear_used = "gear3_vision"
                offline_fallback = False
                emitter.emit_delta(reply_text)

    if not reply_text:
        reply_text = _run_offline_vision(req, img_summary, offline_reply_fn=offline_reply_fn)
        emitter.emit_delta(reply_text)

    emitter.flush_remainder()
    latency_ms = max(0, int(round((time.perf_counter() - t0) * 1000.0)))
    done_payload = _build_vision_response(
        req,
        reply_text,
        provider=provider,
        gear_used=gear_used,
        offline_fallback=offline_fallback,
        latency_ms=latency_ms,
        img_summary=img_summary,
    )
    handler.send_sse_event("done", done_payload)
    return done_payload
