#!/usr/bin/env bash
# Nuclide Research - One-Step Pixel 7 AVF NextOS & Zoe AZA Metacognition Packager
#
# Builds a self-contained, SHA-256-verified tarball at:
#   /tmp/zoe-unified-metacog-pack.tar.gz
# containing pure-stdlib Operational Metacognition modules, nextos_metacog_bridge.py,
# < 64 KB calibration weights, C99 bare-metal source (zoe_edge_core.{c,h}),
# PACK_MANIFEST.sha256, and an install_in_nextos_vm.sh helper script.
#
# With --push-pixel:
#   Safely stages the tarball into /sdcard/Download/zoe-unified-metacog-pack.tar.gz
#   on the connected Pixel 7 via ADB and verifies remote SHA-256 parity.
#   Never flashes, wipes, or modifies system partitions.
#
# Constitutional Invariant:
#   measurement != evidence != belief update != action
#   advisory_only=True | clinical_action_authorized=False | sentience_claimed=False
#
# Usage:
#   bash scripts/sync_pixel_nextos_pack.sh [--push-pixel] [--serial SERIAL] [--output PATH] [--no-sync]

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
AZA_ROOT="${AZA_ROOT:-/home/cowboy/zoe-aza/aza-terminal}"
AZA_CORE="${AZA_ROOT}/aza_core"
OUT_TAR="/tmp/zoe-unified-metacog-pack.tar.gz"
REMOTE_DEST="/sdcard/Download/zoe-unified-metacog-pack.tar.gz"
PUSH_PIXEL=0
RUN_SYNC=1
ADB_SERIAL=""

while [ $# -gt 0 ]; do
  case "$1" in
    --push-pixel)
      PUSH_PIXEL=1
      shift
      ;;
    --no-sync)
      RUN_SYNC=0
      shift
      ;;
    --serial)
      if [ $# -lt 2 ]; then
        echo "[sync_pixel_nextos_pack] ERROR: --serial requires a device serial" >&2
        exit 2
      fi
      ADB_SERIAL="$2"
      shift 2
      ;;
    --output)
      if [ $# -lt 2 ]; then
        echo "[sync_pixel_nextos_pack] ERROR: --output requires a file path" >&2
        exit 2
      fi
      OUT_TAR="$2"
      shift 2
      ;;
    -h|--help)
      echo "Usage: bash scripts/sync_pixel_nextos_pack.sh [--push-pixel] [--serial SERIAL] [--output PATH] [--no-sync]"
      exit 0
      ;;
    *)
      echo "[sync_pixel_nextos_pack] ERROR: unknown option: $1" >&2
      exit 2
      ;;
  esac
done

# 1. Refresh mirrored aza_core/ bundle from zoe-monorepo
if [ "${RUN_SYNC}" -eq 1 ]; then
  bash "${SCRIPT_DIR}/sync_aza_bundle.sh" "${AZA_ROOT}"
fi

# 2. Assemble clean staging tree
STAGE_BASE="$(mktemp -d /tmp/zoe-pixel-pack.XXXXXX)"
cleanup() {
  rm -rf "${STAGE_BASE}"
}
trap cleanup EXIT

PACK_DIR="${STAGE_BASE}/zoe-unified-metacog-pack"
mkdir -p \
  "${PACK_DIR}/aza_core/shims" \
  "${PACK_DIR}/aza_core/weights" \
  "${PACK_DIR}/aza_core/native_src"

REQUIRED_FILES=(
  "kloster_calculus.py"
  "multihorizon.py"
  "tiktok_cognitive_funnel.py"
  "fok_jol_harness.py"
  "multimodal_live.py"
  "multimodal_safety.py"
  "nextos_metacog_bridge.py"
  "shims/__init__.py"
  "shims/edge_ffi.py"
  "shims/lightweight_infer.py"
  "shims/logprob_adapter.py"
  "shims/model_router.py"
  "shims/kevlar_tool_gate.py"
  "weights/metacog_calibration.v1.json"
  "native_src/zoe_edge_core.c"
  "native_src/zoe_edge_core.h"
)

for rel in "${REQUIRED_FILES[@]}"; do
  if [ ! -f "${AZA_CORE}/${rel}" ]; then
    echo "[sync_pixel_nextos_pack] ERROR: missing required file ${AZA_CORE}/${rel}" >&2
    exit 1
  fi
  cp -f "${AZA_CORE}/${rel}" "${PACK_DIR}/aza_core/${rel}"
done

if [ -f "${AZA_CORE}/shims/tiny_zoe_cell.py" ]; then
  cp -f "${AZA_CORE}/shims/tiny_zoe_cell.py" "${PACK_DIR}/aza_core/shims/tiny_zoe_cell.py"
fi

