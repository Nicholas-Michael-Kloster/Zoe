"""
Deterministic $0.00 Offline Mock Engine for Zoe Mindful FaceTime + SIMA-Genie 4
==============================================================================
Provides drop-in async mock implementations of the `google-genai` v1beta surfaces:
  - `client.aio.live.connect` (`MockLiveSession`)
  - `client.aio.interactions.create` / `connect` (`MockGenieConnection`)
  - `client.aio.models.generate_content` (SIMA CRI policy sidecar)
  - `client.aio.voices.list` (Voices API catalog)

Renders 1280x720 world frames from `static/assets/atelier_world.jpg` via Pillow
and synthesizes deterministic 24 kHz mono chimes and 48 kHz stereo rain Foley
at $0.00 cloud cost.
"""

from __future__ import annotations

import asyncio
import io
import json
import math
import random
import re
import struct
from dataclasses import dataclass, field
from pathlib import Path
from types import SimpleNamespace
from typing import Any

from PIL import Image, ImageDraw

ASSETS_DIR = Path(__file__).resolve().parent / "static" / "assets"

MOCK_LANDMARKS: dict[str, tuple[float, float, str]] = {
    "spine": (0.51, 0.58, "MZ-01 Titanium Spine Rig"),
    "calipers": (0.42, 0.74, "Brass Calipers & Blueprints"),
    "window": (0.84, 0.42, "Rain-Speckled Studio Window"),
}

MOCK_PREBUILT_VOICES: tuple[str, ...] = (
    "Kore",
    "Aoede",
    "Zephyr",
    "Charon",
    "Fenrir",
)

_NATIVE_KEYS = frozenset({
    "key_w", "key_a", "key_s", "key_d",
    "arrow_up", "arrow_down", "arrow_left", "arrow_right",
})


def synth_voice_chime_24k_mono(
    freq_a: float = 440.0,
    freq_b: float = 659.25,
    duration_sec: float = 0.16,
    sample_rate: int = 24000,
) -> bytes:
    """Synthesizes a deterministic 24 kHz 16-bit mono mindfulness chime."""
    total = max(1, int(sample_rate * duration_sec))
    half = total // 2
    samples = bytearray(total * 2)
    for i in range(total):
        t = i / sample_rate
        freq = freq_a if i < half else freq_b
        local_t = i / max(1, half) if i < half else (i - half) / max(1, total - half)
        env = math.sin(math.pi * min(1.0, local_t)) ** 0.7
        val = int(max(-32767, min(32767, 5200.0 * env * math.sin(2.0 * math.pi * freq * t))))
        struct.pack_into("<h", samples, i * 2, val)
    return bytes(samples)


def synth_rain_foley_48k_stereo(
    chunk_idx: int = 0,
    duration_sec: float = 0.25,
    sample_rate: int = 48000,
) -> bytes:
    """Synthesizes deterministic 48 kHz 16-bit stereo soft studio rain Foley."""
    total_frames = max(1, int(sample_rate * duration_sec))
    rng = random.Random(20261205 + chunk_idx)
    out = bytearray(total_frames * 4)
    lp_l = 0.0
    lp_r = 0.0
    for i in range(total_frames):
        w_l = rng.uniform(-1.0, 1.0)
        w_r = rng.uniform(-1.0, 1.0)
        lp_l = 0.86 * lp_l + 0.14 * w_l
        lp_r = 0.86 * lp_r + 0.14 * w_r
        s_l = int(max(-32767, min(32767, lp_l * 2400.0)))
        s_r = int(max(-32767, min(32767, lp_r * 2400.0)))
        struct.pack_into("<hh", out, i * 4, s_l, s_r)
    return bytes(out)


