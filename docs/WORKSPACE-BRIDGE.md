# Zoe Workspace Bridge (`zoe-workspace-bridge`)

Offline-safe Google Sites zero-CDN portal validator, Firebase Hosting CSP checker, and Drive/Task readiness bridge for `zoe-monorepo`, ELIZA Web Atelier (`/workspace`), Zoe Desktop, and stdio MCP (`zoe-workspace-bridge`).

**9-Sister Honeycomb Council:** Lead `Zoe (0, 0)` | Support `Sage (-1, 1)`, `Gemma (0, -1)`, `Tosi (1, -1)` | Verifier `Mono (2, -1)`

---

## 1. Constitutional & Offline `$0.00` Safety Invariants

Every Workspace Bridge status probe, portal validation pass, CLI command, Web Atelier route, Desktop endpoint, and MCP tool response enforces these invariants verbatim:

- `advisory_only=True`
- `clinical_action_authorized=False`
- `cure_claim=False`
- `wet_lab_validation_required=True`
- `sentience_claimed=False`
- `zoe_clone_claimed=False`
- `l5_agi_qualified=False`

Default runtime guarantees:

- **`$0.00` offline default:** `get_workspace_bridge_status(probe_rclone=False)` and `run_workspace_readiness()` execute strictly on local filesystem/JSON state (`network_calls_made=0`, `cloud_cost_usd=0.0`, `executed=False`, `external_actions=0`).
- **Explicit `rclone` opt-in:** Remote `rclone` checks only run when `probe_rclone=True` (or CLI `--probe-rclone` / `?probe_rclone=true`) is explicitly requested, never implicitly on import, startup, or default unit/E2E tests.
- **Zero OAuth secret disclosure:** Inspecting `~/.gemini/config/mcp_config.json` reports only server names and boolean `oauth_is_placeholder` state; raw `clientId`, `clientSecret`, access tokens, or refresh tokens are never read into responses or logs.

---

## 2. Core Capabilities & Implementation Surface

| Layer | Module / Surface | Purpose |
| :--- | :--- | :--- |
| **Core Bridge** | `guiai-lab/guiai/gem/workspace_bridge.py` (`zoe-workspace-bridge/v1`) | `get_workspace_bridge_status()`, `validate_portal_bundle()`, and `run_workspace_readiness()` using pure Python 3 stdlib |
| **Registry Extension** | [`guiai-lab/guiai/gem/unified.py`](../guiai-lab/guiai/gem/unified.py) | `ComponentRegistry` additive `EXTENSION_COMPONENTS` entry `"workspace"` (preserving the 17-entry `COMPONENTS` core) |
| **CLI View** | `guiai-lab/guiai/gem/workspace_view.py` + [`guiai-lab/guiai/gem/unified_cli.py`](../guiai-lab/guiai/gem/unified_cli.py) | `zoe workspace status`, `readiness`, `validate-portal`, `serve` |
| **ELIZA Web Atelier** | `guiai-lab/guiai/gem/workspace_ui.py` + `guiai-lab/guiai/gem/_eliza_routes.py` | Standalone zero-CDN `/workspace` workbench, `GET /api/workspace/status`, `POST /api/workspace/validate` |
| **Zoe Desktop** | [`desktop/zoe_desktop.py`](../desktop/zoe_desktop.py) + [`desktop/desktop_home.html`](../desktop/desktop_home.html) | Loopback `/api/workspace/status` and `/api/workspace/validate` handlers + Workspace Bridge card |
| **Stdio MCP Server** | `scripts/zoe_workspace_mcp.py` | Pure-stdlib JSON-RPC 2.0 server (`drive_*`, `tasks_*`, `sites_validate_portal`), respecting `ZOE_TASKS_STORE` isolation |
| **Constellation MCP** | `scripts/zoe_shared_reasoning_mcp.py` | `inspect_zoe_constellation` exposes read-only `extensions.workspace_bridge` status |

---

## 3. Portal & Firebase Hosting Validation Contract