# 3. Generate Pixel 7 AVF NextOS VM installer helper (zero su; uses setpriv if invoked as root)
cat > "${PACK_DIR}/install_in_nextos_vm.sh" <<'EOF'
#!/usr/bin/env bash
# Nuclide Research - Pixel 7 AVF NextOS VM Installer for Zoe Unified Metacognition Pack
#
# Installs pure-stdlib metacognition modules, nextos_metacog_bridge.py, calibration weights,
# and C99 source into /home/droid/aza-terminal/aza_core/ (or TARGET_AZA_DIR), compiles
# native aarch64 libzoe_edge.so if gcc is present, and runs a pure-stdlib self-test.
#
# Note: Never invokes `su`. When run as root inside Android AVF, drops privileges via:
#   /usr/bin/setpriv --reuid=droid --regid=users --init-groups
#
# Constitutional Invariant:
#   measurement != evidence != belief update != action
#   advisory_only=True | clinical_action_authorized=False | sentience_claimed=False

set -euo pipefail

PACK_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
TARGET_AZA_DIR="${1:-${AZA_TARGET_DIR:-/home/droid/aza-terminal}}"
TARGET_CORE="${TARGET_AZA_DIR}/aza_core"
ARCH="$(uname -m)"

echo "[install_in_nextos_vm] Pack root: ${PACK_ROOT}"
echo "[install_in_nextos_vm] Target aza_core: ${TARGET_CORE}"
echo "[install_in_nextos_vm] VM arch: ${ARCH}"

# 1. Verify internal SHA-256 manifest before touching destination
(cd "${PACK_ROOT}" && sha256sum -c --strict PACK_MANIFEST.sha256)

# 2. Copy pure-stdlib modules, shims, weights, and C99 source
mkdir -p "${TARGET_CORE}/shims" "${TARGET_CORE}/weights" "${TARGET_CORE}/native_src"
cp -f "${PACK_ROOT}/aza_core/"*.py "${TARGET_CORE}/"
cp -f "${PACK_ROOT}/aza_core/shims/"*.py "${TARGET_CORE}/shims/"
cp -f "${PACK_ROOT}/aza_core/weights/metacog_calibration.v1.json" "${TARGET_CORE}/weights/"
cp -f "${PACK_ROOT}/aza_core/native_src/zoe_edge_core.c" "${TARGET_CORE}/native_src/"
cp -f "${PACK_ROOT}/aza_core/native_src/zoe_edge_core.h" "${TARGET_CORE}/native_src/"

# 3. Compile native libzoe_edge.so if gcc is present; otherwise use python_fsum_fallback
if command -v gcc >/dev/null 2>&1; then
  echo "[install_in_nextos_vm] Compiling native ${ARCH} libzoe_edge.so from zoe_edge_core.c..."
  gcc -O3 -std=c99 -Wall -Wextra -Werror -fPIC -shared \
    "${TARGET_CORE}/native_src/zoe_edge_core.c" -lm -o "${TARGET_CORE}/libzoe_edge.so"
  printf '%s\n' "${ARCH}" > "${TARGET_CORE}/libzoe_edge.arch"
  echo "[install_in_nextos_vm] Built ${TARGET_CORE}/libzoe_edge.so (${ARCH})"
else
  echo "[install_in_nextos_vm] gcc not installed; runtime will use exact python_fsum_fallback"
  if [ -f "${TARGET_CORE}/libzoe_edge.arch" ]; then
    OLD_ARCH="$(cat "${TARGET_CORE}/libzoe_edge.arch" 2>/dev/null || true)"
    if [ -n "${OLD_ARCH}" ] && [ "${OLD_ARCH}" != "${ARCH}" ]; then
      rm -f "${TARGET_CORE}/libzoe_edge.so" "${TARGET_CORE}/libzoe_edge.arch"
    fi
  fi
fi

# 4. Run pure-stdlib self-test (drop privileges via setpriv if running as root on AVF)
run_python() {
  if [ "$(id -u)" -eq 0 ] && id -u droid >/dev/null 2>&1 && [ -x /usr/bin/setpriv ]; then
    /usr/bin/setpriv --reuid=droid --regid=users --init-groups env \
      PYTHONPATH="${TARGET_AZA_DIR}" python3 "$@"
  else
    PYTHONPATH="${TARGET_AZA_DIR}" python3 "$@"
  fi
}

run_python -c '
from aza_core.nextos_metacog_bridge import (
    evaluate_nextos_metacog_probe,
    evaluate_tiny_zoe_apdu,
    evaluate_unified_metacog,
)
from aza_core.shims.lightweight_infer import assert_no_heavy_ml_imports

