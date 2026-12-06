# Zoe Mindful FaceTime & Guided Vision Studio (`zoe-sima-facetime`)

Self-contained Creative Intelligence live FaceTime, Guided Vision (`64 -> 256` token lock), and SIMA-Genie 4 spatial studio integrated into `zoe-monorepo` (`components/zoe-sima-facetime/`), ELIZA Web Atelier (`/sima-facetime`), Zoe Desktop, and the `zoe` unified CLI.

**9-Sister Honeycomb Council:** Lead `Zoe (0, 0)` | Support `Gemma (0, -1)`, `Lumen (-1, 0)`, `Tosi (1, -1)` | Verifier `Sage (-1, 1)`, `Mono (2, -1)`

---

## 1. Constitutional & Offline `$0.00` Invariants

All Mindful FaceTime backend endpoints, WebSocket telemetry packets, CLI views, Web Atelier panels, and Desktop controls enforce these invariants verbatim:

- `advisory_only=True`
- `clinical_action_authorized=False`
- `cure_claim=False`
- `wet_lab_validation_required=True`
- `sentience_claimed=False`
- `zoe_clone_claimed=False`
- `l5_agi_qualified=False`

Additional runtime guardrails:

- **Offline `$0.00` simulation default:** When `GEMINI_API_KEY` is unset, dummy, or `ZOE_STUDIO_MOCK=1`, `zoe_sima_orchestrator.py` and `sima_facetime_view.py` run in deterministic `$0.00` offline mock mode (`network_calls_made=0`, `cloud_cost_usd=0.0`, `executed=False`, `external_actions=0`).
- **Loopback-only binding:** Both `components/zoe-sima-facetime/zoe_sima_orchestrator.py` `main()` and `zoe sima-facetime serve` validate `--host` strictly against `{"127.0.0.1", "localhost", "::1"}`, rejecting non-loopback hosts.
- **Zero external CDNs & zero browser API keys:** All HTML5/CSS/ESM studio modules (`static/index.html`, `static/studio_app.js`, `static/zoe_facetime_client.js`) load strictly from local origin with zero external CDN scripts and zero browser-side API key prompts.

---

## 2. Three-Gear Architecture & Token-Frugal Guided Vision

1. **`rest_omni` (Cached Omni 1.2 Rest Loop):**
   - Displays local `/assets/studio_rest.jpg` at `$0/sec` world cost while sampling webcam/PiP framing at `0.5 fps` in `MEDIA_RESOLUTION_LOW` (`64` tokens/frame = `32` tok/sec).
2. **`guided_vision` (64 -> 256 Token Framing Lock):**
   - Evaluates reticle sharpness and alignment in `64`-token `LOW` mode under Zoe's CRI Mindfulness Gate (`ANSWER` | `ASK` | `ABSTAIN`).
   - Issues `CRI: ASK` reframing cues until the target is centered and stable, then escalates cleanly to `256`-token `HIGH` zoomed 2x2 inspection (`CRI: ANSWER`).
3. **`genie_burst` (SIMA-Genie 4 Interactive World Co-Op):**
   - Compresses seed frames into a `<48 KB` 16:9 JPEG via `compress_seed_image_under_48kb()` (with an extended quality/dimension fallback ladder and strict malformed-image rejection).
   - Streams `720p` frames + `48 kHz` stereo Foley alongside the `24 kHz` mono voice track (`-11 dB` ducking) and discrete `WASD`/arrow motor packets (`ABSTAIN` safely yields to human `WASD` control).
   - Enforces bounded teardowns: guarantees `await conn.complete()` at the **75-second** coherence handoff (well before the 120s hard cap), **15-second** idle auto-sleep, explicit `complete_genie`, or client WebSocket disconnect, clearing `MockWorldState` keys cleanly on stop.

---

## 3. Monorepo Integration Surfaces

| Layer | Module / Surface | Purpose |
| :--- | :--- | :--- |
| **Core Studio** | [`components/zoe-sima-facetime/zoe_sima_orchestrator.py`](../components/zoe-sima-facetime/zoe_sima_orchestrator.py) + [`components/zoe-sima-facetime/README.md`](../components/zoe-sima-facetime/README.md) | FastAPI + WebSocket `/ws/zoe-studio` backend, `MockGenAIClient`, and `47/47` unit/E2E/challenger test suite |
| **Registry Extension** | [`guiai-lab/guiai/gem/unified.py`](../guiai-lab/guiai/gem/unified.py) | `ComponentRegistry` additive `EXTENSION_COMPONENTS` entry `"sima-facetime"` (preserving 17 core `COMPONENTS`) |
| **Zoe-GEM OS v2 Fold** | `config/zoe-os-unification.json` | Folded alongside `zoe-swellmark` into the `8` folded component directories (`55` active OS units, `0` orphans, `100.0%` coverage) |
| **CLI View** | `guiai-lab/guiai/gem/sima_facetime_view.py` + [`guiai-lab/guiai/gem/unified_cli.py`](../guiai-lab/guiai/gem/unified_cli.py) | `zoe sima-facetime status`, `check`, and `serve` |
| **ELIZA Web Atelier** | `guiai-lab/guiai/gem/sima_facetime_ui.py` + `guiai-lab/guiai/gem/_eliza_routes.py` | Standalone zero-CDN `/sima-facetime` workbench, `GET /api/sima-facetime/status`, `POST /api/sima-facetime/check` |
| **Zoe Desktop** | [`desktop/zoe_desktop.py`](../desktop/zoe_desktop.py) + [`desktop/desktop_home.html`](../desktop/desktop_home.html) | Loopback `/api/sima-facetime/status` and `/api/sima-facetime/check` endpoints + Guided Vision Studio card |
| **Constellation MCP** | `scripts/zoe_shared_reasoning_mcp.py` | `inspect_zoe_constellation` exposes read-only `extensions.sima_facetime` status |

---

## 4. Verification & Offline Commands

```bash
# Offline $0.00 CLI status and static/hygiene check
python3 -m guiai.gem.unified_cli sima-facetime status --json
python3 -m guiai.gem.unified_cli sima-facetime check --json

# Run the standalone Mindful FaceTime studio in $0.00 offline mock mode (loopback only)
python3 -m guiai.gem.unified_cli sima-facetime serve --host 127.0.0.1 --port 8088 --mock

# Run the 47-test zoe-sima-facetime suite (35 unit + 3 E2E + 9 challenger) in $0.00 offline mock mode
ZOE_STUDIO_MOCK=1 pytest -v components/zoe-sima-facetime/tests
```

---

## 5. Related Documentation

- [`components/zoe-sima-facetime/README.md`](../components/zoe-sima-facetime/README.md) -- Component-level API, WebSocket, and TypeScript client reference
- [`docs/WORKSPACE-BRIDGE.md`](WORKSPACE-BRIDGE.md) -- Workspace Bridge (`zoe-workspace-bridge`) guide
- [`docs/CAPABILITY-ATLAS.md`](CAPABILITY-ATLAS.md) -- Full capability and evidence audit directory
- [`docs/INDEX.md`](INDEX.md) -- Shelf-by-shelf documentation index
