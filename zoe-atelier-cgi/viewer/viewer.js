"use strict";

/* ==========================================================================
   Zoe Da Vinci 4-Layer Atelier Studio - Pure WebGL2 Renderer (#version 300 es)
   Zero CDNs | Strict CSP | Dual HTTP + local file | Zero U+2014 em dashes
   ========================================================================== */

(function () {
  const DEFAULT_CAMERA = {
    azimuth: 0.58,
    elevation: 0.20,
    distance: 780.0,
    target: [0.0, 0.0, -135.0],
    preset: "three_quarter"
  };

  const VIEW_PRESETS = {
    anterior: { azimuth: 0.0, elevation: 0.06 },
    three_quarter: { azimuth: 0.58, elevation: 0.20 },
    lateral: { azimuth: Math.PI / 2, elevation: 0.06 },
    superior: { azimuth: 0.0, elevation: 1.45 }
  };

  const RENDER_MODES = {
    sepia: { id: 0, label: "Da Vinci Sepia Chalk" },
    clay: { id: 1, label: "Clay Maquette" },
    ecorche: { id: 2, label: "Anatomical Ecorche" },
    studio: { id: 3, label: "Studio Lit" }
  };

  const CLIP_AXES = {
    none: 0,
    axial: 1,
    sagittal: 2,
    coronal: 3
  };

  const VERTEX_SHADER_SRC = `#version 300 es
precision highp float;

layout(location = 0) in vec3 aPosition;
layout(location = 1) in vec3 aNormal;
layout(location = 2) in float aScalar;

uniform mat4 uModel;
uniform mat4 uView;
uniform mat4 uProj;
uniform mat3 uNormalMatrix;

out vec3 vWorldPos;
out vec3 vNormal;
out float vScalar;

void main() {
  vec4 worldPos = uModel * vec4(aPosition, 1.0);
  vWorldPos = worldPos.xyz;
  vNormal = normalize(uNormalMatrix * aNormal);
  vScalar = aScalar;
  gl_Position = uProj * uView * worldPos;
}
`;

  const FRAGMENT_SHADER_SRC = `#version 300 es
precision highp float;

in vec3 vWorldPos;
in vec3 vNormal;
in float vScalar;

uniform vec3 uCameraPos;
uniform vec3 uBaseColor;
uniform float uOpacity;
uniform float uRoughness;
uniform int uRenderMode;
uniform int uLayerId;
uniform int uHasScalar;
uniform int uClipAxis;
uniform float uClipCoord;
uniform int uThemeDark;

out vec4 outColor;

vec3 strainColorMap(float s) {
  float t = clamp(s, -1.0, 1.0);
  vec3 cobalt = vec3(0.16, 0.36, 0.78);
  vec3 amber  = vec3(0.86, 0.64, 0.24);
  vec3 crimson = vec3(0.78, 0.12, 0.20);
  if (t < 0.0) {
    return mix(cobalt, amber, t + 1.0);
  }
  return mix(amber, crimson, t);
}

void main() {
  if (uClipAxis == 1 && vWorldPos.z > uClipCoord) {
    discard;
  }
  if (uClipAxis == 2 && vWorldPos.x > uClipCoord) {
    discard;
  }
  if (uClipAxis == 3 && vWorldPos.y > uClipCoord) {
    discard;
  }

  vec3 Ngeom = normalize(vNormal) * (gl_FrontFacing ? 1.0 : -1.0);
  vec3 V = normalize(uCameraPos - vWorldPos);

  // Screen-space geometric curvature (dFdx/dFdy) for cavity AO & anatomical ridge pop
  vec3 dNdx = dFdx(Ngeom);
  vec3 dNdy = dFdy(Ngeom);
  vec3 dPdx = dFdx(vWorldPos);
  vec3 dPdy = dFdy(vWorldPos);
  float dpScale = max(dot(dPdx, dPdx) + dot(dPdy, dPdy), 1e-4);
  float signedCurv = (dot(dNdx, dPdx) + dot(dNdy, dPdy)) / dpScale;
  float valleyAO = clamp(-signedCurv * 6.5, 0.0, 0.55);
  float ridgePop = clamp(signedCurv * 5.0, 0.0, 0.35);

  // Procedural Layer 2 myofibril striations & tendinous sheen
  vec3 N = Ngeom;
  float fiberStriation = 0.0;
  float tendonMask = 0.0;
  float anisoSheen = 0.0;
  if (uLayerId == 2) {
    float pecZone = smoothstep(5.0, 45.0, vWorldPos.z) * smoothstep(15.0, 65.0, abs(vWorldPos.x));
    float armZone = smoothstep(75.0, 125.0, abs(vWorldPos.x));
    vec3 axialDir = vec3(0.14 * sign(vWorldPos.x + 0.001), 0.10, 1.0);
    vec3 pecDir = vec3(1.0, 0.22, 0.28);
    vec3 armDir = vec3(0.28 * sign(vWorldPos.x + 0.001), 0.16, 0.94);
    vec3 fiberAxis = normalize(mix(mix(axialDir, pecDir, pecZone * 0.65), armDir, armZone * 0.55));
    vec3 rawTan = fiberAxis - Ngeom * dot(fiberAxis, Ngeom);
    if (dot(rawTan, rawTan) < 1e-6) {
      rawTan = abs(Ngeom.x) < 0.9 ? vec3(1.0, 0.0, 0.0) : vec3(0.0, 1.0, 0.0);
      rawTan = rawTan - Ngeom * dot(rawTan, Ngeom);
    }
    vec3 tangentFiber = normalize(rawTan);
    vec3 rawBitan = cross(Ngeom, tangentFiber);
    vec3 bitangentFiber = dot(rawBitan, rawBitan) > 1e-6 ? normalize(rawBitan) : vec3(0.0, 1.0, 0.0);
    float acrossFiber = dot(vWorldPos, bitangentFiber);
    float alongFiber = dot(vWorldPos, tangentFiber);
    float bundleWave = sin(acrossFiber * 1.45 + 0.35 * sin(alongFiber * 0.12));
    float microFiber = sin(acrossFiber * 4.20 + 0.60 * sin(alongFiber * 0.28));
    fiberStriation = 0.62 * bundleWave + 0.38 * microFiber;
    tendonMask = smoothstep(0.62, 0.98, abs(vScalar)) * float(uHasScalar);
    N = normalize(Ngeom + bitangentFiber * (0.16 * fiberStriation * (1.0 - 0.55 * tendonMask)));
    vec3 LkeyAniso = normalize(vec3(0.55, 0.72, 0.65));
    vec3 Haniso = normalize(LkeyAniso + V);
    anisoSheen = pow(clamp(1.0 - abs(dot(Haniso, tangentFiber)), 0.0, 1.0), 8.0) * (0.16 + 0.26 * tendonMask);
  }

  // Procedural Layer 4 unbleached raw ecru linen micro-texture
  float linenGrain = 1.0;
  if (uLayerId == 4) {
    float warp = sin(vWorldPos.x * 3.1 + vWorldPos.y * 1.4);
    float weft = sin(vWorldPos.z * 3.1 - vWorldPos.y * 1.1);
    float weave = 0.5 * (warp * weft);
    linenGrain = 1.0 + 0.062 * weave + 0.032 * sin((vWorldPos.x + vWorldPos.z) * 6.0);
  }

  vec3 L1 = normalize(vec3(0.55, 0.72, 0.65));
  vec3 L2 = normalize(vec3(-0.75, 0.28, 0.35));
  vec3 L3 = normalize(vec3(0.15, -0.85, 0.40));

  float ndl1 = max(dot(N, L1), 0.0);
  float ndl2 = max(dot(N, L2), 0.0);
  float ndl3 = max(dot(N, L3), 0.0);
  float wrap1 = clamp((dot(N, L1) + 0.35) / 1.35, 0.0, 1.0);

  vec3 H1 = normalize(L1 + V);
  float specPower = mix(48.0, 8.0, clamp(uRoughness, 0.0, 1.0));
  float spec = pow(max(dot(N, H1), 0.0), specPower) * mix(0.28, 0.02, clamp(uRoughness, 0.0, 1.0));
  if (uLayerId == 3 || uLayerId == 4) {
    spec *= 0.12;
  }
  float fresnel = pow(clamp(1.0 - max(dot(N, V), 0.0), 0.0, 1.0), 3.0);

  vec3 albedo = uBaseColor;
  if (uLayerId == 2) {
    albedo *= (1.0 + 0.14 * fiberStriation);
    albedo = mix(albedo, vec3(0.89, 0.85, 0.78), 0.40 * tendonMask);
  } else if (uLayerId == 4) {
    albedo *= linenGrain;
  }

  float cavityFactor = 1.0;
  float crestFactor = 1.0;
  if (uLayerId == 3) {
    cavityFactor = 1.0 - 0.40 * valleyAO;
    crestFactor = 1.0 + 0.16 * ridgePop;
  } else if (uLayerId == 4) {
    cavityFactor = 1.0 - 0.48 * valleyAO;
  } else if (uLayerId == 2) {
    cavityFactor = 1.0 - 0.26 * valleyAO;
  }

  vec3 shaded = vec3(0.0);

  if (uRenderMode == 0) {
    // Da Vinci Sepia Chalk
    vec3 sepiaShadow = vec3(0.22, 0.13, 0.08);
    vec3 parchmentMid = vec3(0.80, 0.68, 0.50);
    vec3 chalkHighlight = vec3(0.96, 0.91, 0.80);
    if (uLayerId == 2) {
      parchmentMid = mix(vec3(0.70, 0.28, 0.20), vec3(0.88, 0.80, 0.68), 0.35 * tendonMask);
      parchmentMid *= (1.0 + 0.16 * fiberStriation);
      sepiaShadow = vec3(0.26, 0.09, 0.07);
    } else if (uLayerId == 4) {
      parchmentMid = vec3(0.90, 0.85, 0.76) * linenGrain;
    }
    float tone = clamp(0.20 + 0.68 * wrap1 + 0.18 * ndl2, 0.0, 1.0);
    float hatch = 0.94 + 0.06 * sin((vWorldPos.x + vWorldPos.z) * 0.95);
    shaded = mix(sepiaShadow, parchmentMid, tone) * hatch * cavityFactor * crestFactor;
    shaded = mix(shaded, chalkHighlight, 0.30 * fresnel + 0.20 * pow(ndl1, 4.0) + 0.18 * anisoSheen);
    float contour = smoothstep(0.18, 0.0, max(dot(N, V), 0.0));
    shaded = mix(shaded, vec3(0.18, 0.10, 0.06), 0.48 * contour);
  } else if (uRenderMode == 1) {
    // Clay Maquette (matte museum plaster / bisque porcelain / travertine restraint)
    vec3 clayTone = vec3(0.86, 0.81, 0.74);
    if (uLayerId == 1) {
      clayTone = vec3(0.88, 0.83, 0.74);
    } else if (uLayerId == 2) {
      clayTone = vec3(0.68, 0.36, 0.28) * (1.0 + 0.10 * fiberStriation);
    } else if (uLayerId == 4) {
      clayTone = vec3(0.91, 0.87, 0.80) * linenGrain;
    }
    vec3 ambient = clayTone * (0.28 * cavityFactor);
    vec3 key = clayTone * vec3(1.00, 0.97, 0.92) * (0.72 * ndl1 * crestFactor);
    vec3 fill = clayTone * vec3(0.88, 0.90, 0.94) * (0.22 * ndl2);
    vec3 rim = vec3(0.96, 0.91, 0.83) * (0.18 * fresnel * (0.3 + 0.7 * ndl3));
    shaded = (ambient + key + fill + rim) * cavityFactor;
  } else if (uRenderMode == 2) {
    // Anatomical Ecorche (signed strain map)
    if (uHasScalar == 1) {
      albedo = strainColorMap(vScalar);
      if (uLayerId == 2) {
        albedo *= (1.0 + 0.15 * fiberStriation);
        albedo = mix(albedo, vec3(0.92, 0.89, 0.83), 0.35 * tendonMask);
      } else if (uLayerId == 4) {
        albedo *= linenGrain;
      }
    } else if (uLayerId == 1) {
      albedo = vec3(0.86, 0.82, 0.72);
    } else if (uLayerId == 3) {
      albedo = vec3(0.86, 0.81, 0.74);
    } else if (uLayerId == 4) {
      albedo = vec3(0.91, 0.87, 0.80) * linenGrain;
    }
    vec3 ambient = albedo * (0.28 * cavityFactor);
    vec3 key = albedo * (0.74 * ndl1 * crestFactor);
    vec3 fill = albedo * (0.22 * ndl2);
    vec3 rim = vec3(1.0, 0.90, 0.82) * (0.24 * fresnel);
    shaded = (ambient + key + fill + rim) * cavityFactor + vec3(0.22 * spec + 0.35 * anisoSheen);
  } else {
    // Studio Lit (matte museum plaster, raw ecru linen, aged bone & oxidized bronze)
    vec3 ambient = albedo * ((uThemeDark == 1 ? 0.25 : 0.29) * cavityFactor);
    vec3 key = albedo * vec3(1.00, 0.96, 0.90) * (0.75 * ndl1 * crestFactor);
    vec3 fill = albedo * vec3(0.82, 0.87, 0.93) * (0.23 * ndl2);
    float rimScale = (uLayerId == 4) ? 0.24 * linenGrain : (uLayerId == 3 ? 0.18 : 0.28);
    vec3 backRim = vec3(0.94, 0.83, 0.65) * (rimScale * fresnel * (0.35 + 0.65 * ndl3));
    vec3 sss = vec3(0.0);
    if (uLayerId == 2) {
      sss = vec3(0.68, 0.20, 0.14) * (0.15 * wrap1 * (1.0 - ndl1));
    } else if (uLayerId == 3) {
      sss = vec3(0.76, 0.42, 0.28) * (0.14 * wrap1 * (1.0 - ndl1 * 0.75) + 0.06 * fresnel);
    }
    shaded = (ambient + key + fill) * cavityFactor + backRim + sss + vec3(spec + 0.38 * anisoSheen);
  }

  outColor = vec4(clamp(shaded, 0.0, 1.0), clamp(uOpacity, 0.0, 1.0));
}
`;

  const state = {
    data: null,
    activePose: "contrapposto_flex",
    renderMode: "studio",
    clipAxis: "none",
    clipNorm: 1.0,
    explodeMm: 0.0,
    showLandmarks: true,
    theme: "vellum",
    layers: {
      1: { visible: true, opacity: 1.0 },
      2: { visible: true, opacity: 1.0 },
      3: { visible: true, opacity: 0.68 },
      4: { visible: true, opacity: 0.85 }
    },
    camera: {
      azimuth: DEFAULT_CAMERA.azimuth,
      elevation: DEFAULT_CAMERA.elevation,
      distance: DEFAULT_CAMERA.distance,
      target: DEFAULT_CAMERA.target.slice()
    },
    bounds: {
      min: [-160, -90, -424],
      max: [160, 90, 151],
      center: [0, 0, -136.5],
      halfExtents: [160, 90, 287.5],
      radius: 335
    },
    gpu: {
      gl: null,
      program: null,
      uniforms: {},
      poseName: null,
      partsByLayer: { 1: [], 2: [], 3: [], 4: [] }
    },
    lightboxIndex: -1,
    needsRender: true
  };

  const dom = {};

  function cacheDom() {
    dom.canvas = document.getElementById("atelierCanvas");
    dom.hudCanvas = document.getElementById("hudCanvas");
    dom.canvasOverlay = document.getElementById("canvasOverlay");
    dom.overlayTitle = document.getElementById("overlayTitle");
    dom.overlayMessage = document.getElementById("overlayMessage");
    dom.statusBanner = document.getElementById("statusBanner");
    dom.viewerStatus = document.getElementById("viewerStatus");
    dom.themeToggle = document.getElementById("themeToggle");
    dom.themeToggleLabel = document.getElementById("themeToggleLabel");
    dom.poseSelect = document.getElementById("poseSelect");
    dom.renderModeSelect = document.getElementById("renderModeSelect");
    dom.activePoseBadge = document.getElementById("activePoseBadge");
    dom.activeModeBadge = document.getElementById("activeModeBadge");
    dom.viewportCoords = document.getElementById("viewportCoords");
    dom.clipAxis = document.getElementById("clipAxis");
    dom.clipOffset = document.getElementById("clipOffset");
    dom.clipOffsetVal = document.getElementById("clipOffsetVal");
    dom.explodeOffset = document.getElementById("explodeOffset");
    dom.explodeOffsetVal = document.getElementById("explodeOffsetVal");
    dom.landmarksToggle = document.getElementById("landmarksToggle");
    dom.resetViewBtn = document.getElementById("resetViewBtn");

    dom.telemetryContract = document.getElementById("telemetryContract");
    dom.telemetryCom = document.getElementById("telemetryCom");
    dom.telemetryClearance = document.getElementById("telemetryClearance");
    dom.telemetryStrain = document.getElementById("telemetryStrain");
    dom.telemetryVolume = document.getElementById("telemetryVolume");
    dom.telemetryMeshStats = document.getElementById("telemetryMeshStats");
    dom.telemetryPose = document.getElementById("telemetryPose");

    dom.platesGrid = document.getElementById("platesGrid");
    dom.plateLightbox = document.getElementById("plateLightbox");
    dom.lightboxBackdrop = document.getElementById("lightboxBackdrop");
    dom.lightboxTitle = document.getElementById("lightboxTitle");
    dom.lightboxCaption = document.getElementById("lightboxCaption");
    dom.lightboxImg = document.getElementById("lightboxImg");
    dom.lightboxPrev = document.getElementById("lightboxPrev");
    dom.lightboxNext = document.getElementById("lightboxNext");
    dom.lightboxClose = document.getElementById("lightboxClose");
  }

  function setStatus(text, level) {
    if (dom.statusBanner) {
      dom.statusBanner.textContent = text;
      dom.statusBanner.classList.remove("is-ready", "is-warn", "is-error");
      if (level === "ready") dom.statusBanner.classList.add("is-ready");
      if (level === "warn") dom.statusBanner.classList.add("is-warn");
      if (level === "error") dom.statusBanner.classList.add("is-error");
    }
    if (dom.viewerStatus) {
      dom.viewerStatus.textContent = level === "ready" ? "WebGL2 Ready" : text;
      dom.viewerStatus.classList.remove("is-warn", "is-error");
      if (level === "warn") dom.viewerStatus.classList.add("is-warn");
      if (level === "error") dom.viewerStatus.classList.add("is-error");
    }
  }

  function showOverlay(title, message) {
    if (!dom.canvasOverlay) return;
    if (dom.overlayTitle) dom.overlayTitle.textContent = title;
    if (dom.overlayMessage) dom.overlayMessage.textContent = message;
    dom.canvasOverlay.classList.remove("is-hidden");
  }

  function hideOverlay() {
    if (dom.canvasOverlay) {
      dom.canvasOverlay.classList.add("is-hidden");
    }
  }

  // ========================================================================
  // MATRIX & VECTOR MATH (COLUMN-MAJOR 4x4)
  // ========================================================================
  function vec3Sub(a, b) {
    return [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
  }

  function vec3Cross(a, b) {
    return [
      a[1] * b[2] - a[2] * b[1],
      a[2] * b[0] - a[0] * b[2],
      a[0] * b[1] - a[1] * b[0]
    ];
  }

  function vec3Dot(a, b) {
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
  }

  function vec3Normalize(v) {
    const len = Math.hypot(v[0], v[1], v[2]) || 1.0;
    return [v[0] / len, v[1] / len, v[2] / len];
  }

  function mat4Translation(tx, ty, tz) {
    return new Float32Array([
      1, 0, 0, 0,
      0, 1, 0, 0,
      0, 0, 1, 0,
      tx, ty, tz, 1
    ]);
  }

  function mat4Perspective(fovYRad, aspect, near, far) {
    const f = 1.0 / Math.tan(fovYRad * 0.5);
    const nf = 1.0 / (near - far);
    return new Float32Array([
      f / Math.max(aspect, 0.1), 0, 0, 0,
      0, f, 0, 0,
      0, 0, (far + near) * nf, -1,
      0, 0, 2 * far * near * nf, 0
    ]);
  }

  function mat4LookAt(eye, target, up) {
    const f = vec3Normalize(vec3Sub(target, eye));
    const s = vec3Normalize(vec3Cross(f, up));
    const u = vec3Cross(s, f);
    return new Float32Array([
      s[0], u[0], -f[0], 0,
      s[1], u[1], -f[1], 0,
      s[2], u[2], -f[2], 0,
      -vec3Dot(s, eye), -vec3Dot(u, eye), vec3Dot(f, eye), 1
    ]);
  }

  function mat4Multiply(a, b) {
    const out = new Float32Array(16);
    for (let c = 0; c < 4; c += 1) {
      const b0 = b[c * 4 + 0];
      const b1 = b[c * 4 + 1];
      const b2 = b[c * 4 + 2];
      const b3 = b[c * 4 + 3];
      out[c * 4 + 0] = a[0] * b0 + a[4] * b1 + a[8] * b2 + a[12] * b3;
      out[c * 4 + 1] = a[1] * b0 + a[5] * b1 + a[9] * b2 + a[13] * b3;
      out[c * 4 + 2] = a[2] * b0 + a[6] * b1 + a[10] * b2 + a[14] * b3;
      out[c * 4 + 3] = a[3] * b0 + a[7] * b1 + a[11] * b2 + a[15] * b3;
    }
    return out;
  }

  function projectToScreen(vpMatrix, worldPos, width, height) {
    const x = worldPos[0];
    const y = worldPos[1];
    const z = worldPos[2];
    const cx = vpMatrix[0] * x + vpMatrix[4] * y + vpMatrix[8] * z + vpMatrix[12];
    const cy = vpMatrix[1] * x + vpMatrix[5] * y + vpMatrix[9] * z + vpMatrix[13];
    const cw = vpMatrix[3] * x + vpMatrix[7] * y + vpMatrix[11] * z + vpMatrix[15];
    if (cw <= 1e-5) return null;
    const ndcX = cx / cw;
    const ndcY = cy / cw;
    if (ndcX < -1.2 || ndcX > 1.2 || ndcY < -1.2 || ndcY > 1.2) return null;
    return {
      x: (ndcX * 0.5 + 0.5) * width,
      y: (1.0 - (ndcY * 0.5 + 0.5)) * height
    };
  }

  // ========================================================================
  // WEBGL2 INITIALIZATION & SHADER COMPILATION
  // ========================================================================
  function compileShader(gl, type, source) {
    const shader = gl.createShader(type);
    gl.shaderSource(shader, source);
    gl.compileShader(shader);
    if (!gl.getShaderParameter(shader, gl.COMPILE_STATUS)) {
      const info = gl.getShaderInfoLog(shader) || "Shader compile error";
      gl.deleteShader(shader);
      throw new Error(info);
    }
    return shader;
  }

  function createProgram(gl, vsSrc, fsSrc) {
    const vs = compileShader(gl, gl.VERTEX_SHADER, vsSrc);
    const fs = compileShader(gl, gl.FRAGMENT_SHADER, fsSrc);
    const prog = gl.createProgram();
    gl.attachShader(prog, vs);
    gl.attachShader(prog, fs);
    gl.linkProgram(prog);
    gl.deleteShader(vs);
    gl.deleteShader(fs);
    if (!gl.getProgramParameter(prog, gl.LINK_STATUS)) {
      const info = gl.getProgramInfoLog(prog) || "Program link error";
      gl.deleteProgram(prog);
      throw new Error(info);
    }
    return prog;
  }

  function initWebGL2() {
    if (!dom.canvas) return false;
    const gl = dom.canvas.getContext("webgl2", {
      antialias: true,
      alpha: true,
      depth: true,
      preserveDrawingBuffer: true
    });
    if (!gl) {
      setStatus("WebGL2 unavailable in this browser", "error");
      showOverlay("WebGL2 Context Unavailable", "This browser or headless profile does not expose WebGL2.");
      return false;
    }

    try {
      const program = createProgram(gl, VERTEX_SHADER_SRC, FRAGMENT_SHADER_SRC);
      const uniformNames = [
        "uModel", "uView", "uProj", "uNormalMatrix",
        "uCameraPos", "uBaseColor", "uOpacity", "uRoughness",
        "uRenderMode", "uLayerId", "uHasScalar",
        "uClipAxis", "uClipCoord", "uThemeDark"
      ];
      const uniforms = {};
      for (const name of uniformNames) {
        uniforms[name] = gl.getUniformLocation(program, name);
      }

      state.gpu.gl = gl;
      state.gpu.program = program;
      state.gpu.uniforms = uniforms;
      return true;
    } catch (err) {
      setStatus("WebGL2 shader error: " + err.message, "error");
      showOverlay("WebGL2 Shader Error", err.message);
      return false;
    }
  }

  function materialStyleForPart(layerId, part) {
    const key = String((part && (part.material_key || part.part_name)) || "").toLowerCase();
    if (layerId === 1) {
      if (key.includes("cable") || key.includes("resonator")) {
        return { color: [0.635, 0.495, 0.305], roughness: 0.34 };
      }
      if (key.includes("tensegrity") || key.includes("strut") || key.includes("auxetic")) {
        return { color: [0.549, 0.416, 0.227], roughness: 0.36 };
      }
      return { color: [0.885, 0.838, 0.745], roughness: 0.62 };
    }
    if (layerId === 2) {
      return { color: [0.645, 0.215, 0.185], roughness: 0.56 };
    }
    if (layerId === 3) {
      return { color: [0.865, 0.822, 0.752], roughness: 0.92 };
    }
    return { color: [0.910, 0.870, 0.800], roughness: 0.95 };
  }

  function disposePoseBuffers() {
    const gl = state.gpu.gl;
    if (!gl) return;
    for (const lid of [1, 2, 3, 4]) {
      const list = state.gpu.partsByLayer[lid] || [];
      for (const item of list) {
        if (item.vao) gl.deleteVertexArray(item.vao);
        if (item.posBuf) gl.deleteBuffer(item.posBuf);
        if (item.normBuf) gl.deleteBuffer(item.normBuf);
        if (item.scalarBuf) gl.deleteBuffer(item.scalarBuf);
        if (item.idxBuf) gl.deleteBuffer(item.idxBuf);
      }
      state.gpu.partsByLayer[lid] = [];
    }
  }

  function computeFitDistance(bounds) {
    const fovHalfRad = 20 * Math.PI / 180;
    const rz = (bounds.halfExtents && bounds.halfExtents[2]) || bounds.radius;
    const verticalFit = (rz / Math.tan(fovHalfRad)) * 1.12;
    return Math.max(bounds.radius * 1.65, verticalFit);
  }

  function uploadPoseToGpu(poseName, fitCamera) {
    const gl = state.gpu.gl;
    if (!gl || !state.data || !state.data.poses) return;

    const poseEntry = state.data.poses[poseName];
    if (!poseEntry || !poseEntry.layers) {
      showOverlay("Missing Pose Data", "Pose '" + poseName + "' has no layer geometry.");
      return;
    }

    disposePoseBuffers();

    let minX = Infinity, minY = Infinity, minZ = Infinity;
    let maxX = -Infinity, maxY = -Infinity, maxZ = -Infinity;
    let totalVertices = 0;
    let totalTriangles = 0;

    for (const lid of [1, 2, 3, 4]) {
      const rawParts = poseEntry.layers[String(lid)] || poseEntry.layers[lid] || [];
      const gpuParts = [];

      for (const part of rawParts) {
        if (!part || !part.positions || !part.indices || part.positions.length < 9 || part.indices.length < 3) {
          continue;
        }
        const posArr = new Float32Array(part.positions);
        const vertexCount = Math.floor(posArr.length / 3);
        const normArr = part.normals && part.normals.length === posArr.length
          ? new Float32Array(part.normals)
          : new Float32Array(posArr.length);

        const hasScalar = Array.isArray(part.scalars) && part.scalars.length === vertexCount;
        const scalarArr = hasScalar
          ? new Float32Array(part.scalars)
          : new Float32Array(vertexCount);

        const idxArr = new Uint32Array(part.indices);

        for (let i = 0; i < posArr.length; i += 3) {
          const x = posArr[i];
          const y = posArr[i + 1];
          const z = posArr[i + 2];
          if (x < minX) minX = x;
          if (y < minY) minY = y;
          if (z < minZ) minZ = z;
          if (x > maxX) maxX = x;
          if (y > maxY) maxY = y;
          if (z > maxZ) maxZ = z;
        }

        const vao = gl.createVertexArray();
        gl.bindVertexArray(vao);

        const posBuf = gl.createBuffer();
        gl.bindBuffer(gl.ARRAY_BUFFER, posBuf);
        gl.bufferData(gl.ARRAY_BUFFER, posArr, gl.STATIC_DRAW);
        gl.enableVertexAttribArray(0);
        gl.vertexAttribPointer(0, 3, gl.FLOAT, false, 0, 0);

        const normBuf = gl.createBuffer();
        gl.bindBuffer(gl.ARRAY_BUFFER, normBuf);
        gl.bufferData(gl.ARRAY_BUFFER, normArr, gl.STATIC_DRAW);
        gl.enableVertexAttribArray(1);
        gl.vertexAttribPointer(1, 3, gl.FLOAT, false, 0, 0);

        const scalarBuf = gl.createBuffer();
        gl.bindBuffer(gl.ARRAY_BUFFER, scalarBuf);
        gl.bufferData(gl.ARRAY_BUFFER, scalarArr, gl.STATIC_DRAW);
        gl.enableVertexAttribArray(2);
        gl.vertexAttribPointer(2, 1, gl.FLOAT, false, 0, 0);

        const idxBuf = gl.createBuffer();
        gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, idxBuf);
        gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, idxArr, gl.STATIC_DRAW);

        gl.bindVertexArray(null);

        const style = materialStyleForPart(lid, part);
        totalVertices += vertexCount;
        totalTriangles += Math.floor(idxArr.length / 3);

        gpuParts.push({
          partName: part.part_name || "layer_" + lid,
          watertight: part.watertight !== false,
          hasScalar: hasScalar,
          indexCount: idxArr.length,
          color: style.color,
          roughness: style.roughness,
          vao,
          posBuf,
          normBuf,
          scalarBuf,
          idxBuf
        });
      }
      state.gpu.partsByLayer[lid] = gpuParts;
    }

    if (Number.isFinite(minX)) {
      const cx = 0.5 * (minX + maxX);
      const cy = 0.5 * (minY + maxY);
      const cz = 0.5 * (minZ + maxZ);
      const rx = 0.5 * (maxX - minX);
      const ry = 0.5 * (maxY - minY);
      const rz = 0.5 * (maxZ - minZ);
      const radius = Math.max(40.0, Math.hypot(rx, ry, rz));
      state.bounds = {
        min: [minX, minY, minZ],
        max: [maxX, maxY, maxZ],
        center: [cx, cy, cz],
        halfExtents: [rx, ry, rz],
        radius: radius
      };
      if (fitCamera) {
        state.camera.target = [cx, cy, cz];
        state.camera.distance = computeFitDistance(state.bounds);
      }
    }

    state.gpu.poseName = poseName;
    hideOverlay();
    updateTelemetry(poseName, poseEntry, totalVertices, totalTriangles);
    state.needsRender = true;
  }

  function layerExplodeX(layerId) {
    if (state.explodeMm <= 0.01) return 0.0;
    return (layerId - 2.5) * state.explodeMm;
  }

  function computeClipCoordMm() {
    if (state.clipAxis === "none") return 1e9;
    let axisIdx = 2;
    if (state.clipAxis === "sagittal") axisIdx = 0;
    if (state.clipAxis === "coronal") axisIdx = 1;
    const lo = state.bounds.min[axisIdx] - 4.0;
    const hi = state.bounds.max[axisIdx] + 4.0;
    const t = 0.5 * (state.clipNorm + 1.0);
    return lo + t * (hi - lo);
  }

  function resizeCanvases() {
    if (!dom.canvas) return;
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    const rect = dom.canvas.getBoundingClientRect();
    const w = Math.max(1, Math.floor(rect.width * dpr));
    const h = Math.max(1, Math.floor(rect.height * dpr));
    if (dom.canvas.width !== w || dom.canvas.height !== h) {
      dom.canvas.width = w;
      dom.canvas.height = h;
      state.needsRender = true;
    }
    if (dom.hudCanvas && (dom.hudCanvas.width !== w || dom.hudCanvas.height !== h)) {
      dom.hudCanvas.width = w;
      dom.hudCanvas.height = h;
      state.needsRender = true;
    }
  }

  function getCameraEye() {
    const cam = state.camera;
    const cosEl = Math.cos(cam.elevation);
    return [
      cam.target[0] + cam.distance * cosEl * Math.sin(cam.azimuth),
      cam.target[1] + cam.distance * cosEl * Math.cos(cam.azimuth),
      cam.target[2] + cam.distance * Math.sin(cam.elevation)
    ];
  }

  function drawHudOverlay(vpMatrix) {
    if (!dom.hudCanvas) return;
    const ctx = dom.hudCanvas.getContext("2d");
    if (!ctx) return;
    const w = dom.hudCanvas.width;
    const h = dom.hudCanvas.height;
    ctx.clearRect(0, 0, w, h);

    if (!state.showLandmarks || !state.data || !state.data.poses) return;
    const poseEntry = state.data.poses[state.activePose];
    if (!poseEntry) return;

    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    ctx.save();
    ctx.lineWidth = 1.5 * dpr;
    ctx.font = Math.round(11 * dpr) + "px monospace";

    // COM Plumb-line down to base Z
    if (Array.isArray(poseEntry.com_mm) && poseEntry.com_mm.length === 3) {
      const com = poseEntry.com_mm;
      const basePt = [com[0], com[1], state.bounds.min[2] - 8.0];
      const pTop = projectToScreen(vpMatrix, com, w, h);
      const pBot = projectToScreen(vpMatrix, basePt, w, h);
      if (pTop && pBot) {
        ctx.strokeStyle = "rgba(232, 192, 89, 0.85)";
        ctx.setLineDash([5 * dpr, 4 * dpr]);
        ctx.beginPath();
        ctx.moveTo(pTop.x, pTop.y);
        ctx.lineTo(pBot.x, pBot.y);
        ctx.stroke();
        ctx.setLineDash([]);

        ctx.fillStyle = "#F43F5E";
        ctx.beginPath();
        ctx.arc(pTop.x, pTop.y, 4.5 * dpr, 0, Math.PI * 2);
        ctx.fill();
        ctx.strokeStyle = "#FAF3F5";
        ctx.stroke();

        ctx.fillStyle = "#E8C059";
        ctx.fillText("COM", pTop.x + 8 * dpr, pTop.y - 4 * dpr);
      }
    }

    // Landmark pins
    const landmarks = poseEntry.landmarks_mm || {};
    const keys = Object.keys(landmarks);
    const priority = new Set([
      "cranial_vertex",
      "sternum_manubrium",
      "c7_vertebra",
      "acromion_L",
      "acromion_R",
      "sacrum"
    ]);
    for (const k of keys) {
      if (keys.length > 8 && !priority.has(k)) continue;
      const pt = landmarks[k];
      if (!Array.isArray(pt) || pt.length !== 3) continue;
      const scr = projectToScreen(vpMatrix, pt, w, h);
      if (!scr) continue;
      ctx.fillStyle = "rgba(43, 196, 204, 0.9)";
      ctx.beginPath();
      ctx.arc(scr.x, scr.y, 3 * dpr, 0, Math.PI * 2);
      ctx.fill();
      ctx.fillStyle = "rgba(220, 248, 250, 0.88)";
      ctx.fillText(k.replace(/_/g, " "), scr.x + 6 * dpr, scr.y + 3 * dpr);
    }

    ctx.restore();
  }

  function renderFrame() {
    const gl = state.gpu.gl;
    if (!gl || !state.gpu.program) return;

    resizeCanvases();
    const w = dom.canvas.width;
    const h = dom.canvas.height;
    gl.viewport(0, 0, w, h);

    if (state.theme === "nocturnal") {
      gl.clearColor(0.045, 0.040, 0.038, 1.0);
    } else {
      gl.clearColor(0.070, 0.063, 0.059, 1.0);
    }
    gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
    gl.enable(gl.DEPTH_TEST);
    gl.depthFunc(gl.LEQUAL);

    const eye = getCameraEye();
    const near = Math.max(1.0, state.bounds.radius * 0.03);
    const far = Math.max(2000.0, state.bounds.radius * 20.0);
    const proj = mat4Perspective(40 * Math.PI / 180, w / Math.max(h, 1), near, far);
    const view = mat4LookAt(eye, state.camera.target, [0.0, 0.0, 1.0]);
    const vp = mat4Multiply(proj, view);

    const u = state.gpu.uniforms;
    gl.useProgram(state.gpu.program);
    gl.uniformMatrix4fv(u.uView, false, view);
    gl.uniformMatrix4fv(u.uProj, false, proj);
    gl.uniformMatrix3fv(u.uNormalMatrix, false, new Float32Array([1, 0, 0, 0, 1, 0, 0, 0, 1]));
    gl.uniform3f(u.uCameraPos, eye[0], eye[1], eye[2]);
    gl.uniform1i(u.uRenderMode, RENDER_MODES[state.renderMode].id);
    gl.uniform1i(u.uClipAxis, CLIP_AXES[state.clipAxis]);
    gl.uniform1f(u.uClipCoord, computeClipCoordMm());
    gl.uniform1i(u.uThemeDark, state.theme === "nocturnal" ? 1 : 0);

    // Two-pass ordering: opaque strata first, translucent strata second
    const passes = [
      { translucent: false },
      { translucent: true }
    ];

    for (const pass of passes) {
      if (pass.translucent) {
        gl.enable(gl.BLEND);
        gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA);
        gl.depthMask(false);
      } else {
        gl.disable(gl.BLEND);
        gl.depthMask(true);
      }

      for (const lid of [1, 2, 3, 4]) {
        const cfg = state.layers[lid];
        if (!cfg || !cfg.visible || cfg.opacity <= 0.005) continue;
        const isTranslucent = cfg.opacity < 0.99;
        if (isTranslucent !== pass.translucent) continue;

        const parts = state.gpu.partsByLayer[lid] || [];
        if (parts.length === 0) continue;

        const model = mat4Translation(layerExplodeX(lid), 0.0, 0.0);
        gl.uniformMatrix4fv(u.uModel, false, model);
        gl.uniform1i(u.uLayerId, lid);
        gl.uniform1f(u.uOpacity, cfg.opacity);

        // Layer 4 cloth drapery always disables backface culling;
        // clipped or translucent closed layers also disable culling so interiors stay legible.
        if (lid === 4 || state.clipAxis !== "none" || isTranslucent) {
          gl.disable(gl.CULL_FACE);
        } else {
          gl.enable(gl.CULL_FACE);
          gl.cullFace(gl.BACK);
        }

        for (const part of parts) {
          gl.uniform3f(u.uBaseColor, part.color[0], part.color[1], part.color[2]);
          gl.uniform1f(u.uRoughness, part.roughness);
          gl.uniform1i(u.uHasScalar, part.hasScalar ? 1 : 0);
          gl.bindVertexArray(part.vao);
          gl.drawElements(gl.TRIANGLES, part.indexCount, gl.UNSIGNED_INT, 0);
        }
      }
    }

    gl.bindVertexArray(null);
    gl.depthMask(true);
    gl.disable(gl.BLEND);

    drawHudOverlay(vp);
    updateViewportCoordsReadout();
    state.needsRender = false;
  }

  function animationLoop() {
    if (state.needsRender) {
      renderFrame();
    }
    window.requestAnimationFrame(animationLoop);
  }

  // ========================================================================
  // TELEMETRY & UI SYNCHRONIZATION
  // ========================================================================
  function fmtNum(val, digits) {
    if (typeof val !== "number" || !Number.isFinite(val)) return "--";
    return val.toFixed(digits === undefined ? 2 : digits);
  }

  function updateTelemetry(poseName, poseEntry, totalVertices, totalTriangles) {
    const metrics = (poseEntry && poseEntry.metrics) || {};
    const pose = (poseEntry && poseEntry.pose) || {};

    if (dom.telemetryContract) {
      dom.telemetryContract.textContent = (state.data && state.data.contract_id) || "zoe-atelier-cgi/v1";
    }

    if (dom.telemetryCom) {
      if (Array.isArray(poseEntry.com_mm) && poseEntry.com_mm.length === 3) {
        dom.telemetryCom.textContent =
          "[" + poseEntry.com_mm.map(function (v) { return fmtNum(v, 1); }).join(", ") + "]";
      } else {
        dom.telemetryCom.textContent = "--";
      }
    }

    if (dom.telemetryClearance) {
      const drClear = metrics.layer4_min_clearance_mm ?? metrics.drapery_min_clearance_mm ?? metrics.min_clearance_mm;
      const surfClear = metrics.layer3_min_clearance_mm ?? metrics.surface_min_clearance_mm;
      if (typeof drClear === "number" && typeof surfClear === "number") {
        dom.telemetryClearance.textContent = "L4: " + fmtNum(drClear, 2) + " mm | L3: " + fmtNum(surfClear, 2) + " mm";
      } else if (typeof drClear === "number") {
        dom.telemetryClearance.textContent = fmtNum(drClear, 2) + " mm";
      } else {
        dom.telemetryClearance.textContent = "--";
      }
    }

    if (dom.telemetryStrain) {
      const l2Delta = metrics.layer2_load_delta_l2_mm ?? metrics.muscle_load_delta_mm ?? metrics.layer2_max_delta_mm;
      const strainMax = metrics.layer2_max_abs_strain ?? metrics.max_muscle_strain;
      if (typeof l2Delta === "number" && typeof strainMax === "number") {
        dom.telemetryStrain.textContent = "Strain " + fmtNum(strainMax, 2) + " | dL2 " + fmtNum(l2Delta, 2) + " mm";
      } else if (typeof l2Delta === "number") {
        dom.telemetryStrain.textContent = "dL2 " + fmtNum(l2Delta, 2) + " mm";
      } else if (typeof strainMax === "number") {
        dom.telemetryStrain.textContent = "Max |" + fmtNum(strainMax, 2) + "|";
      } else {
        dom.telemetryStrain.textContent = "Signed [-1.0, +1.0]";
      }
    }

    if (dom.telemetryVolume) {
      const volErr = metrics.layer2_volume_error_ratio ?? metrics.volume_conservation_error;
      if (typeof volErr === "number") {
        dom.telemetryVolume.textContent = fmtNum(volErr * 100, 2) + "% (<= 3.0%)";
      } else {
        dom.telemetryVolume.textContent = "--";
      }
    }

    if (dom.telemetryMeshStats) {
      dom.telemetryMeshStats.textContent =
        totalVertices.toLocaleString() + " verts / " + totalTriangles.toLocaleString() + " tris";
    }

    if (dom.telemetryPose) {
      const sp = pose.spine_pitch_rad;
      const sr = pose.spine_roll_rad;
      const rc = pose.limb_curl_right_rad;
      if (typeof sp === "number") {
        dom.telemetryPose.textContent =
          "pitch " + fmtNum(sp, 2) + ", roll " + fmtNum(sr, 2) + ", curlR " + fmtNum(rc, 2);
      } else {
        dom.telemetryPose.textContent = poseName;
      }
    }
  }

  function updateViewportCoordsReadout() {
    if (!dom.viewportCoords) return;
    const azDeg = Math.round((state.camera.azimuth * 180 / Math.PI) % 360);
    const elDeg = Math.round(state.camera.elevation * 180 / Math.PI);
    const dist = Math.round(state.camera.distance);
    dom.viewportCoords.textContent =
      "Az: " + azDeg + " deg | El: " + elDeg + " deg | Dist: " + dist + " mm";
  }

  function applyPose(poseName, fitCamera) {
    state.activePose = poseName;
    if (dom.poseSelect) dom.poseSelect.value = poseName;
    if (dom.activePoseBadge) dom.activePoseBadge.textContent = "Pose: " + poseName;
    document.querySelectorAll(".pose-pill").forEach(function (btn) {
      btn.classList.toggle("is-active", btn.getAttribute("data-pose") === poseName);
    });
    if (state.data && state.data.poses && state.data.poses[poseName]) {
      uploadPoseToGpu(poseName, Boolean(fitCamera));
    }
  }

  function applyRenderMode(modeKey) {
    if (!RENDER_MODES[modeKey]) return;
    state.renderMode = modeKey;
    if (dom.renderModeSelect) dom.renderModeSelect.value = modeKey;
    if (dom.activeModeBadge) {
      dom.activeModeBadge.textContent = "Mode: " + RENDER_MODES[modeKey].label;
    }
    document.querySelectorAll(".mode-pill").forEach(function (btn) {
      btn.classList.toggle("is-active", btn.getAttribute("data-mode") === modeKey);
    });
    state.needsRender = true;
  }

  function applyViewPreset(presetKey) {
    const preset = VIEW_PRESETS[presetKey];
    if (!preset) return;
    state.camera.azimuth = preset.azimuth;
    state.camera.elevation = preset.elevation;
    state.camera.target = state.bounds.center.slice();
    state.camera.distance = computeFitDistance(state.bounds);
    document.querySelectorAll(".preset-btn[data-view]").forEach(function (btn) {
      btn.classList.toggle("is-active", btn.getAttribute("data-view") === presetKey);
    });
    state.needsRender = true;
  }

  function toggleTheme() {
    state.theme = state.theme === "vellum" ? "nocturnal" : "vellum";
    document.body.setAttribute("data-theme", state.theme);
    if (dom.themeToggle) {
      dom.themeToggle.setAttribute("aria-pressed", state.theme === "nocturnal" ? "true" : "false");
    }
    if (dom.themeToggleLabel) {
      dom.themeToggleLabel.textContent = state.theme === "nocturnal" ? "Archival Vellum" : "Nocturnal Velvet";
    }
    state.needsRender = true;
  }

  // ========================================================================
  // PLATES GALLERY & CSP-SAFE LIGHTBOX
  // ========================================================================
  function renderPlatesGallery() {
    if (!dom.platesGrid) return;
    dom.platesGrid.textContent = "";
    const plates = (state.data && Array.isArray(state.data.plates)) ? state.data.plates : [];
    if (plates.length === 0) {
      const empty = document.createElement("div");
      empty.className = "plates-empty";
      empty.textContent = "Studio plates will populate here once atelier_bundle.json / atelier-data.js is generated.";
      dom.platesGrid.appendChild(empty);
      return;
    }

    plates.forEach(function (plate, idx) {
      const card = document.createElement("article");
      card.className = "plate-card";

      const thumbBtn = document.createElement("button");
      thumbBtn.type = "button";
      thumbBtn.className = "plate-thumb-btn";
      thumbBtn.setAttribute("aria-label", "Inspect " + (plate.title || "Plate " + (idx + 1)));

      const img = document.createElement("img");
      img.className = "plate-thumb-img";
      img.src = plate.src || "./assets/zoe-official-portrait.jpg";
      img.alt = plate.title || "Zoe Atelier Studio Plate";
      img.loading = "lazy";
      thumbBtn.appendChild(img);

      thumbBtn.addEventListener("click", function () {
        openLightbox(idx);
      });

      const body = document.createElement("div");
      body.className = "plate-card-body";

      const h3 = document.createElement("h3");
      h3.textContent = plate.title || "Studio Plate " + (idx + 1);

      const p = document.createElement("p");
      p.textContent = plate.caption || "";

      body.appendChild(h3);
      body.appendChild(p);
      card.appendChild(thumbBtn);
      card.appendChild(body);
      dom.platesGrid.appendChild(card);
    });
  }

  function openLightbox(index) {
    const plates = (state.data && Array.isArray(state.data.plates)) ? state.data.plates : [];
    if (plates.length === 0 || !dom.plateLightbox) return;
    const safeIdx = ((index % plates.length) + plates.length) % plates.length;
    state.lightboxIndex = safeIdx;
    const plate = plates[safeIdx];
    if (dom.lightboxTitle) dom.lightboxTitle.textContent = plate.title || "Studio Plate";
    if (dom.lightboxCaption) dom.lightboxCaption.textContent = plate.caption || "";
    if (dom.lightboxImg) {
      dom.lightboxImg.src = plate.src || "./assets/zoe-official-portrait.jpg";
      dom.lightboxImg.alt = plate.title || "Studio plate preview";
    }
    dom.plateLightbox.classList.remove("is-hidden");
    if (dom.lightboxClose) dom.lightboxClose.focus();
  }

  function closeLightbox() {
    if (!dom.plateLightbox) return;
    dom.plateLightbox.classList.add("is-hidden");
    state.lightboxIndex = -1;
  }

  // ========================================================================
  // INPUT & POINTER / KEYBOARD CONTROLS
  // ========================================================================
  function bindControls() {
    if (dom.themeToggle) {
      dom.themeToggle.addEventListener("click", toggleTheme);
    }

    if (dom.poseSelect) {
      dom.poseSelect.addEventListener("change", function (e) {
        applyPose(e.target.value, false);
      });
    }
    document.querySelectorAll(".pose-pill").forEach(function (btn) {
      btn.addEventListener("click", function () {
        applyPose(btn.getAttribute("data-pose"), false);
      });
    });

    if (dom.renderModeSelect) {
      dom.renderModeSelect.addEventListener("change", function (e) {
        applyRenderMode(e.target.value);
      });
    }
    document.querySelectorAll(".mode-pill").forEach(function (btn) {
      btn.addEventListener("click", function () {
        applyRenderMode(btn.getAttribute("data-mode"));
      });
    });

    document.querySelectorAll(".preset-btn[data-view]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        applyViewPreset(btn.getAttribute("data-view"));
      });
    });

    if (dom.resetViewBtn) {
      dom.resetViewBtn.addEventListener("click", function () {
        applyViewPreset("three_quarter");
      });
    }

    for (const lid of [1, 2, 3, 4]) {
      const checkEl = document.getElementById("layer" + lid + "Toggle");
      const rangeEl = document.getElementById("layer" + lid + "Opacity");
      const valEl = document.getElementById("layer" + lid + "OpacityVal");

      if (checkEl) {
        checkEl.addEventListener("change", function (e) {
          state.layers[lid].visible = Boolean(e.target.checked);
          state.needsRender = true;
        });
      }
      if (rangeEl) {
        rangeEl.addEventListener("input", function (e) {
          const pct = Number(e.target.value);
          state.layers[lid].opacity = Math.max(0.0, Math.min(1.0, pct / 100.0));
          if (valEl) valEl.textContent = pct + "%";
          state.needsRender = true;
        });
      }
    }

    if (dom.clipAxis) {
      dom.clipAxis.addEventListener("change", function (e) {
        state.clipAxis = e.target.value;
        state.needsRender = true;
      });
    }
    if (dom.clipOffset) {
      dom.clipOffset.addEventListener("input", function (e) {
        const pct = Number(e.target.value);
        state.clipNorm = pct / 100.0;
        if (dom.clipOffsetVal) {
          dom.clipOffsetVal.textContent = (pct > 0 ? "+" : "") + pct + "%";
        }
        state.needsRender = true;
      });
    }
    if (dom.explodeOffset) {
      dom.explodeOffset.addEventListener("input", function (e) {
        const mm = Number(e.target.value);
        state.explodeMm = mm;
        if (dom.explodeOffsetVal) dom.explodeOffsetVal.textContent = mm + " mm";
        state.needsRender = true;
      });
    }
    if (dom.landmarksToggle) {
      dom.landmarksToggle.addEventListener("change", function (e) {
        state.showLandmarks = Boolean(e.target.checked);
        state.needsRender = true;
      });
    }

    // Lightbox events
    if (dom.lightboxBackdrop) dom.lightboxBackdrop.addEventListener("click", closeLightbox);
    if (dom.lightboxClose) dom.lightboxClose.addEventListener("click", closeLightbox);
    if (dom.lightboxPrev) {
      dom.lightboxPrev.addEventListener("click", function () {
        openLightbox(state.lightboxIndex - 1);
      });
    }
    if (dom.lightboxNext) {
      dom.lightboxNext.addEventListener("click", function () {
        openLightbox(state.lightboxIndex + 1);
      });
    }

    document.addEventListener("keydown", function (e) {
      if (dom.plateLightbox && !dom.plateLightbox.classList.contains("is-hidden")) {
        if (e.key === "Escape") closeLightbox();
        if (e.key === "ArrowLeft") openLightbox(state.lightboxIndex - 1);
        if (e.key === "ArrowRight") openLightbox(state.lightboxIndex + 1);
      }
    });

    bindCanvasPointerAndKeys();
  }

  function panCamera(dx, dy) {
    const eye = getCameraEye();
    const f = vec3Normalize(vec3Sub(state.camera.target, eye));
    const s = vec3Normalize(vec3Cross(f, [0.0, 0.0, 1.0]));
    const u = vec3Cross(s, f);
    const scale = state.camera.distance * 0.0018;
    state.camera.target[0] += (-dx * s[0] + dy * u[0]) * scale;
    state.camera.target[1] += (-dx * s[1] + dy * u[1]) * scale;
    state.camera.target[2] += (-dx * s[2] + dy * u[2]) * scale;
    state.needsRender = true;
  }

  function zoomCamera(factor) {
    const minDist = Math.max(40.0, state.bounds.radius * 0.55);
    const maxDist = Math.max(1200.0, state.bounds.radius * 7.5);
    state.camera.distance = Math.max(minDist, Math.min(maxDist, state.camera.distance * factor));
    state.needsRender = true;
  }

  function bindCanvasPointerAndKeys() {
    if (!dom.canvas) return;
    let dragging = false;
    let panMode = false;
    let lastX = 0;
    let lastY = 0;

    dom.canvas.addEventListener("contextmenu", function (e) {
      e.preventDefault();
    });

    dom.canvas.addEventListener("pointerdown", function (e) {
      dragging = true;
      panMode = e.button === 2 || e.shiftKey;
      lastX = e.clientX;
      lastY = e.clientY;
      if (dom.canvas.setPointerCapture) {
        try {
          dom.canvas.setPointerCapture(e.pointerId);
        } catch (_err) {
          // ignore
        }
      }
      dom.canvas.focus();
    });

    dom.canvas.addEventListener("pointermove", function (e) {
      if (!dragging) return;
      const dx = e.clientX - lastX;
      const dy = e.clientY - lastY;
      lastX = e.clientX;
      lastY = e.clientY;

      if (panMode || e.shiftKey) {
        panCamera(dx, dy);
      } else {
        state.camera.azimuth += dx * 0.009;
        state.camera.elevation = Math.max(
          -1.48,
          Math.min(1.48, state.camera.elevation + dy * 0.009)
        );
        state.needsRender = true;
      }
    });

    function stopDrag() {
      dragging = false;
    }

    dom.canvas.addEventListener("pointerup", stopDrag);
    dom.canvas.addEventListener("pointercancel", stopDrag);

    dom.canvas.addEventListener("wheel", function (e) {
      e.preventDefault();
      const factor = e.deltaY > 0 ? 1.09 : 0.92;
      zoomCamera(factor);
    }, { passive: false });

    dom.canvas.addEventListener("keydown", function (e) {
      if (e.key === "ArrowLeft") {
        e.preventDefault();
        if (e.shiftKey) panCamera(-18, 0);
        else { state.camera.azimuth -= 0.09; state.needsRender = true; }
      } else if (e.key === "ArrowRight") {
        e.preventDefault();
        if (e.shiftKey) panCamera(18, 0);
        else { state.camera.azimuth += 0.09; state.needsRender = true; }
      } else if (e.key === "ArrowUp") {
        e.preventDefault();
        if (e.shiftKey) panCamera(0, -18);
        else {
          state.camera.elevation = Math.min(1.48, state.camera.elevation + 0.08);
          state.needsRender = true;
        }
      } else if (e.key === "ArrowDown") {
        e.preventDefault();
        if (e.shiftKey) panCamera(0, 18);
        else {
          state.camera.elevation = Math.max(-1.48, state.camera.elevation - 0.08);
          state.needsRender = true;
        }
      } else if (e.key === "+" || e.key === "=") {
        e.preventDefault();
        zoomCamera(0.88);
      } else if (e.key === "-" || e.key === "_") {
        e.preventDefault();
        zoomCamera(1.14);
      } else if (e.key === "1") {
        applyViewPreset("anterior");
      } else if (e.key === "2") {
        applyViewPreset("three_quarter");
      } else if (e.key === "3") {
        applyViewPreset("lateral");
      } else if (e.key === "4") {
        applyViewPreset("superior");
      } else if (e.key === "r" || e.key === "R") {
        applyViewPreset("three_quarter");
      }
    });

    window.addEventListener("resize", function () {
      state.needsRender = true;
    });
  }

  // ========================================================================
  // DUAL HTTP + FILE:// BUNDLE LOADING
  // ========================================================================
  async function loadAtelierBundle() {
    let loaded = null;
    let sourceLabel = "window.ZOE_ATELIER_DATA (offline bundle)";

    if (window.location.protocol !== "file:") {
      try {
        const res = await fetch("./atelier_bundle.json", { cache: "no-store" });
        if (res.ok) {
          loaded = await res.json();
          sourceLabel = "./atelier_bundle.json (HTTP)";
        }
      } catch (_err) {
        // Automatic fallback to window.ZOE_ATELIER_DATA below
      }
    }

    if (!loaded && window.ZOE_ATELIER_DATA) {
      loaded = window.ZOE_ATELIER_DATA;
    }

    if (!loaded || !loaded.poses) {
      setStatus("Awaiting atelier bundle (atelier-data.js / atelier_bundle.json)", "warn");
      showOverlay(
        "Awaiting Geometry Bundle",
        "Run the zoe-atelier-cgi pipeline to populate atelier-data.js and atelier_bundle.json."
      );
      renderPlatesGallery();
      return;
    }

    state.data = loaded;

    // Populate pose dropdown dynamically if custom poses are present
    const poseNames = Object.keys(loaded.poses);
    if (dom.poseSelect && poseNames.length > 0) {
      dom.poseSelect.textContent = "";
      for (const pName of poseNames) {
        const opt = document.createElement("option");
        opt.value = pName;
        opt.textContent = pName;
        dom.poseSelect.appendChild(opt);
      }
    }

    const defaultPose = loaded.default_pose && loaded.poses[loaded.default_pose]
      ? loaded.default_pose
      : poseNames[0];

    renderPlatesGallery();

    if (defaultPose) {
      applyPose(defaultPose, true);
      setStatus("Studio Ready | Source: " + sourceLabel + " | Pose: " + defaultPose, "ready");
    } else {
      setStatus("Bundle loaded with zero poses", "warn");
      showOverlay("No Poses Found", "The loaded bundle contains no pose geometry.");
    }
  }

  function syncLayerControlsFromState() {
    for (const lid of [1, 2, 3, 4]) {
      const cfg = state.layers[lid];
      const checkEl = document.getElementById("layer" + lid + "Toggle");
      const rangeEl = document.getElementById("layer" + lid + "Opacity");
      const valEl = document.getElementById("layer" + lid + "OpacityVal");
      const pct = Math.round(cfg.opacity * 100);
      if (checkEl) checkEl.checked = Boolean(cfg.visible);
      if (rangeEl) rangeEl.value = String(pct);
      if (valEl) valEl.textContent = pct + "%";
    }
  }

  function bootstrap() {
    cacheDom();
    syncLayerControlsFromState();
    bindControls();
    const glOk = initWebGL2();
    if (glOk) {
      window.requestAnimationFrame(animationLoop);
    }
    loadAtelierBundle();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", bootstrap);
  } else {
    bootstrap();
  }
})();
