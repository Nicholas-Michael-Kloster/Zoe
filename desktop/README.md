# Zoe by Nuclide Research: Unified All-in-One Desktop App (Linux, Windows & Apple macOS)

**Zoe is a Research Partner.** **Zoe by Nuclide Research** (`zoe-unified-app/v1`) brings all of Zoe's local voice, video, research, ABL∀TION security, and GEM OS device tools into **one single program** on **Linux**, **Windows 10/11**, and **Apple macOS** with zero tracking, zero ads, zero external CDNs, and `$0.00` offline capability.

## Live Interface Tour & Studio Views

<p align="center">
  <img src="../assets/showcase/zoe-unified-desktop-tour.gif" alt="Animated tour of Zoe Unified Desktop across Talk to Zoe, Verbatim Proof Drawer, 9-Sister Reasoning Inspector, Archival Bone theme, Live Brain X-Ray, and 10-Service Local Stack" width="100%" />
</p>

<table>
<tr>
<td align="center" width="50%">
<a href="../assets/showcase/zoe-01-talk-and-reasoning.png"><img src="../assets/showcase/zoe-01-talk-and-reasoning.png" alt="Talk to Zoe Parallel Gist and Verbatim Proof Drawer" width="100%" /></a><br/>
<sub><strong>Talk to Zoe: Parallel Gist &amp; Verbatim Proof Drawer</strong></sub>
</td>
<td align="center" width="50%">
<a href="../assets/showcase/zoe-02-archival-bone-equations.png"><img src="../assets/showcase/zoe-02-archival-bone-equations.png" alt="Archival Bone Daylight Studio and 17 Live Equations" width="100%" /></a><br/>
<sub><strong>Archival Bone Daylight Studio &amp; 17 Live Equations</strong></sub>
</td>
</tr>
<tr>
<td align="center" width="50%">
<a href="../assets/showcase/zoe-03-live-brain-xray.png"><img src="../assets/showcase/zoe-03-live-brain-xray.png" alt="Live Brain X-Ray 7-Equation Behavioral Tomography" width="100%" /></a><br/>
<sub><strong>Live Brain X-Ray: 7-Equation Behavioral Tomography</strong></sub>
</td>
<td align="center" width="50%">
<a href="../assets/showcase/zoe-04-research-labs-and-trinity.png"><img src="../assets/showcase/zoe-04-research-labs-and-trinity.png" alt="Research Labs MedGemma 2 x Ergo and Three-Plane Trinity" width="100%" /></a><br/>
<sub><strong>Research Labs: MedGemma 2 x Ergo &amp; Three-Plane Trinity</strong></sub>
</td>
</tr>
</table>

## Everything Included in One Program

- **Nuclide Brand Kit, Dual Themes & Brand Parity (`assets/branding/nuclide/`):** Ships 13 lean production brand assets (`559.5 KB` / `559,481` bytes, `< 1.2 MB` total: `logo-master-16curve-currentColor.svg`, `12-caustic-mineral-bone.svg`, `tile-dark-caustic-mineral.svg`, `icon-md-8curve-currentColor.svg`, `icon-sm-5curve-currentColor.svg`, `favicon.ico`, `favicon.svg`, `apple-touch-icon.png`, `android-chrome-192x192.png`, `android-chrome-512x512.png`, `lockup-horizontal-transparent-light-bone.svg`, `lockup-horizontal-transparent-dark-ink.svg`, and `tile-dark-caustic-mineral-squircle.png`) served safely via `/favicon.ico`, `/favicon.svg`, and `/branding/<asset>` (`Path.resolve()` confined to `assets/branding/nuclide/` or bundled `branding/nuclide/`). Default **Obsidian + Mineral-to-Bone Caustic** dark palette (`#070709` canvas, `#0E1012` chrome, `#141418` surface, `#2E6E86 -> #87BCCA -> #E9E3D3` caustic spectrum) pairs with the **Archival Bone** light toggle (`#themeToggleBtn`, `data-theme="bone"`, `#E9E3D3` canvas) and matches `http://127.0.0.1:8080/xray` (`guiai-lab/guiai/gem/tomography_xray_ui.py`).
- **Talk to Zoe First (Calm 4-Space Gemini-Style Single-Process View):** Centered GEM Lab-inspired obsidian squircle hero (`#geminiHero`) with `sidebar-collapsed` default and a calm **4-space Information Architecture**:
  1. **Zoe** (`#paneTalk` + optional Inspect Reasoning / `#studioControlsDrawer`)
  2. **Research** (`#paneXray`, `#paneEquations`, `#paneLabs`, `#paneBrain`, `#paneDocs`, `#paneClara`)
  3. **ABL∀TION** (`#paneAblation` + `#paneFieldglass`)
  4. **GEM OS & Devices** (`#paneFrontier`, `#paneRome`, `#paneVoice`, `#paneVideo`, `#paneEliza`, `#paneStack`)

  Powered directly **in one single Python process** (`desktop/zoe_unified_brain.py`, contract `zoe-unified-core/v2`) combining a bounded LRU cache (`MAX_RESIDENT_HF_ENGINES = 2`, capped at `1` resident large engine for `>= 4B` / `gemma4` models via pre-load LRU eviction + Linux `/proc/meminfo` `MemAvailable >= 10 GiB` guard, `bfloat16` dtype, nested `cfg.text_config.num_hidden_layers` resolution e.g. `42` for `google/gemma-4-E4B-it`, separate `AutoTokenizer`, and `AutoModelForImageTextToText` / `Gemma4ForConditionalGeneration` loading) of local white-box HuggingFace LMs (`Qwen/Qwen2.5-0.5B-Instruct`, `HuggingFaceTB/SmolLM2-135M-Instruct`, `google/gemma-4-E4B-it`) + all 7 live Operational Metacognition equations (`KlosterMetacognitionLogitsProcessor`), native offline PipeWire/ALSA microphone capture + in-process `faster-whisper` STT (`POST /api/zoe/mic/start`, `POST /api/zoe/mic/stop`, `POST /api/zoe/transcribe`), in-process Kokoro-82M / vocal anatomy speech synthesis (`kokoro_inprocess`), and a 0-token deterministic **Local Tool Router** wrapped by active fail-closed `@kevlar_tool_gate` (`KevlarGateBlockedError`) covering AST-whitelisted SymPy algebra/calculus, 135-book / 5,951-chapter Dorothy Brain Library FTS5 + 31-doc Monorepo `EvidenceIndex`, Dorothy 3D Brain Atlas regions, and 17-equation live telemetry surfaced as clean grounding pills.