assert_no_heavy_ml_imports(extra_banned=("numpy",))
u = evaluate_unified_metacog(
    [0.42, 0.25, 0.14, 0.09, 0.06, 0.04],
    tau=0.05,
    tau_max=0.25,
    q_scores=[2.5, 2.2, 1.4, 0.5, -1.0, -3.5],
)
t = evaluate_tiny_zoe_apdu([0.42, 0.25, 0.14, 0.09, 0.06, 0.04], tau=0.05, tau_max=0.25)
p = evaluate_nextos_metacog_probe()
assert u["ok"] and u["A_tau"] == 5 and u["triad_frame"]["tail_leak_pct"] == 0.0
assert t["ok"] and t["measure"]["A_tau"] == 5 and t["witness"]["status_word"] == "9000"
assert p["ok"] and p["constitutional"]["advisory_only"] is True
assert p["constitutional"]["clinical_action_authorized"] is False
assert p["nextos"]["vm_rss_mb"] <= 45.0
arch = u["host_arch"]
ffi_mode = u["ffi_mode"]
rss_mb = p["nextos"]["vm_rss_mb"]
cal_prob = p["calibration"]["calibrated_prob"]
print(
    f"[install_in_nextos_vm] SELF-TEST PASS: arch={arch} "
    f"ffi_mode={ffi_mode} VmRSS={rss_mb:.2f}MiB cal_prob={cal_prob:.4f}"
)
'
EOF
chmod +x "${PACK_DIR}/install_in_nextos_vm.sh"

# 4. Generate deterministic PACK_MANIFEST.sha256 covering all payload files (excluding manifest itself)
(
  cd "${PACK_DIR}"
  find aza_core install_in_nextos_vm.sh -type f | LC_ALL=C sort | xargs sha256sum > PACK_MANIFEST.sha256
  sha256sum -c --strict PACK_MANIFEST.sha256 >/dev/null
)

# 5. Build deterministic gzip tarball and SHA-256 receipt
OUT_DIR="$(dirname "${OUT_TAR}")"
mkdir -p "${OUT_DIR}"
TAR_TMP="${OUT_TAR}.tmp.$$"
tar -C "${STAGE_BASE}" -czf "${TAR_TMP}" "zoe-unified-metacog-pack"
mv -f "${TAR_TMP}" "${OUT_TAR}"

LOCAL_SHA="$(sha256sum "${OUT_TAR}" | awk '{print $1}')"
printf '%s  %s\n' "${LOCAL_SHA}" "$(basename "${OUT_TAR}")" > "${OUT_TAR}.sha256"
TAR_BYTES="$(wc -c < "${OUT_TAR}")"

echo "[sync_pixel_nextos_pack] Built: ${OUT_TAR} (${TAR_BYTES} bytes)"
echo "[sync_pixel_nextos_pack] SHA-256: ${LOCAL_SHA}"

# 6. Optional ADB staging to Pixel 7 /sdcard/Download/ with remote SHA-256 verification
if [ "${PUSH_PIXEL}" -eq 1 ]; then
  if ! command -v adb >/dev/null 2>&1; then
    echo "[sync_pixel_nextos_pack] ERROR: adb not found in PATH" >&2
    exit 1
  fi

  if [ -z "${ADB_SERIAL}" ]; then
    ADB_SERIAL="$(adb devices | awk 'NR>1 && $2=="device" {print $1; exit}')"
  fi

  if [ -z "${ADB_SERIAL}" ]; then
    echo "[sync_pixel_nextos_pack] ERROR: no connected ADB device found (check USB/ADB authorization)" >&2
    exit 1
  fi

  echo "[sync_pixel_nextos_pack] Staging to Pixel (${ADB_SERIAL}): ${REMOTE_DEST}"
  adb -s "${ADB_SERIAL}" push "${OUT_TAR}" "${REMOTE_DEST}"

  REMOTE_SHA="$(adb -s "${ADB_SERIAL}" shell "sha256sum '${REMOTE_DEST}'" | tr -d '\r' | awk '{print $1}')"
  if [ "${REMOTE_SHA}" != "${LOCAL_SHA}" ]; then
    echo "[sync_pixel_nextos_pack] ERROR: remote SHA-256 mismatch! local=${LOCAL_SHA} remote=${REMOTE_SHA}" >&2
    exit 1
  fi

  echo "[sync_pixel_nextos_pack] Pixel SHA-256 VERIFIED: ${REMOTE_SHA}"
  echo "[sync_pixel_nextos_pack] Inside Pixel 7 AVF NextOS VM, install via:"
  echo "  /usr/bin/setpriv --reuid=droid --regid=users --init-groups /bin/bash -c 'mkdir -p /tmp/zoe-pack && tar -xzf /mnt/shared/Download/zoe-unified-metacog-pack.tar.gz -C /tmp/zoe-pack && bash /tmp/zoe-pack/zoe-unified-metacog-pack/install_in_nextos_vm.sh /home/droid/aza-terminal'"
fi
