# Zoe Unified All-in-One Desktop App (Linux, Windows & Apple macOS)

**Zoe is a Research Partner.** The Unified Zoe Desktop App (`zoe-unified-app/v1`) brings all of Zoe's local voice, video, research, and desktop tools into **one single program** on **Linux**, **Windows 10/11**, and **Apple macOS** with zero tracking, zero ads, and `$0.00` offline capability.

## Everything Included in One Program

- **Talk to Zoe First (Default View):** 9 Sisters + Clara Live Voice & Text Studio, one-click toggle to the offline Whisper microphone bridge (`:8767`), live **Hands-Free Wake-Word (`"Hi Zoe, it's Nick"`)** ON/OFF toggle, and 3-tier spoken synthesis (Kokoro -> local `zoe_voice` WAV -> Web Speech).
- **Unified Left Navigation Rail (12 Workspaces):**
  - **Talk:** `Talk to Zoe`, `Voice Studio` (`:8767` Whisper + `:8766` Kokoro MIDI Synth), `Video Call` (`:8769` hands-free webcam/mic + animated avatar)
  - **Workspaces:** `ELIZA Atelier` (`:8765` with Orbit/Proof/Artline/Forge/Botanical/Optics quick routes), `Fieldglass Video` (`:8765/fieldglass` streaming MP4/MOV/WebM/MKV/AVI upload, sharpest frame, archival plate, SVG, Braille, Causal Chiasm, and Zoe recall; launch via `--start fieldglass`), `Dual-Peer Clara` (`:8768`), `Dorothy 3D Brain` (`240,376` stereotaxic triangles + inline WebGL2 viewer + `Ask Zoe: Brain`), `GEM / Rome OS` (`:8774`), `Frontier OS` (`:8780`)
  - **Labs & Docs:** `Equations (17 Live)` (`GET /api/equations`, `POST /api/equations/evaluate`, live 6D Behavioral Color bars, 7-dimension bounded autonomy profile, Unified NMK Operator, and real 7-equation Qwen2.5 token-level operational metacognition (`A_tau(p)`, `A(S)`, `h_T(S)`, `A_smooth(S)`, autograd `dA_smooth/ds_i`, `K_phi(p)`, and `NMK`) wired directly into **Talk to Zoe**), `Research Labs` (MedGemma 2 x Amazon Ergo, 9-Sister Constellation & Flora Orchid/ESM-2, Mindful FaceTime dry check, Workspace Bridge), `Docs Encyclopedia` (`/docs-encyclopedia`)
  - **System:** `Stack & Launchers` (built-in supervisor for all 10 local loopback services, 1-click **Start All Core Services**, Wake-Word toggle, and native launchers for **Zoe Ears + Mouth + Sign Language** and **Zoe-GEM OS v2.0 UEFI KVM**).
- **Loopback Media & Security Hardening:** Native GTK 3 + WebKit2GTK enables loopback-only microphone/webcam permissions (`127.0.0.1`/`localhost`) for Voice Talk and Video Call while denying external origins and enforcing strict Host/Origin guards on `GET /api/stack/status`, `POST /api/stack/action`, `GET /api/equations`, and `POST /api/equations/evaluate`.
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
python3 desktop/zoe_desktop.py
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

Rebuild all three desktop packages and SHA-256 checksums from source:

```bash
python3 desktop/zoe_desktop.py --self-test
python3 desktop/build_desktop_packages.py
pytest -v tests/test_unified_zoe_app.py tests/test_desktop_9sisters_voice.py
```

## Constitutional Guardrails

All local services and desktop interfaces operate strictly on loopback (`127.0.0.1`) under non-clinical computational research framing: `advisory_only=True`, `clinical_action_authorized=False`, `cure_claim=False`, `wet_lab_validation_required=True`, `sentience_claimed=False`, `zoe_clone_claimed=False`, `l5_agi_qualified=False`, `external_actions=0`, `tokens_used=0`.
