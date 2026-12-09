#!/usr/bin/env bash
# Nuclide Research - Deterministic SHA-256 Verified AZA Metacognition Bundle Sync
# Mirrors pure-stdlib Operational Metacognition modules, Section 8 shims,
# < 64 KB calibration weights, C99 bare-metal edge source, and libzoe_edge.so
# cleanly from zoe-monorepo into aza-terminal/aza_core/.
#
# Constitutional Invariant:
#   measurement != evidence != belief update != action
#   advisory_only=True | clinical_action_authorized=False | sentience_claimed=False
#
# Usage:
#   bash scripts/sync_aza_bundle.sh [TARGET_AZA_TERMINAL_DIR]
#   Default target: /home/droid/aza-terminal (on Pixel AVF) or /home/cowboy/zoe-aza/aza-terminal

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
SRC_PKG="${REPO_ROOT}/components/Zoe-Autonomy/src/zoe_autonomy"
EDGE_C_DIR="${REPO_ROOT}/edge_core/c"
TINY_ZOE_FALLBACK="${REPO_ROOT}/mobile/card/host/zoe_cell.py"

if [ $# -ge 1 ]; then
  AZA_ROOT="$1"
elif [ -d "/home/droid/aza-terminal/aza_core" ]; then
  AZA_ROOT="/home/droid/aza-terminal"
else
  AZA_ROOT="/home/cowboy/zoe-aza/aza-terminal"
fi

DST_CORE="${AZA_ROOT}/aza_core"
DST_SHIMS="${DST_CORE}/shims"
DST_WEIGHTS="${DST_CORE}/weights"
DST_NATIVE="${DST_CORE}/native_src"
mkdir -p "${DST_CORE}" "${DST_SHIMS}" "${DST_WEIGHTS}" "${DST_NATIVE}"

HOST_ARCH="$(uname -m)"
echo "[sync_aza_bundle] Source: ${SRC_PKG}"
echo "[sync_aza_bundle] Target: ${DST_CORE}"
echo "[sync_aza_bundle] Host arch: ${HOST_ARCH}"

MANIFEST="${DST_CORE}/metacog_bundle_manifest.sha256"
MANIFEST_TMP="${MANIFEST}.tmp.$$"
: > "${MANIFEST_TMP}"

record_file() {
  local rel_path="$1"
  (cd "${DST_CORE}" && sha256sum "${rel_path}") >> "${MANIFEST_TMP}"
}

# 1. Sync pure-stdlib core metacognition modules (VmRSS <= 45 MiB, zero numpy/torch/triton/faiss/sklearn)
CORE_MODULES=(
  "kloster_calculus.py"
  "multihorizon.py"
  "tiktok_cognitive_funnel.py"
  "fok_jol_harness.py"
  "multimodal_live.py"
  "multimodal_safety.py"
)

for mod in "${CORE_MODULES[@]}"; do
  if [ ! -f "${SRC_PKG}/${mod}" ]; then
    echo "[sync_aza_bundle] ERROR: required module missing: ${SRC_PKG}/${mod}" >&2
    rm -f "${MANIFEST_TMP}"
    exit 1
  fi
  cp -f "${SRC_PKG}/${mod}" "${DST_CORE}/${mod}"
  record_file "${mod}"
done

# 2. Sync Section 8 pure-stdlib shims into aza_core/shims/
SHIM_MODULES=(
  "__init__.py"
  "edge_ffi.py"
  "lightweight_infer.py"
  "logprob_adapter.py"
  "model_router.py"
  "kevlar_tool_gate.py"
)

for shim in "${SHIM_MODULES[@]}"; do
  if [ ! -f "${SRC_PKG}/shims/${shim}" ]; then
    echo "[sync_aza_bundle] ERROR: required shim missing: ${SRC_PKG}/shims/${shim}" >&2
    rm -f "${MANIFEST_TMP}"
    exit 1
  fi
  cp -f "${SRC_PKG}/shims/${shim}" "${DST_SHIMS}/${shim}"
  record_file "shims/${shim}"
done

# Optional Tiny Zoe Q0.15 APDU host shim (prefer Zoe-Autonomy shim, fall back to mobile/card/host/zoe_cell.py)
if [ -f "${SRC_PKG}/shims/tiny_zoe_cell.py" ]; then
  cp -f "${SRC_PKG}/shims/tiny_zoe_cell.py" "${DST_SHIMS}/tiny_zoe_cell.py"
  record_file "shims/tiny_zoe_cell.py"
elif [ -f "${TINY_ZOE_FALLBACK}" ]; then
  cp -f "${TINY_ZOE_FALLBACK}" "${DST_SHIMS}/tiny_zoe_cell.py"
  record_file "shims/tiny_zoe_cell.py"
fi

# 3. Sync < 64 KB SHA-256-verified calibration weights
WEIGHT_SRC="${SRC_PKG}/shims/metacog_calibration.v1.json"
if [ ! -f "${WEIGHT_SRC}" ]; then
  echo "[sync_aza_bundle] ERROR: calibration weights missing: ${WEIGHT_SRC}" >&2
  rm -f "${MANIFEST_TMP}"
  exit 1
fi
cp -f "${WEIGHT_SRC}" "${DST_WEIGHTS}/metacog_calibration.v1.json"
record_file "weights/metacog_calibration.v1.json"

# 4. Copy C99 bare-metal source into aza_core/native_src/ so Pixel 7 aarch64 VM can build natively
for native_file in "zoe_edge_core.c" "zoe_edge_core.h"; do
  if [ ! -f "${EDGE_C_DIR}/${native_file}" ]; then
    echo "[sync_aza_bundle] ERROR: native C99 source missing: ${EDGE_C_DIR}/${native_file}" >&2
    rm -f "${MANIFEST_TMP}"
    exit 1
  fi
  cp -f "${EDGE_C_DIR}/${native_file}" "${DST_NATIVE}/${native_file}"
  record_file "native_src/${native_file}"
done

# 5. Copy or build libzoe_edge.so and record its host architecture
LIB_DST="${DST_CORE}/libzoe_edge.so"
LIB_COPIED=0
for cand in \
  "${HOME}/.cache/zoe_edge/libzoe_edge.so" \
  "/home/cowboy/.cache/zoe_edge/libzoe_edge.so" \
  "${HOME}/.local/lib/libzoe_edge.so" \
  "/home/cowboy/.local/lib/libzoe_edge.so"; do
  if [ -f "${cand}" ]; then
    cp -f "${cand}" "${LIB_DST}"
    LIB_COPIED=1
    echo "[sync_aza_bundle] Mirrored libzoe_edge.so from ${cand} (${HOST_ARCH})"
    break
  fi
done

if [ "${LIB_COPIED}" -eq 0 ] && command -v gcc >/dev/null 2>&1; then
  gcc -O3 -std=c99 -Wall -Wextra -Werror -fPIC -shared \
    "${DST_NATIVE}/zoe_edge_core.c" -lm -o "${LIB_DST}"
  LIB_COPIED=1
  echo "[sync_aza_bundle] Compiled native libzoe_edge.so (${HOST_ARCH}) from zoe_edge_core.c"
fi

if [ "${LIB_COPIED}" -eq 1 ]; then
  printf '%s\n' "${HOST_ARCH}" > "${DST_CORE}/libzoe_edge.arch"
  record_file "libzoe_edge.so"
  record_file "libzoe_edge.arch"
else
  echo "[sync_aza_bundle] NOTE: libzoe_edge.so unavailable; runtime will use python_fsum_fallback"
fi

# 6. Write deterministic sorted manifest and strictly verify SHA-256 receipts
LC_ALL=C sort -k 2 "${MANIFEST_TMP}" > "${MANIFEST}"
rm -f "${MANIFEST_TMP}"

(cd "${DST_CORE}" && sha256sum -c --strict metacog_bundle_manifest.sha256)
echo "[sync_aza_bundle] Sync complete and SHA-256 manifest verified (${MANIFEST})."
