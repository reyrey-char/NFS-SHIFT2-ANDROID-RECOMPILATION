# Android Go XMem decoder integration

## Implementation

The build pipeline is configured to compile the pinned MIT go-lzx ChunkDecoder into an Android ARM64 C-shared library using Go 1.26.12 and Android NDK 27.2.12479018 (API 24). The JNI Vulkan/CPU probe links the generated shared library and calls its C ABI. The diagnostic app now also exposes a Storage Access Framework BFF picker and passes selected type-2 entries from the Java BFF v3 reader through JNI to this decoder.

- Build script: scripts/build_android_xmem_decoder.sh
- Go C ABI: tools/xmemlzx/cshared.go
- Stable C header: android/native/xmemlzx.h
- CMake option: NFS2_ENABLE_GO_XMEM_DECODER
- Packaged library: app/src/main/jniLibs/arm64-v8a/libxmemlzx.so (generated; not committed)
- The build sets the ELF SONAME to libxmemlzx.so and verifies it before packaging.
- APK loads libxmemlzx.so before libnfs2_android_probe.so.

## C ABI

XMemDecoderVersion returns ABI version 1.

XMemDecode accepts a raw XMem stream, output buffer/capacity, expected decoded size, and complemented BFF stored-input CRC32. It returns zero on success and a negative status on validation/decode failure. It validates pointers, input size (512 MiB maximum), stored CRC, framing, aggregate block output size, and output capacity before copying decoded bytes to the caller. Input and output are each capped at 512 MiB per call; recovered internal panics return status -10 with output length reset.

| Status | Meaning |
|---:|---|
| 0 | Decoded successfully |
| -1 | Invalid/null pointer or empty input |
| -2 | Input too large, output size invalid/too large, or output buffer too small |
| -3 | Stored compressed-input CRC mismatch |
| -4 | Malformed XMem framing |
| -5 | Declared output-size overflow |
| -6 | Sum of block output sizes differs from expected size |
| -7 | LZX decoder initialization failed |
| -8 | LZX block decode failed or produced an unexpected block length |
| -9 | Final decoded output length mismatch |
| -10 | Recovered internal decoder panic |

The wrapper does not retain C pointers after returning. It creates one go-lzx ChunkDecoder per entry and preserves its state across XMem chunks. The library uses the same 17-bit window and Intel/E8-disabled configuration as the validated CLI.

## Startup smoke test

The Android diagnostic app sends a fixed synthetic XMem entry through the C ABI. The expected decoded bytes are ASCII "abc". The UI reports ABI version, decode status, output length, and whether the output matches. The synthetic payload is test data, not a game asset.

## Verification boundary

- The original C-shared ABI smoke test passed locally and in CI. This batch expands the C harness to check stored-CRC, output-capacity, declared-size, malformed-framing, and null-input rejection; the expanded run is pending CI. A separate local host test decoded a real 234-byte XMem entry extracted from Alpental.bff through the C ABI.
- Android ARM64 cross-build and APK packaging: passed on the previous batch. CI verified the ARM64 shared object, ELF SONAME, JNI DT_NEEDED dependency, and both native libraries inside the APK. The current batch adds a host build of the same JNI wrapper to the XMem workflow; its CI result is pending.
- Physical Android execution: pending. The app must be launched on a physical ARM64 device; the SAF picker must open a BFF archive and report a real type-2 entry decode as PASS.
- Android BFF v3 reader prototype: implemented in Java and connected to the Go C ABI through JNI. It reads type-0 entries and decodes type-2 entries, validates complemented stored CRCs, and has a bounded 64 MiB decoded-entry LRU cache. Host JVM tests parse all seven supplied archives and exercise the complete Java -> JNI -> Go decode path for the smallest XMem entry in each archive. SAF picker and native decode have not yet been verified on a physical Android device; type-1 zlib/type-3 Oodle, streaming, and game integration remain unimplemented.

This is a diagnostic integration path, not yet a production asset pipeline. Measure binary size, startup cost, peak memory, and decode throughput before adopting it for in-game streaming.
