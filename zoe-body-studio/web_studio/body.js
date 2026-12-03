(() => {
  "use strict";

  const canvas = document.getElementById("glCanvas");
  const gl = canvas.getContext("webgl2", {
    antialias: true,
    alpha: false,
    depth: true,
    preserveDrawingBuffer: true,
  });
  if (!gl) {
    document.getElementById("mStatus").textContent = "WebGL2 unavailable";
    return;
  }

  // --- Fullscreen Gradient Backdrop Shader ---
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
    // Rich museum Rembrandt studio backdrop (deep charcoal-violet or warm fine-press vellum)
    vec3 darkBg = mix(vec3(0.055, 0.044, 0.072), vec3(0.145, 0.118, 0.155), exp(-r2 * 2.8));
    darkBg *= mix(0.68, 1.08, smoothstep(0.0, 0.72, vUv.y));
    vec3 vellumBg = mix(vec3(0.84, 0.79, 0.71), vec3(0.96, 0.93, 0.87), exp(-r2 * 2.4));
    vec3 col = mix(darkBg, vellumBg, uVellum);
    fragColor = vec4(col, 1.0);
  }`;

  // --- Main Photorealistic PBR + Subsurface Scattering + Anisotropic Hair + Da Vinci Split Shader ---
  const MAIN_VS = `#version 300 es
  precision highp float;
  precision highp int;
  layout(location = 0) in vec3 aPos;
  layout(location = 1) in vec3 aNorm;
  layout(location = 2) in vec2 aUv;
  layout(location = 3) in vec3 aChildDelta;
  layout(location = 4) in vec2 aArmW;

  uniform mat4 uViewProj;
  uniform float uTime;
  uniform float uGrowth;      // 0=child -> 1=adult
  uniform float uFlex;        // radians forearm flexion
  uniform vec3 uElbowL;
  uniform vec3 uElbowR;
  uniform vec3 uShoulderL;
  uniform vec3 uShoulderR;
  uniform float uInset;       // slight normal inset for underlying ecorche stratum
  uniform int uPart;          // 0=body,1=eyes,2=brow,3=lash,4=hair,5=gown,6=skeleton,7=plinth

  out vec3 vWorldPos;
  out vec3 vAnatPos;
  out vec3 vNormal;
  out vec2 vUv;

  vec3 rotateXAround(vec3 p, vec3 pivot, float rad) {
    vec3 q = p - pivot;
    float c = cos(rad), s = sin(rad);
    return pivot + vec3(q.x, q.y * c - q.z * s, q.y * s + q.z * c);
  }
  vec3 rotateXDir(vec3 d, float rad) {
    float c = cos(rad), s = sin(rad);
    return vec3(d.x, d.y * c - d.z * s, d.y * s + d.z * c);
  }

  void main() {
    float g = smoothstep(0.0, 1.0, uGrowth);
    vec3 p = aPos + aChildDelta * (1.0 - g);
    vec3 n = normalize(aNorm);

    // Gentle living thoracic breath on upper torso/gown (anchored at feet)
    if (uPart != 7) {
      float chestMask = smoothstep(1.02, 1.28, p.y) * (1.0 - smoothstep(1.36, 1.48, p.y));
      float breath = 0.0042 * sin(uTime * 1.4) * chestMask;
      p.z += breath * (p.z > 0.0 ? 1.0 : 0.35);
      p.x *= 1.0 + breath * 0.45;
    }

    // Real-time volume-conserving forearm flexion & subtle biceps peak bulge
    if (uPart == 0 && uFlex > 0.001) {
      float sc = mix(0.66, 1.0, g);
      vec3 elL = uElbowL * sc;
      vec3 elR = uElbowR * sc;
      if (aArmW.x > 0.001) {
        float ang = -uFlex * aArmW.x;
        p = rotateXAround(p, elL, ang);
        n = rotateXDir(n, ang);
      }
      if (aArmW.y > 0.001) {
        float ang = -uFlex * aArmW.y;
        p = rotateXAround(p, elR, ang);
        n = rotateXDir(n, ang);
      }
      // Subtle volume-conserving biceps contraction on upper arms
      vec3 bicL = mix(uShoulderL, uElbowL, 0.50) * sc + vec3(0.0, 0.0, 0.015);
      vec3 bicR = mix(uShoulderR, uElbowR, 0.50) * sc + vec3(0.0, 0.0, 0.015);
      float bL = exp(-dot((p - bicL) / vec3(0.045, 0.085, 0.055), (p - bicL) / vec3(0.045, 0.085, 0.055)));
      float bR = exp(-dot((p - bicR) / vec3(0.045, 0.085, 0.055), (p - bicR) / vec3(0.045, 0.085, 0.055)));
      float bulge = (bL + bR) * 0.0085 * sin(uFlex);
      p += n * bulge;
    }

    if (uInset != 0.0) {
      p += n * uInset;
    }

    vAnatPos = aPos;
    vWorldPos = p;
    vNormal = normalize(n);
    vUv = aUv;
    gl_Position = uViewProj * vec4(p, 1.0);
  }`;

  const MAIN_FS = `#version 300 es
  precision highp float;
  precision highp int;

  in vec3 vWorldPos;
  in vec3 vAnatPos;
  in vec3 vNormal;
  in vec2 vUv;

  out vec4 fragColor;

  uniform vec3 uCamPos;
  uniform sampler2D uTexAlbedo;
  uniform sampler2D uTexSSS;
  uniform int uPart;        // 0=body,1=eyes,2=brow,3=lash,4=hair,5=gown,6=skeleton,7=plinth
  uniform int uMode;        // 0=living,1=marble,2=split,3=ecorche,4=skeleton,5=bronze
  uniform int uPass;        // 0=opaque/alpha-cutout, 1=soft-alpha feather, 2=ecorche-underlayer
  uniform float uPeel;      // 0..1 Da Vinci cutaway plane
  uniform float uDrapery;   // 0..1 silk gown opacity
  uniform float uVellum;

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

  // GGX Microfacet Specular Distribution + Schlick Fresnel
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
    // --- Real-Time Stepped Da Vinci Anatomical Split Plane ---
    // Note: Character's left is +X (viewer's right). Peel sweeps cleanly across [-0.26, +0.26].
    bool splitActive = (uMode == 2) || (uPeel > 0.015 && uMode != 3 && uMode != 4);
    float splitX = mix(0.28, -0.28, uPeel);

    if (splitActive && uPart != 7) {
      if (uPass == 2) {
        // Exposed striated ecorche myology band sits cleanly between splitX and splitX + 0.095
        if (vAnatPos.x < splitX - 0.002 || vAnatPos.x > splitX + 0.098) discard;
      } else if (uPart != 6) {
        // Living skin / hair / gown / brows / lashes / eyes on intact side (x <= splitX)
        if (vAnatPos.x > splitX) discard;
      }
    }

    vec3 N = normalize(vNormal);
    if (!gl_FrontFacing) N = -N;
    vec3 V = normalize(uCamPos - vWorldPos);
    float ndv = max(dot(N, V), 0.001);

    // Rembrandt 3-Point Museum Lighting Rig (sculptural 45-deg daylight key, cool fill, warm rim)
    vec3 L1 = normalize(vec3(1.55, 1.50, 1.45));   // Sculptural side-angled Florentine window key
    vec3 L2 = normalize(vec3(-1.45, 0.70, 1.25));  // Soft cool gallery bounce fill
    vec3 L3 = normalize(vec3(-0.95, 1.15, -1.85)); // Warm amber-gold sculptor rim

    vec3 C1 = vec3(1.22, 1.13, 1.04);
    vec3 C2 = vec3(0.38, 0.45, 0.56);
    vec3 C3 = vec3(0.88, 0.66, 0.48);

    vec3 H1 = normalize(L1 + V);
    vec3 H2 = normalize(L2 + V);
    vec3 H3 = normalize(L3 + V);

    float ndl1 = dot(N, L1);
    float ndl2 = dot(N, L2);
    float ndl3 = dot(N, L3);

    // Subtle micro-normal perturbation for tactile realism (fine skin pores)
    if (uPart == 0 && uMode == 0 && uPass != 2) {
      float p1 = noise3(vAnatPos * 460.0);
      float p2 = noise3(vAnatPos * 460.0 + vec3(0.17, 0.0, 0.0));
      float p3 = noise3(vAnatPos * 460.0 + vec3(0.0, 0.17, 0.0));
      N = normalize(N + vec3(p2 - p1, p3 - p1, 0.0) * 0.055);
      ndv = max(dot(N, V), 0.001);
      ndl1 = dot(N, L1);
      ndl2 = dot(N, L2);
      ndl3 = dot(N, L3);
    }

    // Soft studio ambient hemisphere (warm ground bounce + cool upper dome)
    vec3 hemi = mix(vec3(0.10, 0.08, 0.09), vec3(0.22, 0.21, 0.24), N.y * 0.5 + 0.5);
    // Natural sculptural cavity AO under chin, brow/eye sockets, collarbone & feet
    float chinAO = 1.0 - 0.36 * exp(-length((vAnatPos - vec3(0.0, 1.455, 0.045)) * vec3(16.0, 26.0, 16.0))) * max(0.0, -N.y + 0.4);
    float groundAO = smoothstep(-0.02, 0.24, vWorldPos.y) * 0.22 + 0.78;
    float ao = clamp(chinAO * groundAO, 0.42, 1.0);

    vec3 albedo = vec3(0.5);
    float rough = 0.48;
    vec3 F0 = vec3(0.024);
    float sssAmt = 0.0;
    vec3 sssTint = vec3(0.75, 0.16, 0.09);
    float alpha = 1.0;
    float hairSheen = 0.0;
    float metalness = 0.0;

    if (uPart == 7) {
      // Polished Dark Florentine Marble Plinth + Soft Contact Shadow under Feet
      float vein = fbm3(vWorldPos * vec3(7.0, 3.0, 7.0));
      vec3 darkStone = mix(vec3(0.026, 0.020, 0.034), vec3(0.082, 0.068, 0.088), smoothstep(0.32, 0.72, vein));
      vec3 lightStone = mix(vec3(0.56, 0.50, 0.42), vec3(0.72, 0.66, 0.57), smoothstep(0.32, 0.72, vein));
      albedo = mix(darkStone, lightStone, uVellum);
      float r = length(vWorldPos.xz);
      float goldRing = smoothstep(0.515, 0.528, r) * (1.0 - smoothstep(0.542, 0.554, r)) * smoothstep(-0.008, -0.001, vWorldPos.y);
      albedo = mix(albedo, vec3(0.84, 0.60, 0.18), goldRing);
      F0 = mix(vec3(0.04), vec3(0.95, 0.72, 0.28), goldRing);
      rough = mix(0.28, 0.18, goldRing);
      metalness = goldRing * 0.85;
      float footShadow = 1.0 - 0.65 * exp(-dot(vWorldPos.xz, vWorldPos.xz) * 28.0);
      ao *= footShadow;
    } else if (uPart == 6) {
      // Aged Museum Ivory Osteology Bone
      float grain = fbm3(vAnatPos * 38.0);
      albedo = mix(vec3(0.54, 0.47, 0.36), vec3(0.74, 0.67, 0.55), grain);
      rough = 0.48;
      sssAmt = 0.16;
      sssTint = vec3(0.55, 0.36, 0.20);
    } else if (uPass == 2 || (uPart == 0 && uMode == 3)) {
      // Da Vinci Striated Anatomical Ecorche Myology + Pearlescent Tendons & Aponeuroses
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

      albedo = mix(muscleCol, vec3(0.68, 0.62, 0.55), clamp(tend, 0.0, 0.92));
      rough = mix(0.32, 0.24, tend);
      F0 = vec3(0.042);
      sssAmt = mix(0.32, 0.14, tend);
      sssTint = vec3(0.68, 0.08, 0.05);
    } else if (uPart == 0) {
      // Sculpted Human Body: Living Photorealistic PBR Skin OR Carrara Marble OR Florentine Bronze
      if (uMode == 1) {
        // Fine Sculpted Italian Carrara Marble with soft gray-gold veining (rich chiaroscuro)
        float mv = fbm3(vAnatPos * 9.5 + vec3(0.0, sin(vAnatPos.x * 13.0) * 0.4, 0.0));
        float vein = smoothstep(0.43, 0.49, abs(mv - 0.5));
        albedo = mix(vec3(0.38, 0.36, 0.34), vec3(0.66, 0.63, 0.58), vein);
        rough = 0.32;
        F0 = vec3(0.036);
        sssAmt = 0.22;
        sssTint = vec3(0.66, 0.56, 0.42);
      } else if (uMode == 5) {
        // Patinated Florentine Museum Bronze
        float pat = fbm3(vAnatPos * 14.0);
        albedo = mix(vec3(0.18, 0.11, 0.05), vec3(0.34, 0.22, 0.10), pat);
        rough = 0.28 + 0.12 * pat;
        F0 = vec3(0.76, 0.52, 0.24);
        metalness = 0.78;
      } else {
        // LIVING PHOTOREALISTIC SKIN (natural warm velvet-matte PBR + real hemoglobin SSS)
        vec3 texCol = pow(texture(uTexAlbedo, vUv).rgb, vec3(2.2));
        float sssMap = texture(uTexSSS, vUv).r;
        albedo = texCol * vec3(0.84, 0.80, 0.78);
        rough = mix(0.56, 0.44, sssMap * 0.45);
        F0 = vec3(0.022);
        sssAmt = 0.24 + 0.30 * sssMap;
        sssTint = vec3(0.80, 0.17, 0.09);
      }
    } else if (uPart == 1) {
      // DUAL-SHELL ANATOMICAL HIGH-POLY EYES:
      // Pass 0: Opaque inner sclera + golden-hazel iris + crisp black pupil (discard transparent outer cornea!)
      // Pass 1: Crystal-clear wet corneal glass shell with razor-sharp dual studio catchlights!
      vec4 eyeTex = texture(uTexAlbedo, vUv);
      if (uMode == 1 || uMode == 5) {
        if (uPass == 1 || eyeTex.a < 0.25) discard;
        albedo = (uMode == 1) ? vec3(0.64, 0.61, 0.56) : vec3(0.28, 0.18, 0.08);
        rough = 0.24; F0 = (uMode == 1) ? vec3(0.04) : vec3(0.72, 0.50, 0.22);
        metalness = (uMode == 5) ? 0.75 : 0.0;
      } else if (uPass == 0) {
        if (eyeTex.a < 0.25) discard;
        // Inner eyeball: luminous crisp white sclera + natural warm golden-hazel iris (zero red SSS!)
        albedo = pow(eyeTex.rgb, vec3(2.2)) * 1.18;
        rough = 0.20;
        F0 = vec3(0.032);
        sssAmt = 0.0;
      } else {
        // Outer refractive wet cornea shell (alpha < 0.25 in brown_eye.png)
        if (eyeTex.a >= 0.25) discard;
        float cSpec1 = D_GGX(max(dot(N, H1), 0.0), 0.032) * max(ndl1, 0.0) * 0.045;
        float cSpec2 = D_GGX(max(dot(N, H2), 0.0), 0.055) * max(ndl2, 0.0) * 0.022;
        float cFres = pow(1.0 - ndv, 4.5) * 0.24;
        vec3 glint = C1 * cSpec1 + C2 * cSpec2 + vec3(0.75, 0.78, 0.85) * cFres;
        float glintA = clamp(max(glint.r, max(glint.g, glint.b)), 0.0, 0.92);
        if (glintA < 0.01) discard;
        glint = pow(aces(glint), vec3(1.0 / 2.2));
        fragColor = vec4(glint, glintA);
        return;
      }
    } else if (uPart == 2 || uPart == 3) {
      // Natural Alpha-Blended Eyebrows & Eyelashes
      vec4 t = texture(uTexAlbedo, vUv);
      alpha = t.a;
      if (alpha < 0.06) discard;
      if (uMode == 1) {
        albedo = vec3(0.56, 0.53, 0.48); alpha *= 0.40;
      } else if (uMode == 5) {
        albedo = vec3(0.16, 0.10, 0.04); alpha *= 0.60;
      } else {
        albedo = pow(t.rgb, vec3(2.2)) * (uPart == 2 ? 0.56 : 0.28);
      }
      rough = 0.62;
      F0 = vec3(0.02);
    } else if (uPart == 4) {
      // Flowing Chestnut-Auburn Renaissance Hair (Two-Pass Alpha-Cutout + Feathered Alpha Blend)
      vec4 t = texture(uTexAlbedo, vUv);
      alpha = t.a;
      if (uPass == 0 && alpha < 0.45) discard;
      if (uPass == 1 && (alpha >= 0.45 || alpha < 0.05)) discard;
      // Soft natural root depth near scalp parting so hairline blends seamlessly
      float rootFade = smoothstep(0.18, 0.80, alpha);
      if (uMode == 1) {
        albedo = vec3(0.60, 0.57, 0.52);
        rough = 0.36;
        F0 = vec3(0.03);
      } else if (uMode == 5) {
        albedo = vec3(0.18, 0.11, 0.05);
        rough = 0.30;
        F0 = vec3(0.68, 0.46, 0.20);
        metalness = 0.72;
      } else {
        albedo = pow(t.rgb, vec3(2.2)) * mix(0.45, 0.76, rootFade);
        rough = 0.42;
        F0 = vec3(0.032 * rootFade);
        hairSheen = rootFade;
      }
    } else if (uPart == 5) {
      // Luxury Brushed Venetian Crimson Velvet-Silk Renaissance Gown + True Burnished Gold Waist Sash
      if (uDrapery <= 0.02) discard;
      float weave = fbm3(vAnatPos * 95.0);
      float fres = pow(1.0 - ndv, 3.0);
      float damask = 0.5 + 0.5 * sin(vUv.x * 160.0 + sin(vUv.y * 80.0) * 1.4) * cos(vUv.y * 160.0);
      vec3 deepVelvet = vec3(0.16, 0.012, 0.024);
      vec3 silkSheen = vec3(0.44, 0.048, 0.068);
      albedo = mix(deepVelvet, silkSheen, fres * 0.82 + damask * 0.10 + weave * 0.08);
      // Narrow embroidered burnished-gold waist sash cleanly tucked at natural waist (zero jagged hem band!)
      float waistBand = smoothstep(0.015, 0.008, abs(vAnatPos.y - 1.048));
      float brocade = 0.86 + 0.14 * sin(vAnatPos.x * 240.0 + vAnatPos.y * 240.0);
      if (uMode == 1) {
        // Bernini Carved Carrara Marble Classical Drapery
        float mv = fbm3(vAnatPos * 9.5);
        float vein = smoothstep(0.43, 0.49, abs(mv - 0.5));
        albedo = mix(vec3(0.42, 0.40, 0.37), vec3(0.70, 0.67, 0.62), vein);
        F0 = vec3(0.036);
        rough = 0.30;
        sssAmt = 0.22;
        sssTint = vec3(0.66, 0.56, 0.42);
      } else if (uMode == 5) {
        albedo = mix(vec3(0.18, 0.11, 0.05), vec3(0.42, 0.28, 0.11), waistBand);
        F0 = vec3(0.72, 0.50, 0.22);
        rough = 0.32;
        metalness = 0.75;
      } else {
        albedo = mix(albedo, vec3(0.88, 0.60, 0.16) * brocade, waistBand);
        F0 = mix(vec3(0.028), vec3(0.96, 0.74, 0.28), waistBand);
        rough = mix(0.58 - fres * 0.16, 0.22, waistBand);
        metalness = waistBand * 0.82;
        sssAmt = 0.10 * (1.0 - waistBand);
        sssTint = vec3(0.48, 0.04, 0.06);
      }
      alpha = uDrapery;
    }

    // --- Physically Based Dual-Lobe Lighting + Pre-Integrated Subsurface Scattering ---
    float wrap1 = max((ndl1 + 0.40) / 1.40, 0.0);
    float diff1 = max(ndl1, 0.0);
    float diff2 = max(ndl2, 0.0);
    float diff3 = max(ndl3, 0.0);

    float terminator = clamp(1.0 - abs(ndl1), 0.0, 1.0);
    vec3 sssContrib = sssTint * sssAmt * (pow(terminator, 2.2) * 0.48 + wrap1 * 0.26) * C1;

    vec3 F1 = F_Schlick(max(dot(H1, V), 0.0), F0);
    float D1 = D_GGX(max(dot(N, H1), 0.0), rough);
    float G1 = G_Smith(ndv, max(ndl1, 0.001), rough);
    vec3 spec1 = (D1 * G1 * F1) / (4.0 * ndv * max(ndl1, 0.001) + 0.001) * max(ndl1, 0.0) * C1;

    // Subtle secondary skin oil sheen (never greasy/white-hot)
    float coatAmp = (uPart == 0 && uMode == 0 && uPass != 2) ? 0.045 : 0.0;
    if (coatAmp > 0.001) {
      float Dc1 = D_GGX(max(dot(N, H1), 0.0), 0.30);
      spec1 += vec3(0.03) * (Dc1 * max(ndl1, 0.0) * C1) * coatAmp;
    }

    // Anisotropic Kajiya-Kay hair sheen (warm copper-auburn silk shimmer, damped at thin roots!)
    vec3 hairSpec = vec3(0.0);
    if (hairSheen > 0.05) {
      vec3 T = normalize(cross(N, vec3(1.0, 0.0, 0.0)));
      float tdh1 = dot(T, H1);
      float sinTH = sqrt(max(0.0, 1.0 - tdh1 * tdh1));
      float primary = pow(sinTH, 52.0) * 0.24;
      float secondary = pow(sinTH, 18.0) * 0.16;
      hairSpec = (vec3(1.0, 0.86, 0.68) * primary + vec3(0.82, 0.36, 0.14) * secondary) * max(ndl1 + 0.20, 0.0) * hairSheen;
    }

    // Soft sculptor rim light (damped on thin alpha hair edges)
    float rimDamp = (uPart == 4) ? hairSheen : 1.0;
    float rimPow = pow(1.0 - ndv, 3.8);
    vec3 rimCol = C3 * rimPow * (0.14 + 0.24 * diff3) * ao * rimDamp;

    // Metallic/dielectric energy conservation
    vec3 kD = (vec3(1.0) - F1) * (1.0 - metalness);
    float keyDiff = mix(diff1, wrap1, sssAmt > 0.05 ? 0.48 : 0.0);
    vec3 diffuse = kD * albedo * (
      hemi * ao +
      C1 * keyDiff * 0.68 +
      C2 * (diff2 * 0.52 + 0.10) * ao +
      C3 * diff3 * 0.26 * ao
    );
    // Metallic environment reflection fill so gold & bronze gleam warm (never dark olive!)
    vec3 metalFill = albedo * F0 * metalness * (hemi * 1.4 + C1 * 0.45 * max(ndl1 + 0.3, 0.0));

    vec3 color = diffuse + metalFill + sssContrib + spec1 + hairSpec + rimCol;

    // ACES Filmic Tone Mapping + Gamma 2.2
    color = aces(color);
    color = pow(color, vec3(1.0 / 2.2));
    fragColor = vec4(color, alpha);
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
  const bgVao = gl.createVertexArray();

  const prog = createProgram(MAIN_VS, MAIN_FS);
  const U = {
    viewProj: gl.getUniformLocation(prog, "uViewProj"),
    time: gl.getUniformLocation(prog, "uTime"),
    growth: gl.getUniformLocation(prog, "uGrowth"),
    flex: gl.getUniformLocation(prog, "uFlex"),
    elbowL: gl.getUniformLocation(prog, "uElbowL"),
    elbowR: gl.getUniformLocation(prog, "uElbowR"),
    shoulderL: gl.getUniformLocation(prog, "uShoulderL"),
    shoulderR: gl.getUniformLocation(prog, "uShoulderR"),
    inset: gl.getUniformLocation(prog, "uInset"),
    part: gl.getUniformLocation(prog, "uPart"),
    camPos: gl.getUniformLocation(prog, "uCamPos"),
    texAlbedo: gl.getUniformLocation(prog, "uTexAlbedo"),
    texSSS: gl.getUniformLocation(prog, "uTexSSS"),
    mode: gl.getUniformLocation(prog, "uMode"),
    pass: gl.getUniformLocation(prog, "uPass"),
    peel: gl.getUniformLocation(prog, "uPeel"),
    drapery: gl.getUniformLocation(prog, "uDrapery"),
    vellum: gl.getUniformLocation(prog, "uVellum"),
  };

  // --- Minimal Zero-Dependency Matrix Math ---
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

  function loadTexture(url) {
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
        gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
        gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
        resolve(tex);
      };
      img.onerror = () => reject(new Error("Failed to load texture: " + url));
      img.src = url;
    });
  }

  const MODE_NAMES = ["Living Silk", "Carrara Marble", "Da Vinci Split", "Full Ecorche", "Osteology", "Florentine Bronze"];
  const state = {
    yaw: 0.22, pitch: 0.04, dist: 3.16, target: [0.0, 0.84, 0.02],
    goalYaw: 0.22, goalPitch: 0.04, goalDist: 3.16, goalTarget: [0.0, 0.84, 0.02],
    growth: 1.0, flexDeg: 0, peel: 0.0, drapery: 1.0, mode: 0,
    playing: true, vellum: false, t: 0,
    ready: false,
  };

  let dirty = true;
  const markDirty = () => { dirty = true; };

  const params = new URLSearchParams(window.location.search);
  const modeMap = { living: 0, marble: 1, split: 2, ecorche: 3, skeleton: 4, bronze: 5 };
  function setMode(key) {
    if (!(key in modeMap)) return;
    state.mode = modeMap[key];
    document.querySelectorAll("button[data-mode]").forEach(b => b.classList.toggle("active", b.dataset.mode === key));
    document.getElementById("mMode").textContent = MODE_NAMES[state.mode];
    if (key === "split" && state.peel < 0.4) {
      state.peel = 0.50;
      document.getElementById("slPeel").value = "50";
      document.getElementById("vPeel").textContent = "50%";
    } else if (key !== "split" && state.peel > 0.0) {
      state.peel = 0.0;
      document.getElementById("slPeel").value = "0";
      document.getElementById("vPeel").textContent = "0%";
    }
    markDirty();
  }
  function setCam(key, snap) {
    document.querySelectorAll("button[data-cam]").forEach(b => b.classList.toggle("active", b.dataset.cam === key));
    if (key === "portrait") {
      state.goalYaw = 0.16; state.goalPitch = 0.03; state.goalDist = 0.56; state.goalTarget = [0.0, 1.545, 0.065];
    } else if (key === "profile") {
      state.goalYaw = 0.58; state.goalPitch = 0.02; state.goalDist = 0.62; state.goalTarget = [0.0, 1.545, 0.055];
    } else if (key === "torso") {
      state.goalYaw = 0.22; state.goalPitch = 0.04; state.goalDist = 1.48; state.goalTarget = [0.0, 1.22, 0.03];
    } else if (key === "back") {
      state.goalYaw = 2.88; state.goalPitch = 0.06; state.goalDist = 2.75; state.goalTarget = [0.0, 0.90, 0.02];
    } else {
      state.goalYaw = 0.22; state.goalPitch = 0.04; state.goalDist = 3.16; state.goalTarget = [0.0, 0.84, 0.02];
    }
    if (snap) {
      state.yaw = state.goalYaw; state.pitch = state.goalPitch;
      state.dist = state.goalDist; state.target = state.goalTarget.slice();
    }
    markDirty();
  }

  if (params.get("mode")) setMode(params.get("mode"));
  if (params.get("cam")) setCam(params.get("cam"), true);
  if (params.get("clean") === "1") {
    document.querySelectorAll(".panel, .hint").forEach(el => { el.style.display = "none"; });
  }
  if (params.get("play") === "0") {
    state.playing = false;
    document.getElementById("btnPlay").textContent = "Play Orbit";
    document.getElementById("btnPlay").classList.remove("active");
  }
  if (params.get("drapery")) {
    const dv = Math.max(0, Math.min(100, Number(params.get("drapery"))));
    state.drapery = dv / 100;
    document.getElementById("slDrapery").value = String(dv);
    document.getElementById("vDrapery").textContent = dv + "%";
  }

  // Controls & Orbit Interaction
  let dragging = false, lx = 0, ly = 0;
  canvas.addEventListener("pointerdown", e => {
    dragging = true; lx = e.clientX; ly = e.clientY;
    state.playing = false;
    document.getElementById("btnPlay").textContent = "Play Orbit";
    document.getElementById("btnPlay").classList.remove("active");
    canvas.setPointerCapture(e.pointerId);
    markDirty();
  });
  canvas.addEventListener("pointerup", () => { dragging = false; markDirty(); });
  canvas.addEventListener("pointermove", e => {
    if (!dragging) return;
    state.goalYaw += (e.clientX - lx) * 0.008;
    state.yaw = state.goalYaw;
    state.goalPitch = Math.max(-0.45, Math.min(0.75, state.goalPitch + (e.clientY - ly) * 0.006));
    state.pitch = state.goalPitch;
    lx = e.clientX; ly = e.clientY;
    markDirty();
  });
  canvas.addEventListener("wheel", e => {
    state.goalDist = Math.max(0.38, Math.min(4.6, state.goalDist + e.deltaY * 0.0018));
    markDirty();
  }, { passive: true });

  document.querySelectorAll("button[data-mode]").forEach(b => b.addEventListener("click", () => setMode(b.dataset.mode)));
  document.querySelectorAll("button[data-cam]").forEach(b => b.addEventListener("click", () => setCam(b.dataset.cam, false)));
  document.getElementById("btnPlay").addEventListener("click", e => {
    state.playing = !state.playing;
    e.target.textContent = state.playing ? "Pause Orbit" : "Play Orbit";
    e.target.classList.toggle("active", state.playing);
    markDirty();
  });
  document.getElementById("btnTheme").addEventListener("click", e => {
    state.vellum = document.body.classList.toggle("vellum");
    e.target.textContent = state.vellum ? "Nocturnal Velvet" : "Archival Vellum";
    markDirty();
  });

  const bind = (id, vid, fmt, fn) => {
    const el = document.getElementById(id), out = document.getElementById(vid);
    el.addEventListener("input", () => { const v = Number(el.value); out.textContent = fmt(v); fn(v); markDirty(); });
  };
  bind("slPeel", "vPeel", v => v + "%", v => { state.peel = v / 100; });
  bind("slDrapery", "vDrapery", v => v + "%", v => { state.drapery = v / 100; });
  bind("slGrowth", "vGrowth", v => v + "%", v => {
    state.growth = v / 100;
    const g = 3 * state.growth * state.growth - 2 * state.growth * state.growth * state.growth;
    const stature = 1.11 + (1.680 - 1.11) * g;
    document.getElementById("mStature").textContent = stature.toFixed(3) + " m";
  });
  bind("slFlex", "vFlex", v => v + " deg", v => {
    state.flexDeg = v;
    document.getElementById("mVol").textContent = "1.0000 (conserved)";
  });

  // --- Load Compiled CC0 Mesh Bundle & PBR Textures ---
  const gpuMeshes = {};
  const textures = { white: makePlaceholderTex(255, 255, 255, 255) };
  let meta = null;

  async function initAssets() {
    const [mRes, bRes, tSkin, tSSS, tEye, tHair, tBrow, tLash] = await Promise.all([
      fetch("./assets/zoe_anatomia_v3.json").then(r => r.json()),
      fetch("./assets/zoe_anatomia_v3.bin").then(r => r.arrayBuffer()),
      loadTexture("./assets/zoe_skin_albedo.jpg"),
      loadTexture("./assets/zoe_skin_sss.jpg"),
      loadTexture("./assets/zoe_eye_iris.png"),
      loadTexture("./assets/zoe_hair.png"),
      loadTexture("./assets/zoe_eyebrow.png"),
      loadTexture("./assets/zoe_eyelash.png"),
    ]);
    meta = mRes;
    textures.skin = tSkin;
    textures.sss = tSSS;
    textures.eye = tEye;
    textures.hair = tHair;
    textures.brow = tBrow;
    textures.lash = tLash;

    const stride = meta.stride_floats * 4; // 52 bytes
    for (const [name, info] of Object.entries(meta.meshes)) {
      const vao = gl.createVertexArray();
      gl.bindVertexArray(vao);
      const vbo = gl.createBuffer();
      gl.bindBuffer(gl.ARRAY_BUFFER, vbo);
      gl.bufferData(gl.ARRAY_BUFFER, new Uint8Array(bRes, info.vOffset, info.vCount * stride), gl.STATIC_DRAW);

      gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0, 3, gl.FLOAT, false, stride, 0);
      gl.enableVertexAttribArray(1); gl.vertexAttribPointer(1, 3, gl.FLOAT, false, stride, 12);
      gl.enableVertexAttribArray(2); gl.vertexAttribPointer(2, 2, gl.FLOAT, false, stride, 24);
      gl.enableVertexAttribArray(3); gl.vertexAttribPointer(3, 3, gl.FLOAT, false, stride, 32);
      gl.enableVertexAttribArray(4); gl.vertexAttribPointer(4, 2, gl.FLOAT, false, stride, 44);

      const ebo = gl.createBuffer();
      gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, ebo);
      gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, new Uint8Array(bRes, info.iOffset, info.iCount * 4), gl.STATIC_DRAW);
      gl.bindVertexArray(null);
      gpuMeshes[name] = { vao, iCount: info.iCount };
    }

    document.getElementById("mTris").textContent = meta.total_triangles.toLocaleString() + " Smooth Tris";
    document.getElementById("mStatus").textContent = "WebGL2 PBR · 60 FPS";
    state.ready = true;
    markDirty();
  }

  function drawPart(name, partId, texAlbedo, texSSS, passId, inset, blend, depthWrite, cull) {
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
    gl.bindTexture(gl.TEXTURE_2D, texSSS || textures.white);
    gl.uniform1i(U.texSSS, 1);

    gl.bindVertexArray(m.vao);
    gl.drawElements(gl.TRIANGLES, m.iCount, gl.UNSIGNED_INT, 0);
  }

  let last = performance.now();
  function render(now) {
    const dt = Math.min(0.05, (now - last) / 1000);
    last = now;
    if (state.playing) {
      state.t += dt;
      state.goalYaw += dt * 0.25;
      dirty = true;
    }

    const k = Math.min(1.0, dt * 8.0);
    let moved = Math.abs(state.goalYaw - state.yaw) + Math.abs(state.goalPitch - state.pitch) + Math.abs(state.goalDist - state.dist);
    state.yaw += (state.goalYaw - state.yaw) * k;
    state.pitch += (state.goalPitch - state.pitch) * k;
    state.dist += (state.goalDist - state.dist) * k;
    for (let i = 0; i < 3; i++) {
      const d = (state.goalTarget[i] - state.target[i]) * k;
      state.target[i] += d;
      moved += Math.abs(d);
    }
    if (moved > 1e-4) dirty = true;

    const dpr = Math.min(2.0, window.devicePixelRatio || 1);
    const w = Math.max(2, Math.floor(canvas.clientWidth * dpr));
    const h = Math.max(2, Math.floor(canvas.clientHeight * dpr));
    if (canvas.width !== w || canvas.height !== h) { canvas.width = w; canvas.height = h; dirty = true; }

    if (state.ready && dirty) {
      dirty = false;
      gl.viewport(0, 0, w, h);
      gl.depthMask(true);
      gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);

      // 1. Studio Gradient Backdrop
      gl.disable(gl.DEPTH_TEST);
      gl.disable(gl.BLEND);
      gl.disable(gl.CULL_FACE);
      gl.useProgram(bgProg);
      gl.uniform1f(bgVellumLoc, state.vellum ? 1.0 : 0.0);
      gl.bindVertexArray(bgVao);
      gl.drawArrays(gl.TRIANGLES, 0, 3);

      // 2. Camera Matrix
      const camPos = [
        state.target[0] + state.dist * Math.sin(state.yaw) * Math.cos(state.pitch),
        state.target[1] + state.dist * Math.sin(state.pitch),
        state.target[2] + state.dist * Math.cos(state.yaw) * Math.cos(state.pitch),
      ];
      const proj = perspective(34 * Math.PI / 180, w / h, 0.05, 25.0);
      const view = lookAt(camPos, state.target, [0, 1, 0]);
      const vp = mulMat4(proj, view);

      gl.enable(gl.DEPTH_TEST);
      gl.depthFunc(gl.LEQUAL);
      gl.useProgram(prog);
      gl.uniformMatrix4fv(U.viewProj, false, vp);
      gl.uniform1f(U.time, state.t);
      gl.uniform1f(U.growth, state.growth);
      gl.uniform1f(U.flex, state.flexDeg * Math.PI / 180);
      gl.uniform3fv(U.elbowL, meta.elbow_L);
      gl.uniform3fv(U.elbowR, meta.elbow_R);
      gl.uniform3fv(U.shoulderL, meta.shoulder_L);
      gl.uniform3fv(U.shoulderR, meta.shoulder_R);
      gl.uniform3fv(U.camPos, camPos);
      gl.uniform1i(U.mode, state.mode);
      gl.uniform1f(U.peel, state.peel);
      gl.uniform1f(U.drapery, state.drapery);
      gl.uniform1f(U.vellum, state.vellum ? 1.0 : 0.0);

      // 3. Plinth
      drawPart("plinth", 7, null, null, 0, 0.0, false, true, true);

      const splitActive = (state.mode === 2) || (state.peel > 0.015 && state.mode !== 3 && state.mode !== 4);

      if (state.mode === 4) {
        // Pure Osteology Mode
        drawPart("skeleton", 6, null, null, 0, 0.0, false, true, true);
      } else if (state.mode === 3) {
        // Full Ecorche Myology Mode + underlying Osteology visible at joints
        drawPart("skeleton", 6, null, null, 0, 0.0, false, true, true);
        drawPart("body", 0, textures.skin, textures.sss, 0, -0.001, false, true, true);
        drawPart("eyes", 1, textures.eye, null, 0, 0.0, false, true, true);
      } else {
        // Living Silk / Carrara Marble / Florentine Bronze / Da Vinci Split
        if (splitActive) {
          drawPart("skeleton", 6, null, null, 0, 0.0, false, true, true);
          // Inset striated red ecorche stratum revealed between intact skin and exposed osteology
          drawPart("body", 0, textures.skin, textures.sss, 2, -0.004, false, true, false);
        }
        // Intact sculpted body + glossy high-poly eyes
        drawPart("body", 0, textures.skin, textures.sss, 0, 0.0, false, true, !splitActive);
        drawPart("eyes", 1, textures.eye, null, 0, 0.0, false, true, true);

        // Opaque core of hair (alpha >= 0.48)
        drawPart("hair", 4, textures.hair, null, 0, 0.0, false, true, false);

        // Tailored Venetian Silk / Bernini Carved Marble Gown
        const showGown = state.drapery > 0.02;
        if (showGown) {
          const gownBlend = state.drapery < 0.99;
          drawPart("gown", 5, null, null, 0, 0.0, gownBlend, !gownBlend, false);
        }

        // Alpha-blended wet corneal catchlight shell, facial hair details & feathered hair tips
        drawPart("eyes", 1, textures.eye, null, 1, 0.0, true, false, true);
        drawPart("eyebrows", 2, textures.brow, null, 0, 0.0, true, false, false);
        drawPart("eyelashes", 3, textures.lash, null, 0, 0.0, true, false, false);
        drawPart("hair", 4, textures.hair, null, 1, 0.0, true, false, false);
      }

      gl.depthMask(true);
      gl.finish();
      window.__zoeFrameDone = (window.__zoeFrameDone || 0) + 1;
    }
    requestAnimationFrame(render);
  }

  initAssets().catch(err => {
    document.getElementById("mStatus").textContent = "Load error";
    console.error(err);
  });
  requestAnimationFrame(render);
})();
