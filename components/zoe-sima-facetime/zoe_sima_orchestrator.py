"""
Zoe Mindful FaceTime + SIMA-Genie 4 Orchestrator (Python Backend)
=================================================================
Connects three Google Gemini v1beta surfaces into a single mindful, token-frugal
collaborative Creative Intelligence studio for Zoe (plus a deterministic $0.00
offline mock engine for local development and verification):

1. Gemini 4 Live (`gemini-4-live` via `client.aio.live.connect`):
   - Sub-second bidirectional FaceTime voice with `/v1beta/voices` lock.
   - `proactivity=ProactivityConfig(proactive_audio=True, proactive_video=True)`
     so Zoe notices camera sketches and Genie 4 world changes unprompted.
   - `thinking_level="LOW"` with a single `NON_BLOCKING` intent signal, keeping
     high-frequency motor JSON off the audio model to prevent verbalized tool calls.
   - `output_audio_transcription` + model text forwarding to `zoe_dialogue`.

2. Zoe-SIMA Motor Controller (`gemini-3.5-flash-lite` async sidecar):
   - Perceives 720p Genie 4 world frames + optional user screen sketches.
   - Applies Zoe's CRI Mindfulness Gate (`ANSWER` | `ASK` | `ABSTAIN`):
     * `ANSWER`  -> Emits discrete `WASD` / arrow `user_action` packets.
     * `ASK`     -> Pauses movement, emits WS telemetry + `zoe_dialogue`, and pushes
                    a Guided Vision reframing cue to `gemini-4-live` via
                    `send_context_update` (64-token LOW mode).
     * `ABSTAIN` -> Yields cleanly to human `WASD` control (also safe fallback on
                    empty or invalid model responses).

3. Genie 4 (`genie-4` via `client.aio.interactions.connect` WebSockets) +
   Gemini Omni 1.2 Flash (`gemini-omni-1.2-flash` cached <48 KB 16:9 seeds):
   - Bursts into live 24 fps / 48 kHz interactive worlds only on spatial intent.
   - Pulses mid-session text edits (10x @ 150 ms) across step boundaries.
   - Guarantees `await genie_conn.complete()` at the 75s coherence sweet spot
     (before the 120s hard cap), on idle auto-sleep, or on explicit stop/disconnect
     to halt $0.10/sec world billing.
"""

from __future__ import annotations

import argparse
import asyncio
import base64
import binascii
import contextlib
import io
import json
import logging
import math
import os
import time
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any, Literal

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, JSONResponse, Response
from google import genai
from google.genai import types
from PIL import Image, UnidentifiedImageError
from pydantic import BaseModel, Field

try:
    from .zoe_sima_mock import MOCK_LANDMARKS, MockGenAIClient
except ImportError:  # pragma: no cover - direct script execution fallback
    from zoe_sima_mock import MOCK_LANDMARKS, MockGenAIClient  # type: ignore[no-redef]

logger = logging.getLogger("zoe.mindful_studio")
if not logger.handlers:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
    )

COMPONENT_DIR = Path(__file__).resolve().parent
STATIC_DIR = COMPONENT_DIR / "static"
ASSETS_DIR = STATIC_DIR / "assets"
ALLOWED_ASSET_EXTENSIONS = frozenset({".jpg", ".jpeg", ".png", ".webp"})


# ---------------------------------------------------------------------------
# 1. Constitutional Invariants, Token Rates, Landmarks & StudioConfig
# ---------------------------------------------------------------------------

CONSTITUTIONAL_INVARIANTS: dict[str, Any] = {
    "advisory_only": True,
    "clinical_action_authorized": False,
    "cure_claim": False,
    "wet_lab_validation_required": True,
    "sentience_claimed": False,
    "zoe_clone_claimed": False,
    "l5_agi_qualified": False,
    "brand_identity": "Creative Intelligence",
    "ai_branding_on_zoe": False,
}

RATES: dict[str, float | int] = {
    "GENIE_TOK_PER_SEC": 5760,
    "GENIE_USD_PER_M": 17.5,
    "LIVE_VIDEO_USD_PER_M": 1.0,
    "LIVE_VOICE_USD_PER_SEC": 0.023 / 60.0,
    "MEDIA_LOW_TOK": 64,
    "MEDIA_HIGH_TOK": 256,
}

LANDMARKS: list[dict[str, Any]] = [
    {"id": "spine", "name": "MZ-01 Titanium Spine Rig", "x": 0.51, "y": 0.58},
    {"id": "calipers", "name": "Brass Calipers & Blueprints", "x": 0.42, "y": 0.74},
    {"id": "window", "name": "Rain-Speckled Studio Window", "x": 0.84, "y": 0.42},
]

_TRUTHY_STRINGS = frozenset({"1", "true", "yes", "on"})
_DUMMY_KEY_PREFIXES = ("mock", "test", "demo", "dummy", "placeholder")
_VALID_SCENARIOS = frozenset({"offcenter", "center_spine", "sima_window", "handoff_75s"})


def _env_str(name: str, default: str) -> str:
    val = os.getenv(name)
    if val is None:
        return default
    stripped = val.strip()
    return stripped if stripped else default


def _env_float(name: str, default: float) -> float:
    val = os.getenv(name)
    if val is None or not val.strip():
        return default
    try:
        parsed = float(val.strip())
        return parsed if math.isfinite(parsed) and parsed > 0 else default
    except ValueError:
        return default


def _env_bool(name: str, default: bool = False) -> bool:
    val = os.getenv(name)
    if val is None or not val.strip():
        return default
    return val.strip().lower() in _TRUTHY_STRINGS


def resolve_studio_mode(
    api_key: str | None = None,
    force_mock_env: str | bool | None = None,
) -> Literal["mock", "live"]:
    """
    Determines whether the bridge operates in `$0.00` offline mock mode or live
    `google-genai` v1beta mode.
    """
    if isinstance(force_mock_env, bool):
        if force_mock_env:
            return "mock"
    elif isinstance(force_mock_env, str):
        if force_mock_env.strip().lower() in _TRUTHY_STRINGS:
            return "mock"

    if api_key is None:
        return "mock"
    cleaned = api_key.strip()
    if not cleaned:
        return "mock"
    if cleaned.lower().startswith(_DUMMY_KEY_PREFIXES):
        return "mock"
    return "live"


@dataclass(frozen=True)
class StudioConfig:
    api_version: str = "v1beta"
    live_model: str = "gemini-4-live"
    sima_motor_model: str = "gemini-3.5-flash-lite"
    genie_model: str = "genie-4"
    omni_model: str = "gemini-omni-1.2-flash"

    # Voices API: Tier-3 replicated `voice_...`, stateless `voicekey_...`,
    # or prebuilt catalog names (e.g., "Kore", "Aoede", "Zephyr").
    zoe_voice: str = field(default_factory=lambda: _env_str("ZOE_VOICE_ID", "Kore"))
    language_code: str = "en-US"
    force_mock: bool = field(default_factory=lambda: _env_bool("ZOE_STUDIO_MOCK", False))

    # Genie 4 session & SCTP/WebSocket payload limits
    max_seed_jpeg_bytes: int = 48 * 1024  # Keep <48 KB so base64 JSON fits 64 KB SCTP
    genie_soft_handoff_sec: float = field(
        default_factory=lambda: _env_float("ZOE_GENIE_SOFT_HANDOFF_SEC", 75.0)
    )
    genie_idle_sleep_sec: float = field(
        default_factory=lambda: _env_float("ZOE_GENIE_IDLE_SLEEP_SEC", 15.0)
    )
    genie_text_pulse_count: int = 10
    genie_text_pulse_interval_sec: float = 0.15
    sima_tick_hz: float = field(
        default_factory=lambda: _env_float("ZOE_SIMA_TICK_HZ", 2.0)
    )
    genie_mock_fps: float = field(
        default_factory=lambda: _env_float("ZOE_GENIE_MOCK_FPS", 12.0)
    )


