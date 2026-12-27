# Zoe Bare-Metal Edge Core (`edge_core/`)

Zero-heap C99 (`edge_core/c/`) and zero-dependency Rust (`edge_core/rust/`) implementations of Nuclide Research's Unified Operational Metacognition and GAM-1 edge mathematics (`< 1e-12` IEEE-754 parity with `components/Zoe-Autonomy/src/zoe_autonomy/kloster_calculus.py`).

## Constitutional & Epistemic Invariants

- **Epistemic Firewall:** `measurement != evidence != belief update != action`
- **Flags:** `operational_metacognition_verified=True`, `advisory_only=True`, `clinical_action_authorized=False`, `cure_claim=False`, `wet_lab_validation_required=True`, `sentience_claimed=False`, `zoe_clone_claimed=False`, `l5_agi_qualified=False`.

## Layout

- **Canonical C99 ABI:** `edge_core/c/zoe_edge_core.h`, `edge_core/c/zoe_edge_core.c`, `edge_core/c/test_zoe_edge_core.c`: Zero-heap C99 shared library (`AUTOCON_MAX_SCORES = 8192`) used by Shim 1 (`zoe_autonomy.shims.edge_ffi`), exporting `zoe_fsum_f64`, `zoe_erf_f64`, `zoe_norm_cdf_f64`, `zoe_accessible_volume_f64`, `zoe_normalized_accessible_volume_f64`, `zoe_adaptive_accessible_volume_f64`, `zoe_edge_lens_f64` (5 GAM-1 edge lenses), `zoe_kloster_knot_f64`, `zoe_m4_sharpness_f64`, `zoe_solve_bandpass_kkt_f64`, `zoe_gam1_safety_score_f64`, and `zoe_int8_dot_i32` (41 checks).
- **Reference C99 Suite:** `edge_core/c/zoe_edge.h`, `edge_core/c/zoe_edge.c`, `edge_core/c/test_zoe_edge.c`: Companion zero-heap C99 scalar implementation (`zoe_scalar_*`) and 41-check co-linked C test suite proving zero symbol collisions with `zoe_edge_core.c`.
- **Zero-Heap DRI Microkernel, Intel Silicon Intrinsics, Draughts-32 Allocator & Single-Source ABI Codegen:** `edge_core/c/dri_intel_ops.h`, `edge_core/c/dri_kernel.{h,c}`, `edge_core/c/test_dri_kernel.c`, `edge_core/c/dri_abi.yaml`, `edge_core/c/gen_dri_abi.py`, `edge_core/c/dri_kernel_abi.h`, `edge_core/c/dri_abi_generated.py`: Zero-heap C99 lock-hierarchy/process/mutex/flag/record-lock microkernel extended with 6 clean-room Intel Core i5-1145G7 hardware-interlock pillars (`dri_intel_ops.h` SSE4.2 Castagnoli `CRC-32C` + `POPCNT`/`TZCNT`/`LZCNT`/`BLSR`/`BEXTR` + 4-op branchless TMR + `RDTSC` jitter ring with portable C99 fallbacks; 64B-aligned Wupper cycle-parity ring, `HEAD`/`TAIL` torn-write guard, March BIST checkerboard, freeze-on-abort ring; O(1) bandpass `dri_fftv_t` periodic-spiral veto with standalone kill vs run-mode `RODBUSYOUT` + `2 us` LEA + dual-lock disable; cross-coupled glitch-free 3-tier `dri_tier_mux_t` with `popcount <= 1` and `1/8` stabilize + `7/8` drain holdoff; HCC 4-class priority scheduler + early XOFF at `cap - 1`, two-key kill switch, `0xBnnn` stuck-command echo watchdog, and 10-source `dri_busy_tree_t` with Red Box legacy-OR audit guard, `DebugCtl:9`, and `TIM_plds` delayed-trigger clash detector) plus Pillar 7 clean-room 32-square Draughts bitboard silicon resource allocator (`dri_draughts_alloc_t`: canonical `1..32` dark-square masks `DRI_DRAUGHTS_EVEN_RANKS`/`ODD_RANKS` maintaining bipartite parity `|A-B| <= 1`, 2-exit Double-Corner King refuges `1,5,28,32`, 1-exit Single-Corner quarantine `4,29`, atomic 1-for-1 Exchange with zero temporary overshoot, Law 16-17 zero-tick Huff reclamation, and Law 19 40-Move Thrash Draw Lock), byte-mirrored to `LLM-Research-Dashboard/native/c99/` and paired with a zero-dependency YAML-to-C99/Python ABI generator (`gen_dri_abi.py`).
- **Intel Willow Cove Hardware & Synchronous Safety Primitives:** `edge_core/c/dri_cern_primitives.{h,c}`, `edge_core/c/test_dri_cern_primitives.c`: Clean-room zero-heap C99 primitives for Intel Core i5-1145G7 (`-msse4.2 -mbmi -mbmi2 -mpopcnt` with bit-exact portable C99 fallback): SSE4.2 hardware Castagnoli `CRC-32C`, BMI1/BMI2 `TZCNT`/`LZCNT`/`BLSR`/`POPCNT` sparse superlevel (`A_tau`) and edge scanners, 64-byte cache-line-aligned 1-bit parity SPSC ring with dual-length torn-write and `CRC-32C` guards, O(1) bandpass FFTV periodic-loop veto, glitch-free 3-tier failover with 2-phase quiesce, 16-channel sliding-window masked BUSY aggregator with legacy-override conflict detection, 4-class weighted-quantum arbiter with bounded `WaitEOF` timeout, saturating credit hysteresis, two-phase `0xBnnn` bark watchdog, two-key interlock, self-scrubbing 2-of-3 bitwise TMR voter, saturating hysteresis lock, and freeze-on-abort forensic ring.
- **Pillar 8 FlexOS 286/386 Async Multi-Arm & 2-Ring Memory Safety Kernel:** `edge_core/c/dri_flexos_async.{h,c}`, `edge_core/c/test_dri_flexos_async.c` (generated ABI constants/errors `-18..-26` in `dri_abi.yaml` -> `dri_kernel_abi.h`): Clean-room zero-heap C99 two-level `ISR -> DOASR -> prioritized ASR` queue (`DRI_MAX_ASRS=64`, lower numeric priority = higher urgency, FIFO ties), non-blocking `NEXTASR` continuation chaining (`DRI_ERR_NEXTASR_REQUIRED` detection), nested `NODISP`/`OKDISP` deferral, blocking `WAIT` rejection inside ASR context (`DRI_ERR_ASR_CANNOT_WAIT`), 31-bit per-process async event masks (`p_evbits`/`p_evwait`/`p_evflg`, reusing `dri_bmi2_scan_mask64()` `TZCNT`/`BLSR`) with `CANCEL(mask)` / `EV_NOCANCEL` and `SWI` completion upcalls, plus 2-ring (`PL0`/`PL3`) `W^X` + `mrange()` (`RD_ONLY=0x01`, `SYS_SPC=0x02`, `E_ERR=0x80000000`) + `MLOCK` segment validation bound to Pillar 7 Draughts squares, byte-mirrored to `LLM-Research-Dashboard/native/c99/`.
- **Pillar 11 Concurrent DOS XM 6.0 / 386 2.0-3.0 Kernel Extensions:** `edge_core/c/dri_cdos386.{h,c}`, `edge_core/c/test_dri_cdos386.c` (self-contained non-overlapping errors `-60..-69`, byte-mirrored to `LLM-Research-Dashboard/native/c99/` and lockstep-verified against `caustic.cdos_xm386`): Clean-room zero-heap C99 `MWD` (`SYSDAT+98H`, `0x0FFF`/`0xFFFF` lock guard) + `MPAD` (`PD+34H`, zeroed `START/LENGTH` `INT 67h` EMM Interceptor discriminator, `IO_MPALLOC`/`IO_MPFREE`/`IO_MPSAVE`/`IO_MPRESTORE`, `PSF_NOBANK` pinning, `LIM_MAXSIZE` cap, atomic abort reclamation), `V386PTR` (`SYSDAT+C8H`) 1024-byte (`8192`-port) `TSS IOPB` scanned via `dri_bmi2_scan_mask64()`, `16 KiB MP_TABLE` (`0xFFFF` OS/ROM sentinel), `READ_ONLY_MEM_ROOT` write-fault firewall, Sec. 7.6 `PCMODE` dual-dialect bracketing + absolute console-detach ban, Era 5 `CHSET`/`PIFED` policy firewall, and Feb 1989 `CSPOOL` exclusive-owner priority spooler (`1..10`, max 4 concurrent printers, `TIME_OUT` auto-close, `NOT_PRINTER` exclusions).
- **Unified C99 Build:** `edge_core/c/Makefile` compiles to executable `/tmp/zoe_edge_c_build` (handling `noexec` `/media/cowboy/research` mounts seamlessly), installs the canonical `libzoe_edge.so` to both `~/.cache/zoe_edge/libzoe_edge.so` and `~/.local/lib/libzoe_edge.so`, runs all C99 suites + `gen_dri_abi.py --self-test/--check` + portable & Intel ISA builds under AddressSanitizer + UBSan (`make test`), and provides an `arm64` cross-compile target via `aarch64-linux-gnu-gcc`.
- **Rust Edge Core:** `edge_core/rust/Cargo.toml`, `edge_core/rust/src/lib.rs`: Zero-dependency Rust 2021 (`rlib` + `cdylib`) implementing Cody `erf_f64`, 5 GAM-1 edge lenses, exact sorted-knot `kloster_knot`, Capped-Tsallis `solve_bandpass_kkt`, Clean-Room Poetic Resonance (`R(w)`, `R_tau(w)`, N400 Leap, Fast-Map Crossover), and GAM-1 `EQ-12` (15 unit tests).
- **Zoe-1 In-Loop C99 Sampler Bridge:** `edge_core/zoe_sampler_bridge.py`: Zero-heavy-ML Python sampler binding `libzoe_edge.so` (`< 1e-12` parity) and `< 64 KB` SHA-256 isotonic calibration (directly from disk or embedded `zoe.calibration_v1` GGUF KV metadata) to enforce Halbwachs `C0_READY` / `C1_ESCALATED` / `C2_CONTAINED` gating, 2-tick `pre`-delayed early-exit hysteresis, strict zero-lineage Theorem 15 peer enforcement (`D_K` / `VPIN`), and SHA-384 step receipt chaining (`pytest tests/test_zoe_sampler_bridge.py`).
- **One-Command Verifier:** `edge_core/verify_all_edge.sh` runs all 5 checks in one command: canonical `zoe_edge_core.c` (`41/41`), co-linked reference `zoe_edge.c` (`41/41`), ARM64 cross-compile ELF check, Rust `edge_core/rust` (`15/15`), and Rust `poetic-resonance-engine` (`4/4`).

## Build & Verification Commands

Run the consolidated 5-check verifier (handles `noexec` mounts automatically by targeting `/tmp`):

```bash
bash edge_core/verify_all_edge.sh
```

Or invoke individual `edge_core/c/Makefile` and Cargo targets directly:

```bash
# Build & install canonical libzoe_edge.so to ~/.cache/zoe_edge and ~/.local/lib
make -C edge_core/c shared

# Run both C99 test suites (41/41 canonical + 41/41 co-linked scalar, with ASan + UBSan on /tmp)
make -C edge_core/c test

# Cross-compile ARM64 shared library for Pixel 7 NextOS Debian 13 aarch64 AVF VM
make -C edge_core/c arm64

# Run zero-dependency Rust test suites
CARGO_TARGET_DIR=/tmp/zoe_edge_rust_target cargo test --manifest-path edge_core/rust/Cargo.toml
CARGO_TARGET_DIR=/tmp/poetic_resonance_target cargo test --manifest-path poetic-resonance-engine/Cargo.toml
```
