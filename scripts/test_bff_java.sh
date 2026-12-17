#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BUILD_DIR="$(mktemp -d)"
trap 'rm -rf "$BUILD_DIR"' EXIT
javac -Xlint:all -Werror -d "$BUILD_DIR" \
  "$ROOT/app/src/main/java/org/nfs2/probe/BffArchive.java" \
  "$ROOT/tests/java/org/nfs2/probe/BffArchiveHostTest.java"
java -ea -cp "$BUILD_DIR" org.nfs2.probe.BffArchiveHostTest "$@"
