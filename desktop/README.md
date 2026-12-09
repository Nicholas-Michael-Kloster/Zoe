# Zoe Unified All-in-One Desktop App (Linux, Windows & Apple macOS)

**Zoe is a Research Partner.** The Unified Zoe Desktop App (`zoe-unified-app/v1`) brings all of Zoe's local voice, video, research, and desktop tools into **one single program** on **Linux**, **Windows 10/11**, and **Apple macOS** with zero tracking, zero ads, and `$0.00` offline capability.

## Everything Included in One Program

- **Talk to Zoe First (Calm Google Gemini-Style Single-Process View):** Centered conversational UI (`#geminiHero`) powered directly **in one single Python process** (`desktop/zoe_unified_brain.py`, contract `zoe-unified-core/v2`) combining a bounded LRU cache (`MAX_RESIDENT_HF_ENGINES = 2`) of local white-box HuggingFace causal LMs (`Qwen/Qwen2.5-0.5B-Instruct`, `HuggingFaceTB/SmolLM2-135M-Instruct`) + all 7 live Operational Metacognition equations (`KlosterMetacognitionLogitsProcessor`), native offline PipeWire/ALSA microphone capture + in-process `faster-whisper` STT (`POST /api/zoe/mic/start`, `POST /api/zoe/mic/stop`, `POST /api/zoe/transcribe`), in-process Kokoro-82M / vocal anatomy speech synthesis (`kokoro_inprocess`), and a 0-token deterministic **Local Tool Router** wrapped by active fail-closed `@kevlar_tool_gate` (`KevlarGateBlockedError`) covering AST-whitelisted SymPy algebra/calculus, 135-book / 5,951-chapter Dorothy Brain Library FTS5 + 31-doc Monorepo `EvidenceIndex`, Dorothy 3D Brain Atlas regions, and 17-equation live telemetry surfaced as clean grounding pills.
- **Unified Multi-Model Router (`desktop/zoe_model_router.py`, contract `zoe-model-router/v1`):** Pure-stdlib `ModelRouter` with zero heavy ML imports (never imports `triton`, `torch`, `faiss`, or `sklearn`) governing a **31-model** `MODEL_CATALOG` (`28` chat + `3` non-chat `capability`-gated models `txgemma-2b`, `embeddinggemma-2`, `genie-4`) across 5 tiers:
  - **Offline Local (`$0.00` default, `requires_cloud_escalation=False`):** `auto_local`, `qwen2.5-0.5b`, `smollm2-135m`, `eliza-gear1`, `ollama-local` (`:11434` dynamic `ollama:<tag>`), `loopback-8080` (`ZOE_LLM_URL` / `LOCAL_QWEN_URL`).
  - **MedGemma 1 & 2 (`medgemma`):** `medgemma-2-e4b` (`"E4B"`), `medgemma-2-26b` (`"26B"`), `medgemma-1.5-4b` (`"1.5"`), `medgemma-1-4b` (`"1-4B"`), `medgemma-1-27b` (`"1-27B"`), supporting local HF weights, loopback `MEDGEMMA_BASE_URL`, or opt-in HTTPS `MEDGEMMA_REMOTE_URL`.
  - **Google Gemma & Gemini (`google`):** `gemma-4-e4b`, `gemma-4-26b`, `txgemma-2b` (`tdc_predict`), `embeddinggemma-2` (`embedding`), `gemini-2.5-pro`, `gemini-2.5-flash` (explicit opt-in), CLI subprocesses `gemini-cli` / `antigravity-cli` (`shell=False`), and forward-targeted slots `gemini-4-live`, `gemini-3.5-flash-lite`, `genie-4` (`world_sim`, controlled by `GEMINI_4_LIVE_MODEL`, `GEMINI_35_FLASH_LITE_MODEL`, `GENIE_4_ENDPOINT`, or `ZOE_ENABLE_FORWARD_GEMINI=1`).
  - **Amazon Ergo (`ergo`):** `ergo-self-hosted` (`ERGO_BASE_URL`, `$0.00` when loopback, Cloud Escalation when remote HTTPS), `ergo-bedrock` (`AWS_BEARER_TOKEN_BEDROCK` / `AWS_BEDROCK_API_KEY` / `AWS_ACCESS_KEY_ID`), `ergo-openrouter` (`OPENROUTER_API_KEY`, `data_collection=deny`).
  - **Frontier Models (`frontier`):** `openai-gpt-4.1`, `openai-gpt-5`, `anthropic-claude-sonnet-4`, `anthropic-claude-opus-4`, `xai-grok-3`, `openrouter-auto`.
  - **Logical Roles & Airgapped Replay:** `resolve_logical_role` resolves `LIVE_MULTIMODAL` (`ZOE_MODEL_LIVE`), `SIMA_MOTOR_SIDECAR` (`ZOE_MODEL_SIDECAR`), and `WORLD_REHEARSAL` (`ZOE_MODEL_WORLD`) with `ZOE_AIRGAPPED=1` falling back deterministically to `OfflineEdgeReplayModel` (75s `genie-4` idle teardown + 64->256 token Guided Vision loupe).
