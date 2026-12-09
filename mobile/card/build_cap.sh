#!/usr/bin/env bash
set -euo pipefail

# Nuclide Research - Zoe Card Java Card CAP Pipeline & Read-Only PC/SC Probe
# Constitutional invariants:
#   advisory_only=True, clinical_action_authorized=False, cure_claim=False,
#   wet_lab_validation_required=True, sentience_claimed=False,
#   zoe_clone_claimed=False, l5_agi_qualified=False
# Epistemic Firewall: measurement != evidence != belief update != action
# Physical Safety Boundary: This script is strictly read-only with respect to
# smart card hardware. It NEVER flashes, installs, unlocks, or writes to any
# physical smart card, carrier SIM/eUICC, or CAC.

ROOT="$(CDPATH= cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
SRC_FILE="$ROOT/src/main/java/research/nuclide/zoe/card/ZoeCard.java"
CAP_WORK_DIR="${CAP_WORK_DIR:-/tmp/zoe_card_cap_build}"
CAP_OUT_DIR="${CAP_OUT_DIR:-$ROOT/build/cap}"
JAVAC="${JAVAC:-javac}"
JAVA="${JAVA:-java}"

PKG_NAME="research.nuclide.zoe.card"
PKG_AID="0xF2:0x4E:0x75:0x63:0x6C:0x69:0x64:0x65:0x5A:0x6F:0x65"
APPLET_AID="0xF2:0x4E:0x75:0x63:0x6C:0x69:0x64:0x65:0x5A:0x6F:0x65:0x01"
APPLET_CLASS="research.nuclide.zoe.card.ZoeCard"
PKG_VERSION="1.0"

MODE="build"
ALLOW_MISSING_SDK=0

usage() {
  cat <<'EOF'
Usage: build_cap.sh [--probe | --build] [--allow-missing-sdk] [--help]

Modes:
  --probe              Read-only check of local Java, PC/SC, Oracle JC_HOME SDK,
                       GlobalPlatformPro tooling, and PC/SC readers. Never touches
                       or writes to any physical card, SIM/eUICC, or CAC.
  --build              (Default) Compile ZoeCard.java (-source 8 -target 8), emit
                       exact class size and SHA-256, and if JC_HOME (Oracle Java
                       Card SDK 3.0.4/3.0.5/3.1/3.2) is configured, run Oracle
                       converter to emit a verified ZoeCard.cap + SHA-256 receipt.
  --allow-missing-sdk  With --build, exit 0 after reporting honest SDK prerequisite
                       status when JC_HOME is not installed (default exits 2).
  --help, -h           Show this usage summary.

Environment variables:
  JC_HOME              Path to Oracle Java Card Development Kit (contains
                       lib/api_classic*.jar and bin/converter.sh or bin/converter)
  JCARD_SIM            Optional jCardSim 3.0.5.x JAR used only for host -source 8
                       class compilation when JC_HOME is absent
  GP_JAR               Optional path to GlobalPlatformPro gp.jar (probed read-only)
  CAP_WORK_DIR         Writable temp build directory (default: /tmp/zoe_card_cap_build)
  CAP_OUT_DIR          Destination for emitted .cap & receipt (default: mobile/card/build/cap)
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --probe)
      MODE="probe"
      shift
      ;;
    --build)
      MODE="build"
      shift
      ;;
    --allow-missing-sdk)
      ALLOW_MISSING_SDK=1
      shift
      ;;
    --help|-h)
      usage
      exit 0
      ;;
    *)
      printf 'Error: unknown argument: %s\n' "$1" >&2
      usage >&2
      exit 1
      ;;
  esac
done

find_jc_api_jar() {
  local base="${1:-}"
  if [[ -z "$base" || ! -d "$base" ]]; then
    return 1
  fi
  local candidate
  for candidate in \
    "$base/lib/api_classic.jar" \
    "$base"/lib/api_classic-*.jar; do
    if [[ -f "$candidate" ]]; then
      printf '%s\n' "$candidate"
      return 0
    fi
  done
  return 1
}