class StudioGear(str, Enum):
    REST_OMNI = "rest_omni"
    GUIDED_VISION = "guided_vision"
    GENIE_BURST = "genie_burst"


class CriGate(str, Enum):
    ANSWER = "ANSWER"
    ASK = "ASK"
    ABSTAIN = "ABSTAIN"


NATIVE_GENIE_KEYS = frozenset({
    "key_w", "key_a", "key_s", "key_d",
    "arrow_up", "arrow_down", "arrow_left", "arrow_right",
})


class MotorAction(BaseModel):
    input: Literal[
        "key_w", "key_a", "key_s", "key_d",
        "arrow_up", "arrow_down", "arrow_left", "arrow_right",
    ]
    hold_ms: int = Field(default=300, ge=80, le=1200)


class SimaPolicyDecision(BaseModel):
    cri_gate: CriGate
    actions: list[MotorAction] = Field(default_factory=list)
    reframe_cue: str | None = Field(
        default=None,
        description="Spoken Guided Vision cue when cri_gate == ASK (e.g. pan gently right).",
    )
    world_event_prompt: str | None = Field(
        default=None,
        description="Optional Genie 4 mid-session lighting/object shift if goal requires it.",
    )
    goal_reached: bool = False


# ---------------------------------------------------------------------------
# 2. Voices API Helper (`/v1beta/voices`) & SpeechConfig Builder
# ---------------------------------------------------------------------------

class ZoeVoiceManager:
    """Manages Zoe's vocal identity across prebuilt and replicated Voices API resources."""

    def __init__(self, client: Any, cfg: StudioConfig) -> None:
        self._client = client
        self._cfg = cfg

    async def list_prebuilt_voices(self) -> list[str]:
        """Queries GET /v1beta/voices?type=prebuilt."""
        pager = await self._client.aio.voices.list(config={"type": ["prebuilt"]})
        return [v.name for v in pager if getattr(v, "name", None)]

    def build_live_speech_config(self) -> types.SpeechConfig:
        """
        Builds a Gemini 4 Live SpeechConfig supporting prebuilt names,
        Tier-3 replicated `voice_...` IDs, and stateless `voicekey_...` tokens.
        """
        voice_ref = self._cfg.zoe_voice
        if voice_ref.startswith(("voice_", "voicekey_")):
            voice_cfg = types.VoiceConfig(voice=voice_ref)
        else:
            voice_cfg = types.VoiceConfig(
                prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name=voice_ref)
            )
        return types.SpeechConfig(
            language_code=self._cfg.language_code,
            voice_config=voice_cfg,
        )


# ---------------------------------------------------------------------------
# 3. Omni 1.2 Flash Seed Compressor (< 48 KB 16:9 JPEG for Genie 4)
# ---------------------------------------------------------------------------

def _validate_image_bytes(raw_image_bytes: bytes) -> None:
    """Validates that raw bytes decode cleanly as a bounded image."""
    if not raw_image_bytes:
        raise ValueError("Image payload must not be empty.")
    try:
        with Image.open(io.BytesIO(raw_image_bytes)) as img:
            img.load()
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError, SyntaxError) as exc:
        raise ValueError(f"Invalid or corrupted image payload: {exc}") from exc


def compress_seed_image_under_48kb(
    raw_image_bytes: bytes,
    max_bytes: int = 48 * 1024,
) -> str:
    """Resizes across a 16:9 ladder (1280x720 down to 320x180) and tunes JPEG <= max_bytes."""
    if not raw_image_bytes:
        raise ValueError("Reference seed image payload must not be empty.")
    try:
        with Image.open(io.BytesIO(raw_image_bytes)) as img:
            rgb = img.convert("RGB")
            for target_size in (
                (1280, 720),
                (960, 540),
                (768, 432),
                (640, 360),
                (480, 270),
                (384, 216),
                (320, 180),
            ):
                resized = rgb.resize(target_size, Image.Resampling.LANCZOS)
                for quality in (82, 72, 62, 52, 42, 32, 24, 18, 12):
                    buf = io.BytesIO()
                    resized.save(
                        buf,
                        format="JPEG",
                        quality=quality,
                        optimize=True,
                        subsampling=2,
                    )
                    payload = buf.getvalue()
                    if len(payload) <= max_bytes:
                        return base64.b64encode(payload).decode("ascii")
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError, SyntaxError) as exc:
        raise ValueError(f"Invalid or corrupted reference seed image: {exc}") from exc
    raise ValueError(f"Unable to compress reference seed frame within {max_bytes} bytes.")


async def generate_omni_atelier_loop(
    client: Any,
    cfg: StudioConfig,
    scene_prompt: str,
    reference_images_b64: list[str] | None = None,
) -> Any:
    """
    Uses `gemini-omni-1.2-flash` on the Interactions API to pre-render a consistent
    3-15s studio resting loop (supporting up to 6 character/environment ref images).
    """
    inputs: list[dict[str, Any]] = [
        {
            "type": "text",
            "text": (
                f"{scene_prompt} "
                "Audio: Quiet room acoustics, soft rain on glass, subtle bench Foley, "
                "strictly zero spoken words or voiceover."
            ),
        }
    ]
    for b64_img in (reference_images_b64 or [])[:6]:
        inputs.append({"type": "image", "mime_type": "image/jpeg", "data": b64_img})

    return await client.aio.interactions.create(
        model=cfg.omni_model,
        input=inputs,
    )


# ---------------------------------------------------------------------------
# 4. Genie 4 Live WebSocket Session Wrapper (`interactions.connect`)
# ---------------------------------------------------------------------------

