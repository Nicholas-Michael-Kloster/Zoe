# Zoe Mindful FaceTime + SIMA-Genie 4 Studio (`components/zoe-sima-facetime`)

Self-contained Creative Intelligence live FaceTime, Guided Vision, and Genie 4 + SIMA spatial studio bridge.

## Constitutional & Design Framing

- **Creative Intelligence Identity:** Zoe operates strictly as a Creative Intelligence collaborative partner (`advisory_only=True`, `clinical_action_authorized=False`, `cure_claim=False`, `wet_lab_validation_required=True`, `sentience_claimed=False`, `zoe_clone_claimed=False`, `l5_agi_qualified=False`).
- **Offline Simulation Transparency:** When `GEMINI_API_KEY` is unset, dummy, or `ZOE_STUDIO_MOCK=1`, the server runs in deterministic `$0.00` offline mock simulation mode (`measurement != evidence != belief update != action`).
- **Zero External CDNs & Secret Hygiene:** The served HTML5/CSS/ESM studio has zero external CDN scripts, zero browser-side API key prompts, and `GEMINI_API_KEY` is read strictly from server environment variables.

## 9-Sister Honeycomb Council Mapping

- **Lead:** `Zoe (0, 0)` -- Session gear orchestration (`rest_omni`, `guided_vision`, `genie_burst`) and constitutional guardrails.
- **Support:** `Gemma (0, -1)` -- Zero-CDN HTML5/Canvas studio UI & visual plates; `Lumen (-1, 0)` -- Dual-track 24 kHz mono voice + 48 kHz stereo Foley Web Audio ducking (`-11 dB`) and Guided Vision optical reticle; `Tosi (1, -1)` -- Loopback FastAPI/uvicorn hosting, Node 24 TypeScript build, and bounded teardown gates.
- **Verifier:** `Sage (-1, 1)` -- CRI Mindfulness Gate (`ANSWER` / `ASK` / `ABSTAIN`), `<48 KB` seed compression, and 75s/15s watchdog determinism; `Mono (2, -1)` -- Strict CSP, zero `U+2014` em dashes, and secret/ToS hygiene.

## Architecture & Three-Gear Flow

1. **`rest_omni` (Cached Omni 1.2 Loop):** `$0/sec` world video using `/assets/studio_rest.jpg` while sampling webcam/PiP framing at `0.5 fps` (`MEDIA_RESOLUTION_LOW`, 64 tokens/frame = 32 tok/sec).
2. **`guided_vision` (Mindful Framing Lock):** Evaluates reticle sharpness/stability in 64-token `LOW` mode, issuing `CRI: ASK` reframing cues until centered, then escalating to 256-token `HIGH` zoomed 2x2 inspection (`CRI: ANSWER`).
3. **`genie_burst` (Genie 4 + SIMA Co-Op):** Seeds `genie-4` with a `<48 KB` 16:9 JPEG (`compress_seed_image_under_48kb`), streams 720p frames + 48 kHz stereo Foley, runs the `gemini-3.5-flash-lite` SIMA WASD/arrow loop, and guarantees `await conn.complete()` at the 75-second coherence handoff, 15-second idle auto-sleep, `complete_genie`, or client disconnect.

## Running Locally

### Offline `$0.00` Simulation Mode (Default)

```bash
/home/cowboy/security-tools/bin/python3 components/zoe-sima-facetime/zoe_sima_orchestrator.py --host 127.0.0.1 --port 8088
# or via uvicorn:
/home/cowboy/security-tools/bin/uvicorn zoe_sima_orchestrator:app --app-dir components/zoe-sima-facetime --host 127.0.0.1 --port 8088
```

Then open `http://127.0.0.1:8088/` in a local browser.

### Live `google-genai` v1beta Mode

```bash
export GEMINI_API_KEY="your-live-key"
export ZOE_VOICE_ID="Kore"
/home/cowboy/security-tools/bin/python3 components/zoe-sima-facetime/zoe_sima_orchestrator.py --host 127.0.0.1 --port 8088
# or via uvicorn:
/home/cowboy/security-tools/bin/uvicorn zoe_sima_orchestrator:app --app-dir components/zoe-sima-facetime --host 127.0.0.1 --port 8088
```

## HTTP & WebSocket Surface

- `GET /` -- Zero-CDN strict-CSP Studio HTML5 page (`static/index.html`)
- `GET /styles.css`, `GET /zoe_facetime_client.js`, `GET /studio_app.js` -- Static CSS and ESM client modules
- `GET /assets/{filename}` -- Path-confined JPEG atelier plates (`atelier_world.jpg`, `studio_rest.jpg`)
- `GET /api/health` -- Mode, `$0.00` mock indicator, active session count, and `CONSTITUTIONAL_INVARIANTS`
- `GET /api/config` -- Public model IDs, voice name, timings, token rates, landmarks, and `CONSTITUTIONAL_INVARIANTS` (zero secrets)
- `WS /ws/zoe-studio` -- Full-duplex bridge supporting `mic_pcm`, `seed_anchor`, `guided_frame`, `sketch_path`, `manual_key`, `user_text`, `set_gear`, `set_auto_sleep`, `trigger_scenario`, `complete_genie`, and `reset_session`

## Verification

```bash
/home/cowboy/security-tools/bin/python3 -m py_compile \
  /media/cowboy/research/zoe-sima-facetime-wt/components/zoe-sima-facetime/zoe_sima_orchestrator.py \
  /media/cowboy/research/zoe-sima-facetime-wt/components/zoe-sima-facetime/zoe_sima_mock.py

/home/cowboy/security-tools/bin/pytest -v \
  /media/cowboy/research/zoe-sima-facetime-wt/components/zoe-sima-facetime/tests
```