find_jc_converter() {
  local base="${1:-}"
  if [[ -z "$base" || ! -d "$base" ]]; then
    return 1
  fi
  local candidate
  for candidate in \
    "$base/bin/converter.sh" \
    "$base/bin/converter"; do
    if [[ -f "$candidate" ]]; then
      printf '%s\n' "$candidate"
      return 0
    fi
  done
  return 1
}

find_jc_export_path() {
  local base="${1:-}"
  if [[ -z "$base" || ! -d "$base" ]]; then
    return 1
  fi
  local candidate
  for candidate in \
    "$base/api_export_files" \
    "$base"/api_export_files_*; do
    if [[ -d "$candidate" ]]; then
      printf '%s\n' "$candidate"
      return 0
    fi
  done
  return 1
}

find_host_api_jar() {
  if [[ -n "${JC_HOME:-}" ]]; then
    local sdk_jar
    if sdk_jar="$(find_jc_api_jar "$JC_HOME")"; then
      printf '%s\n' "$sdk_jar"
      return 0
    fi
  fi
  if [[ -n "${JCARD_SIM:-}" && -f "${JCARD_SIM}" ]]; then
    printf '%s\n' "${JCARD_SIM}"
    return 0
  fi
  local fallback="$HOME/_temp/zoe-card-deps/jcardsim-3.0.5.9.jar"
  if [[ -f "$fallback" ]]; then
    printf '%s\n' "$fallback"
    return 0
  fi
  return 1
}

