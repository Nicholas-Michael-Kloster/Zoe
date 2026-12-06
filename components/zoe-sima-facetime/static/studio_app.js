import { ZoeFaceTimeStudioClient } from "/zoe_facetime_client.js";

const DEFAULT_RATES = {
  GENIE_TOK_PER_SEC: 5760,
  GENIE_USD_PER_M: 17.5,
  LIVE_VIDEO_USD_PER_M: 1.0,
  LIVE_VOICE_USD_PER_SEC: 0.023 / 60,
  MEDIA_LOW_TOK: 64,
  MEDIA_HIGH_TOK: 256,
  GENIE_SOFT_HANDOFF_SEC: 75,
  GENIE_HARD_MAX_SEC: 120,
};

const DEFAULT_LANDMARKS = [
  {
    id: "spine",
    name: "MZ-01 Titanium Spine Rig",
    x: 0.51,
    y: 0.58,
    detail: "12 Ti-6Al-4V rib blades + MR63ZZ butterfly medallions aligned cleanly on the bench.",
    zoeLockMsg:
      "There we go: centered right on the MZ-01 spine medallions. Escalating to MEDIA_RESOLUTION_HIGH (256-token zoomed reframe) so we can inspect the Torx T5 joints together.",
  },
  {
    id: "calipers",
    name: "Brass Calipers & Blueprints",
    x: 0.42,
    y: 0.74,
    detail: "Vernier brass calipers resting beside curvature layout sheets.",
    zoeLockMsg:
      "Nice framing! We have the calipers and drafting curves crisp inside our 2x2 high-res tile without burning world-generation tokens.",
  },
  {
    id: "window",
    name: "Rain-Speckled Studio Window",
    x: 0.84,
    y: 0.42,
    detail: "Afternoon rain across the garden glass; warm oblique workshop bounce light.",
    zoeLockMsg:
      "We are right by the rain-speckled glass now. Notice how calm the afternoon light looks on the bench from this angle.",
  },
];

const KEY_FROM_MOVE = {
  left: "key_a",
  right: "key_d",
  up: "key_w",
  down: "key_s",
};

const state = {
  mode: "rest_omni",
  serverMode: "mock",
  connected: false,
  camX: 0.51,
  camY: 0.58,
  targetLandmarkIndex: 0,
  isFramedLocked: true,
  lockScore: 0.96,
  criGate: "ANSWER",
  sketchMode: false,
  activeMotorKey: "idle",
  genieSessionSec: 0,
  elapsedSec: 0,
  mindfulTokens: 0,
  bruteTokens: 0,
  mindfulUsd: 0,
  bruteUsd: 0,
  cloudCostUsd: 0,
  audioEnabled: false,
  ttsEnabled: false,
  micEnabled: false,
  webcamActive: false,
  pipTiltOffset: 0,
  hasServerGenieFrame: false,
  lastDialogueSig: "",
  lastDialogueAt: 0,
  historyLabels: ["0s"],
  historyMindful: [0],
  historyBrute: [0],
  rates: { ...DEFAULT_RATES },
  landmarks: DEFAULT_LANDMARKS.map((lm) => ({ ...lm })),
};

const worldImg = new Image();
let worldImgLoaded = false;
worldImg.onload = () => {
  worldImgLoaded = true;
};
worldImg.src = "/assets/atelier_world.jpg";

let client = null;
let toastTimer = null;
let serverTelemetryActive = false;

function showToast(msg) {
  const banner = document.getElementById("toastBanner");
  const text = document.getElementById("toastText");
  if (!banner || !text) return;
  text.textContent = msg;
  banner.classList.remove("hidden");
  if (toastTimer !== null) {
    window.clearTimeout(toastTimer);
  }
  toastTimer = window.setTimeout(() => {
    banner.classList.add("hidden");
  }, 3200);
}

function addDialogue(speaker, text, metaBadge) {
  const sig = `${speaker}|${text}`;
  const now = Date.now();
  if (sig === state.lastDialogueSig && now - state.lastDialogueAt < 600) {
    return;
  }
  state.lastDialogueSig = sig;
  state.lastDialogueAt = now;

  const stream = document.getElementById("chatStream");
  if (!stream) return;

  const isZoe = speaker === "Zoe";
  const item = document.createElement("div");
  item.className = isZoe ? "chat-msg chat-msg-zoe" : "chat-msg chat-msg-user";

  const header = document.createElement("div");
  header.className = "chat-msg-head";

  const nameSpan = document.createElement("span");
  nameSpan.className = isZoe ? "chat-speaker-zoe" : "chat-speaker-user";
  nameSpan.textContent = isZoe ? "\u2698 Zoe" : "You";
  header.appendChild(nameSpan);

  if (metaBadge) {
    const badge = document.createElement("span");
    badge.className = "chat-badge";
    badge.textContent = metaBadge;
    header.appendChild(badge);
  }

  const body = document.createElement("p");
  body.className = "chat-body";
  body.textContent = text;

  item.appendChild(header);
  item.appendChild(body);
  stream.appendChild(item);

  while (stream.children.length > 120) {
    stream.removeChild(stream.firstChild);
  }
  stream.scrollTop = stream.scrollHeight;

  if (isZoe) {
    const sub = document.getElementById("liveSubtitleText");
    if (sub) sub.textContent = text;

    if (state.ttsEnabled && "speechSynthesis" in window) {
      try {
        window.speechSynthesis.cancel();
        const utter = new SpeechSynthesisUtterance(text);
        utter.rate = 1.02;
        utter.pitch = 1.04;
        window.speechSynthesis.speak(utter);
      } catch {
        // Ignore speechSynthesis failures in headless or muted browsers
      }
    }
  }
}

