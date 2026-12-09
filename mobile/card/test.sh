#!/usr/bin/env bash
set -euo pipefail

ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
DEPS="$ROOT/.deps"
JAVAC=${JAVAC:-javac}
JAVA=${JAVA:-java}
PYTHON=${PYTHON:-python3}
BUILD="$ROOT/build"

HOST_ONLY=0
if [[ "${1:-}" == "--host-only" ]]; then
  HOST_ONLY=1
fi

# Auto-resolve cached JARs in mobile/card/.deps/ when env vars are unset (G-05)
if [[ -z "${JCARD_SIM:-}" && -f "$DEPS/jcardsim-3.0.5.9.jar" ]]; then
  JCARD_SIM="$DEPS/jcardsim-3.0.5.9.jar"
fi
if [[ -z "${JUNIT_JAR:-}" && -f "$DEPS/junit-4.13.2.jar" ]]; then
  JUNIT_JAR="$DEPS/junit-4.13.2.jar"
fi
if [[ -z "${HAMCREST_JAR:-}" && -f "$DEPS/hamcrest-core-1.3.jar" ]]; then
  HAMCREST_JAR="$DEPS/hamcrest-core-1.3.jar"
fi

if [[ "$HOST_ONLY" -eq 0 ]]; then
  : "${JCARD_SIM:?Set JCARD_SIM or run: bash mobile/card/fetch_jcardsim.sh}"
  : "${JUNIT_JAR:?Set JUNIT_JAR or run: bash mobile/card/fetch_jcardsim.sh}"
  : "${HAMCREST_JAR:?Set HAMCREST_JAR or run: bash mobile/card/fetch_jcardsim.sh}"

  rm -rf -- "$BUILD"
  mkdir -p "$BUILD/main" "$BUILD/test"
  "$JAVAC" -source 8 -target 8 -g -cp "$JCARD_SIM" -d "$BUILD/main" \
    "$ROOT/src/main/java/research/nuclide/zoe/card/ZoeCard.java"
  "$JAVAC" -source 8 -target 8 -g -cp "$JCARD_SIM:$JUNIT_JAR:$BUILD/main" -d "$BUILD/test" \
    "$ROOT/src/test/java/research/nuclide/zoe/card/ZoeCardTest.java"
  "$JAVA" -cp "$JCARD_SIM:$JUNIT_JAR:$HAMCREST_JAR:$BUILD/main:$BUILD/test" \
    org.junit.runner.JUnitCore research.nuclide.zoe.card.ZoeCardTest
  wc -c "$ROOT/src/main/java/research/nuclide/zoe/card/ZoeCard.java" \
    "$BUILD/main/research/nuclide/zoe/card/ZoeCard.class"
fi

PYTHONDONTWRITEBYTECODE=1 "$PYTHON" -m unittest discover -s "$ROOT/host" -p 'test_*.py'
PYTHONDONTWRITEBYTECODE=1 "$PYTHON" "$ROOT/host/manifest.py" "$ROOT"
