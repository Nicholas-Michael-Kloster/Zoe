/**
 * Zoe Mindful FaceTime + SharePlay Client (TypeScript Frontend Architecture)
 * ==========================================================================
 * Pairs with `zoe_sima_orchestrator.py` (`/ws/zoe-studio`) to deliver:
 *
 * 1. Mindful Guided Vision Frame Sampler:
 *    - Watches webcam / inspection feed locally for center-reticle sharpness & motion.
 *    - Sends frugal 384p overview frames at 0.5 fps (`MEDIA_RESOLUTION_LOW` = 64 tok)
 *      until the subject is calmly centered inside the Guided Vision reticle, avoiding
 *      the 75% token waste of upscaling blurry/off-axis frames in `HIGH` mode.
 *    - Escalates to a centered 1080p/2x2 crop (`MEDIA_RESOLUTION_HIGH` = 256 tok)
 *      only when framing locks.
 *
 * 2. Dual-Gear Viewport Crossfader (Cached Omni 1.2 Loop <-> Genie 4 Stream):
 *    - Defaults to a $0/sec cached `gemini-omni-1.2-flash` resting layer during
 *      pure voice conversation.
 *    - Crossfades smoothly to the 1280x720 `<canvas>` world stage on Guided Vision
 *      or Genie 4 spatial bursts, and automatically fires `complete_genie` on
 *      `pagehide` so server generation ($0.10/sec) never runs orphaned.
 *
 * 3. SIMA-2 Sketch-on-Canvas Steering & WASD Forwarding:
 *    - Routes pointer drag-to-pan in `rest_omni`/`guided_vision` vs normalized `[x, y]`
 *      SIMA trajectories drawn directly onto `#sketchOverlayCanvas`.
 *
 * 4. Dual-Track 48 kHz Audio Mixer with Sidechain Ducking:
 *    - Plays Zoe's 24 kHz mono voice stream cleanly while ducking Genie 4's
 *      48 kHz stereo room Foley by -11 dB whenever Zoe speaks.
 */

export type StudioGear = "rest_omni" | "guided_vision" | "genie_burst";
export type CriGate = "ANSWER" | "ASK" | "ABSTAIN";
export type StudioMode = "mock" | "live";
export type ScenarioId = "offcenter" | "center_spine" | "sima_window" | "handoff_75s";

export type GenieKey =
  | "key_w"
  | "key_a"
  | "key_s"
  | "key_d"
  | "arrow_up"
  | "arrow_down"
  | "arrow_left"
  | "arrow_right";

export type ClientToServerEvent =
  | { type: "mic_pcm"; pcm_b64: string }
  | { type: "seed_anchor"; jpeg_b64: string }
  | {
      type: "guided_frame";
      jpeg_b64: string;
      is_locked: boolean;
      cam_x?: number;
      cam_y?: number;
      target_landmark?: string;
    }
  | { type: "sketch_path"; points: Array<[number, number]>; goal?: string }
  | { type: "manual_key"; input: GenieKey; is_down: boolean }
  | { type: "user_text"; text: string }
  | { type: "set_gear"; target_gear: StudioGear; goal?: string }
  | { type: "set_auto_sleep"; enabled: boolean }
  | { type: "trigger_scenario"; scenario: ScenarioId }
  | { type: "complete_genie" }
  | { type: "reset_session" };

export type ServerToClientEvent =
  | { type: "ready"; gear: StudioGear; mode: StudioMode; cloud_cost_usd: number }
  | { type: "live_voice_pcm"; pcm_b64: string; sample_rate?: number; channels?: number }
  | {
      type: "genie_frame";
      jpeg_b64: string;
      width?: number;
      height?: number;
      cam_x?: number;
      cam_y?: number;
    }
  | { type: "genie_foley_pcm"; pcm_b64: string; sample_rate?: number; channels?: number }
  | { type: "gear_transition"; gear: StudioGear; goal: string }
  | {
      type: "sima_motor_telemetry";
      input: GenieKey;
      hold_ms: number;
      cri_gate?: CriGate;
      cam_x?: number;
      cam_y?: number;
    }
  | {
      type: "telemetry";
      resolution: "LOW_64" | "HIGH_256";
      gear: StudioGear;
      cri_gate?: CriGate;
      lock_score?: number;
      is_locked?: boolean;
      mindful_tokens?: number;
      brute_tokens?: number;
      savings_pct?: number;
      cloud_cost_usd?: number;
      genie_elapsed_sec?: number;
    }
  | {
      type: "zoe_dialogue";
      speaker: string;
      text: string;
      badge: string;
      cri_gate?: CriGate;
    }
  | { type: "sima_arrived"; landmark_id?: string; landmark_name?: string }
  | { type: "soft_handoff"; reason: string; genie_elapsed_sec?: number }
  | { type: "error"; code: string; message: string };

export interface LandmarkInfo {
  id: string;
  name: string;
  x: number;
  y: number;
}