@dataclass
class MockWorldState:
    """Shared camera, landmark, and seed state for offline $0.00 studio runs."""

    cam_x: float = 0.51
    cam_y: float = 0.58
    target_landmark_id: str = "spine"
    seed_jpeg_b64: str | None = None
    pressed_keys: set[str] = field(default_factory=set)
    world_events: list[str] = field(default_factory=list)
    frame_counter: int = 0
    _base_world_img: Image.Image | None = field(default=None, repr=False)

    def _load_world_image(self) -> Image.Image:
        if self._base_world_img is not None:
            return self._base_world_img
        world_path = ASSETS_DIR / "atelier_world.jpg"
        if world_path.exists():
            with Image.open(world_path) as img:
                self._base_world_img = img.convert("RGB")
                return self._base_world_img
        # Deterministic fallback gradient if asset directory is relocated
        fallback = Image.new("RGB", (1280, 714), (9, 34, 42))
        draw = ImageDraw.Draw(fallback)
        draw.rectangle([180, 140, 1100, 620], outline=(24, 184, 191), width=3)
        draw.ellipse([610, 370, 690, 450], outline=(255, 59, 92), width=3)
        self._base_world_img = fallback
        return self._base_world_img

    def clamp_camera(self) -> None:
        self.cam_x = max(0.15, min(0.85, self.cam_x))
        self.cam_y = max(0.20, min(0.80, self.cam_y))

    def step_key(self, key_name: str, step: float = 0.036) -> None:
        if key_name in ("key_a", "arrow_left"):
            self.cam_x -= step
        elif key_name in ("key_d", "arrow_right"):
            self.cam_x += step
        elif key_name in ("key_w", "arrow_up"):
            self.cam_y -= step
        elif key_name in ("key_s", "arrow_down"):
            self.cam_y += step
        self.clamp_camera()

    def clear_keys(self) -> None:
        self.pressed_keys.clear()

    def apply_held_keys(self, step: float = 0.018) -> None:
        for k in tuple(self.pressed_keys):
            self.step_key(k, step=step)

    def render_frame_jpeg(self, width: int = 1280, height: int = 720) -> bytes:
        self.frame_counter += 1
        self.apply_held_keys()
        base = self._load_world_image()
        bw, bh = base.size

        zoom = 1.32
        crop_w = int(bw / zoom)
        crop_h = int(bh / zoom)

        cx_px = int(self.cam_x * bw)
        cy_px = int(self.cam_y * bh)
        left = max(0, min(bw - crop_w, cx_px - crop_w // 2))
        top = max(0, min(bh - crop_h, cy_px - crop_h // 2))

        cropped = base.crop((left, top, left + crop_w, top + crop_h))
        frame = cropped.resize((width, height), Image.Resampling.BILINEAR)

        draw = ImageDraw.Draw(frame)
        # Render subtle world-space landmark beacons and Zoe reticle
        for lm_id, (lx, ly, _) in MOCK_LANDMARKS.items():
            px = (lx * bw - left) * (width / crop_w)
            py = (ly * bh - top) * (height / crop_h)
            if -20 <= px <= width + 20 and -20 <= py <= height + 20:
                color = (24, 184, 191) if lm_id == self.target_landmark_id else (210, 224, 232)
                r = 9 if lm_id == self.target_landmark_id else 6
                draw.ellipse([px - r, py - r, px + r, py + r], outline=color, width=2)

        pulse = 14 + int(3 * math.sin(self.frame_counter * 0.25))
        zx = width // 2
        zy = int(height * 0.56)
        draw.ellipse([zx - pulse, zy - pulse, zx + pulse, zy + pulse], outline=(255, 59, 92), width=2)

        buf = io.BytesIO()
        frame.save(buf, format="JPEG", quality=72)
        return buf.getvalue()


class MockGenieConnection:
    """Async context-managed mock for `client.aio.interactions.connect(...)`."""

    def __init__(
        self,
        interaction_id: str,
        world_state: MockWorldState,
        fps: float = 12.0,
    ) -> None:
        self.interaction_id = interaction_id
        self.world_state = world_state
        self.fps = max(1.0, float(fps))
        self.completed = False
        self.complete_calls = 0
        self.sent_events: list[dict[str, Any]] = []
        self._closed = False
        self._audio_tick = 0

    async def send(self, event: dict[str, Any]) -> None:
        self.sent_events.append(event)
        etype = event.get("event_type")
        if etype == "world_setup":
            ref = event.get("reference_image")
            if isinstance(ref, dict) and ref.get("data"):
                self.world_state.seed_jpeg_b64 = str(ref["data"])
        elif etype == "user_action":
            key_name = str(event.get("input", ""))
            action = str(event.get("action", ""))
            if key_name in _NATIVE_KEYS:
                if action == "key_down":
                    self.world_state.pressed_keys.add(key_name)
                    self.world_state.step_key(key_name, step=0.032)
                elif action == "key_up":
                    self.world_state.pressed_keys.discard(key_name)
        elif etype == "input":
            content = event.get("content")
            if content:
                self.world_state.world_events.append(str(content))

    async def complete(self) -> None:
        self.completed = True
        self.complete_calls += 1
        self._closed = True
        self.world_state.clear_keys()

    def __aiter__(self) -> MockGenieConnection:
        return self

    async def __anext__(self) -> dict[str, Any]:
        if self._closed or self.completed:
            raise StopAsyncIteration
        await asyncio.sleep(1.0 / self.fps)
        if self._closed or self.completed:
            raise StopAsyncIteration
        frame_bytes = self.world_state.render_frame_jpeg(1280, 720)
        msg: dict[str, Any] = {"video": frame_bytes}
        # Emit 0.25s stereo 48 kHz rain Foley chunks roughly 4x per second
        stride = max(1, int(round(self.fps / 4.0)))
        if self.world_state.frame_counter % stride == 1:
            msg["audio"] = synth_rain_foley_48k_stereo(self._audio_tick, duration_sec=0.25)
            self._audio_tick += 1
        return msg


class _MockGenieConnectContext:
    def __init__(self, conn: MockGenieConnection) -> None:
        self._conn = conn

    async def __aenter__(self) -> MockGenieConnection:
        return self._conn

    async def __aexit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        self._conn._closed = True
        self._conn.world_state.clear_keys()


class MockInteractionsAPI:
    """Mock `client.aio.interactions` supporting `create()` and `connect()`."""

    def __init__(self, world_state: MockWorldState, genie_fps: float = 12.0) -> None:
        self._world_state = world_state
        self._genie_fps = genie_fps
        self._counter = 0
        self.connections: list[MockGenieConnection] = []

    async def create(self, model: str, input: Any = None) -> SimpleNamespace:
        self._counter += 1
        if "omni" in str(model).lower():
            return SimpleNamespace(
                id=f"mock-omni-{self._counter}",
                model=model,
                status="completed",
                outputs=[{"type": "image", "mime_type": "image/jpeg"}],
            )
        return SimpleNamespace(
            id=f"mock-genie-{self._counter}",
            model=model,
        )

    def connect(self, interaction_id: str) -> _MockGenieConnectContext:
        conn = MockGenieConnection(
            interaction_id=interaction_id,
            world_state=self._world_state,
            fps=self._genie_fps,
        )
        self.connections.append(conn)
        return _MockGenieConnectContext(conn)


class MockModelsAPI:
    """Deterministic SIMA CRI policy mock for `client.aio.models.generate_content`."""

    def __init__(self, world_state: MockWorldState) -> None:
        self._world_state = world_state

    async def generate_content(
        self,
        model: str,
        contents: Any,
        config: Any = None,
    ) -> SimpleNamespace:
        text_parts: list[str] = []
        for item in contents if isinstance(contents, (list, tuple)) else [contents]:
            txt = getattr(item, "text", None)
            if txt:
                text_parts.append(str(txt))
            elif isinstance(item, str):
                text_parts.append(item)
        prompt = "\n".join(text_parts)
        lower = prompt.lower()

        if "abstain" in lower or "yield" in lower:
            payload = {
                "cri_gate": "ABSTAIN",
                "actions": [],
                "reframe_cue": None,
                "world_event_prompt": None,
                "goal_reached": False,
            }
            return SimpleNamespace(text=json.dumps(payload))

        if "offcenter" in lower or "reframe" in lower or "ask_cue" in lower:
            payload = {
                "cri_gate": "ASK",
                "actions": [],
                "reframe_cue": "We're slightly off-center. Let's pan gently right (key_d) so the target sits inside our reticle.",
                "world_event_prompt": None,
                "goal_reached": False,
            }
            return SimpleNamespace(text=json.dumps(payload))

        target_x, target_y = MOCK_LANDMARKS["spine"][:2]
        if "window" in lower:
            target_x, target_y = MOCK_LANDMARKS["window"][:2]
            self._world_state.target_landmark_id = "window"
        elif "caliper" in lower or "blueprint" in lower:
            target_x, target_y = MOCK_LANDMARKS["calipers"][:2]
            self._world_state.target_landmark_id = "calipers"
        elif "spine" in lower or "titanium" in lower:
            target_x, target_y = MOCK_LANDMARKS["spine"][:2]
            self._world_state.target_landmark_id = "spine"

        # Parse optional sketch waypoints if present
        m = re.search(r"waypoints:\s*(\[.*\])", prompt)
        if m:
            try:
                pts = json.loads(m.group(1).replace("(", "[").replace(")", "]"))
                if isinstance(pts, list) and pts:
                    last = pts[-1]
                    if isinstance(last, (list, tuple)) and len(last) >= 2:
                        # Map screen-space sketch endpoint or world coord toward target
                        lx = float(last[0])
                        ly = float(last[1])
                        if "window" not in lower and "caliper" not in lower and "spine" not in lower:
                            target_x = max(0.15, min(0.85, lx))
                            target_y = max(0.20, min(0.80, ly))
            except Exception:
                pass

        dx = target_x - self._world_state.cam_x
        dy = target_y - self._world_state.cam_y
        dist = math.hypot(dx, dy)

        if dist <= 0.055:
            payload = {
                "cri_gate": "ANSWER",
                "actions": [],
                "reframe_cue": None,
                "world_event_prompt": None,
                "goal_reached": True,
            }
            return SimpleNamespace(text=json.dumps(payload))

        actions: list[dict[str, Any]] = []
        if abs(dx) > 0.025:
            actions.append({
                "input": "key_d" if dx > 0 else "key_a",
                "hold_ms": 220,
            })
        if abs(dy) > 0.025:
            actions.append({
                "input": "key_s" if dy > 0 else "key_w",
                "hold_ms": 220,
            })
        if not actions:
            actions.append({"input": "key_w", "hold_ms": 180})

        payload = {
            "cri_gate": "ANSWER",
            "actions": actions[:2],
            "reframe_cue": None,
            "world_event_prompt": None,
            "goal_reached": False,
        }
        return SimpleNamespace(text=json.dumps(payload))


class MockVoicesAPI:
    """Mock `client.aio.voices` returning prebuilt voice descriptors."""

    async def list(self, config: Any = None) -> list[SimpleNamespace]:
        return [SimpleNamespace(name=n) for n in MOCK_PREBUILT_VOICES]


class MockLiveSession:
    """Mock `client.aio.live.connect(...)` async session."""

    def __init__(self, world_state: MockWorldState, voice_name: str = "Kore") -> None:
        self._world_state = world_state
        self._voice_name = voice_name
        self._queue: asyncio.Queue[Any] = asyncio.Queue()
        self._closed = False
        self.sent_realtime_inputs: list[dict[str, Any]] = []
        self.sent_context_updates: list[dict[str, Any]] = []
        self.sent_tool_responses: list[Any] = []
        self.sent_client_contents: list[dict[str, Any]] = []

        # Enqueue welcoming turn on session open
        self._enqueue_zoe_turn(
            text=(
                "Hey--we're live on our mindful FaceTime loop ($0.00 offline simulation)! "
                "Right now we're resting on a cached Omni 1.2 studio clip at 32 visual tokens/sec. "
                "Try holding up an off-center sketch, centering the MZ-01 spine rig, or drawing a SIMA path to wake Genie 4."
            ),
            freq_a=440.0,
            freq_b=587.33,
        )

    def _enqueue_zoe_turn(
        self,
        text: str,
        freq_a: float = 440.0,
        freq_b: float = 659.25,
        tool_call: Any = None,
    ) -> None:
        pcm = synth_voice_chime_24k_mono(freq_a=freq_a, freq_b=freq_b)
        resp = SimpleNamespace(
            server_content=SimpleNamespace(
                model_turn=SimpleNamespace(
                    parts=[
                        SimpleNamespace(
                            inline_data=SimpleNamespace(data=pcm),
                            text=None,
                        )
                    ]
                ),
                output_transcription=SimpleNamespace(text=text),
            ),
            tool_call=tool_call,
        )
        self._queue.put_nowait(resp)

    async def send_realtime_input(
        self,
        audio: Any = None,
        video: Any = None,
        text: Any = None,
    ) -> None:
        self.sent_realtime_inputs.append({"audio": audio, "video": video, "text": text})

    async def send_context_update(
        self,
        system_instruction: str | None = None,
        tools: Any = None,
    ) -> None:
        self.sent_context_updates.append({
            "system_instruction": system_instruction,
            "tools": tools,
        })

    async def send_tool_response(self, function_responses: Any = None) -> None:
        self.sent_tool_responses.append(function_responses)

    async def send_client_content(
        self,
        turns: Any = None,
        turn_complete: bool = True,
    ) -> None:
        text = self._extract_text(turns)
        self.sent_client_contents.append({"text": text, "turn_complete": turn_complete})
        lower = text.lower()

        if any(kw in lower for kw in ("rest", "calm", "pause", "stop", "complete")):
            tc = SimpleNamespace(
                function_calls=[
                    SimpleNamespace(
                        id="mock-fc-rest",
                        name="set_spatial_intent",
                        args={"target_gear": "rest_omni", "spatial_goal": ""},
                    )
                ]
            )
            self._enqueue_zoe_turn(
                text="Calling session.complete() and settling back into our cached studio loop at 32 visual tokens/sec.",
                freq_a=587.33,
                freq_b=440.0,
                tool_call=tc,
            )
            return

        if any(kw in lower for kw in ("walk", "explore", "window", "genie", "move")):
            if "window" in lower:
                lm_id = "window"
            elif "caliper" in lower or "blueprint" in lower:
                lm_id = "calipers"
            else:
                lm_id = "spine"
            self._world_state.target_landmark_id = lm_id
            lm_name = MOCK_LANDMARKS[lm_id][2]
            tc = SimpleNamespace(
                function_calls=[
                    SimpleNamespace(
                        id="mock-fc-genie",
                        name="set_spatial_intent",
                        args={
                            "target_gear": "genie_burst",
                            "spatial_goal": f"Walk to the {lm_name}",
                        },
                    )
                ]
            )
            self._enqueue_zoe_turn(
                text=f"Waking Genie 4 from our <48 KB studio seed and engaging SIMA WASD navigation toward the {lm_name}.",
                freq_a=440.0,
                freq_b=587.33,
                tool_call=tc,
            )
            return

        if any(kw in lower for kw in ("caliper", "blueprint", "spine", "titanium", "zoom", "inspect", "guided")):
            lm_id = "calipers" if ("caliper" in lower or "blueprint" in lower) else "spine"
            lx, ly, lm_name = MOCK_LANDMARKS[lm_id]
            self._world_state.target_landmark_id = lm_id
            self._world_state.cam_x = lx
            self._world_state.cam_y = ly
            tc = SimpleNamespace(
                function_calls=[
                    SimpleNamespace(
                        id="mock-fc-guided",
                        name="set_spatial_intent",
                        args={
                            "target_gear": "guided_vision",
                            "spatial_goal": f"Inspect {lm_name}",
                        },
                    )
                ]
            )
            self._enqueue_zoe_turn(
                text=f"Centering Guided Vision on the {lm_name} and locking at 256-token HIGH resolution.",
                freq_a=523.25,
                freq_b=659.25,
                tool_call=tc,
            )
            return

        self._enqueue_zoe_turn(
            text=(
                f"I'm right here with you in {self._voice_name} voice mode ($0.00 offline simulation). "
                "Say 'inspect the spine', draw a SIMA path on the studio canvas, or say 'walk to the window' whenever we want to shift gears."
            ),
            freq_a=440.0,
            freq_b=523.25,
        )

    @staticmethod
    def _extract_text(turns: Any) -> str:
        if turns is None:
            return ""
        if isinstance(turns, str):
            return turns
        parts = getattr(turns, "parts", None)
        if parts:
            return " ".join(str(getattr(p, "text", "") or "") for p in parts).strip()
        if isinstance(turns, (list, tuple)):
            collected: list[str] = []
            for t in turns:
                collected.append(MockLiveSession._extract_text(t))
            return " ".join(c for c in collected if c).strip()
        return str(turns)

    async def receive(self):
        while not self._closed:
            item = await self._queue.get()
            if item is None:
                break
            yield item

    async def close(self) -> None:
        if not self._closed:
            self._closed = True
            self._queue.put_nowait(None)


class _MockLiveConnectContext:
    def __init__(self, session: MockLiveSession) -> None:
        self._session = session

    async def __aenter__(self) -> MockLiveSession:
        return self._session

    async def __aexit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        await self._session.close()


class MockLiveAPI:
    """Mock `client.aio.live` returning `MockLiveSession`."""

    def __init__(self, world_state: MockWorldState, voice_name: str = "Kore") -> None:
        self._world_state = world_state
        self._voice_name = voice_name
        self.sessions: list[MockLiveSession] = []

    def connect(self, model: str, config: Any = None) -> _MockLiveConnectContext:
        sess = MockLiveSession(world_state=self._world_state, voice_name=self._voice_name)
        self.sessions.append(sess)
        return _MockLiveConnectContext(sess)


class MockAioSurface:
    """Namespace mimicking `google.genai.Client.aio`."""

    def __init__(
        self,
        world_state: MockWorldState,
        voice_name: str = "Kore",
        genie_fps: float = 12.0,
    ) -> None:
        self.live = MockLiveAPI(world_state=world_state, voice_name=voice_name)
        self.interactions = MockInteractionsAPI(world_state=world_state, genie_fps=genie_fps)
        self.models = MockModelsAPI(world_state=world_state)
        self.voices = MockVoicesAPI()


class MockGenAIClient:
    """Drop-in $0.00 mock replacement for `google.genai.Client`."""

    def __init__(
        self,
        voice_name: str = "Kore",
        genie_fps: float = 12.0,
        world_state: MockWorldState | None = None,
    ) -> None:
        self.world_state = world_state or MockWorldState()
        self.aio = MockAioSurface(
            world_state=self.world_state,
            voice_name=voice_name,
            genie_fps=genie_fps,
        )