function updateBridgeBadge(mode, cloudCostUsd) {
  state.serverMode = mode;
  state.cloudCostUsd = Number(cloudCostUsd || 0);

  const badge = document.getElementById("bridgeStatusBadge");
  const label = document.getElementById("apiStatusLabel");
  const footer = document.getElementById("cloudCostFooter");

  if (label) {
    label.textContent =
      mode === "live" ? "Live GEMINI_API_KEY Server" : "Offline $0.00 Mock";
  }
  if (badge) {
    badge.classList.toggle("is-live", mode === "live");
  }
  if (footer) {
    footer.textContent =
      mode === "live"
        ? `Cloud Cost: $${state.cloudCostUsd.toFixed(4)} (Live Server)`
        : "Cloud Cost: $0.0000 (Offline Simulation)";
  }
}

function evaluateLocalLock(camX, camY) {
  let nearestIdx = state.targetLandmarkIndex;
  let nearestDist = 999;
  state.landmarks.forEach((lm, idx) => {
    const d = Math.hypot(lm.x - camX, lm.y - camY);
    if (d < nearestDist) {
      nearestDist = d;
      nearestIdx = idx;
    }
  });
  state.targetLandmarkIndex = nearestIdx;
  const target = state.landmarks[nearestIdx];
  const dist = Math.hypot(target.x - camX, target.y - camY);
  state.isFramedLocked = dist <= 0.085;
  state.lockScore = Number(Math.max(0, Math.min(1, 1 - dist / 0.35)).toFixed(2));
  state.pipTiltOffset = Math.max(-1, Math.min(1, (target.x - camX) * 3.2));
  state.criGate = state.isFramedLocked ? "ANSWER" : "ASK";
  return target;
}

function syncHudAndButtons() {
  const modeRestBtn = document.getElementById("modeRestBtn");
  const modeGuidedBtn = document.getElementById("modeGuidedBtn");
  const modeGenieBtn = document.getElementById("modeGenieBtn");

  if (modeRestBtn) {
    modeRestBtn.classList.toggle("active-rest", state.mode === "rest_omni");
  }
  if (modeGuidedBtn) {
    modeGuidedBtn.classList.toggle("active-guided", state.mode === "guided_vision");
  }
  if (modeGenieBtn) {
    modeGenieBtn.classList.toggle("active-genie", state.mode === "genie_burst");
  }

  const gearBadge = document.getElementById("activeGearBadge");
  const gearText = document.getElementById("activeGearText");
  const resChip = document.getElementById("hudResolutionChip");
  const criChip = document.getElementById("hudCriChip");
  const genieWrap = document.getElementById("genieHorizonWrap");
  const framingReadout = document.getElementById("framingOffsetReadout");
  const motorReadout = document.getElementById("motorKeyReadout");

  if (motorReadout) motorReadout.textContent = state.activeMotorKey;

  if (state.mode === "rest_omni") {
    if (gearBadge) gearBadge.className = "teal-badge gear-pill";
    if (gearText) gearText.textContent = "Omni 1.2 Rest · LOW (32 tok/s)";
    if (resChip) resChip.textContent = "MEDIA_RESOLUTION_LOW · 64 tok @ 0.5 fps";
    if (criChip) {
      criChip.textContent = "CRI: ANSWER · Calm Presence";
      criChip.className = "hud-chip hud-cri-chip";
    }
    if (genieWrap) genieWrap.classList.add("hidden");
    if (framingReadout) framingReadout.textContent = "Cached 0 tok video";
  } else if (state.mode === "guided_vision") {
    if (genieWrap) genieWrap.classList.add("hidden");
    const lockPct = Math.round(state.lockScore * 100);
    if (framingReadout) {
      framingReadout.textContent = state.isFramedLocked
        ? `${lockPct}% · Locked`
        : `${lockPct}% · Reframe`;
    }
    if (state.isFramedLocked) {
      if (gearBadge) gearBadge.className = "teal-badge gear-pill";
      if (gearText) gearText.textContent = "Guided Vision · HIGH Zoom (256 tok/s)";
      if (resChip) resChip.textContent = "MEDIA_RESOLUTION_HIGH · 256 tok (2x2 Zoom)";
      if (criChip) {
        criChip.textContent = "CRI: ANSWER · Shared Focus Lock";
        criChip.className = "hud-chip hud-cri-chip";
      }
    } else {
      if (gearBadge) gearBadge.className = "amber-badge gear-pill";
      if (gearText) gearText.textContent = "Guided Vision · Reframing (64 tok/s)";
      if (resChip) resChip.textContent = "MEDIA_RESOLUTION_LOW · 64 tok (Awaiting Lock)";
      if (criChip) {
        criChip.textContent = "CRI: ASK · Verbal Reframe Cue";
        criChip.className = "hud-chip hud-cri-chip is-ask";
      }
    }
  } else if (state.mode === "genie_burst") {
    if (gearBadge) gearBadge.className = "ruby-badge gear-pill";
    if (gearText) gearText.textContent = "Genie 4 + SIMA Burst · 24 fps";
    if (resChip) resChip.textContent = "GENIE-4 720p (5,760 tok/s) + PROACTIVE VIDEO";
    if (criChip) {
      criChip.textContent =
        state.criGate === "ASK"
          ? "CRI: ASK · SIMA Reframe"
          : state.criGate === "ABSTAIN"
            ? "CRI: ABSTAIN · Steady"
            : "SIMA: Co-Op Active";
      criChip.className = "hud-chip hud-cri-chip is-genie";
    }
    if (genieWrap) genieWrap.classList.remove("hidden");
    if (framingReadout) framingReadout.textContent = "<48KB Seed Active";
  }

  updateGenieHorizonBar();
}