- **Unified Multi-Model Router (`desktop/zoe_model_router.py`, contract `zoe-model-router/v1`):** Pure-stdlib `ModelRouter` with zero heavy ML imports (never imports `triton`, `torch`, `faiss`, or `sklearn`) governing a **31-model** `MODEL_CATALOG` (`28` chat + `3` non-chat `capability`-gated models `txgemma-2b`, `embeddinggemma-2`, `genie-4`) across 5 tiers:
  - **Offline Local (`$0.00` default, `requires_cloud_escalation=False`):** `auto_local`, `qwen2.5-0.5b`, `smollm2-135m`, `eliza-gear1`, `ollama-local` (`:11434` dynamic `ollama:<tag>`), `loopback-8080` (`ZOE_LLM_URL` / `LOCAL_QWEN_URL`).
  - **MedGemma 1 & 2 (`medgemma`):** `medgemma-2-e4b` (`"E4B"`), `medgemma-2-26b` (`"26B"`), `medgemma-1.5-4b` (`"1.5"`), `medgemma-1-4b` (`"1-4B"`), `medgemma-1-27b` (`"1-27B"`), supporting local HF weights, loopback `MEDGEMMA_BASE_URL`, or opt-in HTTPS `MEDGEMMA_REMOTE_URL`.
  - **Google Gemma & Gemini (`google`):** `gemma-4-e4b`, `gemma-4-26b`, `txgemma-2b` (`tdc_predict`), `embeddinggemma-2` (`embedding`), `gemini-2.5-pro`, `gemini-2.5-flash` (explicit opt-in), CLI subprocesses `gemini-cli` / `antigravity-cli` (`shell=False`), and forward-targeted slots `gemini-4-live`, `gemini-3.5-flash-lite`, `genie-4` (`world_sim`, controlled by `GEMINI_4_LIVE_MODEL`, `GEMINI_35_FLASH_LITE_MODEL`, `GENIE_4_ENDPOINT`, or `ZOE_ENABLE_FORWARD_GEMINI=1`).
  - **Amazon Ergo (`ergo`):** `ergo-self-hosted` (`ERGO_BASE_URL`, `$0.00` when loopback, Cloud Escalation when remote HTTPS), `ergo-bedrock` (`AWS_BEARER_TOKEN_BEDROCK` / `AWS_BEDROCK_API_KEY` / `AWS_ACCESS_KEY_ID`), `ergo-openrouter` (`OPENROUTER_API_KEY`, `data_collection=deny`).
  - **Frontier Models (`frontier`):** `openai-gpt-4.1`, `openai-gpt-5`, `anthropic-claude-sonnet-4`, `anthropic-claude-opus-4`, `xai-grok-3`, `openrouter-auto`.
  - **Logical Roles & Airgapped Replay:** `resolve_logical_role` resolves `LIVE_MULTIMODAL` (`ZOE_MODEL_LIVE`), `SIMA_MOTOR_SIDECAR` (`ZOE_MODEL_SIDECAR`), and `WORLD_REHEARSAL` (`ZOE_MODEL_WORLD`) with `ZOE_AIRGAPPED=1` falling back deterministically to `OfflineEdgeReplayModel` (75s `genie-4` idle teardown + 64->256 token Guided Vision loupe).
