# Android Go XMem decoder integration

## Implementation

The build pipeline is configured to compile the pinned MIT go-lzx ChunkDecoder into an Android ARM64 C-shared library using Go 1.26.12 and Android NDK 27.2.12479018 (API 24). The JNI Vulkan/CPU probe links the generated shared library and calls its C ABI; Android cross-build verification is pending.

- Build script: scripts/build_android_xmem_decoder.sh
- Go C ABI: tools/xmemlzx/cshared.go
- Stable C header: android/native/xmemlzx.h
- CMake option: NFS2_ENABLE_GO_XMEM_DECODER
- Packaged library: app/src/main/jniLibs/arm64-v8a/libxmemlzx.so (generated; not committed)
- The build sets the ELF SONAME to libxmemlzx.so and verifies it before packaging.
- APK loads libxmemlzx.so before libnfs2_android_probe.so.

## C ABI

XMemDecoderVersion returns ABI version 1.

XMemDecode accepts a raw XMem stream, output buffer/capacity, expected decoded size, and complemented BFF stored-input CRC32. It returns zero on success and a negative status on validation/decode failure. It validates pointers, input size, stored CRC, framing, aggregate block output size, and output capacity before copying decoded bytes to the caller. Output is capped at 512 MiB per call.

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

The wrapper does not retain C pointers after returning. It creates one go-lzx ChunkDecoder per entry and preserves its state across XMem chunks. The library uses the same 17-bit window and Intel/E8-disabled configuration as the validated CLI.

## Startup smoke test

The Android diagnostic app sends a fixed synthetic XMem entry through the C ABI. The expected decoded bytes are ASCII "abc". The UI reports ABI version, decode status, output length, and whether the output matches. The synthetic payload is test data, not a game asset.

## Verification boundary

- Host C-shared ABI smoke test: locally built and called from a C harness; returned "abc" successfully. The C harness also verifies stored-CRC and output-capacity rejection. CI execution is pending.
- Android ARM64 cross-build and APK packaging: CI verification pending; workflows are configured to verify the ARM64 shared object, ELF SONAME, JNI link dependency, and both native libraries in the APK.
- Physical Android execution: pending. The app must be launched on a physical ARM64 device and the UI must report the synthetic XMem decode as PASS.
- Real BFF asset loading, caching, streaming, and game integration: not implemented.

This is a diagnostic integration path, not yet a production asset pipeline. Measure binary size, startup cost, peak memory, and decode throughput before adopting it for in-game streaming.
