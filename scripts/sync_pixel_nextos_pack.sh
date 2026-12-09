#!/usr/bin/env bash
# Nuclide Research - One-Step Pixel 7 AVF NextOS & Zoe AZA Metacognition Packager
#
# Builds a self-contained, SHA-256-verified tarball at:
#   /tmp/zoe-unified-metacog-pack.tar.gz
# containing pure-stdlib Operational Metacognition modules, nextos_metacog_bridge.py,
# < 64 KB calibration weights, C99 bare-metal source (zoe_edge_core.{c,h}),
# pre-compiled ARM64 ELF shared library (native_bin/libzoe_edge_aarch64.so when
# aarch64-linux-gnu-gcc is available), PACK_MANIFEST.sha256, and an
# install_in_nextos_vm.sh non-destructive overlay helper script.
#
# With --push-pixel:
#   Safely stages the tarball into /sdcard/Download/zoe-unified-metacog-pack.tar.gz
#   on the connected Pixel 7 via ADB and verifies remote SHA-256 parity.
#   Never flashes, wipes, downgrades APKs, or modifies system partitions.
#
# Constitutional Invariant:
#   measurement != evidence != belief update != action
#   advisory_only=True | clinical_action_authorized=False | sentience_claimed=False
#   cure_claim=False | wet_lab_validation_required=True | zoe_clone_claimed=False | l5_agi_qualified=False
#
# Usage:
#   bash scripts/sync_pixel_nextos_pack.sh [--push-pixel] [--serial SERIAL] [--output PATH] [--no-sync]

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
EDGE_C_SRC="${REPO_ROOT}/edge_core/c/zoe_edge_core.c"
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

if [ -f "${AZA_CORE}/metacognitive_harness.py" ]; then
  cp -f "${AZA_CORE}/metacognitive_harness.py" "${PACK_DIR}/aza_core/metacognitive_harness.py"
fi

# 2b. Cross-compile pre-built ARM64 ELF libzoe_edge_aarch64.so when aarch64-linux-gnu-gcc is available
AARCH64_GCC=""
if [ -x "/usr/bin/aarch64-linux-gnu-gcc" ]; then
  AARCH64_GCC="/usr/bin/aarch64-linux-gnu-gcc"
elif command -v aarch64-linux-gnu-gcc >/dev/null 2>&1; then
  AARCH64_GCC="$(command -v aarch64-linux-gnu-gcc)"
fi

if [ -n "${AARCH64_GCC}" ]; then
  C99_SRC="${EDGE_C_SRC}"
  if [ ! -f "${C99_SRC}" ]; then
    C99_SRC="${PACK_DIR}/aza_core/native_src/zoe_edge_core.c"
  fi
  mkdir -p "${PACK_DIR}/native_bin"
  ARM64_SO="${PACK_DIR}/native_bin/libzoe_edge_aarch64.so"
  echo "[sync_pixel_nextos_pack] Cross-compiling ARM64 ELF: ${ARM64_SO}"
  "${AARCH64_GCC}" -O3 -std=c99 -Wall -Wextra -Werror -fPIC -shared \
    "${C99_SRC}" \
    -o "${ARM64_SO}" -lm
  chmod 0755 "${ARM64_SO}"

  # Verify ELF64 little-endian EM_AARCH64 (e_machine == 183, bytes 18..19 == 0xB7 0x00)
  python3 -c '
import struct, sys
p = sys.argv[1]
with open(p, "rb") as fh:
    hdr = fh.read(20)