function updateGenieHorizonBar() {
  const timerLbl = document.getElementById("genieTimerLabel");
  const bar = document.getElementById("genieProgressBar");
  const softSec = state.rates.GENIE_SOFT_HANDOFF_SEC;
  const hardSec = state.rates.GENIE_HARD_MAX_SEC;
  if (timerLbl) {
    timerLbl.textContent = `${state.genieSessionSec.toFixed(1)}s / ${softSec}s soft handoff (${hardSec}s max)`;
  }
  if (bar) {
    const pct = Math.min(100, (state.genieSessionSec / hardSec) * 100);
    bar.style.width = `${pct.toFixed(1)}%`;
  }
}

function updateKpiDom() {
  const savedPct =
    state.bruteTokens > 0
      ? Math.max(0, ((state.bruteTokens - state.mindfulTokens) / state.bruteTokens) * 100)
      : 99.5;
  const usdSaved = Math.max(0, state.bruteUsd - state.mindfulUsd);

  const setTxt = (id, txt) => {
    const el = document.getElementById(id);
    if (el) el.textContent = txt;
  };
  setTxt("savingsPctReadout", `${savedPct.toFixed(1)}%`);
  setTxt("mindfulTokReadout", `${Math.round(state.mindfulTokens).toLocaleString()} tok`);
  setTxt("bruteTokReadout", `${Math.round(state.bruteTokens).toLocaleString()} tok`);
  setTxt("mindfulCostReadout", `$${state.mindfulUsd.toFixed(4)}`);
  setTxt("bruteCostReadout", `$${state.bruteUsd.toFixed(4)}`);
  setTxt("usdSavedReadout", `$${usdSaved.toFixed(4)}`);
  setTxt("elapsedTimeReadout", `${state.elapsedSec}s call`);
}

function pushChartPoint() {
  state.historyLabels.push(`${state.elapsedSec}s`);
  state.historyBrute.push(Math.round(state.bruteTokens));
  state.historyMindful.push(Math.round(state.mindfulTokens));
  if (state.historyLabels.length > 36) {
    state.historyLabels.shift();
    state.historyBrute.shift();
    state.historyMindful.shift();
  }
  renderTokenChart();
}

// Zero-CDN Canvas2D Chart Renderer
function renderTokenChart() {
  const canvas = document.getElementById("tokenChart");
  if (!canvas) return;
  const rect = canvas.getBoundingClientRect();
  const cssW = Math.max(240, Math.round(rect.width || 420));
  const cssH = Math.max(120, Math.round(rect.height || 176));
  const dpr = Math.min(window.devicePixelRatio || 1, 2);

  if (canvas.width !== cssW * dpr || canvas.height !== cssH * dpr) {
    canvas.width = cssW * dpr;
    canvas.height = cssH * dpr;
  }

  const ctx = canvas.getContext("2d");
  if (!ctx) return;

  ctx.save();
  ctx.scale(dpr, dpr);
  ctx.clearRect(0, 0, cssW, cssH);

  const padL = 40;
  const padR = 12;
  const padT = 24;
  const padB = 22;
  const plotW = Math.max(40, cssW - padL - padR);
  const plotH = Math.max(40, cssH - padT - padB);

  const n = Math.max(1, state.historyBrute.length);
  let maxY = 1000;
  for (let i = 0; i < state.historyBrute.length; i++) {
    maxY = Math.max(maxY, state.historyBrute[i], state.historyMindful[i] || 0);
  }
  maxY = Math.ceil(maxY / 1000) * 1000;

  // Legend
  ctx.font = "10px ui-sans-serif, system-ui, sans-serif";
  ctx.textBaseline = "middle";
  ctx.strokeStyle = "#FF3B5C";
  ctx.lineWidth = 2;
  ctx.setLineDash([4, 3]);
  ctx.beginPath();
  ctx.moveTo(padL, 10);
  ctx.lineTo(padL + 16, 10);
  ctx.stroke();
  ctx.setLineDash([]);
  ctx.fillStyle = "#cbd5e1";
  ctx.fillText("Always-On 24fps", padL + 22, 10);

  const secondLegendX = padL + 126;
  ctx.strokeStyle = "#18B8BF";
  ctx.lineWidth = 2.5;
  ctx.beginPath();
  ctx.moveTo(secondLegendX, 10);
  ctx.lineTo(secondLegendX + 16, 10);
  ctx.stroke();
  ctx.fillText("Mindful Studio", secondLegendX + 22, 10);

  // Horizontal grid + Y labels
  ctx.strokeStyle = "rgba(255, 255, 255, 0.08)";
  ctx.lineWidth = 1;
  ctx.fillStyle = "#94a3b8";
  ctx.font = "9px ui-monospace, SFMono-Regular, monospace";
  ctx.textAlign = "right";
  const ySteps = 4;
  for (let s = 0; s <= ySteps; s++) {
    const frac = s / ySteps;
    const y = padT + plotH - frac * plotH;
    ctx.beginPath();
    ctx.moveTo(padL, y);
    ctx.lineTo(padL + plotW, y);
    ctx.stroke();

    const val = Math.round(frac * maxY);
    const lbl = val >= 1000 ? `${(val / 1000).toFixed(0)}k` : String(val);
    ctx.fillText(lbl, padL - 6, y);
  }

  // X labels
  ctx.textAlign = "center";
  ctx.textBaseline = "top";
  const labelIndices =
    n <= 4 ? [...Array(n).keys()] : [0, Math.floor((n - 1) / 2), n - 1];
  labelIndices.forEach((idx) => {
    const x = n === 1 ? padL : padL + (idx / (n - 1)) * plotW;
    const label = state.historyLabels[idx] || "";
    ctx.fillText(label, x, padT + plotH + 5);
  });

  const drawSeries = (values, strokeColor, fillColor, dashed) => {
    if (values.length === 0) return;
    const pts = values.map((v, idx) => {
      const x = values.length === 1 ? padL + plotW : padL + (idx / (values.length - 1)) * plotW;
      const y = padT + plotH - Math.min(1, Math.max(0, v / maxY)) * plotH;
      return [x, y];
    });

    ctx.save();
    ctx.beginPath();
    pts.forEach(([x, y], idx) => {
      if (idx === 0) ctx.moveTo(x, y);
      else ctx.lineTo(x, y);
    });
    ctx.lineTo(pts[pts.length - 1][0], padT + plotH);
    ctx.lineTo(pts[0][0], padT + plotH);
    ctx.closePath();
    ctx.fillStyle = fillColor;
    ctx.fill();
    ctx.restore();

    ctx.save();
    ctx.strokeStyle = strokeColor;
    ctx.lineWidth = dashed ? 2 : 2.5;
    if (dashed) ctx.setLineDash([5, 4]);
    ctx.beginPath();
    pts.forEach(([x, y], idx) => {
      if (idx === 0) ctx.moveTo(x, y);
      else ctx.lineTo(x, y);
    });
    ctx.stroke();
    ctx.restore();
  };

  drawSeries(state.historyBrute, "#FF3B5C", "rgba(255, 59, 92, 0.10)", true);
  drawSeries(state.historyMindful, "#18B8BF", "rgba(24, 184, 191, 0.18)", false);

  ctx.restore();
}