- **Loopback Model Discovery, UI Toggles & Operational Metacognition Steering (`desktop_home.html` + `zoe_unified_brain.py`):**
  - **Loopback Catalog, Health, Wizard, Embed, TDC, & Guided Vision Routes (`desktop/zoe_gap_bridges.py`):** `GET /api/models/catalog` (`?probe=1` or `?probe_loopback=1`, default `probe=false` read-only scan), `POST /api/models/health` (`probe_loopback=true` live loopback probes with `0` paid network calls and zero leaked secrets), `GET /api/models/wizard` (`--model-wizard` / `zoe-app wizard` actionable provisioning guide with full unprovisioned list and live UI re-probe), `POST /api/models/embed` (`embeddinggemma-2` Matryoshka vectors + INT8 `SorobanInt8RingBuffer` cosine recall, falling back honestly with `neural_used=False`, `backend_mode="deterministic_matryoshka_fallback"`, `fallback_reason="transformers_unsupported_embedding_gemma2"` when `transformers` rejects `embedding_gemma2`), `POST /api/models/tdc-predict` (`txgemma-2b` Flora preclinical advisory screening with honest `weights_missing` and deterministic SMILES descriptors), and `POST /api/zoe/vision/step` (Theorem 14 `64 -> 256` Guided Vision loupe + EMA hazard FPS + 75s `genie-4` idle auto-teardown), paired with interactive controls in `#visionEmbedTdcCard` and `#modelWizardPanel`.
  - **UI Controls & Toggles:** Model selector `#modelSelectDropdown` (`model_id`), `$0.00` **Cloud Escalation** toggle (`#cloudEscalationToggle` / `allow_cloud_escalation`), and **Theorem 15 Consensus** toggle (`#consensusVerifyToggle` / `consensus_mode`).
  - **NISTIR 8367 Fuzzy-Trace Engine, White-Box Output-Distribution Control Gate (v31/v36), Nuclide Ecosystem Bridge & Parallel Gist + Verbatim Proof Drawer (`zoe_fuzzy_trace_v26.py`, `zoe_whitebox_control_signal.py`, `zoe_nuclide_bridge.py`, `desktop_home.html`, `GET /api/fuzzy-trace/status`, `POST /api/fuzzy-trace/evaluate`, `GET /api/whitebox-gate/status`, `POST /api/whitebox-gate/evaluate`, `GET /api/nuclide/ecosystem`):** Implements `EQ-17` adaptive psychometric effort scaling (`tau="auto"` / `adaptive_tau=True`), `EQ-18` zero-log Top-K Schur-convex sharpness bounds (`[Phi_4_min, Phi_4_max]`, `[A_tau_min, A_tau_max]`) with Pigeonhole tail-elimination at `K=16, tau=0.16`, 1-Lipschitz normalized Brier divergence bounds `[D_K_min, D_K_max]`, Edmonds-Karp CFG crux slicing, `EQ-13` 3-pass AFL framing scrub on caller-supplied `citation_sources` forwarded to primary `Qwen4-35B-A3B` (`:8088`) and `THM-15` cross-family referee (`Gemma-4-E4B` on Ollama `:11434` / HF / `smollm2-135m`), `EQ-16` counterfactual citation-collapse auditing (`delta_v_cite > 0`), and `EQ-15` Parallel Gist + collapsed-by-default Verbatim & Proof Drawer cards (`.fuzzy-gist-card` + `<details class="verbatim-proof-drawer">`) in the Zoe Desktop chat feed with SHA-384 receipts, plus direct `whitebox_control_gate` verdicts on `POST /api/sister/chat` whenever live `top_logprobs` are returned.
  - **7-Equation Steering & Rules A/B/C:** Classifies each turn into `scanner_state` (`ANSWER` / `ABSTAIN` / `CONFLICT_ALERT`), dispatching Rule A (`CONFLICT_ALERT` -> distinct-model Theorem 15 consensus check), Rule B (`ABSTAIN` -> max-1 Cloud Escalation offer/verify), and Rule C (`consensus_mode=True` -> distinct-model Theorem 15 consensus verification with `H_K^agg` confidence-free aggregation).
  - **Edge Shims, Logprob & Nelson-Narens Harness, Triad HUD & Diversity Funnel:**
    - `EdgeKernelBridge(prefer_backend="auto"|"c99"|"rust")` delegating to multi-arch `zoe_autonomy.shims.edge_ffi.EdgeFFIBridge` (`libzoe_edge.<arch>.so` C99 + `libzoe_edge_core.<arch>.so` Rust EQ-10 token resonance FFI via `ZOE_EDGE_LIB` / `ZOE_RUST_EDGE_LIB` with `<1e-12` Shewchuk `python_fsum_fallback`, reporting `host_arch`, `prefer_backend`, and `selected_backend`), `StaticMetacogCalibrator` (auto-loading SHA-256-verified `metacog_calibration.v1.json` RBF-SVM + Platt + PAV isotonic `<64 KB` signed JSON), and `LogprobAdapter` (`whitebox_full`, `topk_truncated` Markov bounds, and `hidden_blackbox` Theorem 13 `m2_hat_u` + `S_min` + retry gate).
    - Hybrid Nelson-Narens `FOK`/`JOL` harness (`build_trace_free_retry_context` `H_k^reason` and `build_confidence_free_aggregator_context` `H_K^agg`), `@creative.intel` `MetacognitiveTriadFrame` HUD (`A_tau`, `K_phi`, `M4^(1/4)`, Bandpass KKT `p*(x)`, `NMK`), INT8 `SorobanInt8RingBuffer` (capacity `<= 4096`) + NSRP Bandpass diversity funnel (`build_nsrp_diversity_funnel`), `PremiseSplitProtocol` (`build_premise_split_protocol`), `distillation_isolation` (`cross_family_init_isolated=True`, `zoe_clone_claimed=False`), and lazy `zoe_autonomy.kloster_calculus` bridge (`kloster_calculus_wired` in status, triad frame, NSRP funnel, and `compute_theorem15_consensus_safe` with pure-stdlib fallback).