assert len(hdr) >= 20, f"short ELF header ({len(hdr)} bytes)"
assert hdr[:4] == b"\x7fELF", f"bad ELF magic: {hdr[:4]!r}"
assert hdr[4] == 2, f"expected ELF64 (ei_class=2), got {hdr[4]}"
assert hdr[5] == 1, f"expected little-endian (ei_data=1), got {hdr[5]}"
e_machine = struct.unpack("<H", hdr[18:20])[0]
assert e_machine == 183, f"expected EM_AARCH64 (183), got {e_machine}"
' "${ARM64_SO}"

  if command -v file >/dev/null 2>&1; then
    ELF_DESC="$(file -b "${ARM64_SO}")"
    case "${ELF_DESC}" in
      *"ARM aarch64"*|*"AArch64"*)
        echo "[sync_pixel_nextos_pack] ELF verified: ${ELF_DESC}"
        ;;
      *)
        echo "[sync_pixel_nextos_pack] ERROR: unexpected ELF architecture: ${ELF_DESC}" >&2
        exit 1
        ;;
    esac
  fi

  ARM64_BYTES="$(wc -c < "${ARM64_SO}")"
  ARM64_SHA="$(sha256sum "${ARM64_SO}" | awk '{print $1}')"
  echo "[sync_pixel_nextos_pack] ARM64 binary: native_bin/libzoe_edge_aarch64.so (${ARM64_BYTES} bytes, SHA-256 ${ARM64_SHA})"
else
  echo "[sync_pixel_nextos_pack] NOTE: aarch64-linux-gnu-gcc not found; skipping pre-compiled native_bin/libzoe_edge_aarch64.so"
fi

# 3. Generate Pixel 7 AVF NextOS VM installer helper (zero su; uses setpriv if invoked as root)
cat > "${PACK_DIR}/install_in_nextos_vm.sh" <<'EOF'
#!/usr/bin/env bash
# Nuclide Research - Pixel 7 AVF NextOS VM Non-Destructive Overlay Installer
#
# Layers ONLY pure-stdlib Operational Metacognition modules, nextos_metacog_bridge.py,
# calibration weights, C99 source, and native aarch64 libzoe_edge.so into
# /home/droid/aza-terminal/aza_core/ (or TARGET_AZA_DIR) without modifying existing
# v2.5.0 static/ PWA UI or server.py files.
#
# Native C99 library policy on aarch64 / arm64:
#   1. If gcc is present, compiles natively with -O3 -march=native (falling back to -O3).
#   2. If gcc is absent or fails, immediately installs the SHA-256-verified pre-compiled
#      native_bin/libzoe_edge_aarch64.so -> aza_core/libzoe_edge.so (zero Python fallback).
#
# Note: Never invokes `su`. When run as root inside Android AVF, drops privileges via:
#   /usr/bin/setpriv --reuid=droid --regid=users --init-groups
#
# Constitutional Invariant:
#   measurement != evidence != belief update != action
#   advisory_only=True | clinical_action_authorized=False | sentience_claimed=False
#   cure_claim=False | wet_lab_validation_required=True | zoe_clone_claimed=False | l5_agi_qualified=False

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

# 2. Non-destructive overlay: copy ONLY pure-stdlib metacognition modules, shims, weights, and C99 source.
#    Never overwrites static/, server.py, or aza_core/__init__.py.
mkdir -p "${TARGET_CORE}/shims" "${TARGET_CORE}/weights" "${TARGET_CORE}/native_src"
cp -f "${PACK_ROOT}/aza_core/"*.py "${TARGET_CORE}/"
cp -f "${PACK_ROOT}/aza_core/shims/"*.py "${TARGET_CORE}/shims/"
cp -f "${PACK_ROOT}/aza_core/weights/metacog_calibration.v1.json" "${TARGET_CORE}/weights/"
cp -f "${PACK_ROOT}/aza_core/native_src/zoe_edge_core.c" "${TARGET_CORE}/native_src/"
cp -f "${PACK_ROOT}/aza_core/native_src/zoe_edge_core.h" "${TARGET_CORE}/native_src/"
chmod 0644 "${TARGET_CORE}/"*.py "${TARGET_CORE}/shims/"*.py \
  "${TARGET_CORE}/weights/metacog_calibration.v1.json" \
  "${TARGET_CORE}/native_src/zoe_edge_core.c" \
  "${TARGET_CORE}/native_src/zoe_edge_core.h"