function captureGuidedStageJpegB64() {
  const off = document.createElement("canvas");
  off.width = 384;
  off.height = 216;
  const ctx = off.getContext("2d");
  if (!ctx) return "";
  const worldCanvas = document.getElementById("genieWorldCanvas");
  if (worldCanvas && worldCanvas.width > 0) {
    ctx.drawImage(worldCanvas, 0, 0, off.width, off.height);
  } else {
    ctx.fillStyle = "#062b33";
    ctx.fillRect(0, 0, off.width, off.height);
  }
  return off.toDataURL("image/jpeg", 0.72).split(",")[1] || "";
}

function runTelemetryTick() {
  state.elapsedSec += 1;

  const bruteVisualTok = state.rates.GENIE_TOK_PER_SEC + state.rates.MEDIA_HIGH_TOK;
  const bruteStepUsd =
    (state.rates.GENIE_TOK_PER_SEC / 1e6) * state.rates.GENIE_USD_PER_M +
    (state.rates.MEDIA_HIGH_TOK / 1e6) * state.rates.LIVE_VIDEO_USD_PER_M +
    state.rates.LIVE_VOICE_USD_PER_SEC;

  let mindfulVisualTok = 32;
  let mindfulStepUsd =
    (32 / 1e6) * state.rates.LIVE_VIDEO_USD_PER_M + state.rates.LIVE_VOICE_USD_PER_SEC;

  if (state.mode === "guided_vision") {
    mindfulVisualTok = state.isFramedLocked
      ? state.rates.MEDIA_HIGH_TOK
      : state.rates.MEDIA_LOW_TOK;
    mindfulStepUsd =
      (mindfulVisualTok / 1e6) * state.rates.LIVE_VIDEO_USD_PER_M +
      state.rates.LIVE_VOICE_USD_PER_SEC;
  } else if (state.mode === "genie_burst") {
    mindfulVisualTok = state.rates.GENIE_TOK_PER_SEC + 128;
    mindfulStepUsd =
      (state.rates.GENIE_TOK_PER_SEC / 1e6) * state.rates.GENIE_USD_PER_M +
      (128 / 1e6) * state.rates.LIVE_VIDEO_USD_PER_M +
      state.rates.LIVE_VOICE_USD_PER_SEC;
    if (!serverTelemetryActive) {
      state.genieSessionSec += 1;
    }
    updateGenieHorizonBar();
  }

  if (!serverTelemetryActive) {
    state.mindfulTokens += mindfulVisualTok;
    state.bruteTokens += bruteVisualTok;
  }
  state.mindfulUsd += mindfulStepUsd;
  state.bruteUsd += bruteStepUsd;

  updateKpiDom();
  pushChartPoint();
}