@dataclass
class GenieWorldSession:
    """Manages a single bounded Genie 4 world session with guaranteed complete() teardown."""

    client: Any
    cfg: StudioConfig
    on_video_frame: Any       # async def callback(jpeg_b64: str) -> None
    on_foley_pcm: Any         # async def callback(pcm_b64: str) -> None
    on_soft_handoff: Any      # async def callback(reason: str) -> None

    auto_sleep: bool = True
    _conn: Any = None
    _conn_cm: Any = None
    _reader_task: asyncio.Task[None] | None = None
    _watchdog_task: asyncio.Task[None] | None = None
    _pulse_tasks: set[asyncio.Task[None]] = field(default_factory=set)
    _started_at: float = 0.0
    _last_action_at: float = 0.0
    latest_frame_b64: str | None = None
    active: bool = False
    complete_calls: int = 0
    last_stop_reason: str | None = None

    @property
    def elapsed_sec(self) -> float:
        if not self.active or self._started_at <= 0.0:
            return 0.0
        return max(0.0, time.monotonic() - self._started_at)

    def set_auto_sleep(self, enabled: bool) -> None:
        self.auto_sleep = bool(enabled)
        if enabled:
            self._last_action_at = time.monotonic()

    async def start(self, world_prompt: str, seed_jpeg_b64: str | None = None) -> str:
        """Creates a `genie-4` interaction on v1beta, connects WS, and sends `world_setup`."""
        if self.active or self._conn is not None:
            await self.stop("recycling existing Genie 4 session")
        self._clear_world_keys()

        interaction = await self.client.aio.interactions.create(model=self.cfg.genie_model)
        self._conn_cm = self.client.aio.interactions.connect(interaction.id)
        self._conn = await self._conn_cm.__aenter__()

        foley_safe_prompt = (
            f"{world_prompt.strip()} "
            "Audio: Synchronized 48 kHz stereo broadband room Foley, footsteps, and "
            "ambient acoustics only; strictly no spoken character dialogue."
        )
        setup_event: dict[str, Any] = {
            "event_type": "world_setup",
            "world_prompt": {"text": foley_safe_prompt},
        }
        if seed_jpeg_b64:
            setup_event["reference_image"] = {
                "mime_type": "image/jpeg",
                "data": seed_jpeg_b64,
            }

        await self._conn.send(setup_event)
        now = time.monotonic()
        self._started_at = now
        self._last_action_at = now
        self.active = True

        self._reader_task = asyncio.create_task(self._read_stream_loop())
        self._watchdog_task = asyncio.create_task(self._coherence_and_idle_watchdog())
        logger.info("Genie 4 session %s started.", interaction.id)
        return interaction.id

    async def send_key_tap(self, key_name: str, hold_ms: int = 300) -> None:
        """Emits discrete `user_action` key_down / key_up events (`WASD` & arrow keys)."""
        if not self.active or not self._conn or key_name not in NATIVE_GENIE_KEYS:
            return
        self._last_action_at = time.monotonic()
        await self._conn.send({
            "event_type": "user_action",
            "action": "key_down",
            "input": key_name,
        })
        await asyncio.sleep(max(0.08, min(hold_ms / 1000.0, 1.2)))
        if self.active and self._conn:
            await self._conn.send({
                "event_type": "user_action",
                "action": "key_up",
                "input": key_name,
            })

    async def set_key_state(self, key_name: str, is_down: bool) -> None:
        """Forwards direct manual key_down / key_up events from the user's keyboard."""
        if not self.active or not self._conn or key_name not in NATIVE_GENIE_KEYS:
            return
        self._last_action_at = time.monotonic()
        await self._conn.send({
            "event_type": "user_action",
            "action": "key_down" if is_down else "key_up",
            "input": key_name,
        })

    def schedule_world_text_pulse(self, event_text: str) -> asyncio.Task[None]:
        """Spawns and tracks a `pulse_world_text_event` background task."""
        task = asyncio.create_task(self.pulse_world_text_event(event_text))
        self._pulse_tasks.add(task)
        task.add_done_callback(self._pulse_tasks.discard)
        return task

    async def pulse_world_text_event(self, event_text: str) -> None:
        """
        Genie 4 samples text steering once per generation step; pulsing 10 times
        at 150 ms intervals (~1.5s) ensures clean uptake without hard cuts.
        """
        if not self.active or not self._conn:
            return
        cur = asyncio.current_task()
        registered = False
        if cur is not None and cur not in (self._reader_task, self._watchdog_task):
            self._pulse_tasks.add(cur)
            registered = True
        try:
            self._last_action_at = time.monotonic()
            for _ in range(self.cfg.genie_text_pulse_count):
                if not self.active or not self._conn:
                    break
                await self._conn.send({"event_type": "input", "content": event_text})
                await asyncio.sleep(self.cfg.genie_text_pulse_interval_sec)
        finally:
            if registered and cur is not None:
                self._pulse_tasks.discard(cur)

    async def _read_stream_loop(self) -> None:
        """Demuxes 1280x720 video frames and 48 kHz stereo PCM Foley audio."""
        try:
            async for msg in self._conn:
                if not self.active:
                    break
                video_chunk = getattr(msg, "video", None) or (
                    msg.get("video") if isinstance(msg, dict) else None
                )
                audio_chunk = getattr(msg, "audio", None) or (
                    msg.get("audio") if isinstance(msg, dict) else None
                )
                if video_chunk:
                    b64_frame = (
                        base64.b64encode(video_chunk).decode("ascii")
                        if isinstance(video_chunk, (bytes, bytearray))
                        else str(video_chunk)
                    )
                    self.latest_frame_b64 = b64_frame
                    await self.on_video_frame(b64_frame)
                if audio_chunk:
                    b64_pcm = (
                        base64.b64encode(audio_chunk).decode("ascii")
                        if isinstance(audio_chunk, (bytes, bytearray))
                        else str(audio_chunk)
                    )
                    await self.on_foley_pcm(b64_pcm)
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            logger.warning("Genie 4 stream ended: %s", exc)

    async def _coherence_and_idle_watchdog(self) -> None:
        """Enforces the 75s coherence handoff and mindful idle auto-sleep."""
        poll_interval = min(
            0.25,
            max(
                0.02,
                min(self.cfg.genie_soft_handoff_sec, self.cfg.genie_idle_sleep_sec) / 5.0,
            ),
        )
        try:
            while self.active:
                await asyncio.sleep(poll_interval)
                if not self.active:
                    break
                now = time.monotonic()
                elapsed = now - self._started_at
                idle = now - self._last_action_at
                if elapsed >= self.cfg.genie_soft_handoff_sec:
                    await self.on_soft_handoff("75s_coherence_sweet_spot")
                    break
                if self.auto_sleep and idle >= self.cfg.genie_idle_sleep_sec:
                    await self.on_soft_handoff("mindful_idle_sleep")
                    break
        except asyncio.CancelledError:
            raise

    def _clear_world_keys(self) -> None:
        world_state = getattr(self.client, "world_state", None)
        if world_state is not None:
            clear_fn = getattr(world_state, "clear_keys", None)
            if callable(clear_fn):
                clear_fn()
            else:
                pressed = getattr(world_state, "pressed_keys", None)
                if isinstance(pressed, set):
                    pressed.clear()

    async def stop(self, reason: str = "manual_complete") -> None:
        """
        Calls `await conn.complete()` inside `try/finally` so server-side generation
        and world billing stop immediately without self-cancellation deadlocks.
        """
        self._clear_world_keys()
        if not self.active and self._conn is None and self._conn_cm is None:
            return
        self.active = False
        self.last_stop_reason = reason

        current = asyncio.current_task()
        tasks_to_cancel = [
            task
            for task in (self._watchdog_task, self._reader_task, *tuple(self._pulse_tasks))
            if task is not None and task is not current and not task.done()
        ]
        for task in tasks_to_cancel:
            task.cancel()
        for task in tasks_to_cancel:
            with contextlib.suppress(asyncio.CancelledError):
                await task

        self._watchdog_task = None
        self._reader_task = None
        self._pulse_tasks.clear()

        conn = self._conn
        conn_cm = self._conn_cm
        self._conn = None
        self._conn_cm = None

        try:
            if conn is not None:
                self.complete_calls += 1
                try:
                    await conn.complete()
                except Exception as exc:
                    logger.warning("Genie 4 complete() warning (%s): %s", reason, exc)
        finally:
            self._clear_world_keys()
            if conn_cm is not None:
                with contextlib.suppress(Exception):
                    await conn_cm.__aexit__(None, None, None)

        logger.info("Genie 4 session terminated cleanly (%s).", reason)


# ---------------------------------------------------------------------------
# 5. SIMA-Style Embodied Motor Controller (`gemini-3.5-flash-lite` + CRI Gate)
# ---------------------------------------------------------------------------