# 3. Install native libzoe_edge.so:
#    - Prefer native gcc compilation (-march=native / -O3) when gcc is installed.
#    - On aarch64/arm64, if gcc is absent or fails, immediately install verified
#      native_bin/libzoe_edge_aarch64.so -> aza_core/libzoe_edge.so.
LIB_INSTALLED=0
if command -v gcc >/dev/null 2>&1; then
  echo "[install_in_nextos_vm] Compiling native ${ARCH} libzoe_edge.so from zoe_edge_core.c..."
  if gcc -O3 -march=native -std=c99 -Wall -Wextra -Werror -fPIC -shared \
    "${TARGET_CORE}/native_src/zoe_edge_core.c" -lm -o "${TARGET_CORE}/libzoe_edge.so" 2>/dev/null; then
    chmod 0755 "${TARGET_CORE}/libzoe_edge.so"
    printf '%s\n' "${ARCH}" > "${TARGET_CORE}/libzoe_edge.arch"
    LIB_INSTALLED=1
    echo "[install_in_nextos_vm] Built ${TARGET_CORE}/libzoe_edge.so (${ARCH}, -O3 -march=native)"
  elif gcc -O3 -std=c99 -Wall -Wextra -Werror -fPIC -shared \
    "${TARGET_CORE}/native_src/zoe_edge_core.c" -lm -o "${TARGET_CORE}/libzoe_edge.so"; then
    chmod 0755 "${TARGET_CORE}/libzoe_edge.so"
    printf '%s\n' "${ARCH}" > "${TARGET_CORE}/libzoe_edge.arch"
    LIB_INSTALLED=1
    echo "[install_in_nextos_vm] Built ${TARGET_CORE}/libzoe_edge.so (${ARCH}, -O3)"
  else
    echo "[install_in_nextos_vm] WARN: native gcc build failed; checking pre-compiled ARM64 binary..."
  fi
fi

if [ "${LIB_INSTALLED}" -eq 0 ]; then
  case "${ARCH}" in
    aarch64|arm64)
      PREBUILT_ARM64="${PACK_ROOT}/native_bin/libzoe_edge_aarch64.so"
      if [ -f "${PREBUILT_ARM64}" ]; then
        cp -f "${PREBUILT_ARM64}" "${TARGET_CORE}/libzoe_edge.aarch64.so"
        cp -f "${PREBUILT_ARM64}" "${TARGET_CORE}/libzoe_edge.so"
        chmod 0755 "${TARGET_CORE}/libzoe_edge.aarch64.so" "${TARGET_CORE}/libzoe_edge.so"
        printf '%s\n' "aarch64" > "${TARGET_CORE}/libzoe_edge.arch"
        LIB_INSTALLED=1
        echo "[install_in_nextos_vm] Installed verified pre-compiled ARM64 ${TARGET_CORE}/libzoe_edge.aarch64.so -> libzoe_edge.so (zero gcc required)"
      else
        echo "[install_in_nextos_vm] WARN: pre-compiled native_bin/libzoe_edge_aarch64.so not found in pack"
      fi
      ;;
  esac
fi

if [ "${LIB_INSTALLED}" -eq 0 ]; then
  echo "[install_in_nextos_vm] No native library built or matched for ${ARCH}; runtime will use exact python_fsum_fallback"
  if [ -f "${TARGET_CORE}/libzoe_edge.arch" ]; then
    OLD_ARCH="$(cat "${TARGET_CORE}/libzoe_edge.arch" 2>/dev/null || true)"
    if [ -n "${OLD_ARCH}" ] && [ "${OLD_ARCH}" != "${ARCH}" ]; then
      rm -f "${TARGET_CORE}/libzoe_edge.so" "${TARGET_CORE}/libzoe_edge.arch"
    fi
  fi
fi

# 4. Non-destructive check for existing v2.5.0 static/ PWA UI and server.py routes
if [ -d "${TARGET_AZA_DIR}/static" ]; then
  echo "[install_in_nextos_vm] Preserved existing ${TARGET_AZA_DIR}/static/ untouched (v2.5.0 PWA UI safe)."
