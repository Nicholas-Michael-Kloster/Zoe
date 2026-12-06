"""Standalone Offline Web Atelier UI for the Zoe Workspace Bridge (Sites & Task Sync).

Served locally at `/workspace` by `eliza_view.py` (`0` external CDNs,
strict CSP compatible with zero inline `on*` handlers, zero `U+2014` em dashes,
and >= 44px accessible interactive controls).
"""

from __future__ import annotations

WORKSPACE_HTML = r"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Zoe :: Workspace Bridge (Sites &amp; Task Sync)</title>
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
      --text: #eef4fc;
      --muted: #a6b9d4;
    }
    * { box-sizing: border-box; }
    html, body { margin: 0; padding: 0; min-height: 100%; }
    body {
      background:
        radial-gradient(circle at 12% 10%, rgba(134, 239, 172, 0.12), transparent 36%),
        radial-gradient(circle at 86% 12%, rgba(92, 225, 230, 0.13), transparent 38%),
        radial-gradient(circle at 50% 94%, rgba(242, 198, 94, 0.08), transparent 44%),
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
      background: linear-gradient(135deg, rgba(134, 239, 172, 0.24), rgba(92, 225, 230, 0.24));
      border-color: var(--mint);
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
    textarea, input[type="text"] {
      width: 100%;
      min-height: 44px;
      border-radius: 10px;
      border: 1px solid var(--border);
      background: #060b14;
      color: var(--text);
      padding: 10px 12px;
      font-size: 13.5px;
      font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
    }
    textarea { min-height: 112px; resize: vertical; }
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
    .summary-box {
      background: #060b14;
      border: 1px solid #223454;
      border-radius: 12px;
      padding: 12px 14px;
      white-space: pre-wrap;
      word-break: break-word;
      font-size: 13px;
      color: var(--text);
      min-height: 68px;
    }
    .json-box {
      background: #050912;
      border: 1px solid #1d2d4a;
      border-radius: 10px;
      padding: 10px 12px;
      font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
      font-size: 11.5px;
      color: #c7d6ec;
      max-height: 280px;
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
      <h1>Zoe :: Workspace Bridge (Google Sites &amp; Task Sync)</h1>
      <div class="sub">Zero-CDN Portal Validator, Firebase Hosting CSP Checker, Skills &amp; MCP Config Readiness ($0.00 Offline Default)</div>
    </div>
    <nav class="nav" aria-label="Workspace Navigation">
      <a class="nav-link" href="/">Eliza-GEM Studio</a>
      <a class="nav-link" href="/constellation">Constellation</a>
      <a class="nav-link" href="/medgemma-ergo">MedGemma x Ergo</a>
      <a class="nav-link" href="/sima-facetime">Mindful FaceTime</a>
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
      <section class="card" aria-label="Workspace Bridge Status">
        <h2 class="card-title">
          <span>1. WORKSPACE BRIDGE READINESS (ZERO SECRET EXPOSURE)</span>
          <span id="statusBadge" class="pill">checking status...</span>
        </h2>

        <div class="kv-box" style="font-size:12px;">
          9-Sister Honeycomb Council Triad
          <strong style="font-size:12px;color:var(--mint);">Lead: Gemma (0,-1) [gem3] | Support: Zoe (0,0) [ruby], Tosi (1,-1) [atari] | Verifier: Mono (2,-1) [sm124]</strong>
        </div>

        <div class="kv-grid">
          <div class="kv-box">Contract<strong id="kvContract">zoe-workspace-bridge/v1</strong></div>
          <div class="kv-box">Workspace MCP Script<strong id="kvMcpScript">--</strong></div>
          <div class="kv-box">Skills Ready<strong id="kvSkills">--</strong></div>
          <div class="kv-box">OAuth Placeholder<strong id="kvOauth">--</strong></div>
          <div class="kv-box">Rclone Probed<strong id="kvRclone">false</strong></div>
          <div class="kv-box">Net Calls / Cost<strong id="kvNetCost">0 / $0.00</strong></div>
        </div>

        <div class="btn-row">
          <button type="button" class="btn primary" id="refreshStatusBtn">Refresh Offline Status</button>
          <button type="button" class="btn accent" id="probeRcloneBtn">Status with Explicit Rclone Probe</button>
        </div>
      </section>

      <section class="card" aria-label="Portal Bundle and Firebase CSP Validator">
        <h2 class="card-title">
          <span>2. ZERO-CDN PORTAL &amp; FIREBASE CSP VALIDATOR</span>
          <span style="color:var(--muted);">max 524,288 bytes · confined roots</span>
        </h2>

        <div class="field-grid">
          <label class="field" for="htmlPathInput">
            Allowlisted HTML Path (optional)
            <input id="htmlPathInput" type="text" placeholder="e.g. /home/cowboy/teamwork_projects/google_sites_workspace/public/index.html" autocomplete="off" />
          </label>
          <label class="field" for="firebasePathInput">
            Allowlisted Firebase JSON Path (optional)
            <input id="firebasePathInput" type="text" placeholder="e.g. /home/cowboy/teamwork_projects/google_sites_workspace/firebase.google-sites.sample.json" autocomplete="off" />
          </label>
        </div>

        <label class="field" for="htmlContentInput">
          Inline Portal HTML Content (optional, max 512 KiB)
          <textarea id="htmlContentInput" placeholder="Paste single-file zero-CDN HTML portal to check constitutional markers, external refs, secrets, and zero U+2014..."></textarea>
        </label>

        <div class="btn-row">
          <button type="button" class="btn primary" id="validateBtn">Validate Portal Bundle (POST /api/workspace/validate)</button>
          <button type="button" class="btn" id="loadSampleBtn">Load Clean Constitutional Sample</button>
        </div>
      </section>
    </div>

    <div class="col">
      <section class="card" aria-label="Validation Telemetry and Output">
        <h2 class="card-title">
          <span>3. VALIDATION TELEMETRY &amp; RAW ENVELOPE</span>
          <span id="validateBadge" class="pill">READY</span>
        </h2>

        <div class="kv-grid">
          <div class="kv-box">Bundle OK<strong id="kvValidOk">--</strong></div>
          <div class="kv-box">Core Markers<strong id="kvMarkers">--</strong></div>
          <div class="kv-box">Wet-Lab Marker<strong id="kvWetLab">--</strong></div>
          <div class="kv-box">External CDN Refs<strong id="kvExtRefs">--</strong></div>
          <div class="kv-box">Em-Dash / Secrets<strong id="kvHygiene">--</strong></div>
          <div class="kv-box">Firebase CSP Order<strong id="kvFirebase">--</strong></div>
        </div>

        <div class="summary-box" id="summaryOut" aria-live="polite">Click "Refresh Offline Status" or validate a Google Sites zero-CDN portal bundle.</div>

        <div>
          <div style="font-size:12px;font-weight:700;color:var(--muted);margin-bottom:5px;font-family:ui-monospace,Menlo,monospace;">RAW STATUS / VALIDATION PAYLOAD</div>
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
        document.getElementById("kvContract").textContent = String(doc.contract || "zoe-workspace-bridge/v1");
        const mcpAvail = doc.monorepo_mcp_script
          ? Boolean(doc.monorepo_mcp_script.available)
          : Boolean(doc.workspace_mcp_available);
        document.getElementById("kvMcpScript").textContent = String(mcpAvail);
        const skills = doc.skills || {};
        const skillKeys = Object.keys(skills);
        const skillOk = skillKeys.filter(function (k) {
          const val = skills[k];
          return typeof val === "object" && val !== null ? Boolean(val.available) : Boolean(val);
        }).length;
        document.getElementById("kvSkills").textContent = skillKeys.length ? (skillOk + "/" + skillKeys.length) : "--";
        const oauthMap = (doc.mcp_config && doc.mcp_config.oauth_is_placeholder) || doc.oauth_is_placeholder;
        if (oauthMap && typeof oauthMap === "object") {
          const oKeys = Object.keys(oauthMap);
          const allPh = oKeys.length > 0 && oKeys.every(function (k) { return Boolean(oauthMap[k]); });
          document.getElementById("kvOauth").textContent = oKeys.length ? (allPh ? "true (placeholders)" : "configured") : "none";
        } else {
          document.getElementById("kvOauth").textContent = oauthMap === undefined ? "--" : String(Boolean(oauthMap));
        }
        document.getElementById("kvRclone").textContent = String(Boolean(doc.rclone_probed));
        const netCalls = doc.network_calls_made !== undefined ? doc.network_calls_made : 0;
        const costUsd = doc.cloud_cost_usd !== undefined ? Number(doc.cloud_cost_usd).toFixed(2) : "0.00";
        document.getElementById("kvNetCost").textContent = netCalls + " / $" + costUsd;
        document.getElementById("costPill").textContent = "$" + costUsd + " OFFLINE DEFAULT · " + netCalls + " NET CALLS";
        setBadge("statusBadge", doc.available !== false ? "BRIDGE READY" : "PARTIAL", doc.available !== false ? "" : "warn");
        document.getElementById("rawJson").textContent = JSON.stringify(doc, null, 2);
      }

      function renderValidation(doc, httpStatus) {
        const ok = Boolean(doc.ok);
        setBadge("validateBadge", ok ? "PASS (HTTP " + httpStatus + ")" : "FAIL (HTTP " + httpStatus + ")", ok ? "" : "block");
        document.getElementById("kvValidOk").textContent = String(ok);
        const htmlRep = doc.html || null;
        if (htmlRep) {
          document.getElementById("kvMarkers").textContent =
            String(htmlRep.core_markers_present || 0) + "/" + String(htmlRep.core_markers_total || 6) + " core";
        } else {
          const missing = Array.isArray(doc.missing_constitutional_markers) ? doc.missing_constitutional_markers : [];
          document.getElementById("kvMarkers").textContent = missing.length === 0 && ok ? "6/6 core OK" : ("missing: " + missing.length);
        }
        document.getElementById("kvWetLab").textContent = doc.has_wet_lab_marker !== undefined ? String(Boolean(doc.has_wet_lab_marker)) : "--";
        const htmlIssues = (htmlRep && Array.isArray(htmlRep.issues)) ? htmlRep.issues : [];
        const extRefs = htmlIssues.filter(function (i) { return String(i).indexOf("external CDN") !== -1; }).length;
        document.getElementById("kvExtRefs").textContent = String(extRefs);
        const emHits = htmlIssues.filter(function (i) { return String(i).indexOf("em dash") !== -1; }).length;
        const secHits = htmlIssues.filter(function (i) { return String(i).indexOf("secret pattern") !== -1; }).length;
        document.getElementById("kvHygiene").textContent = emHits + " / " + secHits;
        const fbRep = doc.firebase || null;
        document.getElementById("kvFirebase").textContent = fbRep ? String(Boolean(fbRep.valid)) : "not checked";
        document.getElementById("summaryOut").textContent = doc.error
          ? ("Validation error: " + String(doc.error))
          : (ok ? "Portal bundle passed zero-CDN, secret-hygiene, and constitutional checks." : ("Issues: " + htmlIssues.concat((fbRep && fbRep.issues) || []).join("; ")));
        document.getElementById("rawJson").textContent = JSON.stringify(doc, null, 2);
      }

      async function loadStatus(probeRclone) {
        try {
          const url = "/api/workspace/status" + (probeRclone ? "?probe_rclone=true" : "?probe_rclone=false");
          const resp = await fetch(url);
          const doc = await resp.json();
          renderStatus(doc);
        } catch (err) {
          setBadge("statusBadge", "STATUS ERROR", "block");
          document.getElementById("rawJson").textContent = String(err);
        }
      }

      async function validateBundle() {
        const btn = document.getElementById("validateBtn");
        if (btn) btn.disabled = true;
        setBadge("validateBadge", "VALIDATING...", "warn");
        const htmlPath = document.getElementById("htmlPathInput").value.trim() || null;
        const firebasePath = document.getElementById("firebasePathInput").value.trim() || null;
        const htmlContent = document.getElementById("htmlContentInput").value || null;
        const payload = {
          html_path: htmlPath,
          firebase_json_path: firebasePath,
          html_content: htmlContent
        };
        try {
          const resp = await fetch("/api/workspace/validate", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(payload)
          });
          const doc = await resp.json();
          renderValidation(doc, resp.status);
        } catch (err) {
          setBadge("validateBadge", "REQUEST ERROR", "block");
          document.getElementById("summaryOut").textContent = String(err);
        } finally {
          if (btn) btn.disabled = false;
        }
      }

      document.getElementById("refreshStatusBtn").addEventListener("click", function () { loadStatus(false); });
      document.getElementById("probeRcloneBtn").addEventListener("click", function () { loadStatus(true); });
      document.getElementById("validateBtn").addEventListener("click", validateBundle);
      document.getElementById("loadSampleBtn").addEventListener("click", function () {
        document.getElementById("htmlContentInput").value =
          "<!DOCTYPE html><html lang='en'><head><meta charset='utf-8'><title>Zoe Portal</title></head>" +
          "<body><h1>Zoe Computational Portal</h1>" +
          "<p>advisory_only=True clinical_action_authorized=False cure_claim=False " +
          "wet_lab_validation_required=True sentience_claimed=False zoe_clone_claimed=False l5_agi_qualified=False</p>" +
          "</body></html>";
      });

      loadStatus(false);
    })();
  </script>
</body>
</html>
"""


def render_workspace_html() -> bytes:
    """Return UTF-8 encoded HTML for the `/workspace` Zoe-ELIZA web workbench."""
    return WORKSPACE_HTML.encode("utf-8")


__all__ = ["WORKSPACE_HTML", "render_workspace_html"]