- **Loopback Model Discovery, UI Toggles & Operational Metacognition Steering (`desktop_home.html` + `zoe_unified_brain.py`):**
  - **Loopback Catalog, Health, Wizard, Embed, TDC, & Guided Vision Routes (`desktop/zoe_gap_bridges.py`):** `GET /api/models/catalog` (`?probe=1` or `?probe_loopback=1`, default `probe=false` read-only scan), `POST /api/models/health` (`probe_loopback=true` live loopback probes with `0` paid network calls and zero leaked secrets), `GET /api/models/wizard` (`--model-wizard` / `zoe-app wizard` actionable provisioning guide), `POST /api/models/embed` (`embeddinggemma-2` Matryoshka vectors + INT8 `SorobanInt8RingBuffer` cosine recall), `POST /api/models/tdc-predict` (`txgemma-2b` Flora preclinical advisory screening with honest `weights_missing` and deterministic SMILES descriptors), and `POST /api/zoe/vision/step` (Theorem 14 `64 -> 256` Guided Vision loupe + EMA hazard FPS + 75s `genie-4` idle auto-teardown).
  - **UI Controls & Toggles:** Model selector `#modelSelectDropdown` (`model_id`), `$0.00` **Cloud Escalation** toggle (`#cloudEscalationToggle` / `allow_cloud_escalation`), and **Theorem 15 Consensus** toggle (`#consensusVerifyToggle` / `consensus_mode`).
  - **7-Equation Steering & Rules A/B/C:** Classifies each turn into `scanner_state` (`ANSWER` / `ABSTAIN` / `CONFLICT_ALERT`), dispatching Rule A (`CONFLICT_ALERT` -> distinct-model Theorem 15 consensus check), Rule B (`ABSTAIN` -> max-1 Cloud Escalation offer/verify), and Rule C (`consensus_mode=True` -> distinct-model Theorem 15 consensus verification with `H_K^agg` confidence-free aggregation).
  - **Edge Shims, Logprob & Nelson-Narens Harness, Triad HUD & Diversity Funnel:**
    - `EdgeKernelBridge` (`libzoe_edge.so` C99 `ctypes` FFI via `ZOE_EDGE_LIB` + optional Rust `libzoe_edge_core.so` EQ-10 token resonance FFI via `ZOE_RUST_EDGE_LIB` with `<1e-12` Shewchuk `python_fsum_fallback`), `StaticMetacogCalibrator` (auto-loading SHA-256-verified `metacog_calibration.v1.json` RBF-SVM + Platt + PAV isotonic `<64 KB` signed JSON), and `LogprobAdapter` (`whitebox_full`, `topk_truncated` Markov bounds, and `hidden_blackbox` Theorem 13 `m2_hat_u` + `S_min` + retry gate).
    - Hybrid Nelson-Narens `FOK`/`JOL` harness (`build_trace_free_retry_context` `H_k^reason` and `build_confidence_free_aggregator_context` `H_K^agg`), `@creative.intel` `MetacognitiveTriadFrame` HUD (`A_tau`, `K_phi`, `M4^(1/4)`, Bandpass KKT `p*(x)`, `NMK`), INT8 `SorobanInt8RingBuffer` (capacity `<= 4096`) + NSRP Bandpass diversity funnel (`build_nsrp_diversity_funnel`), `PremiseSplitProtocol` (`build_premise_split_protocol`), `distillation_isolation` (`cross_family_init_isolated=True`, `zoe_clone_claimed=False`), and lazy `zoe_autonomy.kloster_calculus` bridge (`kloster_calculus_wired` in status, triad frame, NSRP funnel, and `compute_theorem15_consensus_safe` with pure-stdlib fallback).