function renderStage(timestamp) {
  const canvas = document.getElementById("genieWorldCanvas");
  if (canvas) {
    const w = canvas.width;
    const h = canvas.height;
    const ctx = canvas.getContext("2d");

    if (ctx && (state.mode === "guided_vision" || (state.mode === "genie_burst" && !state.hasServerGenieFrame))) {
      ctx.clearRect(0, 0, w, h);
      const zoom = state.mode === "genie_burst" ? 1.32 : 1.24;
      const drawW = w * zoom;
      const drawH = h * zoom;
      const ox = Math.min(0, Math.max(w - drawW, w * 0.5 - state.camX * drawW));
      const oy = Math.min(0, Math.max(h - drawH, h * 0.5 - state.camY * drawH));

      if (worldImgLoaded) {
        ctx.drawImage(worldImg, ox, oy, drawW, drawH);
      } else {
        const bgGrad = ctx.createLinearGradient(0, 0, w, h);
        bgGrad.addColorStop(0, "#062b33");
        bgGrad.addColorStop(1, "#0b1820");
        ctx.fillStyle = bgGrad;
        ctx.fillRect(0, 0, w, h);
      }

      // Draw interactive landmark pins
      state.landmarks.forEach((lm, idx) => {
        const sx = ox + lm.x * drawW;
        const sy = oy + lm.y * drawH;
        const isTarget = idx === state.targetLandmarkIndex;

        ctx.save();
        ctx.beginPath();
        ctx.arc(sx, sy, isTarget ? 10 : 7, 0, Math.PI * 2);
        ctx.fillStyle = isTarget
          ? "rgba(24, 184, 191, 0.9)"
          : "rgba(255, 255, 255, 0.5)";
        ctx.fill();
        ctx.lineWidth = 2.5;
        ctx.strokeStyle = "#062B33";
        ctx.stroke();

        ctx.font = "13px ui-sans-serif, system-ui, sans-serif";
        const labelW = ctx.measureText(lm.name).width + 16;
        ctx.fillStyle = "rgba(7, 19, 24, 0.84)";
        ctx.beginPath();
        ctx.roundRect(sx - labelW / 2, sy - 32, labelW, 20, 6);
        ctx.fill();
        ctx.fillStyle = isTarget ? "#5ce6ec" : "#e2e8f0";
        ctx.textAlign = "center";
        ctx.textBaseline = "middle";
        ctx.fillText(lm.name, sx, sy - 22);
        ctx.restore();
      });

      // Guided Vision Reticle & 2x2 Optical Zoom Loupe
      if (state.mode === "guided_vision") {
        const cx = w * 0.5;
        const cy = h * 0.5;
        const boxR = Math.min(w, h) * 0.22;

        if (state.isFramedLocked && worldImgLoaded) {
          ctx.save();
          ctx.beginPath();
          ctx.roundRect(cx - boxR, cy - boxR, boxR * 2, boxR * 2, 16);
          ctx.clip();
          const loupeZoom = zoom * 1.55;
          const lw = w * loupeZoom;
          const lh = h * loupeZoom;
          const lox = w * 0.5 - state.camX * lw;
          const loy = h * 0.5 - state.camY * lh;
          ctx.drawImage(worldImg, lox, loy, lw, lh);
          ctx.restore();
        }

        ctx.save();
        ctx.strokeStyle = state.isFramedLocked ? "#18B8BF" : "#f59e0b";
        ctx.lineWidth = 2.5;
        ctx.setLineDash(state.isFramedLocked ? [] : [10, 8]);
        ctx.beginPath();
        ctx.roundRect(cx - boxR, cy - boxR, boxR * 2, boxR * 2, 16);
        ctx.stroke();
        ctx.restore();
      }
    }
  }

  // Render Synthetic PiP Cam when real webcam isn't active
  if (!state.webcamActive) {
    const pip = document.getElementById("pipSimCanvas");
    if (pip) {
      const pw = pip.width;
      const ph = pip.height;
      const pctx = pip.getContext("2d");
      if (pctx) {
        pctx.fillStyle = "#081c22";
        pctx.fillRect(0, 0, pw, ph);

        const shiftX = state.pipTiltOffset * 34 + Math.sin(timestamp * 0.0015) * 2;
        pctx.save();
        pctx.translate(pw * 0.5 + shiftX, ph * 0.52);
        pctx.rotate(state.pipTiltOffset * 0.18);
        pctx.fillStyle = "#f1f5f9";
        pctx.beginPath();
        pctx.roundRect(-34, -26, 68, 52, 5);
        pctx.fill();

        pctx.strokeStyle = "#062B33";
        pctx.lineWidth = 1.8;
        pctx.beginPath();
        pctx.moveTo(-22, 12);
        pctx.quadraticCurveTo(-2, -16, 22, 8);
        pctx.stroke();

        pctx.strokeStyle = "#FF3B5C";
        pctx.beginPath();
        pctx.arc(4, -2, 6, 0, Math.PI * 2);
        pctx.stroke();
        pctx.restore();
      }
    }
  }

  window.requestAnimationFrame(renderStage);
}

function nudgeGuidedCamera(dir) {
  if (!client) return;
  if (state.mode === "rest_omni") {
    client.setGear(
      "guided_vision",
      "Shifting from our resting loop into Guided Vision so we can frame together."
    );
    state.mode = "guided_vision";
  }

  const step = 0.042;
  if (dir === "left") {
    state.camX = Math.max(0.15, state.camX - step);
    state.activeMotorKey = "key_a";
  } else if (dir === "right") {
    state.camX = Math.min(0.85, state.camX + step);
    state.activeMotorKey = "key_d";
  } else if (dir === "up") {
    state.camY = Math.max(0.2, state.camY - step);
    state.activeMotorKey = "key_w";
  } else if (dir === "down") {
    state.camY = Math.min(0.8, state.camY + step);
    state.activeMotorKey = "key_s";
  }

  const target = evaluateLocalLock(state.camX, state.camY);
  syncHudAndButtons();
  const jpegB64 = captureGuidedStageJpegB64();
  client.sendGuidedFrame(
    jpegB64,
    state.isFramedLocked,
    state.camX,
    state.camY,
    target.id
  );
}

async function fetchServerConfig() {
  try {
    const resp = await fetch("/api/config", { cache: "no-store" });
    if (!resp.ok) return;
    const cfg = await resp.json();
    if (cfg.rates) {
      state.rates = { ...state.rates, ...cfg.rates };
    }
    if (cfg.timings) {
      if (typeof cfg.timings.genie_soft_handoff_sec === "number") {
        state.rates.GENIE_SOFT_HANDOFF_SEC = cfg.timings.genie_soft_handoff_sec;
      }
    }
    if (Array.isArray(cfg.landmarks) && cfg.landmarks.length > 0) {
      state.landmarks = cfg.landmarks.map((lm, i) => ({
        ...(DEFAULT_LANDMARKS[i] || {}),
        ...lm,
      }));
    }
    updateBridgeBadge(cfg.mode || "mock", 0.0);
  } catch {
    updateBridgeBadge("mock", 0.0);
  }
}

