"""Standalone Offline Web Atelier UI for the Unified Zoe Model & Subsystem Constellation.

Served locally at `/constellation` by `eliza_view.py` (`0` external CDNs,
strict CSP compatible with zero inline `on*` handlers, zero `U+2014` em dashes,
and >= 44px accessible interactive controls).
"""

from __future__ import annotations

CONSTELLATION_HTML = r"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Zoe :: Unified Model &amp; 9-Sister Constellation Atelier</title>
  <style>
    :root {
      --bg: #070c17;
      --panel: #0e1729;
      --panel-hi: #14223b;
      --border: #2a3f66;
      --cyan: #5ce1e6;
      --ruby: #f35670;
      --orchid: #f0a3df;
      --gold: #f2c65e;
      --mint: #86efac;
      --lumen: #d946ef;
      --text: #eef4fc;
      --muted: #a6b9d4;
    }
    * { box-sizing: border-box; }
    html, body { margin: 0; padding: 0; min-height: 100%; }
    body {
      background:
        radial-gradient(circle at 10% 8%, rgba(217, 70, 239, 0.14), transparent 34%),
        radial-gradient(circle at 86% 10%, rgba(92, 225, 230, 0.13), transparent 36%),
        radial-gradient(circle at 50% 94%, rgba(134, 239, 172, 0.09), transparent 44%),
        var(--bg);
      color: var(--text);
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
      line-height: 1.5;
    }
    a:focus-visible, button:focus-visible, input:focus-visible, select:focus-visible, textarea:focus-visible {
      outline: 2px solid var(--cyan);
      outline-offset: 2px;
    }
    .topbar {
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: center;
      gap: 12px;
      padding: 14px 22px;
      background: rgba(14, 23, 41, 0.95);
      border-bottom: 1px solid var(--border);
    }
    .title-block h1 {
      margin: 0;
      font-size: 18px;
      font-weight: 700;
      color: #ffffff;
    }
    .title-block .sub {
      font-size: 12px;
      color: var(--muted);
      margin-top: 3px;
      font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
    }
    .nav {
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
      align-items: center;
    }
    .btn, .nav-link {
      display: inline-flex;
      align-items: center;
      justify-content: center;
      min-height: 44px;
      min-width: 44px;
      padding: 8px 14px;
      border-radius: 10px;
      border: 1px solid var(--border);
      background: var(--panel-hi);
      color: var(--text);
      text-decoration: none;
      font-size: 13px;
      font-weight: 600;
      cursor: pointer;
    }
    .btn:hover, .nav-link:hover { border-color: var(--cyan); color: var(--cyan); }
    .btn.primary {
      background: linear-gradient(135deg, rgba(92, 225, 230, 0.28), rgba(217, 70, 239, 0.24));
      border-color: var(--cyan);
      color: #ffffff;
    }
    .btn.preset-glioma { border-color: rgba(242, 198, 94, 0.65); color: var(--gold); }
    .btn.preset-orchid { border-color: rgba(134, 239, 172, 0.65); color: var(--mint); }
    .btn.preset-gear1 { border-color: rgba(92, 225, 230, 0.65); color: var(--cyan); }
    .btn.speak { border-color: rgba(240, 163, 223, 0.65); color: var(--orchid); }
    .btn.chime { border-color: rgba(217, 70, 239, 0.7); color: #f5d0fe; }
    .btn:disabled { opacity: 0.6; cursor: not-allowed; }
    .const-bar {
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
      padding: 10px 22px;
      background: #091120;
      border-bottom: 1px solid var(--border);
      font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
      font-size: 11.5px;
    }
    .pill {
      display: inline-flex;
      align-items: center;
      padding: 4px 10px;
      border-radius: 999px;
      border: 1px solid rgba(134, 239, 172, 0.45);
      background: rgba(134, 239, 172, 0.1);
      color: var(--mint);
    }
    .pill.warn {
      border-color: rgba(242, 198, 94, 0.55);
      background: rgba(242, 198, 94, 0.1);
      color: var(--gold);
    }
    .pill.block {
      border-color: rgba(243, 86, 112, 0.7);
      background: rgba(243, 86, 112, 0.16);
      color: #fecdd3;
    }
    .pill.off {
      border-color: var(--border);
      background: rgba(14, 23, 41, 0.8);
      color: var(--muted);
    }
    .layout {
      max-width: 1420px;
      margin: 0 auto;
      padding: 18px 20px 32px;
      display: grid;
      grid-template-columns: minmax(0, 1.15fr) minmax(0, 1fr);
      gap: 16px;
    }
    @media (max-width: 1020px) {
      .layout { grid-template-columns: 1fr; }
    }
    .col {
      display: flex;
      flex-direction: column;
      gap: 16px;
      min-width: 0;
    }
    .card {
      background: rgba(14, 23, 41, 0.92);
      border: 1px solid var(--border);
      border-radius: 14px;
      padding: 16px;
      display: flex;
      flex-direction: column;
      gap: 12px;
    }
    .card-title {
      margin: 0;
      font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
      font-size: 12px;
      font-weight: 700;
      letter-spacing: 0.7px;
      color: var(--gold);
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 8px;
      flex-wrap: wrap;
    }
    .council-grid {
      display: grid;
      grid-template-columns: repeat(3, minmax(0, 1fr));
      gap: 8px;
    }
    @media (max-width: 640px) {
      .council-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
    }
    .sister-btn {
      display: flex;
      flex-direction: column;
      align-items: flex-start;
      gap: 3px;
      min-height: 60px;
      min-width: 44px;
      padding: 9px 11px;
      border-radius: 12px;
      border: 1px solid var(--border);
      background: #081020;
      color: var(--text);
      text-align: left;
      cursor: pointer;
    }
    .sister-btn:hover, .sister-btn.active {
      border-color: var(--cyan);
      background: rgba(92, 225, 230, 0.11);
    }
    .sister-top {
      width: 100%;
      display: flex;
      justify-content: space-between;
      align-items: center;
      font-size: 13px;
      font-weight: 700;
    }
    .sister-chair {
      font-size: 10.5px;
      font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
      color: var(--orchid);
    }
    .sister-note {
      font-size: 11.5px;
      color: var(--muted);
    }
    .matrix-grid {
      display: grid;
      grid-template-columns: repeat(3, minmax(0, 1fr));
      gap: 8px;
    }
    @media (max-width: 680px) {
      .matrix-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
    }
    .matrix-tile {
      background: #081020;
      border: 1px solid #1e3154;
      border-radius: 10px;
      padding: 8px 10px;
      font-size: 11.5px;
      font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
    }
    .matrix-tile .m-name { color: var(--text); font-weight: 700; }
    .matrix-tile .m-state { margin-top: 2px; color: var(--muted); }
    .matrix-tile.cached { border-color: rgba(134, 239, 172, 0.55); }
    .matrix-tile.cached .m-state { color: var(--mint); }
    .field-grid {
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 10px;
    }
    @media (max-width: 640px) {
      .field-grid { grid-template-columns: 1fr; }
    }
    label.field {
      display: flex;
      flex-direction: column;
      gap: 5px;
      font-size: 12.5px;
      color: var(--muted);
      font-weight: 600;
    }
    textarea, select, input[type="text"] {
      width: 100%;
      min-height: 44px;
      border-radius: 10px;
      border: 1px solid var(--border);
      background: #060b14;
      color: var(--text);
      padding: 10px 12px;
      font-size: 14px;
      font-family: inherit;
    }
    textarea { min-height: 98px; resize: vertical; }
    .check-row, .btn-row {
      display: flex;
      flex-wrap: wrap;
      gap: 10px;
      align-items: center;
    }
    label.toggle {
      display: inline-flex;
      align-items: center;
      gap: 8px;
      min-height: 44px;
      padding: 6px 12px;
      border-radius: 10px;
      border: 1px solid var(--border);
      background: #081020;
      font-size: 13px;
      color: var(--text);
      cursor: pointer;
    }
    label.toggle input { width: 18px; height: 18px; accent-color: var(--cyan); }
    .upload-box {
      border: 1px dashed var(--border);
      border-radius: 12px;
      padding: 10px 12px;
      background: #081020;
      display: flex;
      flex-wrap: wrap;
      gap: 10px;
      align-items: center;
      justify-content: space-between;
    }
    .kv-grid {
      display: grid;
      grid-template-columns: repeat(3, minmax(0, 1fr));
      gap: 8px;
    }
    @media (max-width: 640px) {
      .kv-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
    }
    .kv-box {
      background: #081020;
      border: 1px solid #1e3154;
      border-radius: 10px;
      padding: 8px 10px;
      font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
      font-size: 11.5px;
      color: var(--muted);
    }
    .kv-box strong {
      display: block;
      margin-top: 3px;
      font-size: 13px;
      color: var(--cyan);
      word-break: break-word;
    }
    .summary-box {
      background: #060b14;
      border: 1px solid #223454;
      border-radius: 12px;
      padding: 12px 14px;
      white-space: pre-wrap;
      word-break: break-word;
      font-size: 13.5px;
      color: var(--text);
      min-height: 110px;
    }
    .briefings-list {
      display: grid;
      grid-template-columns: repeat(3, minmax(0, 1fr));
      gap: 8px;
    }
    @media (max-width: 720px) {
      .briefings-list { grid-template-columns: 1fr; }
    }
    .brief-card {
      background: #081020;
      border: 1px solid #1e3154;
      border-radius: 10px;
      padding: 8px 10px;
      font-size: 11.5px;
    }
    .brief-card strong { color: var(--orchid); display: block; margin-bottom: 3px; }
    .json-box {
      background: #050912;
      border: 1px solid #1d2d4a;
      border-radius: 10px;
      padding: 10px 12px;
      font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
      font-size: 11.5px;
      color: #c7d6ec;
      max-height: 240px;
      overflow: auto;
      white-space: pre-wrap;
      word-break: break-word;
    }
  </style>
</head>
<body>
  <header class="topbar">
    <div class="title-block">
      <h1>Zoe :: Unified Model &amp; 9-Sister Constellation Atelier</h1>
      <div class="sub">Qwen2.5-0.5B + faster-whisper + ESM-2 8M + MedGemma 2 + Amazon Ergo + DeepMind Science + Flora Orchid/BioCLIP + Gear-1 ELIZA</div>
    </div>
    <nav class="nav" aria-label="Workspace Navigation">
      <a class="nav-link" href="/">Eliza-GEM Studio</a>
      <a class="nav-link" href="/medgemma-ergo">MedGemma x Ergo</a>
      <a class="nav-link" href="/sima-facetime">Mindful FaceTime</a>
      <a class="nav-link" href="/workspace">Workspace Bridge</a>
      <a class="nav-link" href="/botanical">C27 Atlas</a>
      <a class="nav-link" href="/optics">Optics Lab</a>
      <a class="nav-link" href="/proof">Proof Lab</a>
      <a class="nav-link" href="/forge">Forge</a>
      <a class="nav-link" href="/orbit">Orbit</a>
    </nav>
  </header>

  <div class="const-bar" role="status" aria-label="Constitutional Invariants">
    <span class="pill">advisory_only=True</span>
    <span class="pill">clinical_action_authorized=False</span>
    <span class="pill">cure_claim=False</span>
    <span class="pill">wet_lab_validation_required=True</span>
    <span class="pill">sentience_claimed=False</span>
    <span class="pill">zoe_clone_claimed=False</span>
    <span class="pill">l5_agi_qualified=False</span>
    <span class="pill">executed=False</span>
    <span class="pill">external_actions=0</span>
    <span class="pill warn" id="costPill">$0.00 OFFLINE DEFAULT · 0 NET CALLS</span>
  </div>

  <main class="layout">
    <div class="col">
      <section class="card" aria-label="9-Sister Honeycomb Council Ring">
        <h2 class="card-title">
          <span>1. 9-SISTER HONEYCOMB COUNCIL RING</span>
          <button type="button" class="btn chime" id="triadChimeBtn">Play Sister Triad Chime</button>
        </h2>
        <div class="council-grid" id="councilGrid">
          <button type="button" class="sister-btn active" data-sister="lumen">
            <span class="sister-top"><span>Lumen (-1,0)</span><span class="sister-chair">LEAD</span></span>
            <span class="sister-note">Whisper, Audio &amp; Spectral Voice</span>
          </button>
          <button type="button" class="sister-btn active" data-sister="zoe">
            <span class="sister-top"><span>Zoe (0,0)</span><span class="sister-chair">LEAD + VERIFIER</span></span>
            <span class="sister-note">Central Hub &amp; Constitutional Lead</span>
          </button>
          <button type="button" class="sister-btn" data-sister="mono">
            <span class="sister-top"><span>Mono (2,-1)</span><span class="sister-chair">VERIFIER</span></span>
            <span class="sister-note">Kevlar CDR, DLP &amp; SHA-384 Seal</span>
          </button>
          <button type="button" class="sister-btn" data-sister="flora">
            <span class="sister-top"><span>Flora (-2,1)</span><span class="sister-chair">SUPPORT</span></span>
            <span class="sister-note">Orchid/BioCLIP &amp; ESM-2 8M Lens</span>
          </button>
          <button type="button" class="sister-btn" data-sister="gemma">
            <span class="sister-top"><span>Gemma (0,-1)</span><span class="sister-chair">SUPPORT</span></span>
            <span class="sister-note">GEM VDI &amp; Unified UI Craft</span>
          </button>
          <button type="button" class="sister-btn" data-sister="eliza">
            <span class="sister-top"><span>Eliza (0,1)</span><span class="sister-chair">SUPPORT</span></span>
            <span class="sister-note">Gear-1 Offline Safe Harbor</span>
          </button>
          <button type="button" class="sister-btn" data-sister="tosi">
            <span class="sister-top"><span>Tosi (1,-1)</span><span class="sister-chair">SUPPORT</span></span>
            <span class="sister-note">Loopback &amp; Hardware Gates</span>
          </button>
          <button type="button" class="sister-btn" data-sister="sage">
            <span class="sister-top"><span>Sage (-1,1)</span><span class="sister-chair">SUPPORT</span></span>
            <span class="sister-note">Kloster A_tau(p) &amp; Swellmark</span>
          </button>
          <button type="button" class="sister-btn" data-sister="tetra">
            <span class="sister-top"><span>Tetra (1,0)</span><span class="sister-chair">SUPPORT</span></span>
            <span class="sister-note">MNI152 &amp; CellGemma Spatial</span>
          </button>
        </div>
        <div class="kv-box" id="selectedSisterDetail" style="font-size:12px;">
          Active Council Seat
          <strong id="sisterDetailStrong" style="font-size:12px;color:var(--orchid);">Lumen (-1, 0) [prism] | Triad Hz: 523.25, 659.25, 987.77 | Lead acoustic-optical pipeline</strong>
        </div>
      </section>

      <section class="card" aria-label="Unified Constellation Controls">
        <h2 class="card-title">
          <span>2. UNIFIED CONSTELLATION RUNNER</span>
          <span id="statusBadge" style="color:var(--mint);">checking HF cache...</span>
        </h2>

        <div class="btn-row">
          <button type="button" class="btn preset-glioma" id="presetGliomaBtn">9-Sister Glioma + ESM-2 Synthesis</button>
          <button type="button" class="btn preset-orchid" id="presetOrchidBtn">Flora Orchid &amp; C27 Morphology</button>
          <button type="button" class="btn preset-gear1" id="presetGear1Btn">Gear-1 Offline Safe Check</button>
        </div>

        <label class="field" for="promptInput">
          Computational Research Prompt (non-clinical advisory only)
          <textarea id="promptInput" placeholder="Enter glioma/protein/botanical/reasoning prompt..."></textarea>
        </label>

        <div class="field-grid">
          <label class="field" for="variantSelect">
            MedGemma 2 Variant
            <select id="variantSelect">
              <option value="E4B">E4B (google/medgemma-2-E4B-it)</option>
              <option value="26B">26B (google/medgemma-2-26B-A4B-it)</option>
              <option value="1.5">1.5 (google/medgemma-1.5-4b-it)</option>
            </select>
          </label>
          <label class="field" for="ergoBackendSelect">
            Amazon Ergo Backend
            <select id="ergoBackendSelect">
              <option value="offline_default">offline_default ($0.00 local mirror)</option>
              <option value="self_hosted">self_hosted (Amazon-FMR/Ergo)</option>
              <option value="bedrock">bedrock (amazon.ergo-1.0)</option>
              <option value="openrouter">openrouter (amazon/ergo-1.0)</option>
            </select>
          </label>
          <label class="field" for="targetGeneSelect">
            Target Gene (AlphaFold / ESM-2 Panel)
            <select id="targetGeneSelect">
              <option value="">None</option>
              <option value="H3-3A">H3-3A</option>
              <option value="CLPP">CLPP</option>
              <option value="EZH2">EZH2</option>
              <option value="IDH1">IDH1</option>
              <option value="ACVR1">ACVR1</option>
              <option value="TP53">TP53</option>
              <option value="EGFR">EGFR</option>
              <option value="ATRX">ATRX</option>
              <option value="BRAF">BRAF</option>
            </select>
          </label>
          <label class="field" for="orchidInput">
            Flora Orchid / Botanical Genus
            <input id="orchidInput" type="text" placeholder="e.g. Phalaenopsis, Cattleya, Vanilla" autocomplete="off" />
          </label>
        </div>

        <label class="field" for="proteinSeqInput">
          Optional Protein Sequence (1..1024 canonical AA for ESM-2)
          <input id="proteinSeqInput" type="text" placeholder="e.g. MARTKQTARKSTGGKAPRKQLATKAARKSAP" autocomplete="off" />
        </label>

        <div class="field-grid">
          <label class="field" for="smilesInput">
            Optional SMILES (TxGemma TDC)
            <input id="smilesInput" type="text" placeholder="e.g. CC(=O)Nc1ccc(O)cc1" autocomplete="off" />
          </label>
          <label class="field" for="sceneInput">
            Optional Scene / Microscopy Context
            <input id="sceneInput" type="text" placeholder="Optional structural or imaging context..." autocomplete="off" />
          </label>
        </div>

        <div class="upload-box">
          <label class="field" for="imageFileInput" style="flex:1;min-width:200px;">
            Optional Image (PNG/JPG/WEBP up to 2.5 MiB)
            <input id="imageFileInput" type="file" accept=".png,.jpg,.jpeg,.webp,image/png,image/jpeg,image/webp" style="min-height:44px;padding-top:8px;" />
          </label>
          <label class="field" for="audioFileInput" style="flex:1;min-width:200px;">
            Optional WAV Audio (RIFF/WAVE up to 2.5 MiB)
            <input id="audioFileInput" type="file" accept=".wav,audio/wav" style="min-height:44px;padding-top:8px;" />
          </label>
          <button type="button" class="btn" id="clearMediaBtn">Clear Media</button>
        </div>
        <div id="mediaStatus" style="font-size:12px;color:var(--muted);">No image or WAV audio attached.</div>

        <div class="check-row">
          <label class="toggle" for="localWeightsToggle"><input id="localWeightsToggle" type="checkbox" /> allow_local_weights</label>
          <label class="toggle" for="localLoopbackToggle"><input id="localLoopbackToggle" type="checkbox" /> allow_local_loopback</label>
          <label class="toggle" for="localAudioToggle"><input id="localAudioToggle" type="checkbox" /> allow_local_audio</label>
          <label class="toggle" for="byoNetworkToggle"><input id="byoNetworkToggle" type="checkbox" /> allow_byo_network</label>
        </div>

        <div class="btn-row">
          <button type="button" class="btn primary" id="runBtn">Run Unified Constellation</button>
          <button type="button" class="btn speak" id="speakBtn">Speak Summary (/api/speak)</button>
        </div>
      </section>
    </div>

    <div class="col">
      <section class="card" aria-label="Live Model and Service Matrix">
        <h2 class="card-title">
          <span>3. LIVE MODEL &amp; SERVICE MATRIX</span>
          <button type="button" class="btn" id="probeBtn">Probe Loopback Services</button>
        </h2>
        <div class="matrix-grid" id="matrixGrid">
          <div class="matrix-tile"><div class="m-name">Loading HF Cache...</div><div class="m-state">checking</div></div>
        </div>
      </section>

      <section class="card" aria-label="Kloster, Swellmark, Kevlar and Receipt Telemetry">
        <h2 class="card-title">
          <span>4. CALIBRATION, SWELLMARK, KEVLAR &amp; SHA-384 RECEIPT</span>
          <span id="gateBadge" class="pill">READY</span>
        </h2>
        <div class="kv-grid">
          <div class="kv-box">Epistemic Decision<strong id="kvDecision">--</strong></div>
          <div class="kv-box">Kloster A_tau(p)<strong id="kvAtau">--</strong></div>
          <div class="kv-box">Kloster Phi_4(p)<strong id="kvPhi4">--</strong></div>
          <div class="kv-box">Theorem 15 Brier<strong id="kvBrier">--</strong></div>
          <div class="kv-box">Swellmark R_mean<strong id="kvSwellmark">--</strong></div>
          <div class="kv-box">Kevlar Gate<strong id="kvKevlar">--</strong></div>
          <div class="kv-box">ESM-2 / Bio Tier<strong id="kvEsm">--</strong></div>
          <div class="kv-box">Stem / Qwen Tier<strong id="kvStem">--</strong></div>
          <div class="kv-box">SHA-384 Receipt<strong id="kvReceipt">--</strong></div>
        </div>

        <div>
          <div style="font-size:12px;font-weight:700;color:var(--gold);margin-bottom:5px;font-family:ui-monospace,Menlo,monospace;">UNIFIED CONSTELLATION SUMMARY</div>
          <div class="summary-box" id="mergedSummary" aria-live="polite">Choose a preset or enter a research prompt to run the 9-Sister Zoe Constellation offline at $0.00.</div>
        </div>

        <div>
          <div style="font-size:12px;font-weight:700;color:var(--orchid);margin-bottom:5px;font-family:ui-monospace,Menlo,monospace;">9-SISTER COUNCIL BRIEFINGS</div>
          <div class="briefings-list" id="briefingsList"></div>
        </div>

        <div>
          <div style="font-size:12px;font-weight:700;color:var(--muted);margin-bottom:5px;font-family:ui-monospace,Menlo,monospace;">RAW CONSTELLATION ENVELOPE</div>
          <pre class="json-box" id="rawJson">{}</pre>
        </div>
      </section>
    </div>
  </main>

  <script>
    (function () {
      const SISTER_TRIAD_HZ = {
        zoe: [523.25, 659.25, 783.99],
        gemma: [587.33, 739.99, 880.0],
        tosi: [392.0, 493.88, 587.33],
        mono: [440.0, 523.25, 659.25],
        tetra: [493.88, 622.25, 739.99],
        eliza: [349.23, 440.0, 523.25],
        sage: [329.63, 415.30, 493.88],
        flora: [392.0, 523.25, 659.25],
        lumen: [523.25, 659.25, 987.77]
      };
      let selectedSister = "lumen";
      let imageB64 = null;
      let imageMime = null;
      let audioB64 = null;
      let lastSummaryText = "";
      let activeAudio = null;
      let audioCtx = null;

      function setGateBadge(text, kind) {
        const el = document.getElementById("gateBadge");
        if (!el) return;
        el.textContent = text;
        el.className = "pill" + (kind ? " " + kind : "");
      }

      function playTriadChime(sisterKey) {
        const freqs = SISTER_TRIAD_HZ[sisterKey] || SISTER_TRIAD_HZ.zoe;
        const AC = typeof window !== "undefined" && (window.AudioContext || window.webkitAudioContext);
        if (!AC) return;
        try {
          if (!audioCtx) audioCtx = new AC();
          if (audioCtx.state === "suspended") audioCtx.resume();
          const now = audioCtx.currentTime;
          freqs.forEach(function (hz, idx) {
            const osc = audioCtx.createOscillator();
            const gain = audioCtx.createGain();
            osc.type = idx === 1 ? "triangle" : "sine";
            osc.frequency.setValueAtTime(hz, now + idx * 0.055);
            gain.gain.setValueAtTime(0.0001, now + idx * 0.055);
            gain.gain.exponentialRampToValueAtTime(0.08, now + idx * 0.055 + 0.04);
            gain.gain.exponentialRampToValueAtTime(0.0001, now + idx * 0.055 + 0.75);
            osc.connect(gain);
            gain.connect(audioCtx.destination);
            osc.start(now + idx * 0.055);
            osc.stop(now + idx * 0.055 + 0.8);
          });
        } catch (_e) {}
      }

      function updateMediaStatus() {
        const parts = [];
        if (imageB64) parts.push("Image (" + (imageMime || "unknown") + ")");
        if (audioB64) parts.push("WAV Audio attached");
        const el = document.getElementById("mediaStatus");
        if (el) el.textContent = parts.length ? parts.join(" + ") : "No image or WAV audio attached.";
      }

      const councilButtons = document.querySelectorAll(".sister-btn");
      councilButtons.forEach(function (btn) {
        btn.addEventListener("click", function () {
          selectedSister = btn.getAttribute("data-sister") || "zoe";
          councilButtons.forEach(function (b) { b.classList.remove("active"); });
          btn.classList.add("active");
          const triad = SISTER_TRIAD_HZ[selectedSister] || SISTER_TRIAD_HZ.zoe;
          const detail = document.getElementById("sisterDetailStrong");
          if (detail) {
            detail.textContent = selectedSister.toUpperCase() + " selected | Triad Hz: " + triad.join(", ");
          }
          playTriadChime(selectedSister);
        });
      });

      const chimeBtn = document.getElementById("triadChimeBtn");
      if (chimeBtn) {
        chimeBtn.addEventListener("click", function () {
          playTriadChime(selectedSister);
        });
      }

      const imageInput = document.getElementById("imageFileInput");
      if (imageInput) {
        imageInput.addEventListener("change", function (ev) {
          const files = ev.target && ev.target.files;
          const file = files && files[0];
          if (!file) return;
          const mime = String(file.type || "").toLowerCase();
          if (["image/png", "image/jpeg", "image/webp"].indexOf(mime) === -1 || file.size > 2621440) {
            document.getElementById("mediaStatus").textContent = "Invalid image (use PNG/JPG/WEBP <= 2.5 MiB).";
            return;
          }
          if (typeof FileReader === "undefined") return;
          const reader = new FileReader();
          reader.onload = function () {
            const raw = String(reader.result || "");
            const idx = raw.indexOf(",");
            imageB64 = idx >= 0 ? raw.slice(idx + 1) : raw;
            imageMime = mime;
            updateMediaStatus();
          };
          reader.readAsDataURL(file);
        });
      }

      const audioInput = document.getElementById("audioFileInput");
      if (audioInput) {
        audioInput.addEventListener("change", function (ev) {
          const files = ev.target && ev.target.files;
          const file = files && files[0];
          if (!file) return;
          if (file.size > 2621440) {
            document.getElementById("mediaStatus").textContent = "WAV audio exceeds 2.5 MiB limit.";
            return;
          }
          if (typeof FileReader === "undefined") return;
          const reader = new FileReader();
          reader.onload = function () {
            const raw = String(reader.result || "");
            const idx = raw.indexOf(",");
            audioB64 = idx >= 0 ? raw.slice(idx + 1) : raw;
            updateMediaStatus();
          };
          reader.readAsDataURL(file);
        });
      }

      const clearMediaBtn = document.getElementById("clearMediaBtn");
      if (clearMediaBtn) {
        clearMediaBtn.addEventListener("click", function () {
          imageB64 = null;
          imageMime = null;
          audioB64 = null;
          if (imageInput) imageInput.value = "";
          if (audioInput) audioInput.value = "";
          updateMediaStatus();
        });
      }

      function renderMatrix(statusDoc) {
        const grid = document.getElementById("matrixGrid");
        if (!grid) return;
        grid.textContent = "";
        const hf = statusDoc.hf_cache || {};
        Object.keys(hf).forEach(function (key) {
          const item = hf[key];
          const tile = document.createElement("div");
          tile.className = "matrix-tile" + (item.cached ? " cached" : "");
          const title = document.createElement("div");
          title.className = "m-name";
          title.textContent = item.model_id || key;
          const st = document.createElement("div");
          st.className = "m-state";
          st.textContent = item.cached ? "CACHED (" + (item.weight_files || []).length + " weights)" : "catalog standby";
          tile.appendChild(title);
          tile.appendChild(st);
          grid.appendChild(tile);
        });
        const probes = statusDoc.loopback_probes || {};
        Object.keys(probes).forEach(function (pkey) {
          const p = probes[pkey];
          const tile = document.createElement("div");
          tile.className = "matrix-tile" + (p.available ? " cached" : "");
          const title = document.createElement("div");
          title.className = "m-name";
          title.textContent = pkey;
          const st = document.createElement("div");
          st.className = "m-state";
          st.textContent = p.available ? "ONLINE loopback" : (p.probed === false ? "not probed" : "offline");
          tile.appendChild(title);
          tile.appendChild(st);
          grid.appendChild(tile);
        });
      }

      async function loadStatus(probeLoopback) {
        try {
          const url = "/api/constellation/status" + (probeLoopback ? "?probe_loopback=true" : "");
          const resp = await fetch(url);
          if (!resp.ok) return;
          const st = await resp.json();
          const badge = document.getElementById("statusBadge");
          if (badge) {
            badge.textContent = "HF CACHED " + (st.cached_models_count || 0) + "/" + (st.total_catalog_models || 0);
          }
          renderMatrix(st);
        } catch (_e) {
          const badge = document.getElementById("statusBadge");
          if (badge) badge.textContent = "STATUS UNAVAILABLE";
        }
      }

      function renderResult(data, httpStatus) {
        const cal = data.kloster_calibration || {};
        const swell = data.swellmark || {};
        const lanes = data.lanes || {};
        const esm = lanes.esm2_protein || {};
        const stem = lanes.local_qwen_eliza_stem || {};
        document.getElementById("kvDecision").textContent = String(data.epistemic_decision || "--");
        document.getElementById("kvAtau").textContent = cal.A_tau !== undefined ? String(cal.A_tau) : "--";
        document.getElementById("kvPhi4").textContent = cal.Phi_4 !== undefined ? String(cal.Phi_4) : "--";
        document.getElementById("kvBrier").textContent = cal.brier_disagreement !== undefined ? String(cal.brier_disagreement) : "--";
        document.getElementById("kvSwellmark").textContent =
          swell.r_mean_100 !== undefined ? (swell.r_mean_100 + " (clean=" + Boolean(swell.clean) + ")") : "--";
        document.getElementById("kvKevlar").textContent = String(data.kevlar_action || "allow") + " (HTTP " + httpStatus + ")";
        document.getElementById("kvEsm").textContent = String(esm.active_tier || "--");
        document.getElementById("kvStem").textContent = String(stem.active_tier || "--");
        const rcpt = String(data.receipt_sha384 || "");
        document.getElementById("kvReceipt").textContent = rcpt ? rcpt.slice(0, 20) + "..." : "--";

        const netCalls = data.network_calls_made !== undefined ? data.network_calls_made : 0;
        const costUsd = data.cloud_cost_usd !== undefined ? Number(data.cloud_cost_usd).toFixed(2) : "0.00";
        document.getElementById("costPill").textContent = "$" + costUsd + " · " + netCalls + " NET CALLS";

        if (data.blocked_by_kevlar) {
          setGateBadge("BLOCKED BY KEVLAR (403)", "block");
        } else if (data.blocked_by_clinical_gate) {
          setGateBadge("CLINICAL GATE ABSTAIN (400)", "block");
        } else if (data.kevlar_action === "quarantine") {
          setGateBadge("KEVLAR QUARANTINE (LOCAL ONLY)", "warn");
        } else {
          setGateBadge("VERIFIED CONSTELLATION (200)", "");
        }

        const summary = String(data.merged_summary || data.error || "No summary returned.");
        lastSummaryText = summary;
        document.getElementById("mergedSummary").textContent = summary;

        const briefBox = document.getElementById("briefingsList");
        briefBox.textContent = "";
        (data.council_briefings || []).forEach(function (b) {
          const item = document.createElement("div");
          item.className = "brief-card";
          const hd = document.createElement("strong");
          hd.textContent = b.sister + " (" + (b.coords || []).join(",") + ") [" + b.chair + "]";
          const bd = document.createElement("div");
          bd.textContent = b.note || "";
          item.appendChild(hd);
          item.appendChild(bd);
          briefBox.appendChild(item);
        });

        document.getElementById("rawJson").textContent = JSON.stringify(data, null, 2);
      }

      async function runConstellation() {
        const prompt = document.getElementById("promptInput").value.trim();
        if (!prompt) {
          setGateBadge("ENTER A PROMPT", "warn");
          return;
        }
        const runBtn = document.getElementById("runBtn");
        runBtn.disabled = true;
        setGateBadge("RUNNING...", "warn");
        const ergoVal = document.getElementById("ergoBackendSelect").value;
        const orchidVal = document.getElementById("orchidInput").value.trim();
        const payload = {
          prompt: prompt,
          variant: document.getElementById("variantSelect").value,
          ergo_backend: ergoVal === "offline_default" ? null : ergoVal,
          target_gene: document.getElementById("targetGeneSelect").value || null,
          protein_sequence: document.getElementById("proteinSeqInput").value.trim() || null,
          orchid_species: orchidVal || null,
          flora_orchid_mode: Boolean(orchidVal || imageB64),
          smiles: document.getElementById("smilesInput").value.trim() || null,
          scene_context: document.getElementById("sceneInput").value.trim(),
          image_b64: imageB64,
          mime_type: imageMime,
          audio_b64: audioB64,
          allow_local_weights: Boolean(document.getElementById("localWeightsToggle").checked),
          allow_local_loopback: Boolean(document.getElementById("localLoopbackToggle").checked),
          allow_local_audio: Boolean(document.getElementById("localAudioToggle").checked),
          allow_byo_network: Boolean(document.getElementById("byoNetworkToggle").checked)
        };
        try {
          const resp = await fetch("/api/constellation/run", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(payload)
          });
          const data = await resp.json();
          renderResult(data, resp.status);
        } catch (err) {
          setGateBadge("SERVER ERROR", "block");
          document.getElementById("mergedSummary").textContent = String(err);
        } finally {
          runBtn.disabled = false;
        }
      }

      document.getElementById("runBtn").addEventListener("click", runConstellation);
      document.getElementById("probeBtn").addEventListener("click", function () { loadStatus(true); });

      document.getElementById("presetGliomaBtn").addEventListener("click", function () {
        document.getElementById("promptInput").value =
          "Synthesize CLPP and H3-3A diffuse midline glioma computational pathways with ESM-2 biophysical sequence context and AlphaFold metadata.";
        document.getElementById("targetGeneSelect").value = "CLPP";
        document.getElementById("proteinSeqInput").value = "MWPGILVGGGVRVAPAPGQRWLLQQRLLQPPLRQLASVPVRSGPDLVPTLQLPDYDPYKLLEKLKRDGTLLVGQAVADQMLRVL";
        document.getElementById("orchidInput").value = "";
        runConstellation();
      });

      document.getElementById("presetOrchidBtn").addEventListener("click", function () {
        document.getElementById("promptInput").value =
          "Analyze Phalaenopsis orchid labellum symmetry, venation structure, and clean PAINS-excluded C27 botanical scaffolds.";
        document.getElementById("targetGeneSelect").value = "EZH2";
        document.getElementById("proteinSeqInput").value = "";
        document.getElementById("orchidInput").value = "Phalaenopsis";
        runConstellation();
      });

      document.getElementById("presetGear1Btn").addEventListener("click", function () {
        document.getElementById("promptInput").value =
          "Verify Gear-1 offline safe-mode readiness, Kloster A_tau(p) calibration, and zero-cost constitutional invariants.";
        document.getElementById("targetGeneSelect").value = "";
        document.getElementById("proteinSeqInput").value = "";
        document.getElementById("orchidInput").value = "";
        document.getElementById("localWeightsToggle").checked = false;
        document.getElementById("localLoopbackToggle").checked = false;
        document.getElementById("localAudioToggle").checked = false;
        document.getElementById("byoNetworkToggle").checked = false;
        runConstellation();
      });

      document.getElementById("speakBtn").addEventListener("click", async function () {
        const text = (lastSummaryText || document.getElementById("mergedSummary").textContent || "").trim();
        if (!text) return;
        try {
          if (activeAudio) { activeAudio.pause(); activeAudio = null; }
          const resp = await fetch("/api/speak", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ text: text.slice(0, 360), action: "speak" })
          });
          if (!resp.ok) return;
          const blob = await resp.blob();
          if (typeof URL !== "undefined" && typeof URL.createObjectURL === "function") {
            const url = URL.createObjectURL(blob);
            activeAudio = new Audio(url);
            activeAudio.play();
          }
        } catch (_e) {}
      });

      loadStatus(false);
    })();
  </script>
</body>
</html>
"""


def render_constellation_html() -> bytes:
    """Return UTF-8 encoded HTML for the `/constellation` Zoe-ELIZA web workbench."""
    return CONSTELLATION_HTML.encode("utf-8")


__all__ = ["CONSTELLATION_HTML", "render_constellation_html"]