- **Three-Plane Trinity, Tiny Zoe (`Q0.15`), Pixel 7, & NextOS Ecosystem (`#ecosystemTrinityCard`):**
  - **Tiny Zoe Q0.15 APDU Witness (`run_tiny_zoe_witness`):** Computes bounded `Q0.15` (`q015_scale = 32768`, `<= 64` probabilities) Java Card APDU witnesses (`AID F24E75636C6964655A6F6501`, `8002...` request -> `...9000` response) via `mobile.card.host.zoe_cell` or pure-stdlib `Fraction` fallback, with opt-in lazy `pyscard` physical PC/SC development reader transport (`hardware_apdu=True`, falling back cleanly to the simulator when no reader is attached), attached as `tiny_zoe_witness` on `POST /api/sister/chat` and `POST /api/zoe/tiny-zoe/witness` with an explicit honest physical boundary (never claims carrier SIM/eUICC flashing).
  - **Three-Plane Ecosystem & Device Controls (`#paneLabs` -> `#ecosystemTrinityCard` & `#visionEmbedTdcCard`):** Unites **01 Tiny Zoe**, **02 Zoe (beta)** (`mobile/android/`, `research.zoetic.zoe`), **03 NextOS / Zoe Aza Terminal** (`/home/cowboy/zoe-aza/aza-terminal/`, `com.zoe.aza.terminal`, `<=45 MiB` VmRSS budget), read-only **Pixel 7 ADB** (`2A111FDH200CZY`, inspecting installed Zoe/Aza packages, active USB tunnels, and NextOS `:8779/api/health`), allowlisted `setup_pixel_forward` USB loopback tunnels (`tcp:8779->8765`, reverse `:8778`, `:8774`), and **Pixel Bridges** (`:8774/phone`, `:8778`, `:8779/api/health`, `:8765/fieldglass`, `:8767`) behind `GET /api/zoe/ecosystem/status` (`?probe=1`), `POST /api/zoe/tiny-zoe/witness`, and `POST /api/zoe/devices/action` (`_ECOSYSTEM_ALLOWED_ACTIONS`, `shell=False`, `dry_run` / `ZOE_STACK_NO_SPAWN=1`, paired with `@kevlar_tool_gate`).