- **Unified Ecosystem Bridges (`desktop/zoe_ecosystem_bridges.py`):**
  - **In-App Live Brain X-Ray & 14 MCP v3 Tools (`#paneXray`):** Wires `#navBtnLiveXray` and `#topLiveXrayBtn` to `#paneXray` (embedding `http://127.0.0.1:8080/xray`) alongside `GET /api/zoe/xray/status` and `POST /api/zoe/metacognition/v3/run` (all 14 `zoe-metacognition` v3 tools with `REPO_ROOT` `Path.resolve()` confinement, `shell=False`, `timeout <= 10s`, and `dry_run` / `ZOE_STACK_NO_SPAWN=1` guards).
  - **Unified 4-Doctor & Edge FFI Switcher (`#doctorEdgeCard` inside `#paneStack`):** `GET /api/zoe/doctor/status` and `POST /api/zoe/doctor/run` (`all|ecosystem|toolchain|mcp|components|edge_ffi`) aggregate `zoe-ecosystem-doctor`, `zoe-doctor`, `zoe-mcp-doctor`, `audit_components_ci.py`, sealed SHA-256 manifests, and `EdgeKernelBridge(prefer_backend="auto|c99|rust")` at `$0.00`.
  - **ABL∀TION v2.95.0 Hub (`#paneAblation`):** `GET /api/zoe/ablation/status` and `POST /api/zoe/ablation/action` (`status`, `afl_defuse` 3-pass AFL Prompt Defuser, `verify_seals` read-only SHA-256 verification on `SHA256SUMS.orbit`, `SHA256SUMS.tomography7`, `metacog_bundle_manifest.sha256`, and `launch_workbench` preferring zero-leak runtime discovery of local `ablation app` with `/home/cowboy/.local/share/Ablation/GEM-2.95.0/.venv/bin/gem` fallback, guarded by `dry_run` / `ZOE_STACK_NO_SPAWN=1`).
  - **Frontier OS (`:8780`) & Sibling Bridges (`#paneFrontier` + `#siblingBridgesCard`):** `GET /api/zoe/siblings/status` (read-only status across `frontier_os`, `nina`, `zoe_voice`, Swift `ZoeCore`, and `zoe-pixel-avf`) and `POST /api/zoe/frontier/action` (`status`, `seats`, `docs_search`, `workstation_profile`, `crypto_bench`, `teamwork_offline` normalizing `:8780` list/dict responses with in-process fallback).
- **Three-Plane Trinity (`:18767`), Tiny Zoe (`INS 0x02`/`0x03`), Pixel 7, & 6-Target Device Matrix (`#ecosystemTrinityCard`):**
  - **Tiny Zoe Q0.15 APDU Witness (`run_tiny_zoe_witness`):** Computes bounded `Q0.15` (`q015_scale = 32768`, `<= 64` probabilities) Java Card APDU witnesses (`AID F24E75636C6964655A6F6501`, `INS 0x02` `8002...9000` plus `INS 0x03` `kloster_witness` `8003...9000` via `Decimal` `ROUND_HALF_EVEN` + `_square_q15` parity) via `mobile.card.host.zoe_cell` or pure-stdlib fallback, with opt-in lazy `pyscard` physical PC/SC development reader transport (`hardware_apdu=True`, `kloster_hardware_apdu=True` falling back cleanly on `SW=6D00` or missing reader), attached as `tiny_zoe_witness` on `POST /api/sister/chat` and `POST /api/zoe/tiny-zoe/witness` with an explicit honest physical boundary (never claims carrier SIM/eUICC flashing).
  - **Three-Plane Ecosystem & 6-Target Device/UEFI Matrix (`#paneLabs` -> `#ecosystemTrinityCard`):** Unites **01 Tiny Zoe**, **02 Zoe (beta)** (`mobile/android/`, `research.zoetic.zoe`), **03 NextOS / Zoe Aza Terminal** (`/home/cowboy/zoe-aza/aza-terminal/`, `com.zoe.aza.terminal`, `<=45 MiB` VmRSS budget), read-only **Pixel 7 ADB** (`2A111FDH200CZY`), allowlisted `setup_pixel_forward` USB loopback tunnels, **Pixel Bridges** (`:8774/phone`, `:8778`, `:8779/api/health`, `:8765/fieldglass`, dynamic Trinity `:18767` avoiding `:8767` `zoe-voice` collision), `extended_bridges` & `port_advisories` from `zoe_stack_supervisor.ecosystem_ports()`, and the 6-row `devices_matrix` (`zoe_v1_1_1`, `aza_nextos`, `pixel_avf`, `javacard_cap`, `uefi_hud` `zoe_gem_fb.c` `[K]` HUD, `windows_trinity` `ZoeTrinity.exe`) behind `GET /api/zoe/ecosystem/status` (`?probe=1`), `POST /api/zoe/tiny-zoe/witness`, and `POST /api/zoe/devices/action` (`_ECOSYSTEM_ALLOWED_ACTIONS`, `shell=False`, `dry_run` / `ZOE_STACK_NO_SPAWN=1`, paired with `@kevlar_tool_gate`).