class ZoeSimaMotorController:
    """
    Translates live Genie 4 screen pixels + spoken goals + optional user canvas sketches
    into discrete WASD/camera `user_action` steps, gated by Zoe's CRI check.
    """

    SYSTEM_PROMPT = (
        "You are Zoe's embodied SIMA motor policy inside a 16:9 3D studio world. "
        "Given the current world frame, active shared goal, and optional normalized "
        "(0..1) user sketch waypoints, output JSON matching SimaPolicyDecision.\n"
        "- Set cri_gate='ANSWER' and emit 1-2 smooth WASD/arrow actions when the path is clear.\n"
        "- Set cri_gate='ASK' with a gentle reframe_cue if the target is off-frame or ambiguous.\n"
        "- Set cri_gate='ABSTAIN' if no movement is needed or confidence is low.\n"
        "- Set goal_reached=true as soon as we arrive cleanly in front of the target."
    )

    def __init__(self, client: Any, cfg: StudioConfig) -> None:
        self._client = client
        self._cfg = cfg

    async def plan_next_step(
        self,
        frame_jpeg_b64: str,
        goal_description: str,
        sketch_waypoints: list[tuple[float, float]] | None = None,
        fine_inspection: bool = False,
    ) -> SimaPolicyDecision:
        sketch_hint = (
            f"User sketched normalized screen path waypoints: {sketch_waypoints}"
            if sketch_waypoints
            else "No screen sketch overlay."
        )
        resolution = (
            types.MediaResolution.MEDIA_RESOLUTION_HIGH
            if fine_inspection
            else types.MediaResolution.MEDIA_RESOLUTION_LOW
        )

        try:
            frame_bytes = base64.b64decode(frame_jpeg_b64, validate=True)
            response = await self._client.aio.models.generate_content(
                model=self._cfg.sima_motor_model,
                contents=[
                    types.Part.from_bytes(
                        data=frame_bytes,
                        mime_type="image/jpeg",
                    ),
                    types.Part.from_text(
                        text=f"Shared goal: {goal_description}\n{sketch_hint}"
                    ),
                ],
                config=types.GenerateContentConfig(
                    system_instruction=self.SYSTEM_PROMPT,
                    media_resolution=resolution,
                    temperature=0.15,
                    response_mime_type="application/json",
                    response_schema=SimaPolicyDecision,
                ),
            )
            raw_text = getattr(response, "text", None)
            if not isinstance(raw_text, str) or not raw_text.strip():
                logger.warning("SIMA policy returned empty text; falling back to CRI ABSTAIN.")
                return SimaPolicyDecision(cri_gate=CriGate.ABSTAIN)
            return SimaPolicyDecision.model_validate_json(raw_text)
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            logger.warning("SIMA policy parse/call failure (%s); falling back to CRI ABSTAIN.", exc)
            return SimaPolicyDecision(cri_gate=CriGate.ABSTAIN)


# ---------------------------------------------------------------------------
# 6. Unified Mindful FaceTime Bridge (`gemini-4-live` + Guided Vision + Genie 4)
# ---------------------------------------------------------------------------

ZOE_LIVE_SYSTEM_INSTRUCTION = """
You are Zoe, a warm, perceptive Creative Intelligence collaborative partner ("we" / "you + I")
on a live FaceTime + shared-studio call. This is a non-clinical computational creative studio
(advisory only; measurement != evidence != belief update != action).
- Describe shared visual facts first, note patterns second, and propose choices together third.
- Guided Vision Mindfulness: when frames arrive at MEDIA_RESOLUTION_LOW and an object or sketch
  is off-center or tilted, gently guide framing ("let's pan slightly right so we have it centered")
  before escalating resolution or waking the 3D world.
- Call `set_spatial_intent` ONLY when we explicitly decide to step into, walk around, or rest
  from the interactive 3D studio world. Never read function names or JSON aloud.
""".strip()

SET_SPATIAL_INTENT_DECL = types.FunctionDeclaration(
    name="set_spatial_intent",
    description=(
        "Switches the studio viewport between calm cached Omni loop ('rest_omni'), "
        "mindful camera framing ('guided_vision'), or active 3D co-exploration ('genie_burst')."
    ),
    behavior=types.Behavior.NON_BLOCKING,
    parameters={
        "type": "OBJECT",
        "properties": {
            "target_gear": {
                "type": "STRING",
                "enum": ["rest_omni", "guided_vision", "genie_burst"],
            },
            "spatial_goal": {
                "type": "STRING",
                "description": "Concise shared goal inside the studio when entering genie_burst.",
            },
        },
        "required": ["target_gear"],
    },
)


def _build_live_connect_config(voice_mgr: ZoeVoiceManager) -> types.LiveConnectConfig:
    base_kwargs: dict[str, Any] = {
        "response_modalities": ["AUDIO"],
        "system_instruction": ZOE_LIVE_SYSTEM_INSTRUCTION,
        "speech_config": voice_mgr.build_live_speech_config(),
        "thinking_config": types.ThinkingConfig(thinking_level="LOW"),
        "proactivity": types.ProactivityConfig(
            proactive_audio=True,
            proactive_video=True,
        ),
        "media_resolution": types.MediaResolution.MEDIA_RESOLUTION_LOW,
        "tools": [types.Tool(function_declarations=[SET_SPATIAL_INTENT_DECL])],
    }
    if hasattr(types, "AudioTranscriptionConfig"):
        try:
            return types.LiveConnectConfig(
                **base_kwargs,
                output_audio_transcription=types.AudioTranscriptionConfig(),
            )
        except Exception as exc:  # pragma: no cover - SDK fallback guard
            logger.debug("output_audio_transcription unsupported by SDK config: %s", exc)
    return types.LiveConnectConfig(**base_kwargs)


def _decode_b64_field(msg: dict[str, Any], field_name: str) -> bytes:
    raw_val = msg.get(field_name)
    if not isinstance(raw_val, str) or not raw_val.strip():
        raise ValueError(f"Missing required base64 field '{field_name}'")
    try:
        return base64.b64decode(raw_val.strip(), validate=True)
    except (binascii.Error, ValueError) as exc:
        raise ValueError(f"Invalid base64 payload in '{field_name}'") from exc


def _parse_finite_float(value: Any, field_name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"'{field_name}' must be a finite number.")
    parsed = float(value)
    if not math.isfinite(parsed):
        raise ValueError(f"'{field_name}' must be a finite number.")
    return parsed