- **Unified Left Navigation Rail (12 Workspaces):**
  - **Talk:** `Talk to Zoe`, `Voice Studio` (`:8767` Whisper + `:8766` Kokoro MIDI Synth), `Video Call` (`:8769` hands-free webcam/mic + animated avatar)
  - **Workspaces:** `ELIZA Atelier` (`:8765` with Orbit/Proof/Artline/Forge/Botanical/Optics quick routes), `Fieldglass Video` (`:8765/fieldglass` streaming MP4/MOV/WebM/MKV/AVI upload, sharpest frame, archival plate, SVG, Braille, Causal Chiasm, and Zoe recall; launch via `--start fieldglass`), `Dual-Peer Clara` (`:8768`), `Dorothy 3D Brain` (`240,376` stereotaxic triangles + inline WebGL2 viewer + `Ask Zoe: Brain`), `GEM / Rome OS` (`:8774`), `Frontier OS` (`:8780`)
  - **Labs & Docs:** `Equations (17 Live)` (`GET /api/equations`, `POST /api/equations/evaluate`, live 6D Behavioral Color bars, 7-dimension bounded autonomy profile, Unified NMK Operator, and real 7-equation Qwen2.5 token-level operational metacognition (`A_tau(p)`, `A(S)`, `h_T(S)`, `A_smooth(S)`, autograd `dA_smooth/ds_i`, `K_phi(p)`, and `NMK`) wired directly into **Talk to Zoe**), `Research Labs` (`#paneLabs`: MedGemma 2 x Amazon Ergo, 9-Sister Constellation & Flora Orchid/ESM-2, Mindful FaceTime dry check, Workspace Bridge, and `#ecosystemTrinityCard` Three-Plane Trinity · Pixel 7 · NextOS · Tiny Zoe), `Docs Encyclopedia` (`/docs-encyclopedia`)
  - **System:** `Stack & Launchers` (built-in supervisor for all 10 local loopback services, 1-click **Start All Core Services**, Wake-Word toggle, and native launchers for **Zoe Ears + Mouth + Sign Language** and **Zoe-GEM OS v2.0 UEFI KVM**).
- **Loopback Media & Security Hardening:** Native GTK 3 + WebKit2GTK enables loopback-only microphone/webcam permissions (`127.0.0.1`/`localhost`) for Voice Talk and Video Call while denying external origins and enforcing strict Host/Origin guards on `GET /api/zoe/core/status`, `GET /api/zoe/ecosystem/status` (`?probe=1`), `POST /api/zoe/mic/start`, `POST /api/zoe/mic/stop`, `POST /api/zoe/transcribe`, `POST /api/zoe/tiny-zoe/witness`, `POST /api/zoe/devices/action`, `GET /api/models/catalog` (`?probe=1`), `POST /api/models/health`, `GET /api/stack/status`, `POST /api/stack/action`, `GET /api/equations`, and `POST /api/equations/evaluate`. Redirect-blocked HTTP (`_NoRedirectHandler`), IPv4-mapped IPv6 rejection, secret DLP (`redact_router_secrets`), and Kevlar CDR pre-flight gating run across all router calls.
- **Numerical, Algorithmic & Concurrency Rigor (`zoe_equation_core.py` & `zoe_stack_supervisor.py`):**
  - Exact Shewchuk compensated summation (`math.fsum`) across layer-cake integrals, Brier disagreement, KL divergence, and 6D matrix products.
  - Cancellation-free Kahan `atan2` Fisher-Rao distance (`fisher_rao_uniform_distance`), branch-safe symmetric logistic (`_sigmoid`), and order-statistic pivot-shifted overflow-proof Capped-Tsallis KKT solver (`solve_capped_tsallis`).
  - Linear `O(T)` N400 leap scoring via exact suffix count-of-counts (`compute_resonance_and_word_uniqueness`).
  - Strong exception safety (commit-or-rollback) and bounded SHA-384 receipt chain verification (`verify_receipt_chain`, `deque(maxlen=64)`) in `ZoeCognitiveLoopState`, plus serialized `_ACTION_LOCK` mutation guards, HTTP 401 probe support on `browser_pilot`, and symlink/size-capped wake-state reads in `zoe_stack_supervisor.py`.

## 1. Linux Desktop (`zoe-desktop-v1.0.0-linux.tar.gz`)

Runs in a native **GTK 3 + WebKit2GTK** WebGL2 desktop window (automatically falls back to standalone Chrome/Chromium `--app` window if WebKitGTK is absent).