run_probe() {
  printf '=== Zoe Card Read-Only Tooling & PC/SC Hardware Probe ===\n'
  printf 'Organization:       Nuclide Research\n'
  printf 'Source applet:      %s\n' "$SRC_FILE"
  printf 'Package AID:        F24E75636C6964655A6F65 (version %s)\n' "$PKG_VERSION"
  printf 'Applet AID:         F24E75636C6964655A6F6501 (local dev AID, non-registered)\n'
  printf 'Safety policy:      READ-ONLY probe (no card write, flash, or SIM/eUICC/CAC access)\n'
  printf 'Epistemic Firewall: measurement != evidence != belief update != action\n'
  printf 'Constitutional:     advisory_only=True clinical_action_authorized=False cure_claim=False\n\n'

  if command -v "$JAVAC" >/dev/null 2>&1; then
    printf '[OK]      javac:           %s\n' "$("$JAVAC" -version 2>&1 | head -n 1)"
  else
    printf '[MISSING] javac:           not found in PATH\n'
  fi

  if command -v "$JAVA" >/dev/null 2>&1; then
    printf '[OK]      java:            %s\n' "$("$JAVA" -version 2>&1 | head -n 1)"
  else
    printf '[MISSING] java:            not found in PATH\n'
  fi

  if command -v pcsc_scan >/dev/null 2>&1; then
    printf '[OK]      pcsc_scan:       %s (%s)\n' "$(command -v pcsc_scan)" "$(pcsc_scan -V 2>&1 | tr '\n' ' ' | sed 's/  */ /g; s/ $//')"
  else
    printf '[MISSING] pcsc_scan:       not installed\n'
  fi

  if command -v opensc-tool >/dev/null 2>&1; then
    printf '[OK]      opensc-tool:     %s\n' "$(command -v opensc-tool)"
  else
    printf '[MISSING] opensc-tool:     not installed\n'
  fi

  local jc_api="" jc_conv="" jc_exp=""
  if [[ -n "${JC_HOME:-}" ]]; then
    jc_api="$(find_jc_api_jar "$JC_HOME" 2>/dev/null || true)"
    jc_conv="$(find_jc_converter "$JC_HOME" 2>/dev/null || true)"
    jc_exp="$(find_jc_export_path "$JC_HOME" 2>/dev/null || true)"
    if [[ -n "$jc_api" && -n "$jc_conv" ]]; then
      printf '[OK]      JC_HOME SDK:     %s (api=%s, converter=%s, export=%s)\n' \
        "$JC_HOME" "$jc_api" "$jc_conv" "${jc_exp:-default}"
    else
      printf '[MISSING] JC_HOME SDK:     JC_HOME=%s is incomplete (need lib/api_classic*.jar and bin/converter.sh)\n' "$JC_HOME"
    fi
  else
    printf '[MISSING] JC_HOME SDK:     JC_HOME is not set (Oracle Java Card SDK 3.0.4/3.2 required for .cap conversion)\n'
  fi

  if [[ -n "${GP_JAR:-}" && -f "${GP_JAR}" ]]; then
    printf '[OK]      GlobalPlatform:  GP_JAR=%s (probed read-only; never invoked to flash)\n' "$GP_JAR"
  elif command -v gp >/dev/null 2>&1; then
    printf '[OK]      GlobalPlatform:  %s (probed read-only; never invoked to flash)\n' "$(command -v gp)"
  else
    printf '[MISSING] GlobalPlatform:  neither GP_JAR nor gp CLI found\n'
  fi

  local host_api=""
  host_api="$(find_host_api_jar 2>/dev/null || true)"
  if [[ -n "$host_api" ]]; then
    printf '[OK]      Host API JAR:    %s\n' "$host_api"
  else
    printf '[MISSING] Host API JAR:    set JC_HOME or JCARD_SIM to compile ZoeCard.java\n'
  fi

  printf '\n--- PC/SC Reader Enumeration (read-only) ---\n'
  if command -v opensc-tool >/dev/null 2>&1; then
    local readers_out=""
    set +e
    readers_out="$(opensc-tool --list-readers 2>&1)"
    local readers_rc=$?
    set -e
    if [[ $readers_rc -ne 0 ]] || printf '%s' "$readers_out" | grep -qiE 'No smart card readers found|Failed to establish context|SCardEstablishContext'; then
      printf 'PC/SC status: no physical reader / no dev card detected (%s)\n' \
        "$(printf '%s' "$readers_out" | head -n 1)"
    else
      printf '%s\n' "$readers_out"
      printf 'Note: read-only enumeration only. Never target a carrier SIM/eUICC or CAC.\n'
    fi
  else
    printf 'PC/SC status: opensc-tool unavailable; no physical reader probed.\n'
  fi
}

