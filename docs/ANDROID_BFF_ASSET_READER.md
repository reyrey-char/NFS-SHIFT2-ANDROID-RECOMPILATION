# Android BFF v3 asset-reader prototype

## Scope

The diagnostic Android app can import a local BFF archive through the Storage Access Framework, validate the observed BFF v3 little-endian metadata variant (format flag 0), and decode one small type-2 XMem entry through the Go ARM64 C-shared library and JNI. This is a first runtime asset-reader integration, not a complete production asset pipeline.

## Runtime path

1. The user chooses a local file with Android ACTION_OPEN_DOCUMENT.
2. The app copies the selected stream into its private cache (maximum archive size 1 GiB); it does not request broad storage permissions.
3. BffArchive parses the header, index, name-reference table, entry names, payload bounds, and payload overlap ranges.
4. The app selects the smallest non-empty type-2 XMem entry to keep the diagnostic allocation small.
5. BffArchive.readEntry verifies the complemented IEEE CRC32 over the complete stored payload, then invokes MainActivity.nativeDecodeXMem.
6. JNI checks request bounds and calls the Go C ABI. The app reports the archive entry count, compression counts, entry name, stored CRC, decoded size, and decoded-output CRC.
7. The archive is closed and the temporary cache file is deleted after the diagnostic read.

## Implemented behavior

- BFF signature " KAP", version 3, little-endian, flag 0.
- Bounds checks for the header, index-size formula, names region, name references, payload ranges, and overlapping payloads.
- Compression types 0 (stored) and 2 (XMem) are readable; type 1 (zlib) and type 3 (Oodle) are explicitly unsupported.
- Stored CRC is the one's complement of IEEE CRC32 over the stored entry bytes.
- Per-entry input/output safety limit: 512 MiB.
- Decoded-entry LRU cache: 64 MiB maximum, 16 MiB maximum per cached entry. Returned arrays are copied so callers cannot mutate cached data.
- Cache and file handles are cleared/closed with the archive lifecycle.

## Verification

- Host JVM synthetic tests: stored entry read, cache isolation/clear/close, injected XMem decoder bridge, CRC rejection, unsupported compression, and malformed signature.
- Host JVM real-archive tests: all seven supplied BFF files parsed successfully; type-0 entries were read and CRC-checked; the smallest type-2 entry in each archive passed payload/metadata validation through the decoder callback.
- Host Go C-shared ABI: a real 234-byte type-2 entry from Alpental.bff decoded successfully to its declared 321-byte output through the C ABI; this is separate from the Java host parser test.
- Android CI: the APK workflow runs host JVM parser tests; the XMem workflow builds the host Go C-shared library and the same JNI source used by Android, then runs Java -> JNI -> Go synthetic decode and CRC-error tests. The new combined commit's CI result is pending.
- Physical Android device: SAF import and real BFF XMem decode remain unverified.

## Not yet implemented

- Streaming large assets without whole-entry Java byte arrays.
- Persistent archive/index cache across app sessions.
- Type-1 zlib and type-3 Oodle.
- BFF variants other than the observed v3 flag-0 layout.
- Asset-specific consumers (textures, meshes, audio, shaders), GPU upload, audio playback, or game-engine integration.
- Performance profiling on physical ARM64 hardware.
