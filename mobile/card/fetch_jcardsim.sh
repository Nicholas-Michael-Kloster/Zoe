#!/usr/bin/env bash
# Nuclide Research - Pinned SHA-256 Fetcher for Tiny Zoe JavaCard jCardSim Dev JARs (G-05)
#
# Downloads development-only test JARs into mobile/card/.deps/ (gitignored) and
# verifies exact SHA-256 checksums before exposing them to `mobile/card/test.sh`.
#
# Physical Boundary Guardrail:
#   Development simulation only. Never target carrier SIM/eUICC or CAC cards.
#   Any CAP build/load requires a separately authorized Java Card dev card,
#   Oracle Java Card SDK / ant-javacard, and GlobalPlatformPro (`gp.jar`).
#
# Usage:
#   bash mobile/card/fetch_jcardsim.sh           # Fetch & verify JARs into mobile/card/.deps/
#   bash mobile/card/fetch_jcardsim.sh --check   # Verify cached JARs without network access

set -euo pipefail

ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
DEPS_DIR="$ROOT/.deps"
MANIFEST="$DEPS_DIR/DEPS.sha256"

# Maven Central canonical coordinates (verified against Maven Central .sha256/.sha1)
JCARDSIM_JAR="$DEPS_DIR/jcardsim-3.0.5.9.jar"
JUNIT_JAR_PATH="$DEPS_DIR/junit-4.13.2.jar"
HAMCREST_JAR_PATH="$DEPS_DIR/hamcrest-core-1.3.jar"

JCARDSIM_URL="https://repo1.maven.org/maven2/com/klinec/jcardsim/3.0.5.9/jcardsim-3.0.5.9.jar"
JUNIT_URL="https://repo1.maven.org/maven2/junit/junit/4.13.2/junit-4.13.2.jar"
HAMCREST_URL="https://repo1.maven.org/maven2/org/hamcrest/hamcrest-core/1.3/hamcrest-core-1.3.jar"

JCARDSIM_SHA256="fc89c2bfdd4d25559f0e5f687a9bd87d53b769569424655dfc76b48ce323b90b"
JUNIT_SHA256="8e495b634469d64fb8acfa3495a065cbacc8a0fff55ce1e31007be4c16dc57d3"
HAMCREST_SHA256="66fdef91e9739348df7a096aa384a5685f4e875584cce89386a7a47251c4d8e9"

CHECK_ONLY=0
if [[ "${1:-}" == "--check" ]]; then
  CHECK_ONLY=1
fi

verify_jar() {
  local path="$1"
  local expected_sha="$2"
  [[ -s "$path" ]] || return 1
  python3 -m zipfile -t "$path" >/dev/null 2>&1 || return 1
  if [[ -n "$expected_sha" ]]; then
    local actual
    actual="$(sha256sum "$path" | awk '{print $1}')"
    if [[ "$actual" != "$expected_sha" ]]; then
      echo "ERROR: SHA-256 mismatch for $path (got $actual, expected $expected_sha)" >&2
      return 1
    fi
  fi
  return 0
}

fetch_if_needed() {
  local path="$1"
  local url="$2"
  local expected_sha="$3"
  if verify_jar "$path" "$expected_sha" 2>/dev/null; then
    echo "[OK] Cached $(basename "$path")"
    return 0
  fi
  echo "[FETCH] $(basename "$path") <- $url"
  rm -f "${path}.tmp"
  curl -fSL --retry 3 --retry-delay 2 -o "${path}.tmp" "$url"
  if ! verify_jar "${path}.tmp" "$expected_sha"; then
    rm -f "${path}.tmp"
    echo "ERROR: Downloaded $(basename "$path") failed ZIP/SHA-256 verification" >&2
    exit 1
  fi
  mv -f "${path}.tmp" "$path"
}

if [[ "$CHECK_ONLY" -eq 1 ]]; then
  FAIL=0
  for spec in \
    "$JCARDSIM_JAR|$JCARDSIM_SHA256" \
    "$JUNIT_JAR_PATH|$JUNIT_SHA256" \
    "$HAMCREST_JAR_PATH|$HAMCREST_SHA256"; do
    jar="${spec%%|*}"
    sha="${spec##*|}"
    if verify_jar "$jar" "$sha" 2>/dev/null; then
      echo "[OK]   $(basename "$jar") (SHA-256 verified)"
    else
      echo "[MISS] $(basename "$jar")"
      FAIL=1
    fi
  done
  exit "$FAIL"
fi

mkdir -p "$DEPS_DIR"
fetch_if_needed "$JCARDSIM_JAR" "$JCARDSIM_URL" "$JCARDSIM_SHA256"
fetch_if_needed "$JUNIT_JAR_PATH" "$JUNIT_URL" "$JUNIT_SHA256"
fetch_if_needed "$HAMCREST_JAR_PATH" "$HAMCREST_URL" "$HAMCREST_SHA256"

(cd "$DEPS_DIR" && sha256sum jcardsim-3.0.5.9.jar junit-4.13.2.jar hamcrest-core-1.3.jar > "$MANIFEST")
echo "[fetch_jcardsim] All 3 JARs verified in $DEPS_DIR (manifest: $MANIFEST)"