run_build() {
  if [[ ! -f "$SRC_FILE" ]]; then
    printf 'Error: ZoeCard.java not found at %s\n' "$SRC_FILE" >&2
    exit 1
  fi
  if ! command -v "$JAVAC" >/dev/null 2>&1; then
    printf 'Error: javac not found in PATH\n' >&2
    exit 1
  fi

  local api_jar=""
  api_jar="$(find_host_api_jar 2>/dev/null || true)"
  if [[ -z "$api_jar" ]]; then
    printf 'Error: no Java Card API JAR found. Set JC_HOME (Oracle Java Card SDK) or JCARD_SIM.\n' >&2
    exit 2
  fi

  rm -rf -- "$CAP_WORK_DIR"
  mkdir -p "$CAP_WORK_DIR/classes" "$CAP_WORK_DIR/cap"

  "$JAVAC" -source 8 -target 8 -g -cp "$api_jar" -d "$CAP_WORK_DIR/classes" "$SRC_FILE"
  local class_file="$CAP_WORK_DIR/classes/research/nuclide/zoe/card/ZoeCard.class"
  local class_size class_sha
  class_size="$(wc -c < "$class_file" | tr -d ' ')"
  class_sha="$(sha256sum "$class_file" | awk '{print $1}')"

  printf '=== Zoe Card Build & CAP Conversion Pipeline ===\n'
  printf 'Compiled source:    %s\n' "$SRC_FILE"
  printf 'API classpath:      %s\n' "$api_jar"
  printf 'ZoeCard.class size: %s bytes (host JVM class size; NOT an installable CAP size)\n' "$class_size"
  printf 'ZoeCard.class SHA:  %s\n' "$class_sha"

  local jc_api="" jc_conv="" jc_exp=""
  if [[ -n "${JC_HOME:-}" ]]; then
    jc_api="$(find_jc_api_jar "$JC_HOME" 2>/dev/null || true)"
    jc_conv="$(find_jc_converter "$JC_HOME" 2>/dev/null || true)"
    jc_exp="$(find_jc_export_path "$JC_HOME" 2>/dev/null || true)"
  fi

  if [[ -n "$jc_api" && -n "$jc_conv" ]]; then
    local -a conv_args=(
      -classdir "$CAP_WORK_DIR/classes"
      -d "$CAP_WORK_DIR/cap"
      -out CAP EXP JCA
      -applet "$APPLET_AID" "$APPLET_CLASS"
    )
    if [[ -n "$jc_exp" ]]; then
      conv_args+=(-exportpath "$jc_exp")
    fi
    conv_args+=("$PKG_NAME" "$PKG_AID" "$PKG_VERSION")

    printf 'Invoking Oracle Java Card converter: %s\n' "$jc_conv"
    if [[ -x "$jc_conv" ]]; then
      "$jc_conv" "${conv_args[@]}"
    else
      bash "$jc_conv" "${conv_args[@]}"
    fi

    local cap_file
    cap_file="$(find "$CAP_WORK_DIR/cap" -type f -name '*.cap' | head -n 1 || true)"
    if [[ -z "$cap_file" || ! -f "$cap_file" ]]; then
      printf 'Error: Oracle converter finished without producing a .cap file\n' >&2
      exit 1
    fi

    mkdir -p "$CAP_OUT_DIR"
    cp "$cap_file" "$CAP_OUT_DIR/ZoeCard.cap"
    local cap_size cap_sha
    cap_size="$(wc -c < "$CAP_OUT_DIR/ZoeCard.cap" | tr -d ' ')"
    cap_sha="$(sha256sum "$CAP_OUT_DIR/ZoeCard.cap" | awk '{print $1}')"
    (
      cd "$CAP_OUT_DIR"
      sha256sum ZoeCard.cap > ZoeCard.cap.sha256
    )
    printf 'CAP artifact:       %s\n' "$CAP_OUT_DIR/ZoeCard.cap"
    printf 'CAP size:           %s bytes\n' "$cap_size"
    printf 'CAP SHA-256:        %s\n' "$cap_sha"
    printf 'CAP receipt:        %s\n' "$CAP_OUT_DIR/ZoeCard.cap.sha256"
    printf 'Physical boundary:  CAP emitted locally only; no physical card was flashed or modified.\n'
    return 0
  fi

  printf '\n--- Honest SDK Prerequisite Status ---\n'
  printf 'CAP conversion:     SKIPPED (JC_HOME is not configured with Oracle Java Card SDK 3.0.4/3.2)\n'
  printf 'Required files:     $JC_HOME/lib/api_classic*.jar and $JC_HOME/bin/converter.sh\n'
  printf 'Physical boundary:  No CAP was generated, no card was flashed, and no SIM/eUICC/CAC was touched.\n'
  printf 'Epistemic Firewall: measurement != evidence != belief update != action (advisory_only=True)\n'
  if [[ "$ALLOW_MISSING_SDK" == "1" ]]; then
    printf 'Exit status:        0 (--allow-missing-sdk specified)\n'
    return 0
  fi
  printf 'Exit status:        2 (re-run with JC_HOME set, or pass --allow-missing-sdk for class-only verification)\n' >&2
  return 2
}

if [[ "$MODE" == "probe" ]]; then
  run_probe
else
  run_build
fi