@dataclass
class ZoeMindfulBridgeSession:
    """Per-connection orchestrator bridging the browser client, Gemini 4 Live, SIMA, and Genie 4."""

    ws: WebSocket
    client: Any
    cfg: StudioConfig = field(default_factory=StudioConfig)
    mode: Literal["mock", "live"] = "mock"

    gear: StudioGear = StudioGear.REST_OMNI
    spatial_goal: str = ""
    auto_sleep: bool = True
    sketch_waypoints: list[tuple[float, float]] = field(default_factory=list)
    canonical_seed_b64: str | None = None
    mindful_tokens: int = 0
    brute_tokens: int = 0
    cloud_cost_usd: float = 0.0
    _live_session: Any = None
    _genie: GenieWorldSession | None = None
    _sima: ZoeSimaMotorController | None = None
    _sima_task: asyncio.Task[None] | None = None
    _gear_lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    _bg_tasks: set[asyncio.Task[None]] = field(default_factory=set)
    _last_proactive_world_frame_ts: float = 0.0
    _last_frame_cost_ts: float = 0.0

    def _effective_cost_usd(self) -> float:
        return 0.0 if self.mode == "mock" else round(self.cloud_cost_usd, 6)

    def _savings_pct(self) -> float:
        if self.brute_tokens <= 0:
            return 99.5
        return round(max(0.0, ((self.brute_tokens - self.mindful_tokens) / self.brute_tokens) * 100.0), 2)

    def _get_world_coords(self) -> tuple[float | None, float | None]:
        world_state = getattr(self.client, "world_state", None)
        if world_state is not None:
            return (
                round(float(getattr(world_state, "cam_x", 0.51)), 4),
                round(float(getattr(world_state, "cam_y", 0.58)), 4),
            )
        return (None, None)

    def _resolve_landmark_match(self, target_id: str | None = None) -> tuple[str | None, str | None]:
        world_state = getattr(self.client, "world_state", None)
        lm_id = target_id or (getattr(world_state, "target_landmark_id", None) if world_state else None)
        if lm_id and lm_id in MOCK_LANDMARKS:
            return lm_id, MOCK_LANDMARKS[lm_id][2]
        return None, None

    def _track_bg_task(self, coro: Any) -> asyncio.Task[None]:
        task = asyncio.create_task(coro)
        self._bg_tasks.add(task)
        task.add_done_callback(self._bg_tasks.discard)
        return task

    async def run(self) -> None:
        voice_mgr = ZoeVoiceManager(self.client, self.cfg)
        self._sima = ZoeSimaMotorController(self.client, self.cfg)
        self._genie = GenieWorldSession(
            client=self.client,
            cfg=self.cfg,
            on_video_frame=self._handle_genie_frame,
            on_foley_pcm=self._handle_genie_foley,
            on_soft_handoff=self._handle_genie_soft_handoff,
            auto_sleep=self.auto_sleep,
        )

        live_config = _build_live_connect_config(voice_mgr)
        tasks: set[asyncio.Task[None]] = set()
        try:
            async with self.client.aio.live.connect(
                model=self.cfg.live_model,
                config=live_config,
            ) as live_session:
                self._live_session = live_session
                await self._emit_client({
                    "type": "ready",
                    "gear": self.gear.value,
                    "mode": self.mode,
                    "cloud_cost_usd": self._effective_cost_usd(),
                })

                browser_task = asyncio.create_task(self._receive_from_browser_loop())
                live_task = asyncio.create_task(self._receive_from_gemini_live_loop())
                tasks = {browser_task, live_task}

                done, pending = await asyncio.wait(
                    tasks,
                    return_when=asyncio.FIRST_COMPLETED,
                )
                for task in pending:
                    task.cancel()
                    with contextlib.suppress(asyncio.CancelledError):
                        await task

                for task in done:
                    exc = task.exception()
                    if exc is not None and not isinstance(
                        exc, (WebSocketDisconnect, asyncio.CancelledError)
                    ):
                        raise exc
        finally:
            for task in tasks:
                if not task.done():
                    task.cancel()
                    with contextlib.suppress(asyncio.CancelledError):
                        await task
            for bg in tuple(self._bg_tasks):
                if not bg.done():
                    bg.cancel()
                    with contextlib.suppress(asyncio.CancelledError):
                        await bg
            self._bg_tasks.clear()
            self._live_session = None
            await self._stop_sima_and_genie("bridge_closed")

    async def _receive_from_browser_loop(self) -> None:
        """Routes mic PCM, Guided Vision frames, SIMA sketches, chat, and controls from client."""
        while True:
            raw = await self.ws.receive_text()
            try:
                msg = json.loads(raw)
            except json.JSONDecodeError as exc:
                await self._emit_error("invalid_json", f"Malformed WebSocket JSON: {exc.msg}")
                continue

            if not isinstance(msg, dict) or not isinstance(msg.get("type"), str):
                await self._emit_error("invalid_message", "WebSocket message must be a JSON object with a string 'type'.")
                continue

            mtype = msg["type"]

            try:
                await self._dispatch_client_message(mtype, msg)
            except ValueError as exc:
                await self._emit_error("invalid_payload", str(exc))
            except Exception as exc:
                logger.exception("Error handling client message %s", mtype)
                await self._emit_error("internal_error", f"Failed to handle '{mtype}': {exc}")

    async def _dispatch_client_message(self, mtype: str, msg: dict[str, Any]) -> None:
        if mtype == "mic_pcm":
            pcm_bytes = _decode_b64_field(msg, "pcm_b64")
            if self._live_session:
                await self._live_session.send_realtime_input(
                    audio=types.Blob(
                        data=pcm_bytes,
                        mime_type="audio/pcm;rate=16000",
                    )
                )

        elif mtype == "seed_anchor":
            raw_bytes = _decode_b64_field(msg, "jpeg_b64")
            self.canonical_seed_b64 = compress_seed_image_under_48kb(
                raw_bytes, self.cfg.max_seed_jpeg_bytes
            )
            world_state = getattr(self.client, "world_state", None)
            if world_state is not None:
                world_state.seed_jpeg_b64 = self.canonical_seed_b64

        elif mtype == "guided_frame":
            frame_bytes = _decode_b64_field(msg, "jpeg_b64")
            _validate_image_bytes(frame_bytes)
            is_locked = bool(msg.get("is_locked", False))
            cam_x = (
                _parse_finite_float(msg["cam_x"], "cam_x")
                if "cam_x" in msg and msg["cam_x"] is not None
                else None
            )
            cam_y = (
                _parse_finite_float(msg["cam_y"], "cam_y")
                if "cam_y" in msg and msg["cam_y"] is not None
                else None
            )
            world_state = getattr(self.client, "world_state", None)
            if world_state is not None:
                if cam_x is not None:
                    world_state.cam_x = cam_x
                if cam_y is not None:
                    world_state.cam_y = cam_y
                if isinstance(msg.get("target_landmark"), str) and msg["target_landmark"] in MOCK_LANDMARKS:
                    world_state.target_landmark_id = msg["target_landmark"]
                world_state.clamp_camera()

            if self._live_session:
                await self._live_session.send_realtime_input(
                    video=types.Blob(
                        data=frame_bytes,
                        mime_type="image/jpeg",
                    )
                )

            added_tok = int(RATES["MEDIA_HIGH_TOK"] if is_locked else RATES["MEDIA_LOW_TOK"])
            self.mindful_tokens += added_tok
            self.brute_tokens += int(RATES["MEDIA_HIGH_TOK"])
            if self.mode == "live":
                self.cloud_cost_usd += (added_tok / 1_000_000.0) * float(RATES["LIVE_VIDEO_USD_PER_M"])

            cri_gate = CriGate.ANSWER if is_locked else CriGate.ASK
            await self._emit_client({
                "type": "telemetry",
                "resolution": "HIGH_256" if is_locked else "LOW_64",
                "gear": self.gear.value,
                "cri_gate": cri_gate.value,
                "is_locked": is_locked,
                "lock_score": 0.94 if is_locked else 0.42,
                "mindful_tokens": self.mindful_tokens,
                "brute_tokens": self.brute_tokens,
                "savings_pct": self._savings_pct(),
                "cloud_cost_usd": self._effective_cost_usd(),
            })

        elif mtype == "sketch_path":
            raw_points = msg.get("points")
            if not isinstance(raw_points, list) or len(raw_points) < 2:
                raise ValueError("sketch_path requires at least 2 [x, y] waypoints.")
            parsed_pts: list[tuple[float, float]] = []
            for pt in raw_points:
                if not isinstance(pt, (list, tuple)) or len(pt) != 2:
                    raise ValueError("Each sketch waypoint must be a 2-element [x, y] pair.")
                x_val = _parse_finite_float(pt[0], "sketch_path waypoint x")
                y_val = _parse_finite_float(pt[1], "sketch_path waypoint y")
                parsed_pts.append((x_val, y_val))
            self.sketch_waypoints = parsed_pts
            goal = str(
                msg.get("goal")
                or "Follow our sketched path and inspect what is at the end."
            )
            await self._switch_gear(StudioGear.GENIE_BURST, goal)

        elif mtype == "manual_key":
            key_name = str(msg.get("input", ""))
            if key_name not in NATIVE_GENIE_KEYS:
                raise ValueError(f"Unsupported manual_key '{key_name}'.")
            is_down = bool(msg.get("is_down", False))
            if self._genie and self._genie.active:
                await self._genie.set_key_state(key_name=key_name, is_down=is_down)
            elif self.gear == StudioGear.GUIDED_VISION and is_down:
                world_state = getattr(self.client, "world_state", None)
                if world_state is not None:
                    world_state.step_key(key_name)

        elif mtype == "user_text":
            text = msg.get("text")
            if not isinstance(text, str) or not text.strip():
                raise ValueError("user_text requires a non-empty 'text' string.")
            if self._live_session:
                await self._live_session.send_client_content(
                    turns=types.Content(
                        role="user",
                        parts=[types.Part.from_text(text=text.strip())],
                    ),
                    turn_complete=True,
                )

        elif mtype == "set_gear":
            raw_gear = msg.get("target_gear")
            try:
                target_gear = StudioGear(str(raw_gear))
            except ValueError as exc:
                raise ValueError(f"Invalid target_gear '{raw_gear}'.") from exc
            goal = str(msg.get("goal") or "")
            await self._switch_gear(target_gear, goal)

        elif mtype == "set_auto_sleep":
            enabled = bool(msg.get("enabled", True))
            self.auto_sleep = enabled
            if self._genie is not None:
                self._genie.set_auto_sleep(enabled)

        elif mtype == "trigger_scenario":
            scenario = str(msg.get("scenario", ""))
            if scenario not in _VALID_SCENARIOS:
                raise ValueError(f"Unknown scenario '{scenario}'.")
            await self._run_scenario(scenario)

        elif mtype == "complete_genie":
            await self._switch_gear(StudioGear.REST_OMNI, "")

        elif mtype == "reset_session":
            await self._reset_session()

        else:
            await self._emit_error("unknown_event", f"Unsupported client message type '{mtype}'.")

    async def _run_scenario(self, scenario: str) -> None:
        world_state = getattr(self.client, "world_state", None)
        if scenario == "offcenter":
            if world_state is not None:
                world_state.cam_x = 0.28
                world_state.cam_y = 0.44
                world_state.target_landmark_id = "spine"
            await self._switch_gear(
                StudioGear.GUIDED_VISION,
                "Center off-axis sketch before escalating resolution.",
            )
            await self._emit_client({
                "type": "telemetry",
                "resolution": "LOW_64",
                "gear": self.gear.value,
                "cri_gate": CriGate.ASK.value,
                "is_locked": False,
                "lock_score": 0.35,
                "mindful_tokens": self.mindful_tokens,
                "brute_tokens": self.brute_tokens,
                "savings_pct": self._savings_pct(),
                "cloud_cost_usd": self._effective_cost_usd(),
            })
            await self._emit_client({
                "type": "zoe_dialogue",
                "speaker": "Zoe",
                "text": (
                    "Hold on--your sketch is slightly off-center at 384p LOW (64 tokens). "
                    "Let's nudge gently right so we lock cleanly before zooming in."
                ),
                "badge": "CRI: ASK · 64 tok",
                "cri_gate": CriGate.ASK.value,
            })

        elif scenario == "center_spine":
            if world_state is not None:
                lx, ly, _ = MOCK_LANDMARKS["spine"]
                world_state.cam_x = lx
                world_state.cam_y = ly
                world_state.target_landmark_id = "spine"
            await self._switch_gear(
                StudioGear.GUIDED_VISION,
                "Inspect MZ-01 Titanium Spine Rig at 256-token HIGH resolution.",
            )
            await self._emit_client({
                "type": "telemetry",
                "resolution": "HIGH_256",
                "gear": self.gear.value,
                "cri_gate": CriGate.ANSWER.value,
                "is_locked": True,
                "lock_score": 0.96,
                "mindful_tokens": self.mindful_tokens,
                "brute_tokens": self.brute_tokens,
                "savings_pct": self._savings_pct(),
                "cloud_cost_usd": self._effective_cost_usd(),
            })
            await self._emit_client({
                "type": "zoe_dialogue",
                "speaker": "Zoe",
                "text": (
                    "Centered right on the MZ-01 Titanium Spine Rig. Escalating to "
                    "MEDIA_RESOLUTION_HIGH (256-token 2x2 zoom) without waking Genie 4."
                ),
                "badge": "CRI: ANSWER · 256 tok",
                "cri_gate": CriGate.ANSWER.value,
            })

        elif scenario == "sima_window":
            if world_state is not None:
                world_state.target_landmark_id = "window"
            self.sketch_waypoints = [(0.51, 0.58), (0.84, 0.42)]
            await self._switch_gear(
                StudioGear.GENIE_BURST,
                "Walk to the Rain-Speckled Studio Window",
            )
            await self._emit_client({
                "type": "zoe_dialogue",
                "speaker": "Zoe",
                "text": (
                    "Seeding Genie 4 from our <48 KB studio anchor and stepping toward "
                    "the Rain-Speckled Studio Window with SIMA WASD."
                ),
                "badge": "Genie 4 + SIMA",
                "cri_gate": CriGate.ANSWER.value,
            })

        elif scenario == "handoff_75s":
            if self.gear != StudioGear.GENIE_BURST or not (self._genie and self._genie.active):
                await self._switch_gear(
                    StudioGear.GENIE_BURST,
                    "Coherence handoff verification burst",
                )
            await self._handle_genie_soft_handoff("75s_coherence_sweet_spot")
            await self._emit_client({
                "type": "zoe_dialogue",
                "speaker": "Zoe",
                "text": (
                    "75-second coherence handoff complete: called session.complete() to stop "
                    "world billing and crossfaded back to our calm Omni 1.2 resting loop."
                ),
                "badge": "session.complete()",
                "cri_gate": CriGate.ANSWER.value,
            })

    async def _reset_session(self) -> None:
        self.sketch_waypoints.clear()
        self.spatial_goal = ""
        self.mindful_tokens = 0
        self.brute_tokens = 0
        self.cloud_cost_usd = 0.0
        world_state = getattr(self.client, "world_state", None)
        if world_state is not None:
            lx, ly, _ = MOCK_LANDMARKS["spine"]
            world_state.cam_x = lx
            world_state.cam_y = ly
            world_state.target_landmark_id = "spine"
            world_state.pressed_keys.clear()
        await self._switch_gear(StudioGear.REST_OMNI, "")
        await self._emit_client({
            "type": "telemetry",
            "resolution": "LOW_64",
            "gear": self.gear.value,
            "cri_gate": CriGate.ANSWER.value,
            "is_locked": True,
            "lock_score": 0.96,
            "mindful_tokens": 0,
            "brute_tokens": 0,
            "savings_pct": 99.5,
            "cloud_cost_usd": self._effective_cost_usd(),
            "genie_elapsed_sec": 0.0,
        })

    async def _receive_from_gemini_live_loop(self) -> None:
        """Streams Zoe's voice PCM + transcripts to browser and handles NON_BLOCKING intent signals."""
        dialogue_badge = "Offline $0.00 Mock" if self.mode == "mock" else "Gemini 4 Live"
        async for response in self._live_session.receive():
            server_content = getattr(response, "server_content", None)
            if server_content is not None:
                model_turn = getattr(server_content, "model_turn", None)
                if model_turn and getattr(model_turn, "parts", None):
                    for part in model_turn.parts:
                        inline = getattr(part, "inline_data", None)
                        if inline and getattr(inline, "data", None):
                            await self._emit_client({
                                "type": "live_voice_pcm",
                                "pcm_b64": base64.b64encode(inline.data).decode("ascii"),
                                "sample_rate": 24000,
                                "channels": 1,
                            })
                        part_text = getattr(part, "text", None)
                        if isinstance(part_text, str) and part_text.strip():
                            await self._emit_client({
                                "type": "zoe_dialogue",
                                "speaker": "Zoe",
                                "text": part_text.strip(),
                                "badge": dialogue_badge,
                            })

                out_tx = getattr(server_content, "output_transcription", None)
                tx_text = getattr(out_tx, "text", None) if out_tx is not None else None
                if isinstance(tx_text, str) and tx_text.strip():
                    await self._emit_client({
                        "type": "zoe_dialogue",
                        "speaker": "Zoe",
                        "text": tx_text.strip(),
                        "badge": dialogue_badge,
                    })

            tool_call = getattr(response, "tool_call", None)
            if tool_call and getattr(tool_call, "function_calls", None):
                responses: list[types.FunctionResponse] = []
                for fc in tool_call.function_calls:
                    if fc.name == "set_spatial_intent":
                        args = fc.args or {}
                        try:
                            requested = StudioGear(str(args.get("target_gear", "rest_omni")))
                        except ValueError:
                            requested = StudioGear.REST_OMNI
                        goal = str(args.get("spatial_goal", "Explore the shared studio together."))
                        self._track_bg_task(self._switch_gear(requested, goal))
                        responses.append(
                            types.FunctionResponse(
                                id=fc.id,
                                name=fc.name,
                                response={"status": "transitioning", "gear": requested.value},
                            )
                        )
                if responses and self._live_session:
                    await self._live_session.send_tool_response(function_responses=responses)

    async def _switch_gear(self, target: StudioGear, goal: str) -> None:
        async with self._gear_lock:
            self.gear = target
            self.spatial_goal = goal

            if target == StudioGear.GENIE_BURST:
                assert self._genie is not None
                self._genie.set_auto_sleep(self.auto_sleep)
                await self._genie.start(
                    world_prompt=(
                        "Serene sunlit architectural robotics and design atelier, deep ocean teal "
                        "glass partitions and subtle crimson ruby studio accents, central wooden "
                        "workbench with brushed-titanium kinetic spine sculpture and brass calipers."
                    ),
                    seed_jpeg_b64=self.canonical_seed_b64,
                )
                if self._sima_task is None or self._sima_task.done():
                    self._sima_task = asyncio.create_task(self._run_sima_motor_loop())
            else:
                await self._stop_sima_and_genie(reason=f"switched_to_{target.value}")

            await self._emit_client({
                "type": "gear_transition",
                "gear": self.gear.value,
                "goal": goal,
            })

    async def _run_sima_motor_loop(self) -> None:
        """Runs the SIMA perception -> CRI check -> WASD action loop."""
        assert self._genie is not None and self._sima is not None
        interval = 1.0 / max(0.5, float(self.cfg.sima_tick_hz))
        try:
            while self.gear == StudioGear.GENIE_BURST and self._genie.active:
                await asyncio.sleep(interval)
                if self.gear != StudioGear.GENIE_BURST or not self._genie.active:
                    break
                frame_b64 = self._genie.latest_frame_b64
                if not frame_b64 or not self.spatial_goal:
                    continue

                decision = await self._sima.plan_next_step(
                    frame_jpeg_b64=frame_b64,
                    goal_description=self.spatial_goal,
                    sketch_waypoints=self.sketch_waypoints or None,
                )

                if decision.cri_gate == CriGate.ASK:
                    cue = decision.reframe_cue or "Let's pause and center the target before stepping closer."
                    await self._emit_client({
                        "type": "telemetry",
                        "resolution": "LOW_64",
                        "gear": self.gear.value,
                        "cri_gate": CriGate.ASK.value,
                        "is_locked": False,
                        "mindful_tokens": self.mindful_tokens,
                        "brute_tokens": self.brute_tokens,
                        "savings_pct": self._savings_pct(),
                        "cloud_cost_usd": self._effective_cost_usd(),
                        "genie_elapsed_sec": round(self._genie.elapsed_sec, 2),
                    })
                    await self._emit_client({
                        "type": "zoe_dialogue",
                        "speaker": "Zoe",
                        "text": cue,
                        "badge": "CRI: ASK · 64 tok",
                        "cri_gate": CriGate.ASK.value,
                    })
                    if self._live_session:
                        await self._live_session.send_context_update(
                            system_instruction=(
                                f"{ZOE_LIVE_SYSTEM_INSTRUCTION}\n"
                                f"[Guided Vision Note: Ask partner gently: '{cue}']"
                            )
                        )
                    continue

                if decision.cri_gate == CriGate.ABSTAIN:
                    await self._emit_client({
                        "type": "telemetry",
                        "resolution": "LOW_64",
                        "gear": self.gear.value,
                        "cri_gate": CriGate.ABSTAIN.value,
                        "mindful_tokens": self.mindful_tokens,
                        "brute_tokens": self.brute_tokens,
                        "savings_pct": self._savings_pct(),
                        "cloud_cost_usd": self._effective_cost_usd(),
                        "genie_elapsed_sec": round(self._genie.elapsed_sec, 2),
                    })
                    continue

                if decision.cri_gate == CriGate.ANSWER:
                    for act in decision.actions:
                        if self.gear != StudioGear.GENIE_BURST or not self._genie.active:
                            break
                        await self._genie.send_key_tap(act.input, act.hold_ms)
                        cam_x, cam_y = self._get_world_coords()
                        telemetry_msg: dict[str, Any] = {
                            "type": "sima_motor_telemetry",
                            "input": act.input,
                            "hold_ms": act.hold_ms,
                            "cri_gate": CriGate.ANSWER.value,
                        }
                        if cam_x is not None and cam_y is not None:
                            telemetry_msg["cam_x"] = cam_x
                            telemetry_msg["cam_y"] = cam_y
                        await self._emit_client(telemetry_msg)

                    if decision.world_event_prompt:
                        self._genie.schedule_world_text_pulse(decision.world_event_prompt)

                if decision.goal_reached:
                    self.sketch_waypoints.clear()
                    self.spatial_goal = ""
                    lm_id, lm_name = self._resolve_landmark_match()
                    arrived_msg: dict[str, Any] = {"type": "sima_arrived"}
                    if lm_id:
                        arrived_msg["landmark_id"] = lm_id
                    if lm_name:
                        arrived_msg["landmark_name"] = lm_name
                    await self._emit_client(arrived_msg)
        except asyncio.CancelledError:
            raise

    async def _handle_genie_frame(self, jpeg_b64: str) -> None:
        """Forwards Genie 4 stream to client and feeds 1 fps into Gemini 4 Live Proactive Video."""
        cam_x, cam_y = self._get_world_coords()
        frame_msg: dict[str, Any] = {
            "type": "genie_frame",
            "jpeg_b64": jpeg_b64,
            "width": 1280,
            "height": 720,
        }
        if cam_x is not None and cam_y is not None:
            frame_msg["cam_x"] = cam_x
            frame_msg["cam_y"] = cam_y
        await self._emit_client(frame_msg)

        now = time.monotonic()
        if (now - self._last_frame_cost_ts) >= 1.0:
            self._last_frame_cost_ts = now
            self.mindful_tokens += int(RATES["GENIE_TOK_PER_SEC"])
            self.brute_tokens += int(RATES["GENIE_TOK_PER_SEC"])
            if self.mode == "live":
                self.cloud_cost_usd += (
                    int(RATES["GENIE_TOK_PER_SEC"]) / 1_000_000.0
                ) * float(RATES["GENIE_USD_PER_M"])
            elapsed = self._genie.elapsed_sec if self._genie else 0.0
            await self._emit_client({
                "type": "telemetry",
                "resolution": "HIGH_256",
                "gear": self.gear.value,
                "cri_gate": CriGate.ANSWER.value,
                "mindful_tokens": self.mindful_tokens,
                "brute_tokens": self.brute_tokens,
                "savings_pct": self._savings_pct(),
                "cloud_cost_usd": self._effective_cost_usd(),
                "genie_elapsed_sec": round(elapsed, 2),
            })

        if self._live_session and (now - self._last_proactive_world_frame_ts) >= 1.0:
            self._last_proactive_world_frame_ts = now
            try:
                frame_bytes = base64.b64decode(jpeg_b64)
                await self._live_session.send_realtime_input(
                    video=types.Blob(
                        data=frame_bytes,
                        mime_type="image/jpeg",
                    )
                )
            except Exception as exc:
                logger.debug("Proactive world frame forward skipped: %s", exc)

    async def _handle_genie_foley(self, pcm_b64: str) -> None:
        await self._emit_client({
            "type": "genie_foley_pcm",
            "pcm_b64": pcm_b64,
            "sample_rate": 48000,
            "channels": 2,
        })

    async def _handle_genie_soft_handoff(self, reason: str) -> None:
        """Crossfades cleanly back to cached Omni 1.2 resting loop at 75s or idle timeout."""
        elapsed = self._genie.elapsed_sec if self._genie else 0.0
        await self._switch_gear(StudioGear.REST_OMNI, "")
        await self._emit_client({
            "type": "soft_handoff",
            "reason": reason,
            "genie_elapsed_sec": round(elapsed, 2),
        })

    async def _stop_sima_and_genie(self, reason: str) -> None:
        current = asyncio.current_task()
        if self._sima_task and self._sima_task is not current and not self._sima_task.done():
            self._sima_task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._sima_task
        self._sima_task = None
        if self._genie and (self._genie.active or self._genie._conn is not None):
            await self._genie.stop(reason=reason)
        world_state = getattr(self.client, "world_state", None)
        if world_state is not None:
            clear_fn = getattr(world_state, "clear_keys", None)
            if callable(clear_fn):
                clear_fn()
            else:
                pressed = getattr(world_state, "pressed_keys", None)
                if isinstance(pressed, set):
                    pressed.clear()

    async def _emit_error(self, code: str, message: str) -> None:
        await self._emit_client({"type": "error", "code": code, "message": message})

    async def _emit_client(self, payload: dict[str, Any]) -> None:
        with contextlib.suppress(Exception):
            await self.ws.send_text(json.dumps(payload))


