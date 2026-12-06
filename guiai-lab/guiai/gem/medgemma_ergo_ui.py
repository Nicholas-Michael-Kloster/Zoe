"""Standalone Offline Web Atelier UI for MedGemma 2 x Amazon Ergo x Zoe.

Served locally at `/medgemma-ergo` by `eliza_view.py` (`0` external CDNs,
strict CSP compatible, zero `U+2014` em dashes, >= 44px accessible controls).
"""

from __future__ import annotations

MEDGEMMA_ERGO_HTML = r"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Zoe :: MedGemma 2 x Amazon Ergo Research Lab</title>
  <style>
    :root {
      --bg: #070d18;
      --panel: #0e1729;
      --panel-hi: #14223b;
      --border: #2a3f66;
      --cyan: #5ce1e6;
      --ruby: #ef445a;
      --orchid: #f0a3df;
      --gold: #f2c65e;
      --mint: #86efac;
      --text: #eef4fc;
      --muted: #a6b9d4;
    }
    * { box-sizing: border-box; }
    html, body { margin: 0; padding: 0; min-height: 100%; }
    body {
      background:
        radial-gradient(circle at 12% 10%, rgba(92, 225, 230, 0.13), transparent 36%),
        radial-gradient(circle at 86% 12%, rgba(240, 163, 223, 0.11), transparent 38%),
        radial-gradient(circle at 50% 94%, rgba(134, 239, 172, 0.08), transparent 44%),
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
      background: rgba(14, 23, 41, 0.94);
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
      background: linear-gradient(135deg, rgba(92, 225, 230, 0.28), rgba(240, 163, 223, 0.22));
      border-color: var(--cyan);
      color: #ffffff;
    }
    .btn.demo-glioma {
      border-color: rgba(242, 198, 94, 0.65);
      color: var(--gold);
    }
    .btn.demo-orchid {
      border-color: rgba(134, 239, 172, 0.65);
      color: var(--mint);
    }
    .btn.speak {
      border-color: rgba(240, 163, 223, 0.65);
      color: var(--orchid);
    }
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
      border-color: rgba(239, 68, 90, 0.65);
      background: rgba(239, 68, 90, 0.14);
      color: #fecdd3;
    }
    .grid {
      max-width: 1380px;
      margin: 0 auto;
      padding: 18px 20px 32px;
      display: grid;
      grid-template-columns: minmax(0, 1.15fr) minmax(0, 1fr);
      gap: 16px;
    }
    @media (max-width: 980px) {
      .grid { grid-template-columns: 1fr; }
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
    textarea { min-height: 112px; resize: vertical; }
    .check-row {
      display: flex;
      flex-wrap: wrap;
      gap: 12px;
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
    .drop-zone {
      border: 1px dashed var(--border);
      border-radius: 12px;
      padding: 12px;
      background: #081020;
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 10px;
    }
    .drop-zone.dragover {
      border-color: var(--cyan);
      background: rgba(92, 225, 230, 0.08);
    }
    .btn-row {
      display: flex;
      flex-wrap: wrap;
      gap: 10px;
      align-items: center;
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
      font-size: 13.5px;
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
      min-height: 120px;
    }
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
      <h1>Zoe :: MedGemma 2 x Amazon Ergo Research Lab</h1>
      <div class="sub">Gemma 4 MedGemma 2 (E4B / 26B MoE / 1.5 fallback) + Amazon Ergo 1M-Context + Kloster A_tau(p) &amp; Kevlar CDR</div>
    </div>
    <nav class="nav" aria-label="Workspace Navigation">
      <a class="nav-link" href="/">Eliza-GEM Studio</a>
      <a class="nav-link" href="/constellation">Constellation</a>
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

  <main class="grid">
    <section class="card" aria-label="MedGemma 2 and Ergo Input Controls">
      <h2 class="card-title">
        <span>A. RESEARCH PIPELINE CONTROLS</span>
        <span id="statusBadge" style="color:var(--mint);">checking status...</span>
      </h2>

      <label class="field" for="promptInput">
        Computational Research Prompt (non-clinical advisory only)
        <textarea id="promptInput" placeholder="Enter preclinical oncology, structural biology, or botanical orchid morphology prompt..."></textarea>
      </label>

      <div class="field-grid">
        <label class="field" for="variantSelect">
          MedGemma 2 Variant
          <select id="variantSelect">
            <option value="E4B">E4B (google/medgemma-2-E4B-it, default)</option>
            <option value="26B">26B (google/medgemma-2-26B-A4B-it MoE)</option>
            <option value="1.5">1.5 (google/medgemma-1.5-4b-it fallback)</option>
          </select>
        </label>

        <label class="field" for="ergoBackendSelect">
          Amazon Ergo Backend
          <select id="ergoBackendSelect">
            <option value="offline_default">offline_default ($0.00 local mirror)</option>
            <option value="self_hosted">self_hosted (Amazon-FMR/Ergo vLLM/SGLang)</option>
            <option value="bedrock">bedrock (amazon.ergo-1.0 zero-retention)</option>
            <option value="openrouter">openrouter (amazon/ergo-1.0 zero-retention)</option>
          </select>
        </label>

        <label class="field" for="targetGeneSelect">
          Target Gene Panel (AlphaFold / AlphaMissense)
          <select id="targetGeneSelect">
            <option value="">None (general research)</option>
            <option value="H3-3A">H3-3A (H3K27M DMG)</option>
            <option value="CLPP">CLPP (ONC201 target)</option>
            <option value="EZH2">EZH2 (PRC2 epigenetic)</option>
            <option value="IDH1">IDH1 (glioma metabolism)</option>
            <option value="ACVR1">ACVR1 (BMP receptor)</option>
            <option value="TP53">TP53 (tumor suppressor)</option>
            <option value="EGFR">EGFR (RTK signaling)</option>
            <option value="ATRX">ATRX (chromatin remodeler)</option>
            <option value="BRAF">BRAF (MAPK pathway)</option>
          </select>
        </label>

        <label class="field" for="smilesInput">
          Optional SMILES (TxGemma TDC Prompt)
          <input id="smilesInput" type="text" placeholder="e.g. CC(=O)Nc1ccc(O)cc1" autocomplete="off" />
        </label>
      </div>

      <label class="field" for="sceneInput">
        Optional Scene / Microscopy Context
        <input id="sceneInput" type="text" placeholder="Optional structural, imaging, or assay context..." autocomplete="off" />
      </label>

      <div class="drop-zone" id="imageDropZone">
        <div>
          <label class="field" for="imageFileInput" style="color:var(--text);">
            Optional Image Attachment (PNG, JPG, WEBP up to 2.5 MiB)
            <input id="imageFileInput" type="file" accept=".png,.jpg,.jpeg,.webp,image/png,image/jpeg,image/webp" style="min-height:44px;padding-top:8px;" />
          </label>
          <div id="imageStatus" style="font-size:12px;color:var(--muted);margin-top:4px;">No image attached.</div>
        </div>
        <button type="button" class="btn" id="clearImageBtn">Clear Image</button>
      </div>

      <div class="check-row">
        <label class="toggle" for="floraOrchidToggle">
          <input id="floraOrchidToggle" type="checkbox" />
          Flora Botanical / Orchid Lens (-2, 1)
        </label>
        <label class="toggle" for="loopbackToggle">
          <input id="loopbackToggle" type="checkbox" />
          Opt-in Local Loopback Server
        </label>
        <label class="toggle" for="byoToggle">
          <input id="byoToggle" type="checkbox" />
          Opt-in BYO Network Egress
        </label>
      </div>

      <div class="btn-row">
        <button type="button" class="btn primary" id="runBtn">Run Merged MedGemma 2 + Ergo</button>
        <button type="button" class="btn demo-glioma" id="demoGliomaBtn">Run Preclinical Glioma Demo</button>
        <button type="button" class="btn demo-orchid" id="demoOrchidBtn">Run Orchid Morphology Demo</button>
        <button type="button" class="btn speak" id="speakBtn">Speak Summary</button>
      </div>
    </section>

    <section class="card" aria-label="Telemetry, Calibration, and Output">
      <h2 class="card-title">
        <span>B. CALIBRATION, KEVLAR CDR &amp; SYNTHESIS OUTPUT</span>
        <span id="gateBadge" class="pill">READY</span>
      </h2>

      <div class="kv-grid">
        <div class="kv-box">Epistemic Decision<strong id="kvDecision">--</strong></div>
        <div class="kv-box">Kloster A_tau(p)<strong id="kvAtau">--</strong></div>
        <div class="kv-box">Kloster Phi_4(p)<strong id="kvPhi4">--</strong></div>
        <div class="kv-box">Theorem 15 Brier<strong id="kvBrier">--</strong></div>
        <div class="kv-box">Kevlar Gate<strong id="kvKevlar">--</strong></div>
        <div class="kv-box">Net Calls / Cost<strong id="kvCost">0 / $0.00</strong></div>
        <div class="kv-box">MedGemma 2 Tier<strong id="kvMgTier">--</strong></div>
        <div class="kv-box">Ergo Tier<strong id="kvErgoTier">--</strong></div>
        <div class="kv-box">SHA-384 Receipt<strong id="kvReceipt">--</strong></div>
      </div>

      <div class="kv-box" style="font-size:12px;">
        9-Sister Honeycomb Council Triad
        <strong id="councilLine" style="font-size:12px;color:var(--mint);">Lead: zoe (0,0) | Support: sage (-1,1), gemma (0,-1), flora (-2,1) | Verifier: mono (2,-1)</strong>
      </div>

      <div>
        <div style="font-size:12px;font-weight:700;color:var(--gold);margin-bottom:5px;font-family:ui-monospace,Menlo,monospace;">MERGED ADVISORY SUMMARY</div>
        <div class="summary-box" id="mergedSummary" aria-live="polite">Submit a research prompt or click a 1-click demo preset to run the merged MedGemma 2 x Amazon Ergo pipeline offline.</div>
      </div>

      <div id="floraCard" class="kv-box" style="display:none;font-size:12px;">
        Flora Botanical / Orchid Lens Output
        <strong id="floraText" style="font-size:12px;color:var(--mint);font-weight:500;"></strong>
      </div>

      <div>
        <div style="font-size:12px;font-weight:700;color:var(--muted);margin-bottom:5px;font-family:ui-monospace,Menlo,monospace;">RAW STRUCTURED PAYLOAD</div>
        <pre class="json-box" id="rawJson">{}</pre>
      </div>
    </section>
  </main>

  <script>
    (function () {
      let imageB64 = null;
      let imageMime = null;
      let lastSummaryText = "";
      let activeAudio = null;

      function setGateBadge(text, kind) {
        const el = document.getElementById("gateBadge");
        el.textContent = text;
        el.className = "pill" + (kind ? " " + kind : "");
      }

      function attachImageFile(file) {
        if (!file) return;
        const allowed = ["image/png", "image/jpeg", "image/webp"];
        const mime = (file.type || "").toLowerCase();
        if (allowed.indexOf(mime) === -1) {
          document.getElementById("imageStatus").textContent = "Unsupported image type (use PNG, JPG, or WEBP).";
          return;
        }
        if (file.size > 2621440) {
          document.getElementById("imageStatus").textContent = "Image exceeds 2.5 MiB decoded limit.";
          return;
        }
        if (typeof FileReader === "undefined") {
          document.getElementById("imageStatus").textContent = "FileReader unavailable in this environment.";
          return;
        }
        const reader = new FileReader();
        reader.onload = function () {
          const res = String(reader.result || "");
          const idx = res.indexOf(",");
          imageB64 = idx >= 0 ? res.slice(idx + 1) : res;
          imageMime = mime;
          document.getElementById("imageStatus").textContent = "Attached: " + file.name + " (" + mime + ", " + file.size + " bytes)";
        };
        reader.readAsDataURL(file);
      }

      document.getElementById("imageFileInput").addEventListener("change", function (ev) {
        const files = ev.target && ev.target.files;
        if (files && files[0]) attachImageFile(files[0]);
      });

      const dropZone = document.getElementById("imageDropZone");
      dropZone.addEventListener("dragover", function (ev) {
        ev.preventDefault();
        dropZone.classList.add("dragover");
      });
      dropZone.addEventListener("dragleave", function () {
        dropZone.classList.remove("dragover");
      });
      dropZone.addEventListener("drop", function (ev) {
        ev.preventDefault();
        dropZone.classList.remove("dragover");
        const files = ev.dataTransfer && ev.dataTransfer.files;
        if (files && files[0]) attachImageFile(files[0]);
      });

      document.getElementById("clearImageBtn").addEventListener("click", function () {
        imageB64 = null;
        imageMime = null;
        document.getElementById("imageFileInput").value = "";
        document.getElementById("imageStatus").textContent = "No image attached.";
      });

      async function loadStatus() {
        try {
          const resp = await fetch("/api/medgemma-ergo/status");
          if (!resp.ok) return;
          const st = await resp.json();
          const tier = (st.medgemma2 && st.medgemma2.active_tier) || st.active_tier || "offline_default";
          document.getElementById("statusBadge").textContent = "ONLINE · " + tier;
        } catch (_e) {
          document.getElementById("statusBadge").textContent = "STATUS UNAVAILABLE";
        }
      }

      function renderResult(data, httpStatus) {
        const cal = data.kloster_calibration || {};
        const mg = data.medgemma2 || {};
        const er = data.ergo || {};
        const aTau = cal.A_tau !== undefined ? cal.A_tau : cal.a_tau;
        const phi4 = cal.Phi_4 !== undefined ? cal.Phi_4 : cal.phi_4;
        document.getElementById("kvDecision").textContent = String(data.epistemic_decision || "--");
        document.getElementById("kvAtau").textContent = aTau !== undefined ? String(aTau) : "--";
        document.getElementById("kvPhi4").textContent = phi4 !== undefined ? String(phi4) : "--";
        const brier = cal.brier_disagreement !== undefined ? cal.brier_disagreement : cal.theorem15_brier_disagreement;
        document.getElementById("kvBrier").textContent = brier !== undefined ? String(brier) : "--";
        document.getElementById("kvKevlar").textContent = String(data.kevlar_action || "allow") + " (HTTP " + httpStatus + ")";
        const netCalls = data.network_calls_made !== undefined ? data.network_calls_made : 0;
        const costUsd = data.cloud_cost_usd !== undefined ? Number(data.cloud_cost_usd).toFixed(2) : "0.00";
        document.getElementById("kvCost").textContent = netCalls + " / $" + costUsd;
        document.getElementById("costPill").textContent = "$" + costUsd + " · " + netCalls + " NET CALLS";
        document.getElementById("kvMgTier").textContent = String(mg.active_tier || mg.variant || "--");
        document.getElementById("kvErgoTier").textContent = String(er.active_tier || er.backend || "--");
        const rcpt = String(data.receipt_sha384 || "");
        document.getElementById("kvReceipt").textContent = rcpt ? rcpt.slice(0, 20) + "..." : "--";

        if (data.blocked_by_kevlar) {
          setGateBadge("BLOCKED BY KEVLAR (403)", "block");
        } else if (data.blocked_by_clinical_gate) {
          setGateBadge("CLINICAL GATE ABSTAIN (400)", "block");
        } else if (data.kevlar_action === "quarantine") {
          setGateBadge("KEVLAR QUARANTINE (LOCAL ONLY)", "warn");
        } else {
          setGateBadge("VERIFIED ADVISORY (200)", "");
        }

        if (data.council) {
          const c = data.council;
          const fmtSeat = function (s) {
            if (!s) return "";
            if (typeof s === "string") return s;
            const coords = Array.isArray(s.coords) ? "(" + s.coords.join(",") + ")" : "";
            return (s.sister || s.name || "") + (coords ? " " + coords : "");
          };
          const sup = Array.isArray(c.support) ? c.support.map(fmtSeat).join(", ") : fmtSeat(c.support);
          document.getElementById("councilLine").textContent =
            "Lead: " + (fmtSeat(c.lead) || "Zoe") + " | Support: " + sup + " | Verifier: " + (fmtSeat(c.verifier) || "Mono");
        }

        const summary = String(data.merged_summary || data.error || "No summary returned.");
        lastSummaryText = summary;
        document.getElementById("mergedSummary").textContent = summary;

        const floraCard = document.getElementById("floraCard");
        if (data.flora_orchid) {
          floraCard.style.display = "block";
          document.getElementById("floraText").textContent = JSON.stringify(data.flora_orchid, null, 2);
        } else {
          floraCard.style.display = "none";
        }
        document.getElementById("rawJson").textContent = JSON.stringify(data, null, 2);
      }

      async function runPipeline() {
        const prompt = document.getElementById("promptInput").value.trim();
        if (!prompt) {
          setGateBadge("ENTER A PROMPT", "warn");
          return;
        }
        const runBtn = document.getElementById("runBtn");
        runBtn.disabled = true;
        setGateBadge("RUNNING...", "warn");
        const ergoVal = document.getElementById("ergoBackendSelect").value;
        const payload = {
          prompt: prompt,
          variant: document.getElementById("variantSelect").value,
          ergo_backend: ergoVal === "offline_default" ? null : ergoVal,
          target_gene: document.getElementById("targetGeneSelect").value || null,
          smiles: document.getElementById("smilesInput").value.trim() || null,
          scene_context: document.getElementById("sceneInput").value.trim(),
          flora_orchid_mode: Boolean(document.getElementById("floraOrchidToggle").checked),
          allow_local_loopback: Boolean(document.getElementById("loopbackToggle").checked),
          allow_byo_network: Boolean(document.getElementById("byoToggle").checked),
          image_b64: imageB64,
          mime_type: imageMime
        };
        try {
          const resp = await fetch("/api/medgemma-ergo/run", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(payload)
          });
          const data = await resp.json();
          renderResult(data, resp.status);
        } catch (err) {
          setGateBadge("NETWORK/SERVER ERROR", "block");
          document.getElementById("mergedSummary").textContent = String(err);
        } finally {
          runBtn.disabled = false;
        }
      }

      document.getElementById("runBtn").addEventListener("click", runPipeline);

      document.getElementById("demoGliomaBtn").addEventListener("click", function () {
        document.getElementById("promptInput").value =
          "Synthesize H3-3A K28M diffuse midline glioma preclinical pathway vulnerabilities, AlphaFold structural context, and CLPP/EZH2 epigenetic dependencies.";
        document.getElementById("variantSelect").value = "E4B";
        document.getElementById("ergoBackendSelect").value = "offline_default";
        document.getElementById("targetGeneSelect").value = "H3-3A";
        document.getElementById("floraOrchidToggle").checked = false;
        runPipeline();
      });

      document.getElementById("demoOrchidBtn").addEventListener("click", function () {
        document.getElementById("promptInput").value =
          "Analyze Phalaenopsis orchid labellum symmetry, C27 botanical blood-brain barrier scaffolds, and computational structural homology.";
        document.getElementById("variantSelect").value = "E4B";
        document.getElementById("ergoBackendSelect").value = "offline_default";
        document.getElementById("targetGeneSelect").value = "EZH2";
        document.getElementById("floraOrchidToggle").checked = true;
        runPipeline();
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

      loadStatus();
    })();
  </script>
</body>
</html>
"""


def render_medgemma_ergo_html() -> bytes:
    """Return UTF-8 encoded HTML for the `/medgemma-ergo` Zoe-ELIZA web workbench."""
    return MEDGEMMA_ERGO_HTML.encode("utf-8")


__all__ = ["MEDGEMMA_ERGO_HTML", "render_medgemma_ergo_html"]
