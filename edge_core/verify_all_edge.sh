#!/usr/bin/env bash
set -euo pipefail

# Nuclide Research - Unified Bare-Metal Edge Core Verification Harness
# Runs all 5 native C99 (x86_64 + ARM64) and Rust verification checks in one
# command, compiling executables on /tmp to handle noexec mounts cleanly.
# Epistemic Firewall: measurement != evidence != belief update != action
# Constitutional: advisory_only=True, clinical_action_authorized=False,
#   cure_claim=False, wet_lab_validation_required=True,
#   sentience_claimed=False, zoe_clone_claimed=False, l5_agi_qualified=False

EDGE_DIR="$(CDPATH= cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(CDPATH= cd -- "$EDGE_DIR/.." && pwd)"
C_DIR="$EDGE_DIR/c"
RUST_EDGE_MANIFEST="$EDGE_DIR/rust/Cargo.toml"
POETIC_MANIFEST="$REPO_ROOT/poetic-resonance-engine/Cargo.toml"
TMP_C_BUILD="${TMP_C_BUILD:-/tmp/zoe_edge_c_build}"
RUST_EDGE_TARGET="${RUST_EDGE_TARGET:-/tmp/zoe_edge_rust_target}"
POETIC_TARGET="${POETIC_TARGET:-/tmp/poetic_resonance_target}"

PASS_CHECKS=0
TOTAL_CHECKS=5

printf '=== Nuclide Research Unified Edge Core Verification (%d checks) ===\n' "$TOTAL_CHECKS"
printf 'Epistemic Firewall: measurement != evidence != belief update != action\n'
printf 'Constitutional:     advisory_only=True clinical_action_authorized=False\n\n'

# 1. Canonical C99 zoe_edge_core.c + shared library install
printf '[1/%d] Canonical C99 zoe_edge_core.c (shared library + C99 suite)...\n' "$TOTAL_CHECKS"
make -C "$C_DIR" TMP_BUILD="$TMP_C_BUILD" shared
mkdir -p "$TMP_C_BUILD"
gcc -O2 -std=c99 -Wall -Wextra -Werror -fsanitize=address,undefined -I"$C_DIR" \
  "$C_DIR/test_zoe_edge_core.c" "$C_DIR/zoe_edge_core.c" -lm \
  -o "$TMP_C_BUILD/test_zoe_edge_core"
CORE_OUT="$("$TMP_C_BUILD/test_zoe_edge_core")"
printf '  %s\n' "$CORE_OUT"
rm -f "$TMP_C_BUILD/test_zoe_edge_core"
printf '  Installed: %s and %s\n' "$HOME/.cache/zoe_edge/libzoe_edge.so" "$HOME/.local/lib/libzoe_edge.so"
PASS_CHECKS=$((PASS_CHECKS + 1))

# 2. Companion Reference C99 zoe_edge.c (co-linked with zoe_edge_core.c for zero symbol collisions)
printf '[2/%d] Reference C99 zoe_edge.c (co-linked scalar companion suite)...\n' "$TOTAL_CHECKS"
gcc -O2 -std=c99 -Wall -Wextra -Werror -fsanitize=address,undefined -I"$C_DIR" \
  "$C_DIR/test_zoe_edge.c" "$C_DIR/zoe_edge.c" "$C_DIR/zoe_edge_core.c" -lm \
  -o "$TMP_C_BUILD/test_zoe_edge"
REF_OUT="$("$TMP_C_BUILD/test_zoe_edge")"
printf '  %s\n' "$REF_OUT"
rm -f "$TMP_C_BUILD/test_zoe_edge"
PASS_CHECKS=$((PASS_CHECKS + 1))

# 3. ARM64 cross-compile + ELF verification
printf '[3/%d] ARM64 cross-compile (aarch64-linux-gnu-gcc + ELF check)...\n' "$TOTAL_CHECKS"
make -C "$C_DIR" TMP_BUILD="$TMP_C_BUILD" arm64
ARM64_SO="$TMP_C_BUILD/libzoe_edge_aarch64.so"
if command -v readelf >/dev/null 2>&1; then
  readelf -h "$ARM64_SO" | grep -E 'Class:|Data:|Type:|Machine:' | sed 's/^/  /'
  readelf -h "$ARM64_SO" | grep -qi 'AArch64'
elif command -v file >/dev/null 2>&1; then
  file "$ARM64_SO" | grep -qi 'ARM aarch64'
fi
printf '  ARM64 SHA-256: %s\n' "$(sha256sum "$ARM64_SO" | awk '{print $1}')"
PASS_CHECKS=$((PASS_CHECKS + 1))

# 4. Rust edge_core/rust (13/13 PASS)
printf '[4/%d] Rust edge_core/rust (cargo test)...\n' "$TOTAL_CHECKS"
CARGO_TARGET_DIR="$RUST_EDGE_TARGET" cargo test --manifest-path "$RUST_EDGE_MANIFEST"
PASS_CHECKS=$((PASS_CHECKS + 1))

# 5. Rust poetic-resonance-engine (3/3 PASS)
printf '[5/%d] Rust poetic-resonance-engine (cargo test)...\n' "$TOTAL_CHECKS"
CARGO_TARGET_DIR="$POETIC_TARGET" cargo test --manifest-path "$POETIC_MANIFEST"
PASS_CHECKS=$((PASS_CHECKS + 1))

printf '\n=== UNIFIED EDGE VERIFICATION COMPLETE: %d/%d CHECKS PASSED ===\n' "$PASS_CHECKS" "$TOTAL_CHECKS"