```bash
# Single unified command on Linux workstation:
/home/cowboy/bin/zoe-app                 # Open Zoe (starts on Talk to Zoe)
/home/cowboy/bin/zoe-app video           # Open directly into Live Video Call
/home/cowboy/bin/zoe-app status          # Inspect all 10 local services & wake-word
/home/cowboy/bin/zoe-app start           # Ensure all core local services are running
/home/cowboy/bin/zoe-app wake on         # Toggle hands-free wake-word (on|off|toggle|status)
/home/cowboy/bin/zoe-app wizard          # Show actionable $0.00 provisioning guide for unprovisioned models

# Equivalent via unified `zoe` CLI:
/home/cowboy/security-tools/bin/zoe app
/home/cowboy/security-tools/bin/zoe app status --json
```

From a portable archive:

```bash
tar -xzf zoe-desktop-v1.0.0-linux.tar.gz
cd ZoeDesktop
./zoe-desktop                       # Launch Unified Zoe Desktop immediately
./install-desktop-shortcut.sh       # Optional: install single Zoe app menu & Desktop icon
```

Or run directly from a git clone:

```bash
python3 desktop/zoe_desktop.py                        # Launch single-process Zoe (prewarms Qwen2.5 in-process)
python3 desktop/zoe_desktop.py --autostart-companions # Optional: also boot external companion servers (:8769, :8774, etc.)
python3 desktop/zoe_desktop.py --start stack
python3 desktop/zoe_desktop.py --status --json
```

## 2. Windows 10/11 Desktop (`zoe-desktop-v1.0.0-windows-x64.zip`)

Requires **zero Python, zero .NET, and zero external runtimes**. Uses Windows built-in PowerShell loopback serving with HTTP `206` byte-range video scrubbing and opens a standalone Microsoft Edge app window.

1. Extract `zoe-desktop-v1.0.0-windows-x64.zip`.
2. Double-click **`Launch Zoe.bat`**.
3. The portable native Win32 C++17 companion **`ZoeTrinity.exe`** (for Pixel/Apple local pairing) is also bundled in the same folder (source in [`mobile/windows/`](../mobile/windows/README.md)).

## 3. Apple macOS Desktop (`zoe-desktop-v1.0.0-macos.zip`)

Includes a ready-to-run **`Zoe.app`** bundle (including `zoe_stack_supervisor.py`) plus the native Apple `AppKit + WKWebView` Swift source (`ZoeMacApp.swift`).

1. Extract `zoe-desktop-v1.0.0-macos.zip`.
2. Double-click **`Zoe.app`** (or right-click -> **Open** on first run while unsigned).
3. Optional: compile the pure native Swift `WKWebView` binary directly on macOS:

```bash
swiftc -O ZoeMacApp.swift -framework Cocoa -framework WebKit -o Zoe.app/Contents/MacOS/Zoe
```

## Reproducible Packaging & Verification

Rebuild all three desktop packages (`build_desktop_packages.py`, bundling `zoe_desktop.py`, `zoe_unified_brain.py`, `zoe_model_router.py`, `zoe_gap_bridges.py`, `zoe_equation_core.py`, `zoe_stack_supervisor.py`, `metacog_calibration.v1.json`, `desktop_home.html`, and optional Linux `libzoe_edge.so`/`libzoe_edge_core.so`) and SHA-256 checksums from source:

```bash
python3 desktop/zoe_desktop.py --self-test
python3 desktop/zoe_desktop.py --model-wizard --json
python3 desktop/build_desktop_packages.py
pytest -v tests/test_zoe_tool_gaps_closure.py tests/test_unified_multimodel_7eq.py tests/test_unified_zoe_app.py tests/test_desktop_9sisters_voice.py
```

## Constitutional Guardrails

Built for Nuclide Research across Zoe, ABL∀TION, and GEM OS. All local services and desktop interfaces operate strictly on loopback (`127.0.0.1`) under non-clinical computational research framing: `operational_metacognition_verified=True`, `advisory_only=True`, `clinical_action_authorized=False`, `cure_claim=False`, `wet_lab_validation_required=True`, `sentience_claimed=False`, `zoe_clone_claimed=False`, `l5_agi_qualified=False`, `external_actions=0`, `tokens_used=0`.