export interface StudioConfigResponse {
  mode: StudioMode;
  live_model: string;
  sima_motor_model: string;
  genie_model: string;
  omni_model: string;
  zoe_voice: string;
  language_code: string;
  timings: {
    max_seed_jpeg_bytes: number;
    genie_soft_handoff_sec: number;
    genie_idle_sleep_sec: number;
    sima_tick_hz: number;
  };
  rates: {
    GENIE_TOK_PER_SEC: number;
    GENIE_USD_PER_M: number;
    LIVE_VIDEO_USD_PER_M: number;
    LIVE_VOICE_USD_PER_SEC: number;
    MEDIA_LOW_TOK: number;
    MEDIA_HIGH_TOK: number;
  };
  landmarks: LandmarkInfo[];
  constitutional: Record<string, unknown>;
}

export interface StudioDomElements {
  omniLoopVideo: HTMLVideoElement | null; // Optional cached Omni 1.2 Flash resting video
  omniRestImage?: HTMLImageElement | null; // Static resting frame fallback (/assets/studio_rest.jpg)
  genieWorldCanvas: HTMLCanvasElement; // 1280x720 world render target (Guided Vision & Genie 4)
  sketchOverlayCanvas: HTMLCanvasElement; // Transparent SIMA-2 sketch & pointer interaction layer
  webcamVideo: HTMLVideoElement; // User FaceTime camera stream
  pipSimCanvas?: HTMLCanvasElement | null; // Synthetic sketch PiP canvas when webcam is off
  isSketchModeActive?: () => boolean;
  onReady?: (event: Extract<ServerToClientEvent, { type: "ready" }>) => void;
  onGearChange?: (gear: StudioGear, goal: string) => void;
  onMotorTelemetry?: (
    event: Extract<ServerToClientEvent, { type: "sima_motor_telemetry" }>
  ) => void;
  onFramingLockChange?: (isLocked: boolean, score: number) => void;
  onTelemetry?: (event: Extract<ServerToClientEvent, { type: "telemetry" }>) => void;
  onZoeDialogue?: (event: Extract<ServerToClientEvent, { type: "zoe_dialogue" }>) => void;
  onSimaArrived?: (event: Extract<ServerToClientEvent, { type: "sima_arrived" }>) => void;
  onSoftHandoff?: (reason: string, elapsedSec?: number) => void;
  onGenieFrame?: (event: Extract<ServerToClientEvent, { type: "genie_frame" }>) => void;
  onError?: (code: string, message: string) => void;
  onConnectionChange?: (connected: boolean) => void;
  onManualKey?: (key: GenieKey, isDown: boolean, gear: StudioGear) => void;
  onStageDragPan?: (
    dxNorm: number,
    dyNorm: number,
    phase: "start" | "move" | "end"
  ) => void;
}

const KEYBOARD_TO_GENIE: Record<string, GenieKey> = {
  KeyW: "key_w",
  KeyA: "key_a",
  KeyS: "key_s",
  KeyD: "key_d",
  ArrowUp: "arrow_up",
  ArrowDown: "arrow_down",
  ArrowLeft: "arrow_left",
  ArrowRight: "arrow_right",
};

const MAX_SEED_JPEG_B64_BYTES = 48000;

// ---------------------------------------------------------------------------
// 1. Dual-Track Web Audio Mixer (Zoe Voice + Sidechain-Ducked Genie 4 Foley)
// ---------------------------------------------------------------------------

export class MindfulStudioAudioMixer {
  private ctx: AudioContext | null = null;
  private voiceGain: GainNode | null = null;
  private foleyGain: GainNode | null = null;
  private localRainGain: GainNode | null = null;
  private nextVoicePlayTime = 0;
  private nextFoleyPlayTime = 0;
  private duckResetTimer: number | null = null;
  private voiceEnabled = true;
  private foleyEnabled = false;
  private currentGear: StudioGear = "rest_omni";

  public unlock(): void {
    if (!this.ctx) {
      const AudioCtxCtor =
        window.AudioContext ||
        (window as unknown as { webkitAudioContext?: typeof AudioContext })
          .webkitAudioContext;
      if (!AudioCtxCtor) return;
      try {
        this.ctx = new AudioCtxCtor({ sampleRate: 48000 });
      } catch {
        this.ctx = new AudioCtxCtor();
      }
      this.voiceGain = this.ctx.createGain();
      this.foleyGain = this.ctx.createGain();
      this.localRainGain = this.ctx.createGain();

      this.voiceGain.gain.value = this.voiceEnabled ? 1.0 : 0.0;
      this.foleyGain.gain.value = this.foleyEnabled ? 0.65 : 0.0;
      this.localRainGain.gain.value = 0.0;

      this.voiceGain.connect(this.ctx.destination);
      this.foleyGain.connect(this.ctx.destination);
      this.localRainGain.connect(this.foleyGain);

      this.initAmbientRainLoop();
    }
    if (this.ctx.state === "suspended") {
      void this.ctx.resume().catch(() => {});
    }
    this.syncGainLevels();
  }

  public setVoiceEnabled(enabled: boolean): void {
    this.voiceEnabled = enabled;
    if (this.voiceGain && this.ctx) {
      this.voiceGain.gain.setTargetAtTime(enabled ? 1.0 : 0.0, this.ctx.currentTime, 0.03);
    }
  }

  public setFoleyEnabled(enabled: boolean): void {
    this.foleyEnabled = enabled;
    this.syncGainLevels();
  }

