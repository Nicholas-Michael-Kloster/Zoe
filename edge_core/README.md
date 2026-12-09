# Zoe Bare-Metal Edge Core (`edge_core/`)

Zero-heap C99 (`edge_core/c/`) and zero-dependency Rust (`edge_core/rust/`) implementations of Nuclide Research's Unified Operational Metacognition and GAM-1 edge mathematics (`< 1e-12` IEEE-754 parity with `components/Zoe-Autonomy/src/zoe_autonomy/kloster_calculus.py`).

## Constitutional & Epistemic Invariants

- **Epistemic Firewall:** `measurement != evidence != belief update != action`
- **Flags:** `operational_metacognition_verified=True`, `advisory_only=True`, `clinical_action_authorized=False`, `cure_claim=False`, `wet_lab_validation_required=True`, `sentience_claimed=False`, `zoe_clone_claimed=False`, `l5_agi_qualified=False`.

## Layout

- `edge_core/c/zoe_edge_core.h`, `edge_core/c/zoe_edge_core.c`, `edge_core/c/test_zoe_edge_core.c`: Zero-heap C99 shared library (`AUTOCON_MAX_SCORES = 8192`) exporting `zoe_fsum_f64`, `zoe_erf_f64`, `zoe_norm_cdf_f64`, `zoe_accessible_volume_f64`, `zoe_normalized_accessible_volume_f64`, `zoe_adaptive_accessible_volume_f64`, `zoe_edge_lens_f64` (5 GAM-1 edge lenses), `zoe_kloster_knot_f64`, `zoe_m4_sharpness_f64`, `zoe_solve_bandpass_kkt_f64`, `zoe_gam1_safety_score_f64`, and `zoe_int8_dot_i32`.
- `edge_core/c/zoe_edge.h`, `edge_core/c/zoe_edge.c`, `edge_core/c/test_zoe_edge.c`, `edge_core/c/Makefile`: Companion zero-heap C99 reference core and 36-case standalone C test suite.
- `edge_core/rust/Cargo.toml`, `edge_core/rust/src/lib.rs`: Zero-dependency Rust 2021 (`rlib` + `cdylib`) implementing Cody `erf_f64`, 5 GAM-1 edge lenses, exact sorted-knot `kloster_knot`, Capped-Tsallis `solve_bandpass_kkt`, Clean-Room Poetic Resonance (`R(w)`, `R_tau(w)`, N400 Leap, Fast-Map Crossover), and GAM-1 `EQ-12`.

## Build & Verification Commands

On Linux hosts where `/media/cowboy/research` is mounted `noexec`, compile executable test binaries and shared libraries to an executable filesystem (such as `/tmp`, `~/.cache/zoe_edge`, or `~/.local/lib`):

```bash
# Build shared library for Shim 1 (`zoe_autonomy.shims.edge_ffi`)
mkdir -p ~/.cache/zoe_edge ~/.local/lib
gcc -O3 -std=c99 -Wall -Wextra -Werror -fPIC -shared \
  edge_core/c/zoe_edge_core.c -o ~/.cache/zoe_edge/libzoe_edge.so -lm
cp ~/.cache/zoe_edge/libzoe_edge.so ~/.local/lib/libzoe_edge.so

# Run both 36-case C99 test suites
gcc -O3 -std=c99 -Wall -Wextra -Werror -Iedge_core/c \
  edge_core/c/zoe_edge_core.c edge_core/c/test_zoe_edge_core.c -o /tmp/test_zoe_edge_core -lm && /tmp/test_zoe_edge_core
gcc -O3 -std=c99 -Wall -Wextra -Werror -Iedge_core/c \
  edge_core/c/zoe_edge.c edge_core/c/test_zoe_edge.c -o /tmp/test_zoe_edge -lm && /tmp/test_zoe_edge

# Optional ARM64 cross-compile for Google Pixel 7 NextOS Debian 13 aarch64 AVF VM
aarch64-linux-gnu-gcc -O3 -std=c99 -Wall -Wextra -Werror -fPIC -shared \
  edge_core/c/zoe_edge_core.c -o /tmp/libzoe_edge_aarch64.so -lm

# Run zero-dependency Rust test suite (13 tests)
CARGO_TARGET_DIR=/tmp/zoe_edge_rust_target cargo test --manifest-path edge_core/rust/Cargo.toml
```