`validate_portal_bundle(html_path=..., html_content=..., firebase_json_path=..., firebase_doc=..., allowed_roots=...)` enforces:

1. **Path & Size Confinement:**
   - Disk file paths are confined strictly inside allowlisted roots (`repo_root`, `~/teamwork_projects/google_sites_workspace`, or explicit test `allowed_roots`).
   - Traversal (`..`), NUL bytes, symlinks, and disallowed extensions (only `.html`/`.htm` for portals and `.json` for Firebase configs) are rejected (`403`/`400`).
   - Both disk reads and HTTP `POST` request bodies / inline `html_content` are capped at `<= 524_288` bytes (`400`/`413` on overshoot).
2. **Zero External CDNs & Em-Dash Hygiene:**
   - Rejects external `<script src=...>`, `<link href=...>`, and CSS `@import url(http...)` tags so portals load identically inside sandboxed Google Sites embeds and offline `file://` frames.
   - Enforces zero `U+2014` em dashes (literal Unicode or HTML named/numeric em-dash entities).
3. **Secret Hygiene:**
   - Scans for leaked OAuth secrets, Google API keys, and PEM private key blocks (`GOCSPX-`, `ya29.`, `1//`, `AIza`, `BEGIN ... PRIVATE KEY`).
4. **Constitutional Markers:**
   - Requires the 6 core portal markers (`advisory_only=True`, `clinical_action_authorized=False`, `cure_claim=False`, `sentience_claimed=False`, `zoe_clone_claimed=False`, `l5_agi_qualified=False`) for `ok=True`, and explicitly reports `has_wet_lab_marker` (`wet_lab_validation_required=True`, `7/7` recommended for monorepo surfaces).
5. **Firebase Hosting `frame-ancestors` Precedence:**
   - Verifies that the wildcard `"**"` rule granting `frame-ancestors 'self' https://sites.google.com` appears **before** sensitive payment/checkout routes (`/buy`, `/buy/**`, `/checkout`, `/checkout/**`), which must lock down to `frame-ancestors 'self';` and `"X-Frame-Options": "SAMEORIGIN"`.

---

## 4. CLI, HTTP & MCP Quick Reference

```bash
# Offline $0.00 CLI status and readiness (zero network calls)
python3 -m guiai.gem.unified_cli workspace status --json
python3 -m guiai.gem.unified_cli workspace readiness --json
python3 -m guiai.gem.unified_cli workspace validate-portal --html path/to/portal.html --firebase path/to/firebase.json --json

# Launch the loopback ELIZA Web Atelier /workspace workbench
python3 -m guiai.gem.unified_cli workspace serve --host 127.0.0.1 --port 8765 --no-open
```

HTTP surface security gates (ELIZA Web Atelier and Zoe Desktop):

- `GET /api/workspace/status?probe_rclone=false|true`: strictly validates boolean query values (`400` on invalid values such as `maybe`).
- `POST /api/workspace/validate`: enforces loopback `Host` and `Origin` headers (`403` on non-loopback), allowlisted path confinement (`403`/`400`), and `<= 524_288`-byte body limits (`413`/`400`).

Stdio MCP tools (`scripts/zoe_workspace_mcp.py`, isolated via `ZOE_TASKS_STORE`):

- `drive_status`, `drive_search_files`, `drive_read_text`, `drive_upload_portal`
- `tasks_list_lists`, `tasks_list`, `tasks_create`, `tasks_complete`, `tasks_sync_drive`
- `sites_validate_portal`

---

## 5. Related Documentation

- [`docs/INDEX.md`](INDEX.md) -- Organized shelf-by-shelf documentation map
- [`docs/CAPABILITY-ATLAS.md`](CAPABILITY-ATLAS.md) -- Complete code, test, and evidence audit directory
- [`docs/SIMA-FACETIME.md`](SIMA-FACETIME.md) -- Mindful FaceTime & Guided Vision Studio guide
- [`guiai-lab/docs/UNIFIED.md`](../guiai-lab/docs/UNIFIED.md) -- Unified registry, extension descriptors, and verification discipline