fi
if [ -f "${TARGET_AZA_DIR}/server.py" ]; then
  if grep -q "/api/zoe/metacog/unified" "${TARGET_AZA_DIR}/server.py"; then
    echo "[install_in_nextos_vm] Verified ${TARGET_AZA_DIR}/server.py already exposes /api/zoe/metacog/unified."
  else
    echo "[install_in_nextos_vm] NOTE: Preserved existing ${TARGET_AZA_DIR}/server.py untouched (no /api/zoe/metacog/unified route yet)."
    echo "[install_in_nextos_vm]       aza_core/ metacognition modules + libzoe_edge.so are installed cleanly without clobbering v2.5.0."
    echo "[install_in_nextos_vm]       See PIXEL_V250_SYNC_REPORT.md before adding HTTP routes to v2.5.0 server.py."
  fi
fi

# 5. Run pure-stdlib self-test (drop privileges via setpriv if running as root on AVF)
run_python() {
  if [ "$(id -u)" -eq 0 ] && id -u droid >/dev/null 2>&1 && [ -x /usr/bin/setpriv ]; then
    /usr/bin/setpriv --reuid=droid --regid=users --init-groups env \
      PYTHONPATH="${TARGET_AZA_DIR}" python3 "$@"
  else
    PYTHONPATH="${TARGET_AZA_DIR}" python3 "$@"
  fi
}

run_python -c '
import os, pathlib, shutil
import aza_core

# Non-destructive compatibility shim for self-test if target v2.5.0 aza_core/__init__.py
# predates desktop-portability helpers (never mutates target aza_core/__init__.py on disk).
_compat_shimmed = []
if not hasattr(aza_core, "find_nextos_bin"):
    aza_core.find_nextos_bin = lambda: (
        (os.environ.get("AZA_NEXTOS_BIN") or "").strip()
        or ("/usr/local/bin/nextos" if pathlib.Path("/usr/local/bin/nextos").is_file() else (shutil.which("nextos") or "/usr/local/bin/nextos"))
    )
    _compat_shimmed.append("find_nextos_bin")
if not hasattr(aza_core, "find_nextos_demo_bin"):
    aza_core.find_nextos_demo_bin = lambda: (
        (os.environ.get("AZA_NEXTOS_DEMO_BIN") or "").strip()
        or ("/usr/local/lib/nextos/nextos-demo" if pathlib.Path("/usr/local/lib/nextos/nextos-demo").is_file() else (shutil.which("nextos-demo") or "/usr/local/lib/nextos/nextos-demo"))
    )
    _compat_shimmed.append("find_nextos_demo_bin")
if _compat_shimmed:
    print(f"[install_in_nextos_vm] NOTE: target aza_core/__init__.py lacks { _compat_shimmed }; add helpers when wiring v2.5.0 HTTP routes.")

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
if arch in ("aarch64", "arm64"):
    assert ffi_mode == "c99_ctypes", f"expected c99_ctypes on {arch}, got {ffi_mode}"
rss_mb = p["nextos"]["vm_rss_mb"]
cal_prob = p["calibration"]["calibrated_prob"]
print(
    f"[install_in_nextos_vm] SELF-TEST PASS: arch={arch} "
    f"ffi_mode={ffi_mode} VmRSS={rss_mb:.2f}MiB cal_prob={cal_prob:.4f}"
)
'
EOF
chmod 0755 "${PACK_DIR}/install_in_nextos_vm.sh"
find "${PACK_DIR}/aza_core" -type d -exec chmod 0755 {} +
find "${PACK_DIR}/aza_core" -type f -exec chmod 0644 {} +

# 4. Generate deterministic PACK_MANIFEST.sha256 covering all payload files (excluding manifest itself)
(
  cd "${PACK_DIR}"
  MANIFEST_INPUTS=(aza_core install_in_nextos_vm.sh)
  if [ -d "native_bin" ]; then
    MANIFEST_INPUTS+=(native_bin)
  fi
  find "${MANIFEST_INPUTS[@]}" -type f | LC_ALL=C sort | xargs sha256sum > PACK_MANIFEST.sha256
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