  public setGear(gear: StudioGear): void {
    this.currentGear = gear;
    this.syncGainLevels();
  }

  public playChime(freqA: number, freqB: number): void {
    if (!this.foleyEnabled || !this.ctx || !this.foleyGain) return;
    const now = this.ctx.currentTime;
    [freqA, freqB].forEach((freq, idx) => {
      if (!this.ctx || !this.foleyGain) return;
      const osc = this.ctx.createOscillator();
      const gain = this.ctx.createGain();
      osc.type = "sine";
      osc.frequency.setValueAtTime(freq, now + idx * 0.09);
      gain.gain.setValueAtTime(0.001, now + idx * 0.09);
      gain.gain.exponentialRampToValueAtTime(0.08, now + idx * 0.09 + 0.03);
      gain.gain.exponentialRampToValueAtTime(0.0001, now + idx * 0.09 + 0.55);
      osc.connect(gain);
      gain.connect(this.ctx.destination);
      osc.start(now + idx * 0.09);
      osc.stop(now + idx * 0.09 + 0.6);
    });
  }

  public enqueueVoicePcm24kMono(pcmB64: string, sampleRate = 24000): void {
    if (!this.ctx || !this.voiceGain || !this.foleyGain || !this.voiceEnabled) return;
    const samples = this.decodeInt16ToFloat32(pcmB64);
    if (samples.length === 0) return;

    const buf = this.ctx.createBuffer(1, samples.length, sampleRate);
    buf.getChannelData(0).set(samples);

    // Sidechain duck Genie 4 Foley (-11 dB) while Zoe is speaking
    const now = this.ctx.currentTime;
    if (this.foleyEnabled) {
      this.foleyGain.gain.setTargetAtTime(0.18, now, 0.04);
      if (this.duckResetTimer !== null) {
        window.clearTimeout(this.duckResetTimer);
      }
      this.duckResetTimer = window.setTimeout(() => {
        if (this.ctx && this.foleyGain) {
          this.foleyGain.gain.setTargetAtTime(
            this.foleyEnabled ? 0.65 : 0.0,
            this.ctx.currentTime,
            0.25
          );
        }
      }, Math.max(350, (samples.length / sampleRate) * 1000 + 180));
    }

    const src = this.ctx.createBufferSource();
    src.buffer = buf;
    src.connect(this.voiceGain);
    const startAt = Math.max(now, this.nextVoicePlayTime);
    src.start(startAt);
    this.nextVoicePlayTime = startAt + buf.duration;
  }

  public enqueueGenieFoley48kStereo(
    pcmB64: string,
    sampleRate = 48000,
    channels = 2
  ): void {
    if (!this.ctx || !this.foleyGain || !this.foleyEnabled) return;
    const interleaved = this.decodeInt16ToFloat32(pcmB64);
    const ch = Math.max(1, Math.min(2, channels));
    const frameCount = Math.floor(interleaved.length / ch);
    if (frameCount === 0) return;

    const buf = this.ctx.createBuffer(ch, frameCount, sampleRate);
    if (ch === 2) {
      const left = buf.getChannelData(0);
      const right = buf.getChannelData(1);
      for (let i = 0; i < frameCount; i++) {
        left[i] = interleaved[i * 2];
        right[i] = interleaved[i * 2 + 1];
      }
    } else {
      buf.getChannelData(0).set(interleaved.subarray(0, frameCount));
    }

    const now = this.ctx.currentTime;
    const src = this.ctx.createBufferSource();
    src.buffer = buf;
    src.connect(this.foleyGain);
    const startAt = Math.max(now, this.nextFoleyPlayTime);
    src.start(startAt);
    this.nextFoleyPlayTime = startAt + buf.duration;
  }

  private initAmbientRainLoop(): void {
    if (!this.ctx || !this.localRainGain) return;
    const bufferSize = Math.max(1024, Math.floor(this.ctx.sampleRate * 2));
    const noiseBuffer = this.ctx.createBuffer(1, bufferSize, this.ctx.sampleRate);
    const output = noiseBuffer.getChannelData(0);
    let b0 = 0;
    let b1 = 0;
    let b2 = 0;
    for (let i = 0; i < bufferSize; i++) {
      const white = Math.random() * 2 - 1;
      b0 = 0.99765 * b0 + white * 0.099046;
      b1 = 0.963 * b1 + white * 0.2965164;
      b2 = 0.57 * b2 + white * 1.0526913;
      output[i] = (b0 + b1 + b2 + white * 0.1848) * 0.04;
    }
    const noiseSrc = this.ctx.createBufferSource();
    noiseSrc.buffer = noiseBuffer;
    noiseSrc.loop = true;

    const filter = this.ctx.createBiquadFilter();
    filter.type = "lowpass";
    filter.frequency.value = 680;

    noiseSrc.connect(filter);
    filter.connect(this.localRainGain);
    noiseSrc.start(0);
  }

