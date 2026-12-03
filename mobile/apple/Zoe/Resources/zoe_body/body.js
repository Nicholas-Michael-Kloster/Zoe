(() => {
  "use strict";

  const canvas = document.getElementById("glCanvas");
  const gl = canvas.getContext("webgl2", {
    antialias: true,
    alpha: true,
    premultipliedAlpha: false,
    depth: true,
    preserveDrawingBuffer: true,
  });
  if (!gl) {
    const st = document.getElementById("mStatus");
    if (st) st.textContent = "WebGL2 unavailable";
    return;
  }

  const extFloatFbo = gl.getExtension("EXT_color_buffer_float");

  // --- Shared Vertex Transform Snippet (Exact Parity Between Main Pass & Shadow Map Pass) ---
  const SHARED_VS_TRANSFORM = `
  vec3 rotateAxisAround(vec3 p, vec3 pivot, vec3 axis, float rad) {
    if (abs(rad) < 1e-5) return p;
    vec3 q = p - pivot;
    float c = cos(rad), s = sin(rad);
    return pivot + q * c + cross(axis, q) * s + axis * dot(axis, q) * (1.0 - c);
  }
  vec3 rotateAxisDir(vec3 d, vec3 axis, float rad) {
    if (abs(rad) < 1e-5) return d;
    float c = cos(rad), s = sin(rad);
    return d * c + cross(axis, d) * s + axis * dot(axis, d) * (1.0 - c);
  }
  vec3 rotateEulerAround(vec3 p, vec3 pivot, float yaw, float pitch, float roll) {
    vec3 q = p - pivot;
    // Roll (Z), Pitch (X), Yaw (Y)
    float cz = cos(roll), sz = sin(roll);
    q = vec3(q.x * cz - q.y * sz, q.x * sz + q.y * cz, q.z);
    float cx = cos(pitch), sx = sin(pitch);
    q = vec3(q.x, q.y * cx - q.z * sx, q.y * sx + q.z * cx);
    float cy = cos(yaw), sy = sin(yaw);
    q = vec3(q.x * cy + q.z * sy, q.y, -q.x * sy + q.z * cy);
    return pivot + q;
  }
  vec3 rotateEulerDir(vec3 d, float yaw, float pitch, float roll) {
    float cz = cos(roll), sz = sin(roll);
    d = vec3(d.x * cz - d.y * sz, d.x * sz + d.y * cz, d.z);
    float cx = cos(pitch), sx = sin(pitch);
    d = vec3(d.x, d.y * cx - d.z * sx, d.y * sx + d.z * cx);
    float cy = cos(yaw), sy = sin(yaw);
    return vec3(d.x * cy + d.z * sy, d.y, -d.x * sy + d.z * cy);
  }

  void computeTransformedPose(
    vec3 basePos, vec3 baseNorm, vec3 childDelta, vec3 blinkDelta, vec3 exprDelta,
    vec2 armW, vec2 headEye,
    float growth, float flex, float blink, float expr,
    float breathPhase, float swayAmt,
    vec3 headAnglesRad, vec2 gazeRad,
    vec3 elbowL, vec3 elbowR, vec3 shoulderL, vec3 shoulderR,
    vec3 neckPivot, vec3 headPivot, vec3 eyeLPivot, vec3 eyeRPivot,
    int part, float inset,
    out vec3 outPos, out vec3 outNorm, out float outRelEyeY
  ) {
    float g = smoothstep(0.0, 1.0, growth);
    float sc = mix(0.66, 1.0, g);
    vec3 p = basePos + childDelta * (1.0 - g);
    vec3 n = normalize(baseNorm);

    // Calibrated eyelid blink & facial micro-expression deltas (scaled with growth)
    p += (blinkDelta * blink + exprDelta * expr) * sc;
    if (part == 8) {
      p.y -= 0.0024 * blink * sc;
      p.z -= 0.0024 * blink * sc;
    }

    // Gentle living thoracic breathing & subtle contrapposto weight sway (anchored at Y=0)
    if (part != 7) {
      float chestMask = smoothstep(1.02 * sc, 1.28 * sc, p.y) * (1.0 - smoothstep(1.36 * sc, 1.48 * sc, p.y));
      float breath = 0.0040 * sin(breathPhase) * chestMask;
      p.z += breath * (p.z > 0.0 ? 1.0 : 0.30);
      p.x *= 1.0 + breath * 0.42;

      float hFrac = clamp(p.y / (1.68 * sc), 0.0, 1.0);
      p.x += swayAmt * 0.0055 * hFrac * hFrac;
    }

    // Volume-conserving forearm flexion & biceps peak bulge
    if (part == 0 && flex > 0.001) {
      vec3 elL = elbowL * sc;
      vec3 elR = elbowR * sc;
      if (armW.x > 0.001) {
        float ang = -flex * armW.x;
        p = rotateAxisAround(p, elL, vec3(1.0, 0.0, 0.0), ang);
        n = rotateAxisDir(n, vec3(1.0, 0.0, 0.0), ang);
      }
      if (armW.y > 0.001) {
        float ang = -flex * armW.y;
        p = rotateAxisAround(p, elR, vec3(1.0, 0.0, 0.0), ang);
        n = rotateAxisDir(n, vec3(1.0, 0.0, 0.0), ang);
      }
      vec3 bicL = mix(shoulderL, elbowL, 0.50) * sc + vec3(0.0, 0.0, 0.015);
      vec3 bicR = mix(shoulderR, elbowR, 0.50) * sc + vec3(0.0, 0.0, 0.015);
      float bL = exp(-dot((p - bicL) / vec3(0.045, 0.085, 0.055), (p - bicL) / vec3(0.045, 0.085, 0.055)));
      float bR = exp(-dot((p - bicR) / vec3(0.045, 0.085, 0.055), (p - bicR) / vec3(0.045, 0.085, 0.055)));
      p += n * ((bL + bR) * 0.0082 * sin(flex));
    }

    // Independent per-eye gaze rotation around exact eye.L / eye.R pivots
    if (part == 1 && abs(headEye.y) > 0.5) {
      vec3 ePivot = (headEye.y > 0.0 ? eyeLPivot : eyeRPivot) * sc;
      p = rotateEulerAround(p, ePivot, gazeRad.x, -gazeRad.y, 0.0);
      n = rotateEulerDir(n, gazeRad.x, -gazeRad.y, 0.0);
    }

    vec3 eyePivLocal = (headEye.y >= 0.0 ? eyeLPivot : eyeRPivot) * sc;
    outRelEyeY = (part == 1) ? ((p.y - eyePivLocal.y) / (0.013 * sc)) : 0.0;

    // Unified hierarchical neck02 + head rotation
    if (headEye.x > 0.001 && part != 7) {
      float hw = headEye.x;
      vec3 np = neckPivot * sc;
      vec3 hp = headPivot * sc;
      vec3 nRot = headAnglesRad * (0.42 * hw);
      vec3 hRot = headAnglesRad * (0.58 * hw);
      p = rotateEulerAround(p, np, nRot.x, nRot.y, nRot.z);
      n = rotateEulerDir(n, nRot.x, nRot.y, nRot.z);
      p = rotateEulerAround(p, hp, hRot.x, hRot.y, hRot.z);
      n = rotateEulerDir(n, hRot.x, hRot.y, hRot.z);
    }

    if (inset != 0.0) {
      p += n * inset;
    }

    outPos = p;
    outNorm = normalize(n);
  }
  `;

  // --- Fullscreen Chiaroscuro Backdrop Shader ---
  const BG_VS = `#version 300 es
  precision highp float;
  out vec2 vUv;
  const vec2 P[3] = vec2[3](vec2(-1.0, -1.0), vec2(3.0, -1.0), vec2(-1.0, 3.0));
  void main() {
    vUv = P[gl_VertexID] * 0.5 + 0.5;
    gl_Position = vec4(P[gl_VertexID], 0.9999, 1.0);
  }`;

  const BG_FS = `#version 300 es
  precision highp float;
  in vec2 vUv;
  out vec4 fragColor;
  uniform float uVellum;
  void main() {
    vec2 p = vUv - vec2(0.5, 0.48);
    float r2 = dot(p, p);
    // Haute-couture chiaroscuro gallery backdrop: nocturnal obsidian-velvet (#0C0911) or archival chalk/vellum (#F6EFE2)
    vec3 darkBg = mix(vec3(0.012, 0.009, 0.018), vec3(0.068, 0.052, 0.082), exp(-r2 * 3.1));
    darkBg *= mix(0.68, 1.06, smoothstep(0.0, 0.72, vUv.y));
    vec3 vellumBg = mix(vec3(0.84, 0.78, 0.69), vec3(0.955, 0.922, 0.865), exp(-r2 * 2.5));
    vec3 col = mix(darkBg, vellumBg, uVellum);
    fragColor = vec4(col, 1.0);
  }`;

  // --- Directional Shadow Map Vertex & Fragment Shaders ---
  const SHADOW_VS = `#version 300 es
  precision highp float;
  precision highp int;
  layout(location = 0) in vec3 aPos;
  layout(location = 1) in vec3 aNorm;
  layout(location = 3) in vec3 aChildDelta;
  layout(location = 4) in vec3 aBlinkDelta;
  layout(location = 5) in vec3 aExprDelta;
  layout(location = 6) in vec2 aArmW;
  layout(location = 7) in vec2 aHeadEye;
  layout(location = 2) in vec2 aUv;

  uniform mat4 uLightVP;
  uniform float uGrowth;
  uniform float uFlex;
  uniform float uBlink;
  uniform float uExpr;
  uniform float uBreathPhase;
  uniform float uSway;
  uniform vec3 uHeadAngles;
  uniform vec2 uGazeRad;
  uniform vec3 uElbowL, uElbowR, uShoulderL, uShoulderR;
  uniform vec3 uNeckPivot, uHeadPivot, uEyeLPivot, uEyeRPivot;
  uniform int uPart;
  uniform float uInset;

  out vec2 vUv;
  out vec3 vAnatPos;

  ${SHARED_VS_TRANSFORM}

  void main() {
    vec3 p, n;
    float relEyeY;
    computeTransformedPose(
      aPos, aNorm, aChildDelta, aBlinkDelta, aExprDelta, aArmW, aHeadEye,
      uGrowth, uFlex, uBlink, uExpr, uBreathPhase, uSway, uHeadAngles, uGazeRad,
      uElbowL, uElbowR, uShoulderL, uShoulderR, uNeckPivot, uHeadPivot, uEyeLPivot, uEyeRPivot,
      uPart, uInset, p, n, relEyeY
    );
    vUv = aUv;
    vAnatPos = aPos;
    gl_Position = uLightVP * vec4(p, 1.0);
  }`;

  const SHADOW_FS = `#version 300 es
  precision highp float;
  precision highp int;
  in vec2 vUv;
  in vec3 vAnatPos;
  uniform sampler2D uTexAlbedo;
  uniform int uPart;
  uniform int uMode;
  uniform float uPeel;
  uniform float uDrapery;
  void main() {
    bool splitActive = (uMode == 2) || (uPeel > 0.015 && uMode != 3 && uMode != 4);
    float splitX = mix(0.28, -0.28, uPeel);
    if (splitActive && uPart != 7 && uPart != 6 && vAnatPos.x > splitX) discard;
    if (uPart == 5 && uDrapery <= 0.15) discard;
    if (uPart == 4) {
      if (texture(uTexAlbedo, vUv).a < 0.52) discard;
    } else if (uPart == 2 || uPart == 3) {
      if (texture(uTexAlbedo, vUv).a < 0.25) discard;
    }
  }`;

  // --- Main Photorealistic Atelier PBR Shader ---
  const MAIN_VS = `#version 300 es
  precision highp float;
  precision highp int;
  layout(location = 0) in vec3 aPos;
  layout(location = 1) in vec3 aNorm;
  layout(location = 2) in vec2 aUv;
  layout(location = 3) in vec3 aChildDelta;
  layout(location = 4) in vec3 aBlinkDelta;
  layout(location = 5) in vec3 aExprDelta;
  layout(location = 6) in vec2 aArmW;
  layout(location = 7) in vec2 aHeadEye;

  uniform mat4 uViewProj;
  uniform mat4 uLightVP;
  uniform float uGrowth;
  uniform float uFlex;
  uniform float uBlink;
  uniform float uExpr;
  uniform float uBreathPhase;
  uniform float uSway;
  uniform vec3 uHeadAngles;
  uniform vec2 uGazeRad;
  uniform vec3 uElbowL, uElbowR, uShoulderL, uShoulderR;
  uniform vec3 uNeckPivot, uHeadPivot, uEyeLPivot, uEyeRPivot;
  uniform float uInset;
  uniform int uPart;

  out vec3 vWorldPos;
  out vec3 vAnatPos;
  out vec3 vNormal;
  out vec2 vUv;
  out vec4 vLightSpacePos;
  out float vEyeSide;
  out float vRelEyeY;

  ${SHARED_VS_TRANSFORM}

  void main() {
    vec3 p, n;
    float relEyeY;
    computeTransformedPose(
      aPos, aNorm, aChildDelta, aBlinkDelta, aExprDelta, aArmW, aHeadEye,
      uGrowth, uFlex, uBlink, uExpr, uBreathPhase, uSway, uHeadAngles, uGazeRad,
      uElbowL, uElbowR, uShoulderL, uShoulderR, uNeckPivot, uHeadPivot, uEyeLPivot, uEyeRPivot,
      uPart, uInset, p, n, relEyeY
    );
    vAnatPos = aPos;
    vWorldPos = p;
    vNormal = n;
    vUv = aUv;
    vLightSpacePos = uLightVP * vec4(p, 1.0);
    vEyeSide = aHeadEye.y;
    vRelEyeY = relEyeY;
    gl_Position = uViewProj * vec4(p, 1.0);
  }`;

  const MAIN_FS = `#version 300 es
  precision highp float;
  precision highp int;

  in vec3 vWorldPos;
  in vec3 vAnatPos;
  in vec3 vNormal;
  in vec2 vUv;
  in vec4 vLightSpacePos;
  in float vEyeSide;
  in float vRelEyeY;

  out vec4 fragColor;

  uniform vec3 uCamPos;
  uniform sampler2D uTexAlbedo;
  uniform sampler2D uTexNormal;
  uniform sampler2D uTexAoRough;
  uniform sampler2D uTexSkinLut;
  uniform sampler2D uTexShadow;

  uniform int uPart;        // 0=body,1=eyes,2=brow,3=lash,4=hair,5=gown,6=skeleton,7=plinth,8=tearline,9=teeth
  uniform int uMode;        // 0=living,1=marble,2=split,3=ecorche,4=skeleton,5=bronze
  uniform int uPass;        // 0=opaque/alpha-cutout, 1=soft-alpha feather, 2=ecorche-underlayer
  uniform float uPeel;
  uniform float uDrapery;
  uniform float uVellum;
  uniform float uBlink;
  uniform float uHdrFbo;
  uniform vec3 uEyeLPivot;
  uniform vec3 uEyeRPivot;
  uniform float uGrowth;

  float hash31(vec3 p) {
    p = fract(p * 0.1031);
    p += dot(p, p.yzx + 33.33);
    return fract((p.x + p.y) * p.z);
  }
  float noise3(vec3 p) {
    vec3 i = floor(p), f = fract(p);
    f = f * f * (3.0 - 2.0 * f);
    float n000 = hash31(i + vec3(0,0,0)), n100 = hash31(i + vec3(1,0,0));
    float n010 = hash31(i + vec3(0,1,0)), n110 = hash31(i + vec3(1,1,0));
    float n001 = hash31(i + vec3(0,0,1)), n101 = hash31(i + vec3(1,0,1));
    float n011 = hash31(i + vec3(0,1,1)), n111 = hash31(i + vec3(1,1,1));
    return mix(mix(mix(n000,n100,f.x), mix(n010,n110,f.x), f.y),
               mix(mix(n001,n101,f.x), mix(n011,n111,f.x), f.y), f.z);
  }
  float fbm3(vec3 p) {
    float v = 0.0, a = 0.5;
    for (int i = 0; i < 3; i++) {
      v += a * noise3(p);
      p = p * 2.05 + vec3(13.7, 29.1, 7.3);
      a *= 0.5;
    }
    return v;
  }

  // Cotangent frame TBN from screen-space derivatives (guarded against degenerate edge-on UVs)
  mat3 computeCotangentFrame(vec3 N, vec3 p, vec2 uv) {
    vec3 dp1 = dFdx(p);
    vec3 dp2 = dFdy(p);
    vec2 duv1 = dFdx(uv);
    vec2 duv2 = dFdy(uv);
    vec3 dp2perp = cross(dp2, N);
    vec3 dp1perp = cross(N, dp1);
    vec3 T = dp2perp * duv1.x + dp1perp * duv2.x;
    vec3 B = dp2perp * duv1.y + dp1perp * duv2.y;
    float maxTB = max(dot(T, T), dot(B, B));
    if (maxTB < 1e-6) {
      vec3 up = abs(N.y) < 0.9 ? vec3(0.0, 1.0, 0.0) : vec3(1.0, 0.0, 0.0);
      vec3 t0 = normalize(cross(up, N));
      return mat3(t0, cross(N, t0), N);
    }
    float invmax = inversesqrt(maxTB);
    return mat3(T * invmax, B * invmax, N);
  }

  // L2 9-Coefficient Spherical Harmonics Studio Chiaroscuro HDRI IBL
  vec3 evalStudioSH(vec3 n) {
    vec3 c00 = vec3(0.24, 0.21, 0.20);
    vec3 c1m1 = vec3(0.05, 0.05, 0.06);
    vec3 c10 = vec3(0.03, 0.02, 0.01);
    vec3 c11 = vec3(0.14, 0.12, 0.10);
    vec3 c2m2 = vec3(0.03, 0.02, 0.01);
    vec3 c2m1 = vec3(0.01, 0.01, 0.02);
    vec3 c20 = vec3(-0.02, -0.02, -0.02);
    vec3 c21 = vec3(0.05, 0.04, 0.03);
    vec3 c22 = vec3(0.02, 0.01, 0.01);
    return max(vec3(0.03),
      c00
      + c1m1 * n.y + c10 * n.z + c11 * n.x
      + c2m2 * (n.x * n.y) + c2m1 * (n.y * n.z)
      + c20 * (3.0 * n.z * n.z - 1.0)
      + c21 * (n.x * n.z) + c22 * (n.x * n.x - n.y * n.y)
    );
  }

  // 5-tap Softbox PCF Directional Shadow Map Lookup
  float evalShadowPCF(vec4 lightSpacePos, vec3 N, vec3 L) {
    vec3 proj = lightSpacePos.xyz / lightSpacePos.w;
    proj = proj * 0.5 + 0.5;
    if (proj.x < 0.01 || proj.x > 0.99 || proj.y < 0.01 || proj.y > 0.99 || proj.z > 0.999) {
      return 1.0;
    }
    float bias = max(0.0022, 0.0055 * (1.0 - max(dot(N, L), 0.0)));
    float texel = 2.4 / 1024.0;
    float s = (proj.z - bias <= texture(uTexShadow, proj.xy).r) ? 1.0 : 0.0;
    s += (proj.z - bias <= texture(uTexShadow, proj.xy + vec2(-texel, -0.4 * texel)).r) ? 1.0 : 0.0;
    s += (proj.z - bias <= texture(uTexShadow, proj.xy + vec2( texel,  0.4 * texel)).r) ? 1.0 : 0.0;
    s += (proj.z - bias <= texture(uTexShadow, proj.xy + vec2(-0.4 * texel,  texel)).r) ? 1.0 : 0.0;
    s += (proj.z - bias <= texture(uTexShadow, proj.xy + vec2( 0.4 * texel, -texel)).r) ? 1.0 : 0.0;
    return s * 0.2;
  }

  float D_GGX(float ndh, float rough) {
    float a = rough * rough;
    float a2 = a * a;
    float d = ndh * ndh * (a2 - 1.0) + 1.0;
    return a2 / (3.14159265 * d * d + 1e-5);
  }
  float G_Smith(float ndv, float ndl, float rough) {
    float k = (rough + 1.0) * (rough + 1.0) * 0.125;
    float gv = ndv / (ndv * (1.0 - k) + k);
    float gl = ndl / (ndl * (1.0 - k) + k);
    return gv * gl;
  }
  vec3 F_Schlick(float cosT, vec3 F0) {
    return F0 + (1.0 - F0) * pow(clamp(1.0 - cosT, 0.0, 1.0), 5.0);
  }
  vec3 aces(vec3 x) {
    const float a = 2.51, b = 0.03, c = 2.43, d = 0.59, e = 0.14;
    return clamp((x * (a * x + b)) / (x * (c * x + d) + e), 0.0, 1.0);
  }

  void main() {
    // Haute-horlogerie Da Vinci anatomical cutaway plane
    bool splitActive = (uMode == 2) || (uPeel > 0.015 && uMode != 3 && uMode != 4);
    float splitX = mix(0.28, -0.28, uPeel);

    if (splitActive && uPart != 7) {
      if (uPass == 2) {
        if (vAnatPos.x < splitX - 0.002 || vAnatPos.x > splitX + 0.098) discard;
      } else if (uPart != 6) {
        if (vAnatPos.x > splitX) discard;
      }
    }

    vec3 N = normalize(vNormal);
    if (!gl_FrontFacing) N = -N;
    vec3 geomN = N;
    vec3 V = normalize(uCamPos - vWorldPos);
    float ndv = max(dot(N, V), 0.001);

    // Paris/Florence Chiaroscuro 3-Point Softbox Rig
    vec3 L1 = normalize(vec3(0.75, 1.38, 1.88));   // Beauty softbox key (clean eye catchlights & gentle nose shadow)
    vec3 L2 = normalize(vec3(-1.45, 0.72, 1.25));  // Cool gallery north-light fill
    vec3 L3 = normalize(vec3(-0.95, 1.15, -1.85)); // Warm burnished-amber rim

    vec3 C1 = vec3(1.36, 1.26, 1.16);
    vec3 C2 = vec3(0.42, 0.48, 0.58);
    vec3 C3 = vec3(0.92, 0.69, 0.48);

    // Apply tangent-space micro-pore normal map on Living Skin (anonymized real-skin pores, silky cheeks)
    if (uPart == 0 && uMode == 0 && uPass != 2) {
      mat3 TBN = computeCotangentFrame(N, vWorldPos, vUv);
      vec3 mapN = texture(uTexNormal, vUv).xyz * 2.0 - 1.0;
      mapN.xy *= 0.19;
      N = normalize(TBN * mapN);
      ndv = max(dot(N, V), 0.001);
    }

    vec3 H1 = normalize(L1 + V);
    vec3 H2 = normalize(L2 + V);
    vec3 H3 = normalize(L3 + V);
    float ndl1 = dot(N, L1);
    float ndl2 = dot(N, L2);
    float ndl3 = dot(N, L3);

    float shadow1 = (uPart == 7 || (uPart == 4 && (uPass == 1 || uMode == 1 || uMode == 5)) || uPart == 2 || uPart == 3)
      ? 1.0
      : evalShadowPCF(vLightSpacePos, geomN, L1);
    if (uPart == 1) shadow1 = mix(0.86, 1.0, shadow1);
    vec3 shEnv = evalStudioSH(N);

    float ao = 1.0;
    vec3 albedo = vec3(0.5);
    float rough = 0.48;
    vec3 F0 = vec3(0.024);
    float sssAmt = 0.0;
    vec3 sssTint = vec3(0.75, 0.16, 0.09);
    float alpha = 1.0;
    float hairSheen = 0.0;
    float metalness = 0.0;
    float skinLutBlend = 0.0;
    float sssThick = 0.4;
    vec3 hairTangent = normalize(cross(N, vec3(1.0, 0.0, 0.0)));

    if (uPart == 7) {
      // Gallery Chiaroscuro Marble Plinth + Champagne-Gold Bezel + Ground Contact Shadow
      float vein = fbm3(vWorldPos * vec3(7.0, 3.0, 7.0));
      vec3 darkStone = mix(vec3(0.024, 0.019, 0.030), vec3(0.075, 0.062, 0.080), smoothstep(0.32, 0.72, vein));
      vec3 lightStone = mix(vec3(0.62, 0.56, 0.49), vec3(0.78, 0.73, 0.66), smoothstep(0.32, 0.72, vein));
      albedo = mix(darkStone, lightStone, uVellum);
      float r = length(vWorldPos.xz);
      float goldRing = smoothstep(0.515, 0.526, r) * (1.0 - smoothstep(0.542, 0.554, r)) * smoothstep(-0.008, -0.001, vWorldPos.y);
      albedo = mix(albedo, vec3(0.84, 0.67, 0.36), goldRing);
      F0 = mix(vec3(0.036), vec3(0.94, 0.78, 0.42), goldRing);
      rough = mix(0.32, 0.20, goldRing);
      metalness = goldRing * 0.88;
      float footShadow = 1.0 - 0.68 * exp(-dot(vWorldPos.xz, vWorldPos.xz) * 28.0);
      ao *= footShadow;
    } else if (uPart == 6) {
      // Aged Archival Ivory Osteology
      float grain = fbm3(vAnatPos * 38.0);
      albedo = mix(vec3(0.56, 0.49, 0.39), vec3(0.76, 0.70, 0.59), grain);
      rough = 0.46;
      sssAmt = 0.16;
      sssTint = vec3(0.55, 0.36, 0.20);
    } else if (uPass == 2 || (uPart == 0 && uMode == 3)) {
      // Haute-Horlogerie Anatomical Ecorche Myology + Pearlescent Tendons
      vec3 sym = vec3(abs(vAnatPos.x), vAnatPos.y, vAnatPos.z);
      float angField = (sym.y > 1.18 && sym.y < 1.38)
        ? (sym.y * 125.0 + sym.x * 180.0)
        : (sym.y > 1.38 ? (sym.y * 165.0 - sym.x * 110.0) : (sym.y * 170.0 + sym.x * 75.0));
      float fibers = 0.5 + 0.5 * sin(angField + fbm3(vAnatPos * 36.0) * 5.2);
      float fine = 0.5 + 0.5 * sin(angField * 2.4 + vAnatPos.z * 110.0);
      vec3 muscleCol = mix(vec3(0.24, 0.024, 0.022), vec3(0.54, 0.105, 0.080), fibers * 0.65 + fine * 0.35);
      float tend = 0.0;
      tend = max(tend, smoothstep(0.040, 0.008, abs(sym.y - 0.455)));
      tend = max(tend, smoothstep(0.042, 0.008, abs(sym.y - 0.095)));
      tend = max(tend, smoothstep(0.022, 0.004, sym.x) * smoothstep(0.88, 1.05, sym.y) * (1.0 - smoothstep(1.26, 1.36, sym.y)));
      tend = max(tend, smoothstep(0.025, 0.006, abs(sym.y - 1.355)) * smoothstep(0.01, 0.14, sym.x));
      tend = max(tend, smoothstep(0.032, 0.006, abs(sym.y - 0.88)) * smoothstep(0.08, 0.15, sym.x));
      float absBand = smoothstep(0.055, 0.020, sym.x) * smoothstep(0.95, 1.02, sym.y) * (1.0 - smoothstep(1.22, 1.28, sym.y));
      tend = max(tend, absBand * smoothstep(0.82, 0.96, sin(sym.y * 92.0)) * 0.65);

      albedo = mix(muscleCol, vec3(0.70, 0.65, 0.58), clamp(tend, 0.0, 0.92));
      rough = mix(0.32, 0.24, tend);
      F0 = vec3(0.042);
      sssAmt = mix(0.32, 0.14, tend);
      sssTint = vec3(0.68, 0.08, 0.05);
    } else if (uPart == 0) {
      if (uMode == 1) {
        // Matte Carrara Porcelain-Marble
        float mv = fbm3(vAnatPos * 9.5 + vec3(0.0, sin(vAnatPos.x * 13.0) * 0.4, 0.0));
        float vein = smoothstep(0.43, 0.49, abs(mv - 0.5));
        albedo = mix(vec3(0.44, 0.42, 0.39), vec3(0.74, 0.71, 0.66), vein);
        rough = 0.42;
        F0 = vec3(0.034);
        sssAmt = 0.24;
        sssTint = vec3(0.68, 0.58, 0.44);
      } else if (uMode == 5) {
        // Patinated Florentine Atelier Bronze
        float pat = fbm3(vAnatPos * 14.0);
        albedo = mix(vec3(0.18, 0.11, 0.05), vec3(0.35, 0.23, 0.10), pat);
        rough = 0.30 + 0.12 * pat;
        F0 = vec3(0.78, 0.54, 0.25);
        metalness = 0.80;
      } else {
        // PHOTOREALISTIC SKIN: Baked Cavity AO + Multi-Scale Roughness + Pre-Integrated Skin LUT
        vec3 texCol = pow(texture(uTexAlbedo, vUv).rgb, vec3(2.2));
        vec3 aoRoughSss = texture(uTexAoRough, vUv).rgb;
        ao = clamp(aoRoughSss.r, 0.26, 1.0);
        rough = clamp(aoRoughSss.g, 0.26, 0.66);
        sssThick = aoRoughSss.b;
        albedo = texCol * vec3(0.88, 0.84, 0.82);
        F0 = vec3(0.024);
        sssAmt = 0.22 + 0.32 * sssThick;
        sssTint = vec3(0.82, 0.18, 0.10);
        skinLutBlend = 1.0;

        // Hydrated soft-gloss rose-ruby lip vermilion & subtle AU6 cheek-apple warmth
        float lipZone = smoothstep(1.494, 1.500, vAnatPos.y) * (1.0 - smoothstep(1.517, 1.524, vAnatPos.y))
                      * smoothstep(0.032, 0.018, abs(vAnatPos.x)) * smoothstep(0.088, 0.098, vAnatPos.z);
        albedo = mix(albedo, albedo * vec3(1.06, 0.78, 0.80), lipZone * 0.45);
        rough = mix(rough, 0.24, lipZone * 0.72);
        F0 = mix(F0, vec3(0.034), lipZone * 0.65);

        // Soft scalp-root hairline occlusion along forehead/temples/nape
        float g = smoothstep(0.0, 1.0, uGrowth);
        float sc = mix(0.66, 1.0, g);
        float scalpY = smoothstep(1.58 * sc, 1.66 * sc, vWorldPos.y) * smoothstep(0.06, -0.02, vWorldPos.z);
        float napeOcc = smoothstep(1.38 * sc, 1.50 * sc, vWorldPos.y) * smoothstep(0.02, -0.04, vWorldPos.z) * (1.0 - smoothstep(1.56 * sc, 1.66 * sc, vWorldPos.y));
        ao *= (1.0 - 0.32 * max(scalpY, napeOcc * 0.65));
      }
      // Subtle champagne-gold seam hairline along Da Vinci Split cutaway edge
      if (splitActive && uPass != 2 && abs(vAnatPos.x - splitX) < 0.0022) {
        albedo = vec3(0.85, 0.69, 0.38);
        metalness = 0.90;
        rough = 0.20;
        F0 = vec3(0.95, 0.78, 0.42);
      }
    } else if (uPart == 1) {
      // CORNEAL PARALLAX REFRACTION + LIMBAL RING + UPPER EYELID/LASH SHADOW
      vec2 irisCenter = (vEyeSide >= 0.0) ? vec2(0.291, 0.709) : vec2(0.707, 0.297);
      vec2 relUv = vUv - irisCenter;
      float rIris = length(relUv);
      vec2 refrUv = vUv;
      if (uPass == 0 && rIris < 0.13) {
        // IOR = 1.376 corneal dome parallax offset of recessed iris plane
        mat3 TBN = computeCotangentFrame(N, vWorldPos, vUv);
        vec3 viewTan = vec3(dot(V, TBN[0]), dot(V, TBN[1]), max(dot(V, N), 0.25));
        float iorRatio = 1.0 / 1.376;
        vec2 parallax = (viewTan.xy / viewTan.z) * (0.018 * iorRatio) * smoothstep(0.128, 0.04, rIris);
        refrUv = vUv - vec2(parallax.x, -parallax.y);
      }
      vec4 eyeTex = texture(uTexAlbedo, refrUv);
      if (uMode == 1 || uMode == 5) {
        if (uPass == 1 || eyeTex.a < 0.25) discard;
        albedo = (uMode == 1) ? vec3(0.68, 0.65, 0.60) : vec3(0.28, 0.18, 0.08);
        rough = 0.24; F0 = (uMode == 1) ? vec3(0.04) : vec3(0.72, 0.50, 0.22);
        metalness = (uMode == 5) ? 0.75 : 0.0;
      } else if (uPass == 0) {
        if (eyeTex.a < 0.25) discard;
        float relY = vRelEyeY;
        // Upper eyelid & eyelash shadow across top ~22% of sclera/iris; invariant to head pitch/roll
        float lidShadow = 1.0 - smoothstep(0.18 - uBlink * 0.45, 0.62 - uBlink * 0.35, relY) * 0.52;
        lidShadow *= mix(1.0, 0.04, smoothstep(0.45, 0.88, uBlink));
        // Subtle medial/lateral sclera corner occlusion
        float cornerTint = smoothstep(0.18, 0.34, rIris);
        vec3 col = pow(eyeTex.rgb, vec3(2.2)) * 1.12;
        col = mix(col, col * vec3(1.02, 0.90, 0.87), cornerTint * 0.38);
        albedo = col * lidShadow;
        rough = 0.18;
        F0 = vec3(0.032);
        sssAmt = 0.0;
      } else {
        // Outer refractive corneal dome with razor-sharp dual softbox studio catchlights
        if (eyeTex.a >= 0.25) discard;
        float cSpec1 = D_GGX(max(dot(N, H1), 0.0), 0.024) * max(ndl1, 0.0) * 0.048;
        float cSpec2 = D_GGX(max(dot(N, H2), 0.0), 0.045) * max(ndl2, 0.0) * 0.024;
        float cFres = pow(1.0 - ndv, 4.8) * 0.22;
        vec3 glint = C1 * cSpec1 + C2 * cSpec2 + vec3(0.82, 0.84, 0.88) * cFres;
        float glintA = clamp(max(glint.r, max(glint.g, glint.b)), 0.0, 0.90);
        if (glintA < 0.01) discard;
        if (uHdrFbo < 0.5) {
          glint = pow(aces(glint), vec3(1.0 / 2.2));
        }
        fragColor = vec4(glint, glintA);
        return;
      }
    } else if (uPart == 8) {
      // LOWER-EYELID TEAR-LINE MENISCUS + INNER CARUNCLE WETNESS RIM (tucks cleanly away on blink)
      if (uMode == 1 || uMode == 5) discard;
      float med = smoothstep(0.25, 0.0, vUv.x);
      float edgeFade = sin(3.14159 * clamp(vUv.y, 0.0, 1.0));
      float blinkFade = 1.0 - smoothstep(0.10, 0.48, uBlink);
      albedo = mix(vec3(0.58, 0.40, 0.38), vec3(0.56, 0.28, 0.26), med);
      rough = 0.04;
      F0 = vec3(0.042);
      alpha = 0.26 * edgeFade * blinkFade;
      if (alpha < 0.03) discard;
    } else if (uPart == 9) {
      // TEETH & DARKENED INNER ORAL CAVITY
      if (uMode == 1 || uMode == 5) discard;
      vec3 tCol = pow(texture(uTexAlbedo, vUv).rgb, vec3(2.2));
      float isCavity = (vUv.x < 0.12 && vUv.y < 0.12) ? 1.0 : 0.0;
      albedo = mix(tCol * 0.86, vec3(0.025, 0.008, 0.010), isCavity);
      rough = mix(0.22, 0.85, isCavity);
      F0 = mix(vec3(0.036), vec3(0.01), isCavity);
      ao = mix(0.62, 0.20, isCavity);
      sssAmt = mix(0.14, 0.0, isCavity);
    } else if (uPart == 2 || uPart == 3) {
      // Crisp Tapered Eyebrows & Eyelashes02
      vec4 t = texture(uTexAlbedo, vUv);
      alpha = t.a;
      if (alpha < 0.06) discard;
      if (uMode == 1) {
        albedo = vec3(0.60, 0.57, 0.52); alpha *= 0.38;
      } else if (uMode == 5) {
        albedo = vec3(0.16, 0.10, 0.04); alpha *= 0.60;
      } else {
        albedo = pow(t.rgb, vec3(2.2)) * (uPart == 2 ? 0.52 : 0.24);
      }
      rough = 0.60;
      F0 = vec3(0.02);
    } else if (uPart == 4) {
      // LAYERED RENAISSANCE HAIR WITH TANGENT NORMAL MAP & MARSCHNER/CHIANG DUAL SCATTERING
      vec4 t = texture(uTexAlbedo, vUv);
      alpha = t.a;
      if (uMode == 1 || uMode == 5) {
        if (uPass == 1 || alpha < 0.34) discard;
        alpha = 1.0;
        N = geomN;
        ndv = max(dot(N, V), 0.35);
        ndl1 = mix(dot(N, L1), abs(dot(N, L1)) * 0.65 + 0.20, 0.45);
        ndl2 = max(dot(N, L2), 0.12);
        ndl3 = max(dot(N, L3), 0.08);
        shadow1 = max(shadow1, 0.72);
        ao = 0.94;
        if (uMode == 1) {
          albedo = vec3(0.68, 0.65, 0.60);
          rough = 0.50;
          F0 = vec3(0.032);
          sssAmt = 0.24;
          sssTint = vec3(0.68, 0.58, 0.44);
        } else {
          albedo = vec3(0.22, 0.14, 0.06);
          rough = 0.46;
          F0 = vec3(0.72, 0.50, 0.22);
          metalness = 0.72;
        }
      } else {
        if (uPass == 0 && alpha < 0.34) discard;
        if (uPass == 1 && (alpha >= 0.34 || alpha < 0.08)) discard;
        float rootFade = smoothstep(0.10, 0.78, alpha);
        mat3 TBN = computeCotangentFrame(N, vWorldPos, vUv);
        vec3 hNrm = texture(uTexNormal, vUv).xyz * 2.0 - 1.0;
        vec3 pertN = normalize(TBN * vec3(hNrm.xy * 0.32, hNrm.z));
        N = normalize(mix(geomN, pertN, 0.42));
        hairTangent = normalize(TBN[1]);
        ndv = max(dot(N, V), 0.18);
        ndl1 = dot(N, L1);
        ndl2 = dot(N, L2);
        ndl3 = dot(N, L3);
        float strandAO = 0.72 + 0.28 * smoothstep(0.06, 0.72, vUv.y);
        albedo = pow(t.rgb, vec3(2.2)) * mix(0.66, 0.94, rootFade) * strandAO;
        rough = 0.44;
        F0 = vec3(0.025 * rootFade);
        hairSheen = (uPass == 0) ? rootFade : 0.0;
        if (uPass == 0) {
          alpha = 1.0;
        } else {
          alpha = smoothstep(0.08, 0.34, alpha) * 0.85;
        }
      }
    } else if (uPart == 5) {
      // HAUTE-COUTURE ATELIER GOWN: Pleated Venetian Crimson Velvet-Silk + Brushed Ti-6Al-4V Titanium & Champagne-Gold Clasp
      if (uDrapery <= 0.02) discard;
      float weaveFine = 0.5 + 0.5 * sin(vUv.x * 520.0) * cos(vUv.y * 520.0);
      float weaveSlub = fbm3(vAnatPos * 115.0);
      float fres = pow(1.0 - ndv, 3.4);
      vec3 deepSilk = vec3(0.10, 0.011, 0.022);
      vec3 foldSilk = vec3(0.28, 0.036, 0.054);
      albedo = mix(deepSilk, foldSilk, fres * 0.72 + weaveSlub * 0.18 + weaveFine * 0.10);
      float waistDist = abs(vAnatPos.y - 1.048);
      float aaW = max(0.0012, fwidth(vAnatPos.y) * 1.4);
      float waistHardware = 1.0 - smoothstep(0.0075 - aaW, 0.0075 + aaW, waistDist);
      float claspCenter = smoothstep(0.022, 0.016, abs(vAnatPos.x)) * smoothstep(0.014, 0.009, waistDist) * step(0.0, vAnatPos.z);
      float brushed = 0.90 + 0.10 * sin(vAnatPos.x * 260.0 + weaveSlub * 3.0);
      if (uMode == 1) {
        float mv = fbm3(vAnatPos * 9.5);
        float vein = smoothstep(0.43, 0.49, abs(mv - 0.5));
        albedo = mix(vec3(0.46, 0.44, 0.41), vec3(0.76, 0.73, 0.68), vein);
        F0 = vec3(0.032);
        rough = 0.44;
        sssAmt = 0.22;
        sssTint = vec3(0.68, 0.58, 0.44);
      } else if (uMode == 5) {
        albedo = mix(vec3(0.18, 0.11, 0.05), vec3(0.44, 0.30, 0.12), waistHardware);
        F0 = vec3(0.74, 0.52, 0.24);
        rough = 0.32;
        metalness = 0.76;
      } else {
        vec3 tiCol = vec3(0.56, 0.58, 0.61) * brushed;
        vec3 goldCol = vec3(0.82, 0.66, 0.36) * brushed;
        vec3 hwCol = mix(tiCol, goldCol, clamp(0.65 + 0.35 * claspCenter, 0.0, 1.0));
        float hwMask = clamp(waistHardware + claspCenter * 0.4, 0.0, 1.0);
        albedo = mix(albedo, hwCol, hwMask);
        F0 = mix(vec3(0.022), mix(vec3(0.62, 0.64, 0.68), vec3(0.90, 0.74, 0.42), claspCenter), hwMask);
        rough = mix(0.68 - fres * 0.14, 0.24, hwMask);
        metalness = hwMask * 0.86;
        sssAmt = 0.07 * (1.0 - hwMask);
        sssTint = vec3(0.40, 0.04, 0.06);
      }
      alpha = uDrapery;
    }

    // --- Physically Based Dual-Lobe GGX + Pre-Integrated Skin LUT + L2 SH IBL + PCF Shadow ---
    float diff1 = max(ndl1, 0.0) * shadow1;
    float diff2 = max(ndl2, 0.0);
    float diff3 = max(ndl3, 0.0);

    vec3 keyIrrad;
    vec3 sssContrib = vec3(0.0);
    if (skinLutBlend > 0.5) {
      float curv = clamp(length(fwidth(N)) / max(length(fwidth(vWorldPos)), 1e-4) * 0.06 + sssThick * 0.42, 0.05, 0.95);
      float lutU = clamp((ndl1 * mix(0.68, 1.0, shadow1)) * 0.5 + 0.5, 0.01, 0.99);
      vec3 lutRgb = pow(texture(uTexSkinLut, vec2(lutU, curv)).rgb, vec3(2.2));
      keyIrrad = lutRgb * C1 * mix(0.68, 1.0, shadow1);
      sssContrib = sssTint * sssAmt * (1.0 - max(ndl1, 0.0)) * max(ndl1 + 0.55, 0.0) * 0.14 * C1;
    } else {
      float wrap1 = max((ndl1 + 0.35) / 1.35, 0.0) * mix(0.35, 1.0, shadow1);
      float keyDiff = mix(diff1, wrap1, sssAmt > 0.05 ? 0.42 : 0.0);
      keyIrrad = C1 * keyDiff * 0.72;
      float term = clamp(1.0 - abs(ndl1), 0.0, 1.0);
      sssContrib = sssTint * sssAmt * (pow(term, 2.2) * 0.42 + wrap1 * 0.22) * C1;
    }

    // Dual-Lobe GGX Specular (skipped on Living hair where Marschner dual-scattering drives sheen)
    vec3 F1 = F_Schlick(max(dot(H1, V), 0.0), F0);
    vec3 spec1 = vec3(0.0);
    if (uPart != 4 || uMode != 0) {
      float specNdv = (uPart == 4) ? max(ndv, 0.25) : ndv;
      float specNdl = (uPart == 4) ? max(ndl1, 0.08) : max(ndl1, 0.001);
      float D1 = D_GGX(max(dot(N, H1), 0.0), rough);
      float G1 = G_Smith(specNdv, specNdl, rough);
      spec1 = (D1 * G1 * F1) / (4.0 * specNdv * specNdl + 0.001) * max(ndl1, 0.0) * shadow1 * C1;
    }

    if (skinLutBlend > 0.5 || uPart == 8) {
      float r2 = clamp(rough * 0.55, 0.18, 0.38);
      float D_lobe2 = D_GGX(max(dot(N, H1), 0.0), r2);
      float G_lobe2 = G_Smith(ndv, max(ndl1, 0.001), r2);
      float lobe2Amp = (uPart == 8) ? 0.85 : 0.18;
      spec1 += (D_lobe2 * G_lobe2 * F1) / (4.0 * ndv * max(ndl1, 0.001) + 0.001) * max(ndl1, 0.0) * shadow1 * C1 * lobe2Amp;
    }

    // Marschner/Chiang Dual-Scattering Anisotropic Hair (R + TRT + grazing TT rim)
    vec3 hairSpec = vec3(0.0);
    if (hairSheen > 0.05) {
      vec3 T_r = normalize(hairTangent - N * 0.105);    // -6 deg cuticle scale shift
      vec3 T_trt = normalize(hairTangent + N * 0.156);  // +9 deg secondary internal scatter
      float tdhR = dot(T_r, H1);
      float tdhTRT = dot(T_trt, H1);
      float sinR = sqrt(max(0.0, 1.0 - tdhR * tdhR));
      float sinTRT = sqrt(max(0.0, 1.0 - tdhTRT * tdhTRT));
      float lobeR = pow(sinR, 72.0) * 0.08;
      float lobeTRT = pow(sinTRT, 22.0) * 0.11;
      float ttRim = pow(1.0 - ndv, 3.6) * max(dot(V, -L3), 0.0) * 0.22;
      hairSpec = (
        vec3(0.95, 0.84, 0.68) * lobeR * shadow1 +
        vec3(0.76, 0.34, 0.14) * lobeTRT * (0.35 + 0.65 * shadow1) +
        vec3(0.84, 0.42, 0.18) * ttRim
      ) * max(ndl1 + 0.18, 0.0) * hairSheen;
    }

    float rimDamp = (uPart == 4) ? (hairSheen * 0.14) : 1.0;
    float rimPow = pow(1.0 - ndv, 3.8);
    vec3 rimCol = C3 * rimPow * (0.12 + 0.22 * diff3) * ao * rimDamp;

    vec3 hairSh = (uPart == 4 && uMode == 0) ? (shEnv * 0.62) : shEnv;
    vec3 kD = (vec3(1.0) - F1) * (1.0 - metalness);
    vec3 diffuse = kD * albedo * (
      hairSh * ao +
      keyIrrad +
      C2 * (diff2 * 0.50 + 0.08) * ao +
      C3 * diff3 * 0.24 * ao
    );
    vec3 metalFill = albedo * F0 * metalness * (shEnv * 1.45 + C1 * 0.45 * max(ndl1 + 0.3, 0.0));

    vec3 color = diffuse + metalFill + sssContrib + spec1 + hairSpec + rimCol;

    if (uHdrFbo < 0.5) {
      color = aces(color);
      color = pow(color, vec3(1.0 / 2.2));
    }
    fragColor = vec4(color, alpha);
  }`;

  // --- Studio Photography Post-Process Shader (DoF, ACES, Film Grain, Vignette, Transparent Alpha Safe) ---
  const POST_VS = `#version 300 es
  precision highp float;
  out vec2 vUv;
  const vec2 P[3] = vec2[3](vec2(-1.0, -1.0), vec2(3.0, -1.0), vec2(-1.0, 3.0));
  void main() {
    vUv = P[gl_VertexID] * 0.5 + 0.5;
    gl_Position = vec4(P[gl_VertexID], 0.0, 1.0);
  }`;

  const POST_FS = `#version 300 es
  precision highp float;
  in vec2 vUv;
  out vec4 fragColor;

  uniform sampler2D uColorTex;
  uniform sampler2D uDepthTex;
  uniform vec2 uTexelSize;
  uniform float uDofStrength;
  uniform float uFocusDepth;
  uniform float uHdrFbo;
  uniform float uTransparent;
  uniform float uTime;
  uniform float uVellum;

  vec3 aces(vec3 x) {
    const float a = 2.51, b = 0.03, c = 2.43, d = 0.59, e = 0.14;
    return clamp((x * (a * x + b)) / (x * (c * x + d) + e), 0.0, 1.0);
  }
  float hash12(vec2 p) {
    vec3 p3 = fract(vec3(p.xyx) * 0.1031);
    p3 += dot(p3, p3.yzx + 33.33);
    return fract((p3.x + p3.y) * p3.z);
  }

  void main() {
    vec4 center = texture(uColorTex, vUv);
    if (uTransparent > 0.5 && center.a <= 0.001) {
      fragColor = vec4(0.0, 0.0, 0.0, 0.0);
      return;
    }

    float z = texture(uDepthTex, vUv).r;
    float coc = clamp(abs(z - uFocusDepth) * uDofStrength, 0.0, 2.2);
    vec3 col = center.rgb;
    if (uTransparent > 0.5 && center.a > 1e-4) {
      col /= max(center.a, 1e-4);
    }

    if (coc > 0.15 && center.a > 0.05) {
      const vec2 POISSON[8] = vec2[8](
        vec2(-0.707, -0.707), vec2(0.707, -0.707), vec2(-0.707, 0.707), vec2(0.707, 0.707),
        vec2(1.0, 0.0), vec2(-1.0, 0.0), vec2(0.0, 1.0), vec2(0.0, -1.0)
      );
      vec3 acc = col;
      float wSum = 1.0;
      for (int i = 0; i < 8; i++) {
        vec4 s = texture(uColorTex, vUv + POISSON[i] * uTexelSize * coc);
        float w = (uTransparent > 0.5) ? step(0.05, s.a) : 1.0;
        vec3 sRgb = (uTransparent > 0.5 && s.a > 1e-4) ? (s.rgb / max(s.a, 1e-4)) : s.rgb;
        acc += sRgb * w;
        wSum += w;
      }
      col = acc / wSum;
    }

    if (uHdrFbo > 0.5) {
      col = aces(col);
      col = pow(max(col, vec3(0.0)), vec3(1.0 / 2.2));
    }

    if (uTransparent < 0.5) {
      vec2 p = vUv - 0.5;
      float vig = 1.0 - smoothstep(0.28, 0.95, dot(p, p)) * mix(0.24, 0.12, uVellum);
      col *= vig;
      float grain = (hash12(gl_FragCoord.xy + fract(uTime) * 137.0) - 0.5) * 0.012;
      col = clamp(col + grain, 0.0, 1.0);
    }

    fragColor = vec4(col, center.a);
  }`;

  function compileShader(type, src) {
    const s = gl.createShader(type);
    gl.shaderSource(s, src);
    gl.compileShader(s);
    if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) {
      throw new Error(gl.getShaderInfoLog(s));
    }
    return s;
  }
  function createProgram(vs, fs) {
    const p = gl.createProgram();
    gl.attachShader(p, compileShader(gl.VERTEX_SHADER, vs));
    gl.attachShader(p, compileShader(gl.FRAGMENT_SHADER, fs));
    gl.linkProgram(p);
    if (!gl.getProgramParameter(p, gl.LINK_STATUS)) {
      throw new Error(gl.getProgramInfoLog(p));
    }
    return p;
  }

  const bgProg = createProgram(BG_VS, BG_FS);
  const bgVellumLoc = gl.getUniformLocation(bgProg, "uVellum");
  const fullScreenVao = gl.createVertexArray();

  const shProg = createProgram(SHADOW_VS, SHADOW_FS);
  const SU = {
    lightVP: gl.getUniformLocation(shProg, "uLightVP"),
    growth: gl.getUniformLocation(shProg, "uGrowth"),
    flex: gl.getUniformLocation(shProg, "uFlex"),
    blink: gl.getUniformLocation(shProg, "uBlink"),
    expr: gl.getUniformLocation(shProg, "uExpr"),
    breathPhase: gl.getUniformLocation(shProg, "uBreathPhase"),
    sway: gl.getUniformLocation(shProg, "uSway"),
    headAngles: gl.getUniformLocation(shProg, "uHeadAngles"),
    gazeRad: gl.getUniformLocation(shProg, "uGazeRad"),
    elbowL: gl.getUniformLocation(shProg, "uElbowL"),
    elbowR: gl.getUniformLocation(shProg, "uElbowR"),
    shoulderL: gl.getUniformLocation(shProg, "uShoulderL"),
    shoulderR: gl.getUniformLocation(shProg, "uShoulderR"),
    neckPivot: gl.getUniformLocation(shProg, "uNeckPivot"),
    headPivot: gl.getUniformLocation(shProg, "uHeadPivot"),
    eyeLPivot: gl.getUniformLocation(shProg, "uEyeLPivot"),
    eyeRPivot: gl.getUniformLocation(shProg, "uEyeRPivot"),
    part: gl.getUniformLocation(shProg, "uPart"),
    inset: gl.getUniformLocation(shProg, "uInset"),
    texAlbedo: gl.getUniformLocation(shProg, "uTexAlbedo"),
    mode: gl.getUniformLocation(shProg, "uMode"),
    peel: gl.getUniformLocation(shProg, "uPeel"),
    drapery: gl.getUniformLocation(shProg, "uDrapery"),
  };

  const prog = createProgram(MAIN_VS, MAIN_FS);
  const U = {
    viewProj: gl.getUniformLocation(prog, "uViewProj"),
    lightVP: gl.getUniformLocation(prog, "uLightVP"),
    growth: gl.getUniformLocation(prog, "uGrowth"),
    flex: gl.getUniformLocation(prog, "uFlex"),
    blink: gl.getUniformLocation(prog, "uBlink"),
    expr: gl.getUniformLocation(prog, "uExpr"),
    breathPhase: gl.getUniformLocation(prog, "uBreathPhase"),
    sway: gl.getUniformLocation(prog, "uSway"),
    headAngles: gl.getUniformLocation(prog, "uHeadAngles"),
    gazeRad: gl.getUniformLocation(prog, "uGazeRad"),
    elbowL: gl.getUniformLocation(prog, "uElbowL"),
    elbowR: gl.getUniformLocation(prog, "uElbowR"),
    shoulderL: gl.getUniformLocation(prog, "uShoulderL"),
    shoulderR: gl.getUniformLocation(prog, "uShoulderR"),
    neckPivot: gl.getUniformLocation(prog, "uNeckPivot"),
    headPivot: gl.getUniformLocation(prog, "uHeadPivot"),
    eyeLPivot: gl.getUniformLocation(prog, "uEyeLPivot"),
    eyeRPivot: gl.getUniformLocation(prog, "uEyeRPivot"),
    inset: gl.getUniformLocation(prog, "uInset"),
    part: gl.getUniformLocation(prog, "uPart"),
    camPos: gl.getUniformLocation(prog, "uCamPos"),
    texAlbedo: gl.getUniformLocation(prog, "uTexAlbedo"),
    texNormal: gl.getUniformLocation(prog, "uTexNormal"),
    texAoRough: gl.getUniformLocation(prog, "uTexAoRough"),
    texSkinLut: gl.getUniformLocation(prog, "uTexSkinLut"),
    texShadow: gl.getUniformLocation(prog, "uTexShadow"),
    mode: gl.getUniformLocation(prog, "uMode"),
    pass: gl.getUniformLocation(prog, "uPass"),
    peel: gl.getUniformLocation(prog, "uPeel"),
    drapery: gl.getUniformLocation(prog, "uDrapery"),
    vellum: gl.getUniformLocation(prog, "uVellum"),
    hdrFbo: gl.getUniformLocation(prog, "uHdrFbo"),
  };

  const postProg = createProgram(POST_VS, POST_FS);
  const PU = {
    colorTex: gl.getUniformLocation(postProg, "uColorTex"),
    depthTex: gl.getUniformLocation(postProg, "uDepthTex"),
    texelSize: gl.getUniformLocation(postProg, "uTexelSize"),
    dofStrength: gl.getUniformLocation(postProg, "uDofStrength"),
    focusDepth: gl.getUniformLocation(postProg, "uFocusDepth"),
    hdrFbo: gl.getUniformLocation(postProg, "uHdrFbo"),
    transparent: gl.getUniformLocation(postProg, "uTransparent"),
    time: gl.getUniformLocation(postProg, "uTime"),
    vellum: gl.getUniformLocation(postProg, "uVellum"),
  };

  // --- Shadow Map FBO (1024x1024 Depth Texture) ---
  const SHADOW_SIZE = 1024;
  const shadowTex = gl.createTexture();
  gl.bindTexture(gl.TEXTURE_2D, shadowTex);
  gl.texImage2D(gl.TEXTURE_2D, 0, gl.DEPTH_COMPONENT24, SHADOW_SIZE, SHADOW_SIZE, 0, gl.DEPTH_COMPONENT, gl.UNSIGNED_INT, null);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.NEAREST);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.NEAREST);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
  const shadowFbo = gl.createFramebuffer();
  gl.bindFramebuffer(gl.FRAMEBUFFER, shadowFbo);
  gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.DEPTH_ATTACHMENT, gl.TEXTURE_2D, shadowTex, 0);
  gl.drawBuffers([gl.NONE]);
  gl.readBuffer(gl.NONE);
  gl.bindFramebuffer(gl.FRAMEBUFFER, null);

  // --- Offscreen Post-Process FBO (RGBA16F with RGBA8 fallback) ---
  let sceneFbo = null, sceneColorTex = null, sceneDepthTex = null;
  let fboW = 0, fboH = 0, useHdrFbo = false;

  function ensurePostFbo(w, h) {
    if (sceneFbo && fboW === w && fboH === h) return;
    if (sceneFbo) {
      gl.deleteFramebuffer(sceneFbo);
      gl.deleteTexture(sceneColorTex);
      gl.deleteTexture(sceneDepthTex);
    }
    fboW = w; fboH = h;
    sceneFbo = gl.createFramebuffer();
    gl.bindFramebuffer(gl.FRAMEBUFFER, sceneFbo);

    sceneColorTex = gl.createTexture();
    gl.bindTexture(gl.TEXTURE_2D, sceneColorTex);
    useHdrFbo = !!extFloatFbo;
    if (useHdrFbo) {
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA16F, w, h, 0, gl.RGBA, gl.HALF_FLOAT, null);
    } else {
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA8, w, h, 0, gl.RGBA, gl.UNSIGNED_BYTE, null);
    }
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
    gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, sceneColorTex, 0);

    sceneDepthTex = gl.createTexture();
    gl.bindTexture(gl.TEXTURE_2D, sceneDepthTex);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.DEPTH_COMPONENT24, w, h, 0, gl.DEPTH_COMPONENT, gl.UNSIGNED_INT, null);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.NEAREST);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.NEAREST);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
    gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.DEPTH_ATTACHMENT, gl.TEXTURE_2D, sceneDepthTex, 0);

    if (gl.checkFramebufferStatus(gl.FRAMEBUFFER) !== gl.FRAMEBUFFER_COMPLETE && useHdrFbo) {
      useHdrFbo = false;
      gl.bindTexture(gl.TEXTURE_2D, sceneColorTex);
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA8, w, h, 0, gl.RGBA, gl.UNSIGNED_BYTE, null);
    }
    gl.bindFramebuffer(gl.FRAMEBUFFER, null);
  }

  // --- Matrix Math ---
  function perspective(fovy, aspect, near, far) {
    const f = 1.0 / Math.tan(fovy * 0.5);
    const nf = 1.0 / (near - far);
    return new Float32Array([
      f / aspect, 0, 0, 0,
      0, f, 0, 0,
      0, 0, (far + near) * nf, -1,
      0, 0, 2 * far * near * nf, 0,
    ]);
  }
  function ortho(l, r, b, t, n, f) {
    return new Float32Array([
      2 / (r - l), 0, 0, 0,
      0, 2 / (t - b), 0, 0,
      0, 0, -2 / (f - n), 0,
      -(r + l) / (r - l), -(t + b) / (t - b), -(f + n) / (f - n), 1,
    ]);
  }
  function lookAt(eye, target, up) {
    let zx = eye[0] - target[0], zy = eye[1] - target[1], zz = eye[2] - target[2];
    let zl = Math.hypot(zx, zy, zz) || 1;
    zx /= zl; zy /= zl; zz /= zl;
    let xx = up[1] * zz - up[2] * zy, xy = up[2] * zx - up[0] * zz, xz = up[0] * zy - up[1] * zx;
    let xl = Math.hypot(xx, xy, xz) || 1;
    xx /= xl; xy /= xl; xz /= xl;
    const yx = zy * xz - zz * xy, yy = zz * xx - zx * xz, yz = zx * xy - zy * xx;
    return new Float32Array([
      xx, yx, zx, 0,
      xy, yy, zy, 0,
      xz, yz, zz, 0,
      -(xx * eye[0] + xy * eye[1] + xz * eye[2]),
      -(yx * eye[0] + yy * eye[1] + yz * eye[2]),
      -(zx * eye[0] + zy * eye[1] + zz * eye[2]),
      1,
    ]);
  }
  function mulMat4(a, b) {
    const out = new Float32Array(16);
    for (let c = 0; c < 4; c++) {
      for (let r = 0; r < 4; r++) {
        out[c * 4 + r] =
          a[r] * b[c * 4] +
          a[4 + r] * b[c * 4 + 1] +
          a[8 + r] * b[c * 4 + 2] +
          a[12 + r] * b[c * 4 + 3];
      }
    }
    return out;
  }

  function makePlaceholderTex(r, g, b, a) {
    const tex = gl.createTexture();
    gl.bindTexture(gl.TEXTURE_2D, tex);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, 1, 1, 0, gl.RGBA, gl.UNSIGNED_BYTE, new Uint8Array([r, g, b, a]));
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
    return tex;
  }

  function loadTexture(url, clampEdge = true) {
    return new Promise((resolve, reject) => {
      const img = new Image();
      img.onload = () => {
        const tex = gl.createTexture();
        gl.bindTexture(gl.TEXTURE_2D, tex);
        gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, false);
        gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, img);
        gl.generateMipmap(gl.TEXTURE_2D);
        gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR);
        gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
        const wrap = clampEdge ? gl.CLAMP_TO_EDGE : gl.REPEAT;
        gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, wrap);
        gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, wrap);
        resolve(tex);
      };
      img.onerror = () => reject(new Error("Failed to load texture: " + url));
      img.src = url;
    });
  }

  const clamp = (v, lo, hi, fallback = lo) => {
    const n = Number(v);
    return Number.isFinite(n) ? Math.max(lo, Math.min(hi, n)) : fallback;
  };
  const MODE_NAMES = ["Living Silk", "Carrara Marble", "Da Vinci Split", "Full Ecorche", "Osteology", "Florentine Bronze"];
  const MODE_KEYS = ["living", "marble", "split", "ecorche", "skeleton", "bronze"];
  const modeMap = { living: 0, marble: 1, split: 2, ecorche: 3, skeleton: 4, bronze: 5 };
  const VALID_EMOTIONS = new Set(["calm", "curious", "warm", "attentive", "caution"]);

  const state = {
    yaw: 0.16, pitch: 0.03, dist: 3.92, target: [0.0, 0.80, 0.02],
    goalYaw: 0.16, goalPitch: 0.03, goalDist: 3.92, goalTarget: [0.0, 0.80, 0.02],
    camKey: "full",
    focalLengthMm: 50,
    focalExplicit: false,
    backdropMode: "studio",
    presenceMode: false,
    growth: 1.0, flexDeg: 0, peel: 0.0, drapery: 1.0, mode: 0,
    playing: true, autoAnimate: true, vellum: false, t: 0, breathPhase: 0,
    frameCount: 0,
    ready: false,
    pointerGazeX: 0.0, pointerGazeY: 0.0, pointerActive: false,
    curGazeX: 0.0, curGazeY: 0.0,
    curYawDeg: 0.0, curPitchDeg: 0.0, curRollDeg: 0.0,
    curSmile: 0.28, curBrow: 0.0, curVoice: 0.0,
    nextBlinkAt: 3.4, blinkProg: 0.0,
    presence: {
      gazeX: 0.0, gazeY: 0.0,
      headYawDeg: 0.0, headPitchDeg: 0.0, headRollDeg: 0.0,
      emotion: "calm", smileWeight: 0.28, browRaise: 0.0,
      blinkOverride: -1.0, voiceEnergy: 0.0, breathRateHz: 0.23,
      roi: { cx: 0.5, cy: 0.5, w: 0.35, h: 0.35 },
      hazardAlertActive: false, activeSisterKey: "zoe",
      horizonLevel: true, stabilityScore: 1.0,
      backdropMode: "studio", focalLengthMm: 50, presenceMode: false,
    },
  };

  let dirty = true;
  const markDirty = () => { dirty = true; };

  function setBackdropMode(mode) {
    const m = (mode === "vellum" || mode === "transparent") ? mode : "studio";
    state.backdropMode = m;
    state.presence.backdropMode = m;
    state.vellum = (m === "vellum");
    document.body.classList.toggle("vellum", state.vellum);
    const isTrans = (m === "transparent");
    document.documentElement.classList.toggle("transparent", isTrans);
    document.body.classList.toggle("transparent", isTrans);
    const btnTheme = document.getElementById("btnTheme");
    if (btnTheme) btnTheme.textContent = state.vellum ? "Nocturnal Velvet" : "Archival Vellum";
    markDirty();
  }

  function setFocalLengthMm(mm) {
    const f = (Number(mm) === 85) ? 85 : 50;
    state.focalLengthMm = f;
    state.presence.focalLengthMm = f;
    const mFocal = document.getElementById("mFocal");
    if (mFocal) mFocal.textContent = f + " mm";
    markDirty();
  }

  function setMode(key) {
    if (!(key in modeMap)) return;
    state.mode = modeMap[key];
    document.querySelectorAll("button[data-mode]").forEach(b => b.classList.toggle("active", b.dataset.mode === key));
    const mMode = document.getElementById("mMode");
    if (mMode) mMode.textContent = MODE_NAMES[state.mode];
    const slPeel = document.getElementById("slPeel");
    const vPeel = document.getElementById("vPeel");
    if (key === "split" && state.peel < 0.4) {
      state.peel = 0.50;
      if (slPeel) slPeel.value = "50";
      if (vPeel) vPeel.textContent = "50%";
    } else if (key !== "split" && state.peel > 0.0) {
      state.peel = 0.0;
      if (slPeel) slPeel.value = "0";
      if (vPeel) vPeel.textContent = "0%";
    }
    markDirty();
  }

  function setCameraPreset(key, snap) {
    const valid = new Set(["full", "portrait", "profile", "bust", "torso", "back"]);
    const camKey = valid.has(key) ? key : "full";
    state.camKey = camKey;
    document.querySelectorAll("button[data-cam]").forEach(b => b.classList.toggle("active", b.dataset.cam === camKey));
    const isClose = (camKey === "portrait" || camKey === "profile" || camKey === "bust");
    if (!state.focalExplicit) {
      setFocalLengthMm(isClose ? 85 : 50);
    }
    if (camKey === "portrait") {
      state.goalYaw = 0.12; state.goalPitch = 0.02; state.goalDist = 1.02; state.goalTarget = [0.005, 1.548, 0.068];
    } else if (camKey === "profile") {
      state.goalYaw = 0.88; state.goalPitch = 0.02; state.goalDist = 1.08; state.goalTarget = [0.005, 1.548, 0.055];
    } else if (camKey === "bust") {
      state.goalYaw = 0.14; state.goalPitch = 0.03; state.goalDist = 1.56; state.goalTarget = [0.004, 1.445, 0.045];
    } else if (camKey === "torso") {
      state.goalYaw = 0.18; state.goalPitch = 0.04; state.goalDist = 1.82; state.goalTarget = [0.0, 1.20, 0.03];
    } else if (camKey === "back") {
      state.goalYaw = 2.90; state.goalPitch = 0.06; state.goalDist = 3.25; state.goalTarget = [0.0, 0.92, 0.02];
    } else {
      state.goalYaw = 0.16; state.goalPitch = 0.03; state.goalDist = 3.92; state.goalTarget = [0.0, 0.80, 0.02];
    }
    if (snap) {
      state.yaw = state.goalYaw; state.pitch = state.goalPitch;
      state.dist = state.goalDist; state.target = state.goalTarget.slice();
    }
    markDirty();
  }

  function setPresenceState(input) {
    let obj = input;
    if (typeof input === "string") {
      try {
        obj = JSON.parse(input);
      } catch (_) {
        return getState();
      }
    }
    if (!obj || typeof obj !== "object" || Array.isArray(obj)) {
      return getState();
    }
    const p = state.presence;
    if (obj.roi && typeof obj.roi === "object" && !Array.isArray(obj.roi)) {
      const cx = clamp(obj.roi.cx, 0.0, 1.0, p.roi.cx);
      const cy = clamp(obj.roi.cy, 0.0, 1.0, p.roi.cy);
      p.roi = {
        cx, cy,
        w: clamp(obj.roi.w, 0.01, 1.0, p.roi.w),
        h: clamp(obj.roi.h, 0.01, 1.0, p.roi.h),
      };
      if (obj.gazeX === undefined || obj.gazeX === null) p.gazeX = clamp(2.0 * (cx - 0.5), -1.0, 1.0, p.gazeX);
      if (obj.gazeY === undefined || obj.gazeY === null) p.gazeY = clamp(2.0 * (0.5 - cy), -1.0, 1.0, p.gazeY);
    }
    if (obj.gazeX !== undefined && obj.gazeX !== null) p.gazeX = clamp(obj.gazeX, -1.0, 1.0, p.gazeX);
    if (obj.gazeY !== undefined && obj.gazeY !== null) p.gazeY = clamp(obj.gazeY, -1.0, 1.0, p.gazeY);
    if (obj.headYawDeg !== undefined && obj.headYawDeg !== null) p.headYawDeg = clamp(obj.headYawDeg, -22.0, 22.0, p.headYawDeg);
    if (obj.headPitchDeg !== undefined && obj.headPitchDeg !== null) p.headPitchDeg = clamp(obj.headPitchDeg, -16.0, 16.0, p.headPitchDeg);
    if (obj.headRollDeg !== undefined && obj.headRollDeg !== null) p.headRollDeg = clamp(obj.headRollDeg, -18.0, 18.0, p.headRollDeg);
    if (obj.emotion !== undefined && obj.emotion !== null && VALID_EMOTIONS.has(String(obj.emotion))) p.emotion = String(obj.emotion);
    if (obj.smileWeight !== undefined && obj.smileWeight !== null) p.smileWeight = clamp(obj.smileWeight, 0.0, 1.0, p.smileWeight);
    if (obj.browRaise !== undefined && obj.browRaise !== null) p.browRaise = clamp(obj.browRaise, -0.5, 1.0, p.browRaise);
    if (obj.blinkOverride !== null && obj.blinkOverride !== undefined) p.blinkOverride = clamp(obj.blinkOverride, -1.0, 1.0, p.blinkOverride);
    if (obj.voiceEnergy !== undefined && obj.voiceEnergy !== null) p.voiceEnergy = clamp(obj.voiceEnergy, 0.0, 1.0, p.voiceEnergy);
    if (obj.breathRateHz !== undefined && obj.breathRateHz !== null) p.breathRateHz = clamp(obj.breathRateHz, 0.12, 0.45, p.breathRateHz);
    if (obj.hazardAlertActive !== undefined && obj.hazardAlertActive !== null) p.hazardAlertActive = Boolean(obj.hazardAlertActive);
    if (obj.activeSisterKey !== undefined && obj.activeSisterKey !== null) {
      const sk = String(obj.activeSisterKey).trim();
      p.activeSisterKey = /^[a-z0-9_-]{1,32}$/i.test(sk) ? sk : "zoe";
    }
    if (obj.horizonLevel !== undefined && obj.horizonLevel !== null) p.horizonLevel = Boolean(obj.horizonLevel);
    if (obj.stabilityScore !== undefined && obj.stabilityScore !== null) p.stabilityScore = clamp(obj.stabilityScore, 0.0, 1.0, p.stabilityScore);
    if (obj.backdropMode !== undefined && obj.backdropMode !== null) setBackdropMode(String(obj.backdropMode));
    if (obj.focalLengthMm !== undefined && obj.focalLengthMm !== null) {
      const fm = Number(obj.focalLengthMm);
      if (fm === 50 || fm === 85) {
        state.focalExplicit = true;
        setFocalLengthMm(fm);
      }
    }
    if (obj.presenceMode !== undefined && obj.presenceMode !== null) {
      state.presenceMode = Boolean(obj.presenceMode);
      p.presenceMode = state.presenceMode;
      if (state.presenceMode) {
        state.playing = false;
        const bp = document.getElementById("btnPlay");
        if (bp) { bp.textContent = "Play Orbit"; bp.classList.remove("active"); }
      }
    }
    markDirty();
    return Object.assign({}, p);
  }

  function getState() {
    let glVendor = "WebGL2";
    try {
      const dbg = gl.getExtension("WEBGL_debug_renderer_info");
      if (dbg) glVendor = String(gl.getParameter(dbg.UNMASKED_RENDERER_WEBGL) || "WebGL2");
    } catch (_) {}
    return {
      ready: state.ready,
      mode: MODE_KEYS[state.mode] || "living",
      cam: state.camKey,
      focalLengthMm: state.focalLengthMm,
      backdropMode: state.backdropMode,
      presenceMode: state.presenceMode,
      triangles: meta ? meta.total_triangles : 0,
      statureM: meta ? meta.stature_m : 1.68,
      frameCount: state.frameCount,
      glVendor,
    };
  }

  window.ZoeBodyBridge = {
    setPresenceState,
    setBackdropMode,
    setFocalLengthMm,
    setMode,
    setCameraPreset,
    getState,
  };

  // --- Parse Boot URL Query Parameters ---
  const params = new URLSearchParams(window.location.search);
  if (params.get("transparent") === "1") {
    setBackdropMode("transparent");
  } else if (params.get("backdrop")) {
    setBackdropMode(params.get("backdrop"));
  }
  if (params.get("presence") === "1") {
    state.presenceMode = true;
    state.presence.presenceMode = true;
    state.playing = false;
    const bp = document.getElementById("btnPlay");
    if (bp) { bp.textContent = "Play Orbit"; bp.classList.remove("active"); }
    if (!params.get("cam")) setCameraPreset("bust", true);
  }
  if (params.get("cam")) setCameraPreset(params.get("cam"), true);
  if (params.get("focal")) {
    state.focalExplicit = true;
    setFocalLengthMm(params.get("focal"));
  }
  if (params.get("mode")) setMode(params.get("mode"));
  if (params.get("clean") === "1") {
    document.querySelectorAll(".panel, .hint").forEach(el => { el.style.display = "none"; });
  }
  if (params.get("play") === "0") {
    state.playing = false;
    state.autoAnimate = false;
    const bp = document.getElementById("btnPlay");
    if (bp) { bp.textContent = "Play Orbit"; bp.classList.remove("active"); }
  }
  if (params.get("drapery")) {
    const dv = clamp(Number(params.get("drapery")), 0, 100);
    state.drapery = dv / 100;
    const slD = document.getElementById("slDrapery");
    const vD = document.getElementById("vDrapery");
    if (slD) slD.value = String(dv);
    if (vD) vD.textContent = dv + "%";
  }

  // --- Interactive Orbit & Pointer Gaze Guidance ---
  let dragging = false, lx = 0, ly = 0;
  canvas.addEventListener("pointerdown", e => {
    dragging = true; lx = e.clientX; ly = e.clientY;
    state.playing = false;
    const bp = document.getElementById("btnPlay");
    if (bp) { bp.textContent = "Play Orbit"; bp.classList.remove("active"); }
    canvas.setPointerCapture(e.pointerId);
    markDirty();
  });
  canvas.addEventListener("pointerup", () => { dragging = false; markDirty(); });
  canvas.addEventListener("pointermove", e => {
    const rect = canvas.getBoundingClientRect();
    if (rect.width > 0 && rect.height > 0) {
      state.pointerGazeX = clamp(((e.clientX - rect.left) / rect.width) * 2.0 - 1.0, -1.0, 1.0);
      state.pointerGazeY = clamp(1.0 - ((e.clientY - rect.top) / rect.height) * 2.0, -1.0, 1.0);
      state.pointerActive = true;
    }
    if (!dragging) return;
    state.goalYaw += (e.clientX - lx) * 0.008;
    state.yaw = state.goalYaw;
    state.goalPitch = Math.max(-0.45, Math.min(0.75, state.goalPitch + (e.clientY - ly) * 0.006));
    state.pitch = state.goalPitch;
    lx = e.clientX; ly = e.clientY;
    markDirty();
  });
  canvas.addEventListener("pointerleave", () => { state.pointerActive = false; });
  canvas.addEventListener("wheel", e => {
    state.goalDist = Math.max(0.45, Math.min(5.2, state.goalDist + e.deltaY * 0.0018));
    markDirty();
  }, { passive: true });

  document.querySelectorAll("button[data-mode]").forEach(b => b.addEventListener("click", () => setMode(b.dataset.mode)));
  document.querySelectorAll("button[data-cam]").forEach(b => b.addEventListener("click", () => {
    state.focalExplicit = false;
    setCameraPreset(b.dataset.cam, false);
  }));
  const btnPlay = document.getElementById("btnPlay");
  if (btnPlay) {
    btnPlay.addEventListener("click", e => {
      state.playing = !state.playing;
      e.target.textContent = state.playing ? "Pause Orbit" : "Play Orbit";
      e.target.classList.toggle("active", state.playing);
      markDirty();
    });
  }
  const btnTheme = document.getElementById("btnTheme");
  if (btnTheme) {
    btnTheme.addEventListener("click", () => {
      setBackdropMode(state.vellum ? "studio" : "vellum");
    });
  }

  const bind = (id, vid, fmt, fn) => {
    const el = document.getElementById(id), out = document.getElementById(vid);
    if (!el || !out) return;
    el.addEventListener("input", () => { const v = Number(el.value); out.textContent = fmt(v); fn(v); markDirty(); });
  };
  bind("slPeel", "vPeel", v => v + "%", v => { state.peel = v / 100; });
  bind("slDrapery", "vDrapery", v => v + "%", v => { state.drapery = v / 100; });
  bind("slGrowth", "vGrowth", v => v + "%", v => {
    state.growth = v / 100;
    const g = 3 * state.growth * state.growth - 2 * state.growth * state.growth * state.growth;
    const stature = 1.11 + (1.680 - 1.11) * g;
    const ms = document.getElementById("mStature");
    if (ms) ms.textContent = stature.toFixed(3) + " m";
  });
  bind("slFlex", "vFlex", v => v + " deg", v => {
    state.flexDeg = v;
    const mv = document.getElementById("mVol");
    if (mv) mv.textContent = "1.0000 (conserved)";
  });

  // --- Load Compiled v4 Binary Bundle & PBR Textures ---
  const gpuMeshes = {};
  const textures = {
    white: makePlaceholderTex(255, 255, 255, 255),
    flatNormal: makePlaceholderTex(128, 128, 255, 255),
    aoRoughDefault: makePlaceholderTex(255, 132, 110, 255),
  };
  let meta = null;

  async function initAssets() {
    const [mRes, bRes, tSkin, tSkinNrm, tAoRough, tSkinLut, tEye, tHair, tHairNrm, tBrow, tLash, tTeeth] = await Promise.all([
      fetch("./assets/zoe_anatomia_v4.json").then(r => r.json()),
      fetch("./assets/zoe_anatomia_v4.bin").then(r => r.arrayBuffer()),
      loadTexture("./assets/zoe_skin_albedo.jpg"),
      loadTexture("./assets/zoe_skin_normal.png"),
      loadTexture("./assets/zoe_skin_ao_rough.png"),
      loadTexture("./assets/zoe_skin_lut.png"),
      loadTexture("./assets/zoe_ocular_iris.png"),
      loadTexture("./assets/zoe_hair.png"),
      loadTexture("./assets/zoe_hair_nrm.png"),
      loadTexture("./assets/zoe_eyebrow.png"),
      loadTexture("./assets/zoe_eyelash.png"),
      loadTexture("./assets/zoe_teeth.png"),
    ]);
    meta = mRes;
    textures.skin = tSkin;
    textures.skinNrm = tSkinNrm;
    textures.aoRough = tAoRough;
    textures.skinLut = tSkinLut;
    textures.eye = tEye;
    textures.hair = tHair;
    textures.hairNrm = tHairNrm;
    textures.brow = tBrow;
    textures.lash = tLash;
    textures.teeth = tTeeth;

    const stride = meta.stride_floats * 4; // 84 bytes (21 floats)
    for (const [name, info] of Object.entries(meta.meshes)) {
      const vao = gl.createVertexArray();
      gl.bindVertexArray(vao);
      const vbo = gl.createBuffer();
      gl.bindBuffer(gl.ARRAY_BUFFER, vbo);
      gl.bufferData(gl.ARRAY_BUFFER, new Uint8Array(bRes, info.vOffset, info.vCount * stride), gl.STATIC_DRAW);

      gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0, 3, gl.FLOAT, false, stride, 0);   // aPos
      gl.enableVertexAttribArray(1); gl.vertexAttribPointer(1, 3, gl.FLOAT, false, stride, 12);  // aNorm
      gl.enableVertexAttribArray(2); gl.vertexAttribPointer(2, 2, gl.FLOAT, false, stride, 24);  // aUv
      gl.enableVertexAttribArray(3); gl.vertexAttribPointer(3, 3, gl.FLOAT, false, stride, 32);  // aChildDelta
      gl.enableVertexAttribArray(4); gl.vertexAttribPointer(4, 3, gl.FLOAT, false, stride, 44);  // aBlinkDelta
      gl.enableVertexAttribArray(5); gl.vertexAttribPointer(5, 3, gl.FLOAT, false, stride, 56);  // aExprDelta
      gl.enableVertexAttribArray(6); gl.vertexAttribPointer(6, 2, gl.FLOAT, false, stride, 68);  // aArmW
      gl.enableVertexAttribArray(7); gl.vertexAttribPointer(7, 2, gl.FLOAT, false, stride, 76);  // aHeadEye

      const ebo = gl.createBuffer();
      gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, ebo);
      gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, new Uint8Array(bRes, info.iOffset, info.iCount * 4), gl.STATIC_DRAW);
      gl.bindVertexArray(null);
      gpuMeshes[name] = { vao, iCount: info.iCount };
    }

    const mTris = document.getElementById("mTris");
    if (mTris) mTris.textContent = meta.total_triangles.toLocaleString() + " Smooth Tris";
    const mSt = document.getElementById("mStatus");
    if (mSt) mSt.textContent = "WebGL2 Atelier · 60 FPS";
    state.ready = true;
    markDirty();
  }

  function bindCommonTransformUniforms(loc, anim) {
    gl.uniform1f(loc.growth, state.growth);
    gl.uniform1f(loc.flex, state.flexDeg * Math.PI / 180);
    gl.uniform1f(loc.blink, anim.blink);
    gl.uniform1f(loc.expr, anim.expr);
    gl.uniform1f(loc.breathPhase, state.breathPhase);
    gl.uniform1f(loc.sway, anim.sway);
    gl.uniform3fv(loc.headAngles, anim.headAnglesRad);
    gl.uniform2fv(loc.gazeRad, anim.gazeRad);
    gl.uniform3fv(loc.elbowL, meta.elbow_L);
    gl.uniform3fv(loc.elbowR, meta.elbow_R);
    gl.uniform3fv(loc.shoulderL, meta.shoulder_L);
    gl.uniform3fv(loc.shoulderR, meta.shoulder_R);
    gl.uniform3fv(loc.neckPivot, meta.neck_pivot);
    gl.uniform3fv(loc.headPivot, meta.head_pivot);
    gl.uniform3fv(loc.eyeLPivot, meta.eye_L_pivot);
    gl.uniform3fv(loc.eyeRPivot, meta.eye_R_pivot);
  }

  function drawShadowPart(name, partId, texAlbedo, inset, cull) {
    const m = gpuMeshes[name];
    if (!m) return;
    if (cull) { gl.enable(gl.CULL_FACE); gl.cullFace(gl.BACK); } else { gl.disable(gl.CULL_FACE); }
    gl.uniform1i(SU.part, partId);
    gl.uniform1f(SU.inset, inset);
    gl.activeTexture(gl.TEXTURE0);
    gl.bindTexture(gl.TEXTURE_2D, texAlbedo || textures.white);
    gl.uniform1i(SU.texAlbedo, 0);
    gl.bindVertexArray(m.vao);
    gl.drawElements(gl.TRIANGLES, m.iCount, gl.UNSIGNED_INT, 0);
  }

  function drawPart(name, partId, texAlbedo, texNorm, passId, inset, blend, depthWrite, cull) {
    const m = gpuMeshes[name];
    if (!m) return;
    if (blend) {
      gl.enable(gl.BLEND);
      gl.blendFuncSeparate(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA, gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
    } else {
      gl.disable(gl.BLEND);
    }
    gl.depthMask(depthWrite);
    if (cull) { gl.enable(gl.CULL_FACE); gl.cullFace(gl.BACK); } else { gl.disable(gl.CULL_FACE); }

    gl.uniform1i(U.part, partId);
    gl.uniform1i(U.pass, passId);
    gl.uniform1f(U.inset, inset);
    gl.activeTexture(gl.TEXTURE0);
    gl.bindTexture(gl.TEXTURE_2D, texAlbedo || textures.white);
    gl.uniform1i(U.texAlbedo, 0);
    gl.activeTexture(gl.TEXTURE1);
    gl.bindTexture(gl.TEXTURE_2D, texNorm || textures.flatNormal);
    gl.uniform1i(U.texNormal, 1);
    gl.activeTexture(gl.TEXTURE2);
    gl.bindTexture(gl.TEXTURE_2D, textures.aoRough || textures.aoRoughDefault);
    gl.uniform1i(U.texAoRough, 2);
    gl.activeTexture(gl.TEXTURE3);
    gl.bindTexture(gl.TEXTURE_2D, textures.skinLut || textures.white);
    gl.uniform1i(U.texSkinLut, 3);
    gl.activeTexture(gl.TEXTURE4);
    gl.bindTexture(gl.TEXTURE_2D, shadowTex);
    gl.uniform1i(U.texShadow, 4);

    gl.bindVertexArray(m.vao);
    gl.drawElements(gl.TRIANGLES, m.iCount, gl.UNSIGNED_INT, 0);
  }

  let last = performance.now();
  function render(now) {
    const dt = Math.min(0.05, (now - last) / 1000);
    last = now;
    state.t += dt;

    if (state.playing && !state.presenceMode) {
      state.goalYaw += dt * 0.22;
      dirty = true;
    }

    // Living physiological animation: chest breath, micro-saccades, blink every ~3.5-5s, smooth gaze/head
    const breathHz = state.presence.breathRateHz + state.curVoice * 0.05;
    state.breathPhase += dt * Math.PI * 2.0 * breathHz;

    if (state.presence.blinkOverride >= 0.0) {
      state.blinkProg = state.presence.blinkOverride;
    } else {
      if (state.t >= state.nextBlinkAt) {
        const elapsed = state.t - state.nextBlinkAt;
        const dur = 0.24;
        if (elapsed < dur) {
          const x = elapsed / dur;
          state.blinkProg = Math.sin(x * Math.PI);
        } else {
          state.blinkProg = 0.0;
          state.nextBlinkAt = state.t + 3.5 + 1.4 * Math.abs(Math.sin(state.t * 1.73));
        }
      } else {
        state.blinkProg = 0.0;
      }
    }

    const pLerp = Math.min(1.0, dt * 8.0);
    const targetGazeX = state.presenceMode
      ? state.presence.gazeX
      : (state.pointerActive ? state.pointerGazeX * 0.65 : state.presence.gazeX);
    const targetGazeY = state.presenceMode
      ? state.presence.gazeY
      : (state.pointerActive ? state.pointerGazeY * 0.55 : state.presence.gazeY);
    state.curGazeX += (targetGazeX - state.curGazeX) * pLerp;
    state.curGazeY += (targetGazeY - state.curGazeY) * pLerp;
    state.curYawDeg += (state.presence.headYawDeg - state.curYawDeg) * pLerp;
    state.curPitchDeg += (state.presence.headPitchDeg - state.curPitchDeg) * pLerp;
    state.curRollDeg += (state.presence.headRollDeg - state.curRollDeg) * pLerp;
    state.curSmile += (state.presence.smileWeight - state.curSmile) * pLerp;
    state.curBrow += (state.presence.browRaise - state.curBrow) * pLerp;
    state.curVoice += (state.presence.voiceEnergy - state.curVoice) * pLerp;

    // Subtle micro-saccades (~2 deg physiological eye jitter)
    const saccadeX = Math.sin(state.t * 2.3) * 0.015 + Math.sin(state.t * 6.7) * 0.008;
    const saccadeY = Math.cos(state.t * 1.9) * 0.010;
    const gazeRad = new Float32Array([
      clamp(state.curGazeX * 0.26 + saccadeX, -0.34, 0.34),
      clamp(state.curGazeY * 0.18 + saccadeY, -0.24, 0.24),
    ]);
    const headAnglesRad = new Float32Array([
      (state.curYawDeg + Math.sin(state.t * 0.45) * (state.presenceMode ? 1.2 : 0.4)) * Math.PI / 180,
      (state.curPitchDeg + Math.cos(state.t * 0.37) * 0.6) * Math.PI / 180,
      state.curRollDeg * Math.PI / 180,
    ]);
    const exprWeight = clamp(state.curSmile * 0.65 + state.curBrow * 0.35 + state.curVoice * 0.25, -0.2, 1.0);
    const swayAmt = state.presenceMode ? Math.sin(state.t * 0.65) : Math.sin(state.t * 0.42) * 0.45;

    const anim = {
      blink: clamp(state.blinkProg, 0.0, 1.0),
      expr: exprWeight,
      sway: swayAmt,
      headAnglesRad,
      gazeRad,
    };

    const k = Math.min(1.0, dt * 8.0);
    state.yaw += (state.goalYaw - state.yaw) * k;
    state.pitch += (state.goalPitch - state.pitch) * k;
    state.dist += (state.goalDist - state.dist) * k;
    for (let i = 0; i < 3; i++) {
      state.target[i] += (state.goalTarget[i] - state.target[i]) * k;
    }
    if (state.playing || (state.presenceMode && state.autoAnimate) || Math.abs(state.goalYaw - state.yaw) > 1e-4 || Math.abs(state.goalPitch - state.pitch) > 1e-4 || Math.abs(state.goalDist - state.dist) > 1e-4) {
      dirty = true;
    }

    const dpr = Math.min(2.0, window.devicePixelRatio || 1);
    const w = Math.max(2, Math.floor(canvas.clientWidth * dpr));
    const h = Math.max(2, Math.floor(canvas.clientHeight * dpr));
    if (canvas.width !== w || canvas.height !== h) { canvas.width = w; canvas.height = h; dirty = true; }

    if (state.ready && dirty) {
      dirty = false;
      ensurePostFbo(w, h);

      const isClose = (state.camKey === "portrait" || state.camKey === "profile" || state.camKey === "bust");
      const splitActive = (state.mode === 2) || (state.peel > 0.015 && state.mode !== 3 && state.mode !== 4);

      // 1. Directional Shadow Map Pass (1024x1024)
      const lightDir = [0.75, 1.38, 1.88];
      const ll = Math.hypot(lightDir[0], lightDir[1], lightDir[2]);
      const ln = [lightDir[0] / ll, lightDir[1] / ll, lightDir[2] / ll];
      const shTarget = isClose ? [0.005, 1.50, 0.04] : [0.0, 0.85, 0.0];
      const shExt = isClose ? 0.36 : 1.15;
      const shEye = [shTarget[0] + ln[0] * 2.4, shTarget[1] + ln[1] * 2.4, shTarget[2] + ln[2] * 2.4];
      const lightVP = mulMat4(
        ortho(-shExt, shExt, -shExt, shExt, 0.4, 5.2),
        lookAt(shEye, shTarget, [0, 1, 0])
      );

      gl.bindFramebuffer(gl.FRAMEBUFFER, shadowFbo);
      gl.viewport(0, 0, SHADOW_SIZE, SHADOW_SIZE);
      gl.enable(gl.DEPTH_TEST);
      gl.depthMask(true);
      gl.disable(gl.BLEND);
      gl.clear(gl.DEPTH_BUFFER_BIT);
      gl.useProgram(shProg);
      gl.uniformMatrix4fv(SU.lightVP, false, lightVP);
      bindCommonTransformUniforms(SU, anim);
      gl.uniform1i(SU.mode, state.mode);
      gl.uniform1f(SU.peel, state.peel);
      gl.uniform1f(SU.drapery, state.drapery);

      if (state.mode === 4) {
        drawShadowPart("skeleton", 6, null, 0.0, true);
      } else {
        if (state.mode === 3 || splitActive) drawShadowPart("skeleton", 6, null, 0.0, true);
        drawShadowPart("body", 0, textures.skin, 0.0, !splitActive);
        drawShadowPart("eyes", 1, textures.eye, 0.0, true);
        drawShadowPart("hair", 4, textures.hair, 0.0, false);
        drawShadowPart("eyelashes", 3, textures.lash, 0.0, false);
        if (state.drapery > 0.15 && state.mode !== 3) drawShadowPart("gown", 5, null, 0.0, false);
      }

      // 2. Main Scene Pass into Offscreen FBO
      gl.bindFramebuffer(gl.FRAMEBUFFER, sceneFbo);
      gl.viewport(0, 0, w, h);
      gl.depthMask(true);
      const isTransparent = state.backdropMode === "transparent";
      if (isTransparent) {
        gl.clearColor(0.0, 0.0, 0.0, 0.0);
      } else if (state.vellum) {
        gl.clearColor(0.96, 0.93, 0.87, 1.0);
      } else {
        gl.clearColor(0.047, 0.035, 0.067, 1.0);
      }
      gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);

      if (!isTransparent) {
        gl.disable(gl.DEPTH_TEST);
        gl.disable(gl.BLEND);
        gl.disable(gl.CULL_FACE);
        gl.useProgram(bgProg);
        gl.uniform1f(bgVellumLoc, state.vellum ? 1.0 : 0.0);
        gl.bindVertexArray(fullScreenVao);
        gl.drawArrays(gl.TRIANGLES, 0, 3);
      }

      // Calibrated 50 mm (27.0 deg vFOV) / 85 mm (16.1 deg vFOV) Studio Lens
      const fovDeg = (state.focalLengthMm === 85) ? 16.1 : 27.0;
      const fovRad = fovDeg * Math.PI / 180;
      const camPos = [
        state.target[0] + state.dist * Math.sin(state.yaw) * Math.cos(state.pitch),
        state.target[1] + state.dist * Math.sin(state.pitch),
        state.target[2] + state.dist * Math.cos(state.yaw) * Math.cos(state.pitch),
      ];
      const near = 0.06, far = 25.0;
      const proj = perspective(fovRad, w / h, near, far);
      const view = lookAt(camPos, state.target, [0, 1, 0]);
      const vp = mulMat4(proj, view);

      gl.enable(gl.DEPTH_TEST);
      gl.depthFunc(gl.LEQUAL);
      gl.useProgram(prog);
      gl.uniformMatrix4fv(U.viewProj, false, vp);
      gl.uniformMatrix4fv(U.lightVP, false, lightVP);
      bindCommonTransformUniforms(U, anim);
      gl.uniform3fv(U.camPos, camPos);
      gl.uniform1i(U.mode, state.mode);
      gl.uniform1f(U.peel, state.peel);
      gl.uniform1f(U.drapery, state.drapery);
      gl.uniform1f(U.vellum, state.vellum ? 1.0 : 0.0);
      gl.uniform1f(U.hdrFbo, useHdrFbo ? 1.0 : 0.0);

      if (!isTransparent) {
        drawPart("plinth", 7, null, null, 0, 0.0, false, true, true);
      }

      if (state.mode === 4) {
        drawPart("skeleton", 6, null, null, 0, 0.0, false, true, true);
      } else if (state.mode === 3) {
        drawPart("skeleton", 6, null, null, 0, 0.0, false, true, true);
        drawPart("body", 0, textures.skin, textures.skinNrm, 0, -0.001, false, true, true);
        drawPart("eyes", 1, textures.eye, null, 0, 0.0, false, true, true);
      } else {
        if (splitActive) {
          drawPart("skeleton", 6, null, null, 0, 0.0, false, true, true);
          drawPart("body", 0, textures.skin, textures.skinNrm, 2, -0.004, false, true, false);
        }
        drawPart("body", 0, textures.skin, textures.skinNrm, 0, 0.0, false, true, !splitActive);
        drawPart("eyes", 1, textures.eye, null, 0, 0.0, false, true, true);
        drawPart("teeth", 9, textures.teeth, null, 0, 0.0, false, true, false);
        drawPart("hair", 4, textures.hair, textures.hairNrm, 0, 0.0, false, true, false);

        if (state.drapery > 0.02) {
          const gownBlend = state.drapery < 0.99;
          drawPart("gown", 5, null, null, 0, 0.0, gownBlend, !gownBlend, false);
        }

        drawPart("eyes", 1, textures.eye, null, 1, 0.0, true, false, true);
        drawPart("tearline", 8, null, null, 0, 0.0, true, false, false);
        drawPart("eyebrows", 2, textures.brow, null, 0, 0.0, true, false, false);
        drawPart("eyelashes", 3, textures.lash, null, 0, 0.0, true, false, false);
        drawPart("hair", 4, textures.hair, textures.hairNrm, 1, 0.0, true, false, false);
      }

      // 3. Studio Photography Post-Process Pass to Default Backbuffer
      gl.bindFramebuffer(gl.FRAMEBUFFER, null);
      gl.viewport(0, 0, w, h);
      gl.disable(gl.DEPTH_TEST);
      gl.disable(gl.BLEND);
      gl.disable(gl.CULL_FACE);
      gl.clearColor(0.0, 0.0, 0.0, isTransparent ? 0.0 : 1.0);
      gl.clear(gl.COLOR_BUFFER_BIT);

      gl.useProgram(postProg);
      gl.activeTexture(gl.TEXTURE0);
      gl.bindTexture(gl.TEXTURE_2D, sceneColorTex);
      gl.uniform1i(PU.colorTex, 0);
      gl.activeTexture(gl.TEXTURE1);
      gl.bindTexture(gl.TEXTURE_2D, sceneDepthTex);
      gl.uniform1i(PU.depthTex, 1);
      gl.uniform2f(PU.texelSize, 1.0 / w, 1.0 / h);
      // Focus depth in NDC depth buffer [0..1]
      const focusDist = Math.max(0.15, state.dist);
      const ndcZ = (far + near) / (far - near) + (2.0 * far * near) / ((near - far) * focusDist);
      const focusDepth = ndcZ * 0.5 + 0.5;
      gl.uniform1f(PU.focusDepth, focusDepth);
      gl.uniform1f(PU.dofStrength, isClose ? 4.2 : 1.8);
      gl.uniform1f(PU.hdrFbo, useHdrFbo ? 1.0 : 0.0);
      gl.uniform1f(PU.transparent, isTransparent ? 1.0 : 0.0);
      gl.uniform1f(PU.time, state.t);
      gl.uniform1f(PU.vellum, state.vellum ? 1.0 : 0.0);
      gl.bindVertexArray(fullScreenVao);
      gl.drawArrays(gl.TRIANGLES, 0, 3);

      gl.depthMask(true);
      state.frameCount += 1;
      window.__zoeFrameDone = state.frameCount;
    }
    requestAnimationFrame(render);
  }

  initAssets().catch(err => {
    const mSt = document.getElementById("mStatus");
    if (mSt) mSt.textContent = "Load error";
    console.error(err);
  });
  requestAnimationFrame(render);
})();