- **Unified Navigation & Workspaces:**
  - **Zoe:** `Talk to Zoe` (`#paneTalk`), `Voice Studio` (`:8767` Whisper + `:8766` Kokoro MIDI Synth), `Video Call` (`:8769` hands-free webcam/mic + animated avatar)
  - **Research:** `Live Brain X-Ray` (`#paneXray`, `:8080/xray` + 14 MCP v3 tools), `Equations (17 Live)` (`#paneEquations`, `GET /api/equations`, `POST /api/equations/evaluate`), `Research Labs` (`#paneLabs`, MedGemma 2 x Amazon Ergo, Constellation, Guided Vision/Embed/TDC, Model Wizard, Sibling Bridges, `#ecosystemTrinityCard`), `Dorothy 3D Brain` (`240,376` stereotaxic triangles + inline WebGL2 viewer + `Ask Zoe: Brain`), `Docs Encyclopedia` (`/docs-encyclopedia`), `Dual-Peer Clara` (`:8768`)
  - **ABL∀TION:** `ABL∀TION v2.95.0 Hub` (`#paneAblation`, AFL Prompt Defuser, Kevlar Tool Gate, read-only SHA-256 seals, native GEM Workbench launch), `Fieldglass Video` (`:8765/fieldglass` streaming MP4/MOV/WebM/MKV/AVI upload, sharpest frame, archival plate, SVG, Braille, Causal Chiasm, and Zoe recall; launch via `--start fieldglass`)
  - **GEM OS & Devices:** `Frontier OS` (`:8780` + live `/api/zoe/frontier/action` control bar), `GEM / Rome OS` (`:8774`), `ELIZA Atelier` (`:8765`), `Stack, Doctors & Edge` (`#paneStack` with `#doctorEdgeCard`, 10-service supervisor, Wake-Word toggle, and native launchers for **Zoe Ears + Mouth + Sign Language** and **Zoe-GEM OS v2.0 UEFI KVM**).
- **Loopback Media & Security Hardening:** Native GTK 3 + WebKit2GTK enables loopback-only microphone/webcam permissions (`127.0.0.1`/`localhost`) for Voice Talk and Video Call while denying external origins and enforcing strict Host/Origin guards across `/favicon.ico`, `/favicon.svg`, `/branding/<asset>`, `/docs-encyclopedia`, `/brain/*`, and all `/api/*` endpoints (`/api/sisters`, `/api/live-endpoints`, `/api/models/{catalog,wizard,health,embed,tdc-predict}`, `/api/zoe/core/status`, `/api/zoe/ecosystem/status`, `/api/zoe/tiny-zoe/witness`, `/api/zoe/devices/action`, `/api/zoe/vision/step`, `/api/zoe/mic/{start,stop}`, `/api/zoe/transcribe`, `/api/zoe/xray/status`, `/api/zoe/metacognition/v3/run`, `/api/zoe/doctor/{status,run}`, `/api/zoe/siblings/status`, `/api/zoe/frontier/action`, `/api/zoe/ablation/{status,action}`, `/api/stack/{status,action}`, `/api/equations`, `/api/equations/evaluate`, `/api/sister/{chat,speak}`, `/api/medgemma-ergo/{status,run}`, `/api/constellation/{status,run}`, `/api/sima-facetime/{status,check}`, `/api/workspace/{status,validate}`, `/api/docs-encyclopedia/status`). Redirect-blocked HTTP (`_NoRedirectHandler`), IPv4-mapped IPv6 rejection, secret DLP (`redact_router_secrets`), `REPO_ROOT` path confinement, and Kevlar CDR pre-flight gating run across all router and bridge calls.
- **Numerical, Algorithmic & Concurrency Rigor (`zoe_equation_core.py` & `zoe_stack_supervisor.py`):**
  - Exact Shewchuk compensated summation (`math.fsum`) across layer-cake integrals, Brier disagreement, KL divergence, and 6D matrix products.
  - Cancellation-free Kahan `atan2` Fisher-Rao distance (`fisher_rao_uniform_distance`), branch-safe symmetric logistic (`_sigmoid`), and order-statistic pivot-shifted overflow-proof Capped-Tsallis KKT solver (`solve_capped_tsallis`).
  - Linear `O(T)` N400 leap scoring via exact suffix count-of-counts (`compute_resonance_and_word_uniqueness`).
  - Strong exception safety (commit-or-rollback) and bounded SHA-384 receipt chain verification (`verify_receipt_chain`, `deque(maxlen=64)`) in `ZoeCognitiveLoopState`, plus serialized `_ACTION_LOCK` mutation guards, HTTP 401 probe support on `browser_pilot`, and symlink/size-capped wake-state reads in `zoe_stack_supervisor.py`.