  private syncGainLevels(): void {
    if (!this.ctx || !this.foleyGain || !this.localRainGain) return;
    const now = this.ctx.currentTime;
    this.foleyGain.gain.setTargetAtTime(this.foleyEnabled ? 0.65 : 0.0, now, 0.12);
    const rainTarget = !this.foleyEnabled
      ? 0.0
      : this.currentGear === "genie_burst"
        ? 0.26
        : 0.12;
    this.localRainGain.gain.setTargetAtTime(rainTarget, now, 0.25);
  }

  private decodeInt16ToFloat32(b64: string): Float32Array {
    try {
      const binary = window.atob(b64);
      const bytes = new Uint8Array(binary.length);
      for (let i = 0; i < binary.length; i++) {
        bytes[i] = binary.charCodeAt(i);
      }
      const int16 = new Int16Array(bytes.buffer);
      const out = new Float32Array(int16.length);
      for (let i = 0; i < int16.length; i++) {
        out[i] = int16[i] / 32768.0;
      }
      return out;
    } catch {
      return new Float32Array(0);
    }
  }
}

// ---------------------------------------------------------------------------
// 2. Mindful Guided Vision Adaptive Frame Sampler (64-tok LOW -> 256-tok HIGH)
// ---------------------------------------------------------------------------

export class GuidedVisionFrameSampler {
  private scratchLow = document.createElement("canvas");
  private scratchHigh = document.createElement("canvas");
  private prevCenterLuma: Float32Array | null = null;

  constructor() {
    // 683x384 saturates Gemini's single-tile LOW (64-token) overview cleanly
    this.scratchLow.width = 683;
    this.scratchLow.height = 384;
    // 1280x720 saturates 2x2 tiled HIGH (256-token zoomed reframing) cleanly
    this.scratchHigh.width = 1280;
    this.scratchHigh.height = 720;
  }

  /**
   * Evaluates whether the subject in the center reticle is steady and sharp enough
   * to justify escalating from 64-token LOW framing to 256-token HIGH inspection.
   */
  public sampleMindfulFrame(source: HTMLVideoElement | HTMLCanvasElement): {
    jpegB64: string;
    isLocked: boolean;
    lockScore: number;
  } | null {
    let vw = 0;
    let vh = 0;
    if (source instanceof HTMLVideoElement) {
      if (source.readyState < HTMLMediaElement.HAVE_CURRENT_DATA) {
        return null;
      }
      vw = source.videoWidth || 1280;
      vh = source.videoHeight || 720;
    } else {
      if (source.width <= 0 || source.height <= 0) {
        return null;
      }
      vw = source.width;
      vh = source.height;
    }

    const lowCtx = this.scratchLow.getContext("2d", { willReadFrequently: true });
    if (!lowCtx) return null;

    lowCtx.drawImage(source, 0, 0, this.scratchLow.width, this.scratchLow.height);

    // Measure edge gradient (sharpness) + stability inside the central 40% reticle
    const rx = Math.floor(this.scratchLow.width * 0.3);
    const ry = Math.floor(this.scratchLow.height * 0.3);
    const rw = Math.floor(this.scratchLow.width * 0.4);
    const rh = Math.floor(this.scratchLow.height * 0.4);
    const imgData = lowCtx.getImageData(rx, ry, rw, rh).data;

    const luma = new Float32Array(rw * rh);
    let edgeSum = 0;
    let motionDiffSum = 0;

    for (let y = 0; y < rh; y++) {
      for (let x = 0; x < rw; x++) {
        const idx = (y * rw + x) * 4;
        const yVal =
          0.299 * imgData[idx] +
          0.587 * imgData[idx + 1] +
          0.114 * imgData[idx + 2];
        const pIdx = y * rw + x;
        luma[pIdx] = yVal;
        if (x > 0) {
          edgeSum += Math.abs(yVal - luma[pIdx - 1]);
        }
        if (this.prevCenterLuma && this.prevCenterLuma.length === luma.length) {
          motionDiffSum += Math.abs(yVal - this.prevCenterLuma[pIdx]);
        }
      }
    }
    this.prevCenterLuma = luma;

    const meanEdge = edgeSum / (rw * rh);
    const meanMotion = motionDiffSum / (rw * rh);
    // Steady hand (low motion blur) + clear subject detail inside center reticle = Lock
    const stability = Math.max(0, 1 - meanMotion / 18);
    const detail = Math.min(1, meanEdge / 14);
    const lockScore = Number((stability * 0.55 + detail * 0.45).toFixed(2));
    const isLocked = lockScore >= 0.68;

    if (!isLocked) {
      const dataUrl = this.scratchLow.toDataURL("image/jpeg", 0.72);
      return { jpegB64: dataUrl.split(",")[1], isLocked: false, lockScore };
    }

    // Centered & steady: capture high-density zoomed crop for 256-token HIGH mode
    const highCtx = this.scratchHigh.getContext("2d");
    if (!highCtx) return null;
    highCtx.drawImage(
      source,
      vw * 0.15,
      vh * 0.15,
      vw * 0.7,
      vh * 0.7,
      0,
      0,
      this.scratchHigh.width,
      this.scratchHigh.height
    );
    const highUrl = this.scratchHigh.toDataURL("image/jpeg", 0.84);
    return { jpegB64: highUrl.split(",")[1], isLocked: true, lockScore };
  }
}

