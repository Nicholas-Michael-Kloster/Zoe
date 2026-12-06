"""Standalone Offline Web Atelier UI for Zoe Mindful FaceTime & Guided Vision Studio.

Served locally at `/sima-facetime` by `eliza_view.py` (`0` external CDNs,
strict CSP compatible with zero inline `on*` handlers, zero `U+2014` em dashes,
and >= 44px accessible interactive controls).
"""

from __future__ import annotations

SIMA_FACETIME_HTML = r"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Zoe :: Mindful FaceTime &amp; Guided Vision Studio</title>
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
        radial-gradient(circle at 12% 8%, rgba(92, 225, 230, 0.14), transparent 36%),
        radial-gradient(circle at 86% 12%, rgba(240, 163, 223, 0.12), transparent 38%),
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
      background: linear-gradient(135deg, rgba(92, 225, 230, 0.28), rgba(240, 163, 223, 0.22));
      border-color: var(--cyan);
      color: #ffffff;
    }
    .btn.accent {
      border-color: rgba(242, 198, 94, 0.65);
      color: var(--gold);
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
      border-color: rgba(243, 86, 112, 0.7);
      background: rgba(243, 86, 112, 0.16);
      color: #fecdd3;
    }
    .layout {
      max-width: 1380px;
      margin: 0 auto;
      padding: 18px 20px 32px;
      display: grid;
      grid-template-columns: minmax(0, 1.05fr) minmax(0, 1fr);
      gap: 16px;
    }
    @media (max-width: 980px) {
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
    .gear-grid {
      display: grid;
      grid-template-columns: repeat(3, minmax(0, 1fr));
      gap: 10px;
    }
    @media (max-width: 680px) {
      .gear-grid { grid-template-columns: 1fr; }
    }
    .gear-card {
      background: #081020;
      border: 1px solid #1e3154;
      border-radius: 12px;
      padding: 12px;
      display: flex;
      flex-direction: column;
      gap: 5px;
    }
    .gear-card strong {
      font-size: 13px;
      color: var(--cyan);
    }
    .gear-card .gear-meta {
      font-size: 11px;
      font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
      color: var(--orchid);
    }
    .gear-card p {
      margin: 0;
      font-size: 12.5px;
      color: var(--muted);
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
    .btn-row {
      display: flex;
      flex-wrap: wrap;
      gap: 10px;
      align-items: center;
    }
    .asset-list {
      display: flex;
      flex-direction: column;
      gap: 6px;
    }
    .asset-row {
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 10px;
      padding: 8px 10px;
      background: #081020;
      border: 1px solid #1e3154;
      border-radius: 10px;
      font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
      font-size: 12px;
    }
    .asset-row .ok { color: var(--mint); font-weight: 700; }
    .asset-row .missing { color: var(--ruby); font-weight: 700; }
    .summary-box {
      background: #060b14;
      border: 1px solid #223454;
      border-radius: 12px;
      padding: 12px 14px;
      white-space: pre-wrap;
      word-break: break-word;
      font-size: 13px;
      color: var(--text);
      min-height: 72px;
    }
    .json-box {
      background: #050912;
      border: 1px solid #1d2d4a;
      border-radius: 10px;
      padding: 10px 12px;
      font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
      font-size: 11.5px;
      color: #c7d6ec;
      max-height: 260px;
      overflow: auto;
      white-space: pre-wrap;
      word-break: break-word;
      margin: 0;
    }
  </style>
</head>
<body>
  <header class="topbar">
    <div class="title-block">
      <h1>Zoe :: Mindful FaceTime &amp; Guided Vision Studio</h1>
      <div class="sub">Three-Gear Token-Frugal Studio: Rest Omni + Guided Vision (64 to 256 Token Lock) + SIMA-Genie 4 Burst (75s/15s Teardown)</div>
    </div>
    <nav class="nav" aria-label="Workspace Navigation">
      <a class="nav-link" href="/">Eliza-GEM Studio</a>
      <a class="nav-link" href="/constellation">Constellation</a>
      <a class="nav-link" href="/medgemma-ergo">MedGemma x Ergo</a>
      <a class="nav-link" href="/workspace">Workspace Bridge</a>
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
      <section class="card" aria-label="Three-Gear Mindful FaceTime Architecture">
        <h2 class="card-title">
          <span>1. THREE-GEAR MINDFUL FACETIME ARCHITECTURE</span>
          <span id="statusBadge" class="pill">checking status...</span>
        </h2>

        <div class="gear-grid">
          <div class="gear-card">
            <strong>Gear 1: Rest &amp; Omni</strong>
            <span class="gear-meta">rest_omni · &lt;48 KB seed</span>
            <p>Cached 16:9 resting frame with ambient room acoustics and zero world billing when idle.</p>
          </div>
          <div class="gear-card">
            <strong>Gear 2: Guided Vision</strong>
            <span class="gear-meta">guided_vision · 64 to 256 tok</span>
            <p>Mindfulness Gate (ANSWER / ASK / ABSTAIN) holds 64-token LOW mode until visual reframe locks at 256.</p>
          </div>
          <div class="gear-card">
            <strong>Gear 3: Genie 4 Burst</strong>
            <span class="gear-meta">genie_burst · 75s / 15s cap</span>
            <p>Bounded 24 fps interactive world burst with guaranteed complete() teardown at 75s or 15s idle sleep.</p>
          </div>
        </div>

        <div class="kv-box" style="font-size:12px;">
          9-Sister Honeycomb Council Triad
          <strong style="font-size:12px;color:var(--orchid);">Lead: Gemma (0,-1) [gem3] | Support: Lumen (-1,0) [prism], Zoe (0,0) [ruby] | Verifier: Mono (2,-1) [sm124]</strong>
        </div>

        <div class="kv-grid">
          <div class="kv-box">Contract<strong id="kvContract">zoe-sima-facetime/v1</strong></div>
          <div class="kv-box">Runtime Mode<strong id="kvMode">--</strong></div>
          <div class="kv-box">Available<strong id="kvAvailable">--</strong></div>
          <div class="kv-box">Live Model<strong id="kvLiveModel">--</strong></div>
          <div class="kv-box">SIMA Motor<strong id="kvSimaModel">--</strong></div>
          <div class="kv-box">Genie / Omni<strong id="kvGenieModel">--</strong></div>
        </div>

        <div class="btn-row">
          <button type="button" class="btn primary" id="refreshStatusBtn">Refresh Status (/api/sima-facetime/status)</button>
          <button type="button" class="btn accent" id="runCheckBtn">Run Offline Dry Check (/api/sima-facetime/check)</button>
        </div>
      </section>

      <section class="card" aria-label="Studio Routes and CLI Reference">
        <h2 class="card-title">
          <span>2. LOCAL ROUTES &amp; LOOPBACK LAUNCHER</span>
          <span style="color:var(--muted);">127.0.0.1 / localhost / ::1</span>
        </h2>
        <div class="summary-box" id="cliHelpBox">CLI commands ($0.00 offline default):
  python3 -m guiai.gem.unified_cli sima-facetime status --json
  python3 -m guiai.gem.unified_cli sima-facetime check --json
  ZOE_STUDIO_MOCK=1 python3 -m guiai.gem.unified_cli sima-facetime serve --host 127.0.0.1 --port 8088 --mock</div>
      </section>
    </div>

    <div class="col">
      <section class="card" aria-label="Static Asset, Hygiene and Gate Dry Check">
        <h2 class="card-title">
          <span>3. OFFLINE STATIC, SEED &amp; MINDFULNESS GATE CHECK</span>
          <span id="checkBadge" class="pill">READY</span>
        </h2>
        <div class="kv-grid">
          <div class="kv-box">Assets Verified<strong id="kvAssets">--</strong></div>
          <div class="kv-box">Em-Dash Count<strong id="kvEmDash">--</strong></div>
          <div class="kv-box">External CDN Refs<strong id="kvCdn">--</strong></div>
          <div class="kv-box">Secret Scan<strong id="kvSecrets">--</strong></div>
          <div class="kv-box">Net Calls / Cost<strong id="kvNetCost">0 / $0.00</strong></div>
          <div class="kv-box">Component Path<strong id="kvPath">--</strong></div>
        </div>
        <div class="asset-list" id="assetList"></div>
        <div>
          <div style="font-size:12px;font-weight:700;color:var(--muted);margin-bottom:5px;font-family:ui-monospace,Menlo,monospace;">RAW STATUS / CHECK PAYLOAD</div>
          <pre class="json-box" id="rawJson">{}</pre>
        </div>
      </section>
    </div>
  </main>

  <script>
    (function () {
      function setBadge(elId, text, kind) {
        const el = document.getElementById(elId);
        if (!el) return;
        el.textContent = text;
        el.className = "pill" + (kind ? " " + kind : "");
      }

      function renderStatus(doc) {
        document.getElementById("kvContract").textContent = String(doc.contract || "zoe-sima-facetime/v1");
        document.getElementById("kvMode").textContent = String(doc.mode || "mock");
        document.getElementById("kvAvailable").textContent = String(Boolean(doc.available));
        const models = doc.models || {};
        document.getElementById("kvLiveModel").textContent = String(models.live_model || "--");
        document.getElementById("kvSimaModel").textContent = String(models.sima_motor_model || "--");
        const genieStr = (models.genie_model || "--") + " / " + (models.omni_model || "--");
        document.getElementById("kvGenieModel").textContent = genieStr;
        document.getElementById("kvPath").textContent = String(doc.component_path || "--");
        const netCalls = doc.network_calls_made !== undefined ? doc.network_calls_made : 0;
        const costUsd = doc.cloud_cost_usd !== undefined ? Number(doc.cloud_cost_usd).toFixed(2) : "0.00";
        document.getElementById("kvNetCost").textContent = netCalls + " / $" + costUsd;
        document.getElementById("costPill").textContent = "$" + costUsd + " OFFLINE DEFAULT · " + netCalls + " NET CALLS";
        setBadge("statusBadge", doc.available ? ("READY · " + String(doc.mode || "mock")) : "UNAVAILABLE", doc.available ? "" : "warn");
        document.getElementById("rawJson").textContent = JSON.stringify(doc, null, 2);
      }

      function renderCheck(doc) {
        const passed = Boolean(doc.ok !== undefined ? doc.ok : doc.passed);
        setBadge("checkBadge", passed ? "PASS (OFFLINE)" : "ISSUES FOUND", passed ? "" : "block");
        let assetItems = [];
        if (Array.isArray(doc.assets)) {
          assetItems = doc.assets.map(function (a) {
            return {
              path: String((a && (a.path || a.name)) || "asset"),
              exists: Boolean(a && (a.exists || a.present)),
              bytes: Number((a && a.bytes) || 0)
            };
          });
        } else if (doc.assets && typeof doc.assets === "object") {
          assetItems = Object.keys(doc.assets).map(function (k) {
            const a = doc.assets[k] || {};
            return {
              path: k,
              exists: Boolean(a.present !== undefined ? a.present : a.exists),
              bytes: Number(a.bytes || 0)
            };
          });
        }
        const okCount = assetItems.filter(function (a) { return a.exists; }).length;
        document.getElementById("kvAssets").textContent = assetItems.length ? (okCount + "/" + assetItems.length) : String(doc.assets_checked || "--");
        const emCount = Array.isArray(doc.em_dash_findings) ? doc.em_dash_findings.length : (doc.em_dash_count !== undefined ? doc.em_dash_count : 0);
        const cdnCount = Array.isArray(doc.cdn_findings) ? doc.cdn_findings.length : (doc.external_cdn_count !== undefined ? doc.external_cdn_count : 0);
        const secCount = Array.isArray(doc.secret_findings) ? doc.secret_findings.length : (doc.secret_hits !== undefined ? doc.secret_hits : 0);
        document.getElementById("kvEmDash").textContent = String(emCount);
        document.getElementById("kvCdn").textContent = String(cdnCount);
        document.getElementById("kvSecrets").textContent = String(secCount);
        const netCalls = doc.network_calls_made !== undefined ? doc.network_calls_made : 0;
        const costUsd = doc.cloud_cost_usd !== undefined ? Number(doc.cloud_cost_usd).toFixed(2) : "0.00";
        document.getElementById("kvNetCost").textContent = netCalls + " / $" + costUsd;

        const listEl = document.getElementById("assetList");
        if (listEl) {
          listEl.textContent = "";
          assetItems.forEach(function (item) {
            const row = document.createElement("div");
            row.className = "asset-row";
            const left = document.createElement("span");
            left.textContent = item.path;
            const right = document.createElement("span");
            right.className = item.exists ? "ok" : "missing";
            right.textContent = item.exists ? ("OK (" + item.bytes + " B)") : "MISSING";
            row.appendChild(left);
            row.appendChild(right);
            listEl.appendChild(row);
          });
        }
        document.getElementById("rawJson").textContent = JSON.stringify(doc, null, 2);
      }

      async function loadStatus() {
        try {
          const resp = await fetch("/api/sima-facetime/status");
          const doc = await resp.json();
          renderStatus(doc);
        } catch (err) {
          setBadge("statusBadge", "STATUS ERROR", "block");
          document.getElementById("rawJson").textContent = String(err);
        }
      }

      async function runCheck() {
        const btn = document.getElementById("runCheckBtn");
        if (btn) btn.disabled = true;
        setBadge("checkBadge", "CHECKING...", "warn");
        try {
          const resp = await fetch("/api/sima-facetime/check", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: "{}"
          });
          const doc = await resp.json();
          renderCheck(doc);
        } catch (err) {
          setBadge("checkBadge", "CHECK ERROR", "block");
          document.getElementById("rawJson").textContent = String(err);
        } finally {
          if (btn) btn.disabled = false;
        }
      }

      const refreshBtn = document.getElementById("refreshStatusBtn");
      if (refreshBtn) refreshBtn.addEventListener("click", loadStatus);
      const checkBtn = document.getElementById("runCheckBtn");
      if (checkBtn) checkBtn.addEventListener("click", runCheck);

      loadStatus();
    })();
  </script>
</body>
</html>
"""


def render_sima_facetime_html() -> bytes:
    """Return UTF-8 encoded HTML for the `/sima-facetime` Zoe-ELIZA web workbench."""
    return SIMA_FACETIME_HTML.encode("utf-8")


__all__ = ["SIMA_FACETIME_HTML", "render_sima_facetime_html"]