## 1. Linux Desktop (`zoe-desktop-v1.0.0-linux.tar.gz`)

Runs in a native **GTK 3 + WebKit2GTK** WebGL2 desktop window (automatically falls back to standalone Chrome/Chromium `--app` window if WebKitGTK is absent).

```bash
# Single unified command on Linux workstation:
/home/cowboy/bin/zoe-app                 # Open Zoe by Nuclide Research (starts on Talk to Zoe)
/home/cowboy/bin/zoe-app research        # Open directly into Research / Live Brain X-Ray
/home/cowboy/bin/zoe-app ablation        # Open directly into ABL∀TION v2.95.0 Hub
/home/cowboy/bin/zoe-app gemos           # Open directly into GEM OS & Devices / Stack
/home/cowboy/bin/zoe-app xray            # Open directly into in-app Live Brain X-Ray + MCP v3
/home/cowboy/bin/zoe-app doctor          # Open directly into Unified 4-Doctor & Edge FFI panel
/home/cowboy/bin/zoe-app video           # Open directly into Live Video Call
/home/cowboy/bin/zoe-app status          # Inspect all 10 local services & wake-word
/home/cowboy/bin/zoe-app start           # Ensure all core local services are running
/home/cowboy/bin/zoe-app wake on         # Toggle hands-free wake-word (on|off|toggle|status)
/home/cowboy/bin/zoe-app wizard          # Show actionable $0.00 provisioning guide for unprovisioned models

# Equivalent via unified `zoe` CLI:
/home/cowboy/security-tools/bin/zoe app
/home/cowboy/security-tools/bin/zoe app ablation
/home/cowboy/security-tools/bin/zoe app xray
/home/cowboy/security-tools/bin/zoe app doctor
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

Rebuild all three desktop packages (`build_desktop_packages.py`, bundling `zoe_desktop.py`, `zoe_unified_brain.py`, `zoe_model_router.py`, `zoe_gap_bridges.py`, `zoe_ecosystem_bridges.py`, `zoe_equation_core.py`, `zoe_stack_supervisor.py`, `branding/nuclide/`, `metacog_calibration.v1.json`, `desktop_home.html`, and optional Linux `libzoe_edge.so`/`libzoe_edge_core.so`) and SHA-256 checksums from source:

```bash
python3 desktop/zoe_desktop.py --self-test
python3 desktop/zoe_desktop.py --model-wizard --json
python3 desktop/build_desktop_packages.py
pytest -v tests/test_zoe_tool_gaps_closure.py tests/test_unified_multimodel_7eq.py tests/test_unified_zoe_app.py tests/test_desktop_9sisters_voice.py
```

## Zoe + ABL∀TION Inverse-Reasoning Spine (`v1`)

`desktop/zoe_inverse_spine_v1.py` implements the 8-book six-stage inverse-reasoning spine integrated across `zoe-partition`, `desktop/zoe_fuzzy_trace_v26.py`, `desktop/zoe_desktop.py` (`/api/fuzzy-trace/evaluate`), and `tools/generate_ablation_inverse_traces_v1.py`:

- **Phase 1 (Zero-Token Prime-CFG, Horst Zuse 1991 & Semiring Pre-Compression):** `ZuseFlowgraphAnalyzer` plus the full clean-room Horst Zuse (1991) Software Complexity & Representational Measurement engine (`desktop/zoe_zuse_complexity_v1.py`: Ch. 4-10 scale meaningfulness & admissible-transformation gate with p. 46 `a>0` fix, Bollmann Modified Extensive Structure A1-A5 verifier with automatic additive-shift synthesis and max-idempotent Archimedean detection fixing p. 280/531/539 `DMAX AR=Y` errata, Sec. 9.6 exact `Fraction` ordinal-mean drift witness fixing `-0.01` MDS truncation, Sec. 9.7 `CREF` with `*100` fix, Paper `#27` certification of `A_tau(p)` as Extensive Ratio/Absolute vs. Fuzzy-Trace Gist Tiers as Ordinal, exact Fenton-Whitty unique prime decomposition tree, `SBSM-*`, `VINAP-PD`/`VINAP-SUM` with Bache 9-Axiom verifier, `PRATH-E`/`LAMBDA`, `PATH` sole Absolute Scale, `BLA-*` with Defs. 8.101-8.102 fixes, `EJ-*`, `DTOT`/`DAVE`/`DMAX` with Defs. 8.66/8.69 fixes, `MIN`/`Z` with p. 262-264 shift fixes, Belady `BAND` with Def. 8.109 exit-node fix, Hecht interval reducibility `H-RED`/`IDSL`/`N-LOOPS`/`LC`/`LN-SUM`/`LN-ABS`, Tarjan SCC fix for Def. 5.13, Howatt-Baker `Range`/`Range'` with Def. 8.134 `GLB` exclusion fix, `SCOPE`/`PEN`/`AVG`/`NL` 4-condition FOP loop test, Woodward `KNOTS` with Def. 8.157 Cond. 2 fix, Schmidt-Gong `CSG`/`CR`/`CD`/`CN`, and Piwowarski `PIWO`/`CPIWO`/`UN`/`UOV`/`UO`/`UOD`/`UODD`/`UNSTR`/`UNST`/`UNSTZ` with Def. 8.178 negation & p. 486 `PIWO - 1` BSEQ ratio fixes + Sec. 9.4.5 Minimal 44-Measure Vector), Leighton `semiring_fold_straight_line` ($O(\log N)$ parallel doubling), and the full Hromkovic (1997) Ch. 2-5 communication-complexity engine (`desktop/zoe_hromkovic_cc_v1.py`: dual-field `GF(2)` + exact `Q/R` rank closing the Hadamard `IP_2` gap, exact delta-fooling & sigma-regularity DAG check, constructive row-dedup tiling, exact one-way `cc_1 = ceil(log2 |Row(M)|)`, 2-round interactive gap detector, nondeterministic `Cov(M)` & Aho-Ullman-Yannakakis rectangle halving, prime-modulo MC/LV fingerprints, $s$-communication complexity over active crux subsets, Karchmer-Wigderson / Khrapchenko depth bounds, VLSI `AT^2` & multilective peeling, uniform DFA state bounds, and TM crossing-sequence bounds) wired into `PartitionedAgentWrapper` (`inverse_spine_precompress=True`), cutting 30-task escalated paid tokens from `1,217` to `604` (`96.28%` overall token savings; Merkle SHA-384 receipt in `evidence/qwen4-partition-benchmark/inverse_spine_v1_summary.json`).
- **Phase 2 (Galois/Region-Effect Gate, Divide-and-Query, Synchronous Observer, Cosnard 1989, Leighton 1992 & Rajasekaran-Reif CRC Handbook Ch. 3/4/18 Engines):** `RegionEffectGate` stage isolation (`MEASUREMENT`, `EVIDENCE`, `BELIEF_UPDATE`, `ACTION`) and `EQ-15` parallel drawer non-interference, Shapiro `Divide-and-Query` fault localization on `THM-15` cross-family divergence in `O(log N)` referee checks, Halbwachs `SynchronousSafetyObserver` (`ANSWER / ASK / ABSTAIN`), the complete Cosnard, Robert, Quinton & Raynal (1989) engine (`desktop/zoe_cosnard_dist_v1.py`), the complete F. Thomson Leighton (1992) parallel algorithms & architectures engine (`desktop/zoe_leighton_par_v1.py`), and the clean-room Rajasekaran & Reif *CRC Handbook of Parallel Computing* engines: **Chapter 18** (`desktop/zoe_crc_prob_method_v1.py`, Kliemann & Srivastav: `Thms. 18.1-18.6` concentration bounds, fixed `CONDPROB`/`CONDEXP`, `ABI` `k`-wise `Thm. 18.7` + `Prop. 18.2` `j=0` fix, Luby `Thm. 18.8`, `AGHP`/Naor-Naor `eps`-bias `Thm. 18.9` + corrected Diaconis-Shahshahani, exact `O(N)` bucketed `Thm. 18.10` `Z_2^k` derandomizer, `Prop. 18.3`/`Thm. 18.11` multivalued derandomizer, fixed `LFMIS` + pairwise-derandomized Luby MIS `Lemmas 18.1-18.2`, Spencer `Thm. 18.12` + MNN `k`-th moment coloring `Thm. 18.13`, `Half-LAP` `Thm. 18.14` + active-column `DERAND-BIT` `Thm. 18.15`, scaled support-preserving LAP `Thm. 18.16`, relative & exact basis crashing `Thm. 18.17` with heavy-element `p_j=1` pinning fix, fixed `Algorithm 8: FOOL` `Thm. 18.18`, multidimensional bin packing `Thm. 18.19`, and Srinivasan derandomized PIP `Thms. 18.21-18.22` with `A` rounded UP and weighted `U'`), plus **Chapters 3 & 4** (`desktop/zoe_crc_membrane_otis_v1.py`, Ibarra & Paun P Systems: `MembraneTree` Figs. 3.1-3.2, exact maximal/bounded/minimal/SCO parallelism, static infinite-import Symport/Antiport guard, active-membrane `2^n` generator, Milano polynomial counter simulator, Eq. `(3.1)` conserved protein membranes, and Spiking Neural P systems; Wang & Sahni OTIS: corrected 180-deg `OTISOpticalModel`, constructive `Thm. 4.1` 2-OTIS 3-stage Hopcroft-Karp permutation router, `OTISMesh` `Thms. 4.2-4.4` + 4D/GRM/GSM emulators, `OTISHypercube` `Thms. 4.5-4.6` + Zane `2d`-cube simulator + BPC, and errata-fixed Tables 4.1-4.5) attached to `/api/fuzzy-trace/evaluate` and `zoe-partition`.
- **Phase 3 (ABL∀TION Multi-ISA Synthetic Inverse-Training Corpus):** `tools/generate_ablation_inverse_traces_v1.py` compiles and lifts multi-ISA ELF probes (`x86_64` and `aarch64`), runs ABL∀TION deterministic static analysis + Zuse prime decomposition + Leighton semiring folding, and writes SHA-384 verified JSONL traces to `evidence/ablation-inverse-corpus/`.
- **Phase 4 (Reproducible Real-Time Live A/B Proof Harness & SHA-384 Evidence):** `tools/run_inverse_spine_live_proof.py` archives verifiable, SHA-384-sealed real-time A/B proof data across all **6** monograph engines in `evidence/inverse-spine-live-proof/` (`LIVE_PROOF_REPORT.json`, `LIVE_PROOF_REPORT.md`, `SHA384SUMS.proof`): (1) 16-step straight-line arithmetic fold (`5,774x` warmed speedup / `62,506x` vs. default thinking mode, `0` tokens, eliminating raw `:8088` hallucination), (2) 12-block stripped firmware CFG 6-engine pre-analysis (`59.43 ms`, `6/6` engines, `754 -> 211` prompt tokens / `72.02%` input reduction reaching the `memcpy` sink where raw CFG stalled), (3) live cross-family `Qwen4 (:8088)` <-> `Gemma4 (:11434)` `THM-15` verification (`CROSS_FAMILY_VERIFIED`, `C_K=0.95904`, `D_K=0.015315`), live `:8770` HTTP `/api/fuzzy-trace/evaluate` (`HTTP 200`, `52.81 ms`, `5/5` engines), Cosnard Mattern causal-cut attack detection (`consistent_cut_valid=False`), and Leighton `GF(2^8)` Rabin IDA byte-exact recovery from `33.3%` (`2/6`) receipt share destruction (`3.10 ms`), (4) Hromkovic `Thm. 2.4.4.3` interactive 2-round cut asymmetry detection (`1.12 ms`, `0` tokens), (5) Horst Zuse `P4` vs. `P6` `PIWO=6` structural disambiguation + Paper `#27` `A_tau(p)` Ratio vs. Gist Ordinal certification + Bache `9/9` axioms (`6.28 ms`), (6) CRC Ch. 18 `Thm. 18.17` basis crashing on live `:8088` `top_logprobs=16` (`16 -> 3`, `81.25%` compression, `0.0` relative error), fixed `Alg. 8 FOOL` (`64 -> 10` trajectories, `84.38%` compression, `1.80e-16` error), and `Thm. 18.22` Srinivasan PIP (`12x3`, `feasible=True`), and (7) CRC Ch. 3/4 hostile infinite-import firewall, Milano `2^1000` counter sim, `2^8` Active-Membrane bijection (`257` membranes in `9` steps), `256`-processor `Thm. 4.1` 2-OTIS permutation routing, and `Thm. 4.4` `16x16` GSM (`24E + 2O`) vs. GRM (`0E + 1O`) transpose (`17.13 ms`).

```bash
python3 -m pytest tests/test_crc_handbook_ch3_ch4_ch18_v1.py tests/test_zuse_complexity_v1.py tests/test_inverse_spine_live_proof.py tests/test_leighton_par_v1.py tests/test_cosnard_dist_v1.py tests/test_hromkovic_cc_v1.py tests/test_inverse_spine_v1.py tests/test_fuzzy_trace_v26.py tests/test_whitebox_control_signal_v31.py -q
python3 tools/generate_ablation_inverse_traces_v1.py --verify
python3 tools/run_inverse_spine_live_proof.py --verify
python3 tools/run_inverse_spine_live_proof.py --offline
```

## Constitutional Guardrails

Built for Nuclide Research across Zoe, ABL∀TION, and GEM OS. All local services and desktop interfaces operate strictly on loopback (`127.0.0.1`) under non-clinical computational research framing: `operational_metacognition_verified=True`, `advisory_only=True`, `clinical_action_authorized=False`, `cure_claim=False`, `wet_lab_validation_required=True`, `sentience_claimed=False`, `zoe_clone_claimed=False`, `l5_agi_qualified=False`, `external_actions=0`, `tokens_used=0`.