// ---------------------------------------------------------------------------
// 3. Main FaceTime + SharePlay Client Controller
// ---------------------------------------------------------------------------

export class ZoeFaceTimeStudioClient {
  private ws: WebSocket | null = null;
  private audioMixer = new MindfulStudioAudioMixer();
  private sampler = new GuidedVisionFrameSampler();
  private gear: StudioGear = "rest_omni";
  private samplerTimer: number | null = null;
  private pressedKeys = new Set<GenieKey>();
  private sketchStroke: Array<[number, number]> = [];
  private isSketching = false;
  private isDraggingPan = false;
  private lastDragPt: [number, number] | null = null;
  private seedSent = false;
  private inputsBound = false;
  private micStream: MediaStream | null = null;
  private micProcessor: ScriptProcessorNode | null = null;
  private micCtx: AudioContext | null = null;

  private readonly onKeyDownBound = (e: KeyboardEvent): void => this.handleKeyDown(e);
  private readonly onKeyUpBound = (e: KeyboardEvent): void => this.handleKeyUp(e);
  private readonly onPageHideBound = (): void => {
    this.send({ type: "complete_genie" });
    this.ws?.close(1000, "pagehide");
  };
  private readonly onPointerDownBound = (e: PointerEvent): void =>
    this.handlePointerDown(e);
  private readonly onPointerMoveBound = (e: PointerEvent): void =>
    this.handlePointerMove(e);
  private readonly onPointerUpBound = (): void => this.handlePointerEnd();

  constructor(
    private readonly wsUrl: string,
    private readonly dom: StudioDomElements
  ) {}

  public connect(): void {
    if (
      this.ws &&
      (this.ws.readyState === WebSocket.OPEN ||
        this.ws.readyState === WebSocket.CONNECTING)
    ) {
      return;
    }

    this.seedSent = false;
    this.ws = new WebSocket(this.wsUrl);

    this.ws.addEventListener("open", () => {
      this.dom.onConnectionChange?.(true);
      this.bindInputs();
      this.startMindfulFrameLoop();
      this.captureInitialOmniSeed();
    });

    this.ws.addEventListener("message", (evt) => {
      try {
        const msg = JSON.parse(String(evt.data)) as ServerToClientEvent;
        this.handleServerEvent(msg);
      } catch {
        this.dom.onError?.("invalid_server_json", "Malformed server WebSocket message");
      }
    });

    this.ws.addEventListener("close", () => {
      this.dom.onConnectionChange?.(false);
    });

    this.ws.addEventListener("error", () => {
      this.dom.onError?.("ws_error", "WebSocket transport error");
    });

    window.addEventListener("pagehide", this.onPageHideBound);
  }

  public disconnect(): void {
    if (this.samplerTimer !== null) {
      window.clearInterval(this.samplerTimer);
      this.samplerTimer = null;
    }
    this.unbindInputs();
    this.stopMicCapture();
    window.removeEventListener("pagehide", this.onPageHideBound);

    if (this.ws) {
      if (this.ws.readyState === WebSocket.OPEN && this.gear === "genie_burst") {
        this.send({ type: "complete_genie" });
      }
      this.ws.close(1000, "client_disconnect");
      this.ws = null;
    }
  }

  public getGear(): StudioGear {
    return this.gear;
  }

  public unlockAudioOnGesture(): void {
    this.audioMixer.unlock();
  }

  public setLocalAudioEnabled(enabled: boolean): void {
    this.audioMixer.setFoleyEnabled(enabled);
  }

  public setVoicePlaybackEnabled(enabled: boolean): void {
    this.audioMixer.setVoiceEnabled(enabled);
  }

  public playChime(freqA: number, freqB: number): void {
    this.audioMixer.playChime(freqA, freqB);
  }

  public requestGenieComplete(): void {
    this.send({ type: "complete_genie" });
  }

  public sendUserText(text: string): void {
    const trimmed = text.trim();
    if (!trimmed) return;
    this.send({ type: "user_text", text: trimmed });
  }

  public setGear(gear: StudioGear, goal?: string): void {
    if (gear === "genie_burst" && !this.seedSent) {
      this.captureInitialOmniSeed();
    }
    if (goal !== undefined) {
      this.send({ type: "set_gear", target_gear: gear, goal });
    } else {
      this.send({ type: "set_gear", target_gear: gear });
    }
  }

  public setAutoSleep(enabled: boolean): void {
    this.send({ type: "set_auto_sleep", enabled });
  }

  public triggerScenario(scenario: ScenarioId): void {
    if ((scenario === "sima_window" || scenario === "handoff_75s") && !this.seedSent) {
      this.captureInitialOmniSeed();
    }
    this.send({ type: "trigger_scenario", scenario });
  }

  public resetSession(): void {
    this.pressedKeys.clear();
    this.clearSketchFeedback();
    this.send({ type: "reset_session" });
  }

  public sendGuidedFrame(
    jpegB64: string,
    isLocked: boolean,
    camX?: number,
    camY?: number,
    targetLandmark?: string
  ): void {
    const payload: Extract<ClientToServerEvent, { type: "guided_frame" }> = {
      type: "guided_frame",
      jpeg_b64: jpegB64,
      is_locked: isLocked,
    };
    if (camX !== undefined) payload.cam_x = camX;
    if (camY !== undefined) payload.cam_y = camY;
    if (targetLandmark !== undefined) payload.target_landmark = targetLandmark;
    this.send(payload);
  }