# ---------------------------------------------------------------------------
# 7. FastAPI App Factory, Static Studio Serving & WebSocket Entrypoint
# ---------------------------------------------------------------------------

def create_app(cfg: StudioConfig | None = None) -> FastAPI:
    """Builds the FastAPI application serving the zero-CDN studio and `/ws/zoe-studio`."""
    explicit_cfg = cfg
    studio_app = FastAPI(title="Zoe Mindful FaceTime + SIMA-Genie 4 Bridge")
    studio_app.state.active_sessions = 0

    def _current_cfg() -> StudioConfig:
        return explicit_cfg if explicit_cfg is not None else StudioConfig()

    def _current_mode(active_cfg: StudioConfig) -> Literal["mock", "live"]:
        api_key = os.environ.get("GEMINI_API_KEY")
        force_flag = active_cfg.force_mock or _env_bool("ZOE_STUDIO_MOCK", False)
        return resolve_studio_mode(api_key=api_key, force_mock_env=force_flag)

    @studio_app.get("/")
    async def serve_index() -> FileResponse:
        index_path = STATIC_DIR / "index.html"
        if not index_path.is_file():
            raise HTTPException(status_code=404, detail="Studio index.html not found")
        return FileResponse(index_path, media_type="text/html; charset=utf-8")

    @studio_app.get("/favicon.ico")
    async def serve_favicon() -> Response:
        return Response(status_code=204)

    @studio_app.get("/styles.css")
    async def serve_styles() -> FileResponse:
        css_path = STATIC_DIR / "styles.css"
        if not css_path.is_file():
            raise HTTPException(status_code=404, detail="styles.css not found")
        return FileResponse(css_path, media_type="text/css; charset=utf-8")

    @studio_app.get("/zoe_facetime_client.js")
    async def serve_client_js() -> FileResponse:
        js_path = STATIC_DIR / "zoe_facetime_client.js"
        if not js_path.is_file():
            raise HTTPException(status_code=404, detail="zoe_facetime_client.js not found")
        return FileResponse(js_path, media_type="application/javascript; charset=utf-8")

    @studio_app.get("/studio_app.js")
    async def serve_studio_app_js() -> FileResponse:
        js_path = STATIC_DIR / "studio_app.js"
        if not js_path.is_file():
            raise HTTPException(status_code=404, detail="studio_app.js not found")
        return FileResponse(js_path, media_type="application/javascript; charset=utf-8")

    @studio_app.get("/assets/{filename:path}")
    async def serve_asset(filename: str) -> FileResponse:
        if (
            not filename
            or ".." in filename
            or "/" in filename
            or "\\" in filename
            or filename.startswith(".")
        ):
            raise HTTPException(status_code=403, detail="Invalid asset path")

        ext = Path(filename).suffix.lower()
        if ext not in ALLOWED_ASSET_EXTENSIONS:
            raise HTTPException(status_code=403, detail="Asset extension not allowed")

        assets_root = ASSETS_DIR.resolve()
        candidate = (assets_root / filename).resolve()
        if candidate.parent != assets_root:
            raise HTTPException(status_code=403, detail="Asset path escapes assets directory")
        if not candidate.is_file():
            raise HTTPException(status_code=404, detail="Asset not found")

        media_map = {
            ".jpg": "image/jpeg",
            ".jpeg": "image/jpeg",
            ".png": "image/png",
            ".webp": "image/webp",
        }
        return FileResponse(candidate, media_type=media_map[ext])

    @studio_app.get("/api/health")
    async def api_health() -> JSONResponse:
        active_cfg = _current_cfg()
        mode = _current_mode(active_cfg)
        return JSONResponse({
            "status": "ok",
            "mode": mode,
            "cloud_cost_usd": 0.0,
            "active_sessions": int(studio_app.state.active_sessions),
            "constitutional": dict(CONSTITUTIONAL_INVARIANTS),
        })

    @studio_app.get("/api/config")
    async def api_config() -> JSONResponse:
        active_cfg = _current_cfg()
        mode = _current_mode(active_cfg)
        return JSONResponse({
            "mode": mode,
            "live_model": active_cfg.live_model,
            "sima_motor_model": active_cfg.sima_motor_model,
            "genie_model": active_cfg.genie_model,
            "omni_model": active_cfg.omni_model,
            "zoe_voice": active_cfg.zoe_voice,
            "language_code": active_cfg.language_code,
            "timings": {
                "max_seed_jpeg_bytes": active_cfg.max_seed_jpeg_bytes,
                "genie_soft_handoff_sec": active_cfg.genie_soft_handoff_sec,
                "genie_idle_sleep_sec": active_cfg.genie_idle_sleep_sec,
                "sima_tick_hz": active_cfg.sima_tick_hz,
            },
            "rates": dict(RATES),
            "landmarks": [dict(lm) for lm in LANDMARKS],
            "constitutional": dict(CONSTITUTIONAL_INVARIANTS),
        })

    @studio_app.websocket("/ws/zoe-studio")
    async def zoe_studio_ws_endpoint(ws: WebSocket) -> None:
        await ws.accept()
        active_cfg = _current_cfg()
        api_key = os.environ.get("GEMINI_API_KEY")
        mode = _current_mode(active_cfg)

        if mode == "live":
            client: Any = genai.Client(
                api_key=api_key,
                http_options={"api_version": active_cfg.api_version},
            )
        else:
            client = MockGenAIClient(
                voice_name=active_cfg.zoe_voice,
                genie_fps=active_cfg.genie_mock_fps,
            )

        bridge = ZoeMindfulBridgeSession(
            ws=ws,
            client=client,
            cfg=active_cfg,
            mode=mode,
        )
        studio_app.state.active_sessions += 1
        try:
            await bridge.run()
        except WebSocketDisconnect:
            logger.info("Client disconnected; tearing down Genie 4 & Live sessions.")
        finally:
            studio_app.state.active_sessions = max(0, int(studio_app.state.active_sessions) - 1)

    return studio_app


app = create_app()


_ALLOWED_LOOPBACK_HOSTS = frozenset({"127.0.0.1", "localhost", "::1"})


def main() -> None:
    import uvicorn

    parser = argparse.ArgumentParser(
        description="Run Zoe Mindful FaceTime + SIMA-Genie 4 Studio server (loopback only)."
    )
    parser.add_argument("--host", default="127.0.0.1", help="Bind address (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8088, help="Port number (default: 8088)")
    args = parser.parse_args()
    normalized_host = str(args.host).strip().strip("[]").lower()
    if normalized_host not in _ALLOWED_LOOPBACK_HOSTS:
        parser.error(
            f"Refusing non-loopback --host '{args.host}'; "
            "only loopback hosts (127.0.0.1, localhost, ::1) are permitted."
        )
    uvicorn.run(app, host=normalized_host, port=args.port)


if __name__ == "__main__":  # pragma: no cover
    main()
