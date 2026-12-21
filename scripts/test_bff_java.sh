#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BUILD_DIR="$(mktemp -d)"
trap 'rm -rf "$BUILD_DIR"' EXIT
javac -Xlint:all -Werror -d "$BUILD_DIR" \
  "$ROOT/app/src/main/java/org/nfs2/probe/BffArchive.java" \
  "$ROOT/tests/java/org/nfs2/probe/MainActivity.java" \
  "$ROOT/tests/java/org/nfs2/probe/BffArchiveHostTest.java" \
  "$ROOT/app/src/main/java/org/nfs2/probe/Iso9660Reader.java" \
  "$ROOT/tests/java/android/os/ParcelFileDescriptor.java" \
  "$ROOT/tests/java/org/nfs2/probe/Iso9660ReaderHostTest.java"
JAVA_ARGS=()
if [[ -n "${NFS2_HOST_XMEM_LIB:-}" && -n "${NFS2_HOST_JNI_LIB:-}" ]]; then
  JAVA_ARGS+=("-Dnfs2.xmem.library=$NFS2_HOST_XMEM_LIB")
  JAVA_ARGS+=("-Dnfs2.jni.library=$NFS2_HOST_JNI_LIB")
fi
java "${JAVA_ARGS[@]}" -ea -cp "$BUILD_DIR" org.nfs2.probe.BffArchiveHostTest "$@"
java -ea -cp "$BUILD_DIR" org.nfs2.probe.Iso9660ReaderHostTest