  public sendSketchPath(points: Array<[number, number]>, goal?: string): void {
    if (points.length < 2) return;
    if (!this.seedSent) {
      this.captureInitialOmniSeed();
    }
    this.send({
      type: "sketch_path",
      points,
      goal:
        goal ??
        "Walk along the sketched trajectory and describe what we find together.",
    });
  }

  public sendManualKey(input: GenieKey, isDown: boolean): void {
    this.send({ type: "manual_key", input, is_down: isDown });
  }

  public async startMicCapture(): Promise<boolean> {
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      return false;
    }
    try {
      this.micStream = await navigator.mediaDevices.getUserMedia({
        audio: {
          channelCount: 1,
          sampleRate: 16000,
          echoCancellation: true,
          noiseSuppression: true,
        },
      });
      const AudioCtxCtor =
        window.AudioContext ||
        (window as unknown as { webkitAudioContext?: typeof AudioContext })
          .webkitAudioContext;
      if (!AudioCtxCtor) return false;
      this.micCtx = new AudioCtxCtor({ sampleRate: 16000 });
      const src = this.micCtx.createMediaStreamSource(this.micStream);
      const proc = this.micCtx.createScriptProcessor(2048, 1, 1);
      proc.onaudioprocess = (ev) => {
        if (!this.ws || this.ws.readyState !== WebSocket.OPEN) return;
        const floatSamples = ev.inputBuffer.getChannelData(0);
        const pcm16 = new Int16Array(floatSamples.length);
        for (let i = 0; i < floatSamples.length; i++) {
          const s = Math.max(-1, Math.min(1, floatSamples[i]));
          pcm16[i] = s < 0 ? s * 0x8000 : s * 0x7fff;
        }
        const bytes = new Uint8Array(pcm16.buffer);
        let bin = "";
        for (let i = 0; i < bytes.length; i++) {
          bin += String.fromCharCode(bytes[i]);
        }
        this.send({ type: "mic_pcm", pcm_b64: window.btoa(bin) });
      };
      src.connect(proc);
      proc.connect(this.micCtx.destination);
      this.micProcessor = proc;
      return true;
    } catch {
      return false;
    }
  }

  public stopMicCapture(): void {
    if (this.micProcessor) {
      this.micProcessor.disconnect();
      this.micProcessor = null;
    }
    if (this.micCtx) {
      void this.micCtx.close().catch(() => {});
      this.micCtx = null;
    }
    if (this.micStream) {
      this.micStream.getTracks().forEach((t) => t.stop());
      this.micStream = null;
    }
  }

  private handleServerEvent(msg: ServerToClientEvent): void {
    switch (msg.type) {
      case "ready":
        this.applyViewportCrossfade(msg.gear);
        this.dom.onReady?.(msg);
        break;

      case "live_voice_pcm":
        this.audioMixer.enqueueVoicePcm24kMono(
          msg.pcm_b64,
          msg.sample_rate ?? 24000
        );
        break;

      case "genie_foley_pcm":
        this.audioMixer.enqueueGenieFoley48kStereo(
          msg.pcm_b64,
          msg.sample_rate ?? 48000,
          msg.channels ?? 2
        );
        break;

      case "genie_frame":
        this.renderGenieFrame(msg.jpeg_b64);
        this.dom.onGenieFrame?.(msg);
        break;

      case "gear_transition":
        this.applyViewportCrossfade(msg.gear);
        this.dom.onGearChange?.(msg.gear, msg.goal);
        break;

      case "sima_motor_telemetry":
        this.dom.onMotorTelemetry?.(msg);
        break;

      case "telemetry":
        if (msg.is_locked !== undefined || msg.lock_score !== undefined) {
          this.dom.onFramingLockChange?.(
            Boolean(msg.is_locked ?? msg.resolution === "HIGH_256"),
            Number(msg.lock_score ?? (msg.resolution === "HIGH_256" ? 0.92 : 0.45))
          );
        }
        this.dom.onTelemetry?.(msg);
        break;

      case "zoe_dialogue":
        this.dom.onZoeDialogue?.(msg);
        break;

      case "sima_arrived":
        this.dom.onSimaArrived?.(msg);
        break;

      case "soft_handoff":
        this.applyViewportCrossfade("rest_omni");
        this.dom.onSoftHandoff?.(msg.reason, msg.genie_elapsed_sec);
        break;

      case "error":
        this.dom.onError?.(msg.code, msg.message);
        break;

      default:
        break;
    }
  }

  public applyViewportCrossfade(nextGear: StudioGear): void {
    this.gear = nextGear;
    this.audioMixer.setGear(nextGear);
    const showWorldCanvas = nextGear === "genie_burst" || nextGear === "guided_vision";

    // Smoothly crossfade between cached $0/min Omni resting layer (z:1) and world canvas (z:2)
    this.dom.genieWorldCanvas.style.transition = "opacity 420ms ease-in-out";
    if (this.dom.omniRestImage) {
      this.dom.omniRestImage.style.transition = "opacity 420ms ease-in-out";
      this.dom.omniRestImage.style.opacity = showWorldCanvas ? "0" : "1";
    }
    if (this.dom.omniLoopVideo) {
      this.dom.omniLoopVideo.style.transition = "opacity 420ms ease-in-out";
      this.dom.omniLoopVideo.style.opacity = showWorldCanvas ? "0" : "1";
      if (showWorldCanvas) {
        this.dom.omniLoopVideo.pause();
      } else if (this.dom.omniLoopVideo.src || this.dom.omniLoopVideo.srcObject) {
        void this.dom.omniLoopVideo.play().catch(() => {});
      }
    }
    this.dom.genieWorldCanvas.style.opacity = showWorldCanvas ? "1" : "0";
  }

  private renderGenieFrame(jpegB64: string): void {
    const img = new Image();
    img.onload = () => {
      const ctx = this.dom.genieWorldCanvas.getContext("2d");
      if (!ctx) return;
      ctx.drawImage(
        img,
        0,
        0,
        this.dom.genieWorldCanvas.width,
        this.dom.genieWorldCanvas.height
      );
    };
    img.src = `data:image/jpeg;base64,${jpegB64}`;
  }

  private startMindfulFrameLoop(): void {
    if (this.samplerTimer !== null) {
      window.clearInterval(this.samplerTimer);
    }
    // 0.5 fps (every 2,000 ms) keeps resting visual attention at 32 tokens/sec
    this.samplerTimer = window.setInterval(() => {
      if (this.gear === "genie_burst") {
        return; // Backend feeds Genie 4 world frames directly into Proactive Video
      }
      // Sample live webcam when active; synthetic PiP framing is driven by studio_app.js
      if (this.dom.webcamVideo.readyState >= HTMLMediaElement.HAVE_CURRENT_DATA) {
        const sample = this.sampler.sampleMindfulFrame(this.dom.webcamVideo);
        if (!sample) return;
        this.dom.onFramingLockChange?.(sample.isLocked, sample.lockScore);
        this.sendGuidedFrame(sample.jpegB64, sample.isLocked);
      }
    }, 2000);
  }

  private captureInitialOmniSeed(): void {
    if (this.seedSent) return;

    const vid = this.dom.omniLoopVideo;
    if (vid && vid.readyState >= HTMLMediaElement.HAVE_CURRENT_DATA) {
      this.emitSeedFromDrawable(vid);
      return;
    }

    const restImg = this.dom.omniRestImage;
    if (restImg) {
      if (restImg.complete && restImg.naturalWidth > 0) {
        this.emitSeedFromDrawable(restImg);
        return;
      }
      restImg.addEventListener("load", () => this.captureInitialOmniSeed(), {
        once: true,
      });
      restImg.addEventListener(
        "error",
        () => {
          if (!this.seedSent) {
            this.emitSeedFallbackPlate();
          }
        },
        { once: true }
      );
      return;
    }

    if (vid && (vid.src || vid.currentSrc)) {
      vid.addEventListener("loadeddata", () => this.captureInitialOmniSeed(), {
        once: true,
      });
      return;
    }

    this.emitSeedFallbackPlate();
  }

  private emitSeedFromDrawable(source: CanvasImageSource): void {
    if (this.seedSent) return;
    const c = document.createElement("canvas");
    c.width = 960;
    c.height = 540;
    const ctx = c.getContext("2d");
    if (!ctx) return;
    ctx.drawImage(source, 0, 0, c.width, c.height);
    let jpegB64 = c.toDataURL("image/jpeg", 0.72).split(",")[1];
    if (jpegB64.length > MAX_SEED_JPEG_B64_BYTES) {
      jpegB64 = c.toDataURL("image/jpeg", 0.5).split(",")[1];
    }
    this.seedSent = true;
    this.send({ type: "seed_anchor", jpeg_b64: jpegB64 });
  }

  private emitSeedFallbackPlate(): void {
    if (this.seedSent) return;
    const c = document.createElement("canvas");
    c.width = 640;
    c.height = 360;
    const ctx = c.getContext("2d");
    if (!ctx) return;
    const grad = ctx.createLinearGradient(0, 0, c.width, c.height);
    grad.addColorStop(0, "#062B33");
    grad.addColorStop(0.6, "#0c1f26");
    grad.addColorStop(1, "#300816");
    ctx.fillStyle = grad;
    ctx.fillRect(0, 0, c.width, c.height);
    const jpegB64 = c.toDataURL("image/jpeg", 0.72).split(",")[1];
    this.seedSent = true;
    this.send({ type: "seed_anchor", jpeg_b64: jpegB64 });
  }

  private bindInputs(): void {
    if (this.inputsBound) return;
    this.inputsBound = true;

    window.addEventListener("keydown", this.onKeyDownBound);
    window.addEventListener("keyup", this.onKeyUpBound);

    const overlay = this.dom.sketchOverlayCanvas;
    overlay.addEventListener("pointerdown", this.onPointerDownBound);
    overlay.addEventListener("pointermove", this.onPointerMoveBound);
    overlay.addEventListener("pointerup", this.onPointerUpBound);
    overlay.addEventListener("pointercancel", this.onPointerUpBound);
  }

  private unbindInputs(): void {
    if (!this.inputsBound) return;
    this.inputsBound = false;

    window.removeEventListener("keydown", this.onKeyDownBound);
    window.removeEventListener("keyup", this.onKeyUpBound);

    const overlay = this.dom.sketchOverlayCanvas;
    overlay.removeEventListener("pointerdown", this.onPointerDownBound);
    overlay.removeEventListener("pointermove", this.onPointerMoveBound);
    overlay.removeEventListener("pointerup", this.onPointerUpBound);
    overlay.removeEventListener("pointercancel", this.onPointerUpBound);
  }

  private isInputFocused(): boolean {
    const active = document.activeElement as HTMLElement | null;
    if (!active) return false;
    if (active.isContentEditable) return true;
    return ["INPUT", "TEXTAREA", "SELECT"].includes(active.tagName);
  }

  private handleKeyDown(e: KeyboardEvent): void {
    if (this.isInputFocused()) return;
    const mapped = KEYBOARD_TO_GENIE[e.code];
    if (!mapped) return;

    if (e.code.startsWith("Arrow")) {
      e.preventDefault();
    }
    if (this.gear !== "genie_burst" && this.gear !== "guided_vision") {
      return;
    }
    if (this.pressedKeys.has(mapped)) return;

    this.pressedKeys.add(mapped);
    this.send({ type: "manual_key", input: mapped, is_down: true });
    this.dom.onManualKey?.(mapped, true, this.gear);
  }

  private handleKeyUp(e: KeyboardEvent): void {
    if (this.isInputFocused()) return;
    const mapped = KEYBOARD_TO_GENIE[e.code];
    if (!mapped || !this.pressedKeys.has(mapped)) return;
    this.pressedKeys.delete(mapped);
    this.send({ type: "manual_key", input: mapped, is_down: false });
    this.dom.onManualKey?.(mapped, false, this.gear);
  }

  private toNorm(e: PointerEvent): [number, number] {
    const r = this.dom.sketchOverlayCanvas.getBoundingClientRect();
    const w = Math.max(1, r.width);
    const h = Math.max(1, r.height);
    return [
      Number(Math.max(0, Math.min(1, (e.clientX - r.left) / w)).toFixed(3)),
      Number(Math.max(0, Math.min(1, (e.clientY - r.top) / h)).toFixed(3)),
    ];
  }

  private handlePointerDown(e: PointerEvent): void {
    const pt = this.toNorm(e);
    const sketchActive =
      Boolean(this.dom.isSketchModeActive?.()) || this.gear === "genie_burst";
    if (sketchActive) {
      this.isSketching = true;
      this.isDraggingPan = false;
      this.sketchStroke = [pt];
    } else {
      this.isDraggingPan = true;
      this.isSketching = false;
      this.lastDragPt = pt;
      this.dom.onStageDragPan?.(0, 0, "start");
    }
  }

  private handlePointerMove(e: PointerEvent): void {
    const pt = this.toNorm(e);
    if (this.isSketching) {
      this.sketchStroke.push(pt);
      this.drawSketchFeedback();
    } else if (this.isDraggingPan && this.lastDragPt) {
      const dx = pt[0] - this.lastDragPt[0];
      const dy = pt[1] - this.lastDragPt[1];
      this.lastDragPt = pt;
      this.dom.onStageDragPan?.(dx, dy, "move");
    }
  }

  private handlePointerEnd(): void {
    if (this.isSketching) {
      this.isSketching = false;
      if (this.sketchStroke.length >= 2) {
        const decimated = this.sketchStroke.filter(
          (_, idx) => idx % 4 === 0 || idx === this.sketchStroke.length - 1
        );
        this.sendSketchPath(decimated);
      }
      window.setTimeout(() => this.clearSketchFeedback(), 900);
    } else if (this.isDraggingPan) {
      this.isDraggingPan = false;
      this.lastDragPt = null;
      this.dom.onStageDragPan?.(0, 0, "end");
    }
  }

  private drawSketchFeedback(): void {
    const c = this.dom.sketchOverlayCanvas;
    const ctx = c.getContext("2d");
    if (!ctx || this.sketchStroke.length < 2) return;
    ctx.clearRect(0, 0, c.width, c.height);
    ctx.strokeStyle = "#FF3B5C";
    ctx.lineWidth = 3;
    ctx.lineCap = "round";
    ctx.lineJoin = "round";
    ctx.beginPath();
    this.sketchStroke.forEach(([nx, ny], idx) => {
      const x = nx * c.width;
      const y = ny * c.height;
      if (idx === 0) ctx.moveTo(x, y);
      else ctx.lineTo(x, y);
    });
    ctx.stroke();
  }

  private clearSketchFeedback(): void {
    const c = this.dom.sketchOverlayCanvas;
    c.getContext("2d")?.clearRect(0, 0, c.width, c.height);
  }

  private send(payload: ClientToServerEvent): void {
    if (this.ws && this.ws.readyState === WebSocket.OPEN) {
      this.ws.send(JSON.stringify(payload));
    }
  }
}
