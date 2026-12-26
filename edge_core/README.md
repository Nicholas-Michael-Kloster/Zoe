# Zoe Bare-Metal Edge Core (`edge_core/`)

Zero-heap C99 (`edge_core/c/`) and zero-dependency Rust (`edge_core/rust/`) implementations of Nuclide Research's Unified Operational Metacognition and GAM-1 edge mathematics (`< 1e-12` IEEE-754 parity with `components/Zoe-Autonomy/src/zoe_autonomy/kloster_calculus.py`).

## Constitutional & Epistemic Invariants

- **Epistemic Firewall:** `measurement != evidence != belief update != action`
- **Flags:** `operational_metacognition_verified=True`, `advisory_only=True`, `clinical_action_authorized=False`, `cure_claim=False`, `wet_lab_validation_required=True`, `sentience_claimed=False`, `zoe_clone_claimed=False`, `l5_agi_qualified=False`.

## Layout

- **Canonical C99 ABI:** `edge_core/c/zoe_edge_core.h`, `edge_core/c/zoe_edge_core.c`, `edge_core/c/test_zoe_edge_core.c`: Zero-heap C99 shared library (`AUTOCON_MAX_SCORES = 8192`) used by Shim 1 (`zoe_autonomy.shims.edge_ffi`), exporting `zoe_fsum_f64`, `zoe_erf_f64`, `zoe_norm_cdf_f64`, `zoe_accessible_volume_f64`, `zoe_normalized_accessible_volume_f64`, `zoe_adaptive_accessible_volume_f64`, `zoe_edge_lens_f64` (5 GAM-1 edge lenses), `zoe_kloster_knot_f64`, `zoe_m4_sharpness_f64`, `zoe_solve_bandpass_kkt_f64`, `zoe_gam1_safety_score_f64`, and `zoe_int8_dot_i32` (39 checks).
- **Reference C99 Suite:** `edge_core/c/zoe_edge.h`, `edge_core/c/zoe_edge.c`, `edge_core/c/test_zoe_edge.c`: Companion zero-heap C99 scalar implementation (`zoe_scalar_*`) and 41-check co-linked C test suite proving zero symbol collisions with `zoe_edge_core.c`.
- **Unified C99 Build:** `edge_core/c/Makefile` compiles to executable `/tmp/zoe_edge_c_build` (handling `noexec` `/media/cowboy/research` mounts seamlessly), installs the canonical `libzoe_edge.so` to both `~/.cache/zoe_edge/libzoe_edge.so` and `~/.local/lib/libzoe_edge.so`, runs both C99 suites under AddressSanitizer + UBSan (`make test`), and provides an `arm64` cross-compile target via `aarch64-linux-gnu-gcc`.
- **Rust Edge Core:** `edge_core/rust/Cargo.toml`, `edge_core/rust/src/lib.rs`: Zero-dependency Rust 2021 (`rlib` + `cdylib`) implementing Cody `erf_f64`, 5 GAM-1 edge lenses, exact sorted-knot `kloster_knot`, Capped-Tsallis `solve_bandpass_kkt`, Clean-Room Poetic Resonance (`R(w)`, `R_tau(w)`, N400 Leap, Fast-Map Crossover), and GAM-1 `EQ-12` (15 unit tests).
- **Zoe-1 In-Loop C99 Sampler Bridge:** `edge_core/zoe_sampler_bridge.py`: Zero-heavy-ML Python sampler binding `libzoe_edge.so` (`< 1e-12` parity) and `< 64 KB` SHA-256 isotonic calibration (directly from disk or embedded `zoe.calibration_v1` GGUF KV metadata) to enforce Halbwachs `C0_READY` / `C1_ESCALATED` / `C2_CONTAINED` gating, 2-tick `pre`-delayed early-exit hysteresis, strict zero-lineage Theorem 15 peer enforcement (`D_K` / `VPIN`), and SHA-384 step receipt chaining (`pytest tests/test_zoe_sampler_bridge.py`).
- **One-Command Verifier:** `edge_core/verify_all_edge.sh` runs all 5 checks in one command: canonical `zoe_edge_core.c` (`39/39`), co-linked reference `zoe_edge.c` (`41/41`), ARM64 cross-compile ELF check, Rust `edge_core/rust` (`15/15`), and Rust `poetic-resonance-engine` (`4/4`).

## Build & Verification Commands

Run the consolidated 5-check verifier (handles `noexec` mounts automatically by targeting `/tmp`):

```bash
bash edge_core/verify_all_edge.sh
```

Or invoke individual `edge_core/c/Makefile` and Cargo targets directly:

```bash
# Build & install canonical libzoe_edge.so to ~/.cache/zoe_edge and ~/.local/lib
make -C edge_core/c shared

# Run both C99 test suites (39/39 canonical + 41/41 co-linked scalar, with ASan + UBSan on /tmp)
make -C edge_core/c test

# Cross-compile ARM64 shared library for Pixel 7 NextOS Debian 13 aarch64 AVF VM
make -C edge_core/c arm64

# Run zero-dependency Rust test suites
CARGO_TARGET_DIR=/tmp/zoe_edge_rust_target cargo test --manifest-path edge_core/rust/Cargo.toml
CARGO_TARGET_DIR=/tmp/poetic_resonance_target cargo test --manifest-path poetic-resonance-engine/Cargo.toml
```