function setSketchMode(enabled) {
  state.sketchMode = enabled;
  const btn = document.getElementById("sketchToggleBtn");
  const label = document.getElementById("sketchBtnText");
  const overlay = document.getElementById("sketchOverlayCanvas");
  if (btn) btn.classList.toggle("is-active", enabled);
  if (label) label.textContent = enabled ? "Sketching Active" : "Draw SIMA Path";
  if (overlay) overlay.classList.toggle("sketch-cursor", enabled);
}

window.addEventListener("DOMContentLoaded", async () => {
  await fetchServerConfig();

  const omniLoopVideo = document.getElementById("omniLoopVideo");
  const omniRestImage = document.getElementById("omniRestImg");
  const genieWorldCanvas = document.getElementById("genieWorldCanvas");
  const sketchOverlayCanvas = document.getElementById("sketchOverlayCanvas");
  const webcamVideo = document.getElementById("webcamVideo");
  const pipSimCanvas = document.getElementById("pipSimCanvas");

  const wsProto = window.location.protocol === "https:" ? "wss:" : "ws:";
  const wsUrl = `${wsProto}//${window.location.host}/ws/zoe-studio`;

  client = new ZoeFaceTimeStudioClient(wsUrl, {
    omniLoopVideo,
    omniRestImage,
    genieWorldCanvas,
    sketchOverlayCanvas,
    webcamVideo,
    pipSimCanvas,
    isSketchModeActive: () => state.sketchMode,
    onConnectionChange: (connected) => {
      state.connected = connected;
      if (!connected) {
        showToast("Studio WebSocket disconnected");
      }
    },
    onReady: (ev) => {
      state.mode = ev.gear;
      updateBridgeBadge(ev.mode, ev.cloud_cost_usd);
      syncHudAndButtons();
      addDialogue(
        "Zoe",
        "Hey, we are live on our mindful FaceTime loop! Right now we are resting on a cached Omni 1.2 studio frame at 32 visual tokens/sec. Try holding up an off-center sketch, centering the MZ-01 spine rig, or drawing a SIMA path to wake Genie 4.",
        "LOW · 32 tok/s"
      );
    },
    onGearChange: (gear, goal) => {
      const prevMode = state.mode;
      state.mode = gear;
      if (gear !== "genie_burst") {
        state.genieSessionSec = 0;
        state.hasServerGenieFrame = false;
        state.activeMotorKey = "idle";
      } else if (prevMode !== "genie_burst") {
        client?.playChime(440, 587.33);
      }
      if (gear === "rest_omni" && prevMode !== "rest_omni") {
        client?.playChime(587.33, 440);
      }
      if (goal && gear === "genie_burst") {
        setSketchMode(false);
      }
      syncHudAndButtons();
    },
    onGenieFrame: (ev) => {
      state.hasServerGenieFrame = true;
      if (typeof ev.cam_x === "number") state.camX = ev.cam_x;
      if (typeof ev.cam_y === "number") state.camY = ev.cam_y;
    },
    onMotorTelemetry: (ev) => {
      state.activeMotorKey = ev.input;
      if (ev.cri_gate) state.criGate = ev.cri_gate;
      if (typeof ev.cam_x === "number") state.camX = ev.cam_x;
      if (typeof ev.cam_y === "number") state.camY = ev.cam_y;
      evaluateLocalLock(state.camX, state.camY);
      syncHudAndButtons();
    },
    onFramingLockChange: (isLocked, score) => {
      const wasLocked = state.isFramedLocked;
      state.isFramedLocked = isLocked;
      state.lockScore = score;
      if (state.mode === "guided_vision" && isLocked && !wasLocked) {
        client?.playChime(523.25, 659.25);
      }
      syncHudAndButtons();
    },
    onTelemetry: (ev) => {
      state.mode = ev.gear;
      if (ev.cri_gate) state.criGate = ev.cri_gate;
      if (typeof ev.is_locked === "boolean") state.isFramedLocked = ev.is_locked;
      if (typeof ev.lock_score === "number") state.lockScore = ev.lock_score;
      if (typeof ev.genie_elapsed_sec === "number") {
        state.genieSessionSec = ev.genie_elapsed_sec;
      }
      if (typeof ev.mindful_tokens === "number" && typeof ev.brute_tokens === "number") {
        serverTelemetryActive = true;
        state.mindfulTokens = ev.mindful_tokens;
        state.bruteTokens = ev.brute_tokens;
        updateKpiDom();
      }
      if (typeof ev.cloud_cost_usd === "number") {
        updateBridgeBadge(state.serverMode, ev.cloud_cost_usd);
      }
      syncHudAndButtons();
    },
    onZoeDialogue: (ev) => {
      addDialogue(ev.speaker || "Zoe", ev.text, ev.badge);
    },
    onSimaArrived: (ev) => {
      state.activeMotorKey = "idle";
      client?.playChime(523.25, 659.25);
      syncHudAndButtons();
      if (ev.landmark_name) {
        showToast(`SIMA arrived at ${ev.landmark_name}`);
      } else {
        showToast("SIMA arrived at sketched destination");
      }
    },
    onSoftHandoff: (reason, elapsedSec) => {
      state.mode = "rest_omni";
      state.genieSessionSec = 0;
      state.hasServerGenieFrame = false;
      state.activeMotorKey = "idle";
      client?.playChime(587.33, 440);
      syncHudAndButtons();
      const suffix = typeof elapsedSec === "number" ? ` (${elapsedSec.toFixed(1)}s)` : "";
      showToast(`Soft Handoff (${reason})${suffix} -> session.complete()`);
    },
    onError: (code, message) => {
      showToast(`Studio notice [${code}]: ${message}`);
    },
    onManualKey: (key, isDown, gear) => {
      state.activeMotorKey = isDown ? key : "idle";
      if (isDown && gear === "guided_vision") {
        const dirMap = {
          key_a: "left",
          arrow_left: "left",
          key_d: "right",
          arrow_right: "right",
          key_w: "up",
          arrow_up: "up",
          key_s: "down",
          arrow_down: "down",
        };
        const dir = dirMap[key];
        if (dir) nudgeGuidedCamera(dir);
      } else {
        syncHudAndButtons();
      }
    },
    onStageDragPan: (dxNorm, dyNorm, phase) => {
      if (phase === "start") {
        if (state.mode === "rest_omni") {
          state.mode = "guided_vision";
          client?.applyViewportCrossfade("guided_vision");
          client?.setGear("guided_vision", "Entering Guided Vision framing");
        }
        syncHudAndButtons();
        return;
      }
      if (phase === "move") {
        state.camX = Math.max(0.15, Math.min(0.85, state.camX - dxNorm * 0.75));
        state.camY = Math.max(0.2, Math.min(0.8, state.camY - dyNorm * 0.75));
        evaluateLocalLock(state.camX, state.camY);
        syncHudAndButtons();
        return;
      }
      if (phase === "end") {
        const target = evaluateLocalLock(state.camX, state.camY);
        syncHudAndButtons();
        const jpegB64 = captureGuidedStageJpegB64();
        client?.sendGuidedFrame(
          jpegB64,
          state.isFramedLocked,
          state.camX,
          state.camY,
          target.id
        );
      }
    },
  });

  client.connect();

  // Mode Switcher Buttons
  document.getElementById("modeRestBtn")?.addEventListener("click", () => {
    client?.setGear(
      "rest_omni",
      "Settling into calm Omni 1.2 resting loop at 32 visual tokens/sec."
    );
  });

  document.getElementById("modeGuidedBtn")?.addEventListener("click", () => {
    client?.setGear("guided_vision", "Opening Mindful Guided Vision framing.");
    const target = evaluateLocalLock(state.camX, state.camY);
    const jpegB64 = captureGuidedStageJpegB64();
    client?.sendGuidedFrame(
      jpegB64,
      state.isFramedLocked,
      state.camX,
      state.camY,
      target.id
    );
  });

  document.getElementById("modeGenieBtn")?.addEventListener("click", () => {
    client?.setGear(
      "genie_burst",
      "Explore the shared studio floor together using WASD or a SIMA sketch path."
    );
  });

  // Audio / Voice / Mic Toggles
  document.getElementById("audioToggleBtn")?.addEventListener("click", () => {
    state.audioEnabled = !state.audioEnabled;
    client?.unlockAudioOnGesture();
    client?.setLocalAudioEnabled(state.audioEnabled);
    if (state.audioEnabled) {
      client?.playChime(440, 659.25);
      showToast("48 kHz Studio Rain Foley & Mindfulness Chimes On");
    }
    const lbl = document.getElementById("audioBtnLabel");
    const btn = document.getElementById("audioToggleBtn");
    if (lbl) lbl.textContent = state.audioEnabled ? "Foley On" : "Foley Off";
    if (btn) btn.classList.toggle("is-active", state.audioEnabled);
  });

  document.getElementById("ttsToggleBtn")?.addEventListener("click", () => {
    state.ttsEnabled = !state.ttsEnabled;
    client?.unlockAudioOnGesture();
    client?.setVoicePlaybackEnabled(state.ttsEnabled);
    const lbl = document.getElementById("ttsBtnLabel");
    const btn = document.getElementById("ttsToggleBtn");
    if (lbl) lbl.textContent = state.ttsEnabled ? "Voice On" : "Voice Off";
    if (btn) btn.classList.toggle("is-active", state.ttsEnabled);
    if (!state.ttsEnabled && "speechSynthesis" in window) {
      try {
        window.speechSynthesis.cancel();
      } catch {
        // Ignore
      }
    } else {
      showToast("Zoe 24 kHz Voice Playback Enabled");
    }
  });

  document.getElementById("micToggleBtn")?.addEventListener("click", async () => {
    const lbl = document.getElementById("micBtnLabel");
    const btn = document.getElementById("micToggleBtn");
    if (state.micEnabled) {
      client?.stopMicCapture();
      state.micEnabled = false;
      if (lbl) lbl.textContent = "Mic Off";
      if (btn) btn.classList.remove("is-active");
      showToast("16 kHz Microphone Stream Stopped");
      return;
    }
    const ok = await client?.startMicCapture();
    state.micEnabled = Boolean(ok);
    if (lbl) lbl.textContent = state.micEnabled ? "Mic On" : "Mic Off";
    if (btn) btn.classList.toggle("is-active", state.micEnabled);
    showToast(
      state.micEnabled
        ? "Streaming 16 kHz Microphone PCM to /ws/zoe-studio"
        : "Microphone unavailable or permission declined"
    );
  });

  // Webcam PiP Toggle
  document.getElementById("toggleWebcamBtn")?.addEventListener("click", async () => {
    if (!webcamVideo || !pipSimCanvas) return;
    if (state.webcamActive) {
      if (webcamVideo.srcObject) {
        webcamVideo.srcObject.getTracks().forEach((t) => t.stop());
        webcamVideo.srcObject = null;
      }
      state.webcamActive = false;
      webcamVideo.classList.add("hidden");
      pipSimCanvas.classList.remove("hidden");
      showToast("Switched PiP to Simulated Sketch Cam");
      return;
    }
    try {
      if (navigator.mediaDevices && navigator.mediaDevices.getUserMedia) {
        const stream = await navigator.mediaDevices.getUserMedia({
          video: { width: 320, height: 240 },
        });
        webcamVideo.srcObject = stream;
        state.webcamActive = true;
        webcamVideo.classList.remove("hidden");
        pipSimCanvas.classList.add("hidden");
        showToast("Live FaceTime Webcam active in PiP");
      } else {
        showToast("Camera unavailable here: using Simulated Sketch Cam");
      }
    } catch {
      showToast("Camera permission declined: using Simulated Sketch Cam");
    }
  });

  // On-screen WASD D-pad Buttons
  document.querySelectorAll(".steer-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      const move = btn.getAttribute("data-move");
      if (!move) return;
      if (state.mode === "genie_burst") {
        const key = KEY_FROM_MOVE[move];
        if (key) {
          state.activeMotorKey = key;
          syncHudAndButtons();
          client?.sendManualKey(key, true);
          window.setTimeout(() => {
            client?.sendManualKey(key, false);
            state.activeMotorKey = "idle";
            syncHudAndButtons();
          }, 160);
        }
      } else {
        nudgeGuidedCamera(move);
      }
    });
  });

  // SIMA Sketch Toggle Button
  document.getElementById("sketchToggleBtn")?.addEventListener("click", () => {
    const next = !state.sketchMode;
    setSketchMode(next);
    if (next) {
      if (state.mode !== "genie_burst") {
        client?.setGear(
          "genie_burst",
          "Draw a SIMA navigation path directly across the studio canvas."
        );
      } else {
        showToast("Draw a path on the 16:9 canvas for Zoe-SIMA");
      }
    }
  });

  // Auto-Sleep Checkbox
  document.getElementById("autoMindfulCheck")?.addEventListener("change", (e) => {
    const enabled = Boolean(e.target.checked);
    client?.setAutoSleep(enabled);
    showToast(enabled ? "Auto-Sleep enabled" : "Auto-Sleep paused");
  });

  // Explicit session.complete() Button
  document.getElementById("completeGenieBtn")?.addEventListener("click", () => {
    client?.requestGenieComplete();
    showToast("session.complete() -> Stopping Genie 4 world billing");
  });

  // 4 Preset Mindful Scenarios
  document.querySelectorAll(".scenario-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      const sc = btn.getAttribute("data-scenario");
      if (!sc) return;
      setSketchMode(false);
      if (sc === "offcenter") {
        state.targetLandmarkIndex = 0;
        state.camX = 0.28;
        state.camY = 0.44;
        evaluateLocalLock(state.camX, state.camY);
        showToast("Off-center frame -> Held at 64 tok with CRI: ASK cue");
      } else if (sc === "center_spine") {
        state.targetLandmarkIndex = 0;
        state.camX = state.landmarks[0].x;
        state.camY = state.landmarks[0].y;
        evaluateLocalLock(state.camX, state.camY);
        showToast("Centered on MZ-01 -> Zoomed 256-tok HIGH Loupe");
      } else if (sc === "sima_window") {
        state.targetLandmarkIndex = 2;
        showToast("Seeding Genie 4 + SIMA walk to Studio Window");
      } else if (sc === "handoff_75s") {
        state.genieSessionSec = 73;
        showToast("Simulating 75s coherence handoff -> session.complete()");
      }
      client?.triggerScenario(sc);
      syncHudAndButtons();
    });
  });

  // Chat Form Submit
  document.getElementById("chatForm")?.addEventListener("submit", (e) => {
    e.preventDefault();
    const input = document.getElementById("chatInput");
    if (!input) return;
    const text = input.value.trim();
    if (!text) return;
    input.value = "";
    addDialogue("You", text, state.mode.toUpperCase());
    client?.sendUserText(text);
  });

  // Copy Log Button
  document.getElementById("copyLogBtn")?.addEventListener("click", () => {
    const items = Array.from(document.querySelectorAll("#chatStream > div")).map((el) =>
      el.innerText.replace(/\n+/g, " ")
    );
    const pct = document.getElementById("savingsPctReadout")?.textContent || "99.5%";
    const summary = `Zoe Mindful Studio Log (${pct} tokens saved)\n` + items.join("\n");
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard
        .writeText(summary)
        .then(() => showToast("Dialogue & token log copied!"))
        .catch(() => showToast("Clipboard unavailable"));
    } else {
      showToast("Clipboard unavailable");
    }
  });

  // Reset Session Button
  document.getElementById("resetSessionBtn")?.addEventListener("click", () => {
    serverTelemetryActive = false;
    state.elapsedSec = 0;
    state.mindfulTokens = 0;
    state.bruteTokens = 0;
    state.mindfulUsd = 0;
    state.bruteUsd = 0;
    state.genieSessionSec = 0;
    state.camX = 0.51;
    state.camY = 0.58;
    state.hasServerGenieFrame = false;
    state.activeMotorKey = "idle";
    state.historyLabels = ["0s"];
    state.historyMindful = [0];
    state.historyBrute = [0];
    setSketchMode(false);
    evaluateLocalLock(state.camX, state.camY);
    updateKpiDom();
    renderTokenChart();
    syncHudAndButtons();
    client?.resetSession();
    showToast("Session counters and chart reset");
  });

  // Initial render & 1s telemetry loop
  evaluateLocalLock(state.camX, state.camY);
  syncHudAndButtons();
  updateKpiDom();
  renderTokenChart();
  window.setInterval(runTelemetryTick, 1000);
  window.addEventListener("resize", renderTokenChart);
  window.requestAnimationFrame(renderStage);
});
