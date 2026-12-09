#!/usr/bin/env bash
# Nuclide Research - Deterministic SHA-256 Verified Multi-Arch AZA Metacognition Bundle Sync
# Delegates to single-source `scripts/sync_aza_metacog_bundle.py --sync --verify`
# to mirror pure-stdlib Operational Metacognition modules, Section 8 shims,
# < 64 KB calibration weights, C99 bare-metal edge source, and multi-arch
# libzoe_edge.{x86_64,aarch64}.so cleanly from zoe-monorepo into aza-terminal/aza_core/.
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

if [ $# -ge 1 ]; then
  AZA_ROOT="$1"
elif [ -d "/home/droid/aza-terminal/aza_core" ]; then
  AZA_ROOT="/home/droid/aza-terminal"
else
  AZA_ROOT="/home/cowboy/zoe-aza/aza-terminal"
fi

python3 "${SCRIPT_DIR}/sync_aza_metacog_bundle.py" --sync --verify --aza-root "${AZA_ROOT}"
