# Android platform feasibility and porting gaps — PC source target

**Status: Android ARM64 diagnostic APK and one Vulkan clear-color presentation are verified on physical Mali-G615 MC6 hardware; game-runtime support remains unverified.** The primary game source is the PC release. This document separates Android platform proof from game compatibility work.

## Known PC-side requirements to verify

Public technical documentation reports a 32-bit x86 Windows executable, Direct3D 9.0c, PhysX, FMOD 4.32, and Bink Video for Shift 2. Verify these details against the exact local PC build before selecting libraries or writing shims:
https://www.pcgamingwiki.com/wiki/Shift_2_Unleashed

## Android NDK proof-of-concept

A deliberately small native library under `android/native/`:
- builds with Android NDK r27c and CMake for `arm64-v8a`;
- links the Android Vulkan loader;
- creates an Android `VkSurfaceKHR` from the `SurfaceView`;
- queries surface capabilities, formats, present modes, and graphics/present queue-family support;
- creates a logical device with `VK_KHR_swapchain`, retrieves graphics/present queues, and creates a surface-compatible swapchain;
- acquires a swapchain image, submits a clear-color render pass, and presents one diagnostic frame.

Physical-device verification on Mali-G615 MC6 (Vulkan device API 1.3.247): logical-device creation returned `VK_SUCCESS`, swapchain creation returned `VK_SUCCESS` at 1100 × 288 with five images, and `vkQueuePresentKHR` returned `VK_SUCCESS` (0). The dark-blue clear-color frame was visible. This proves one presentation on this device only; it does not prove game rendering or repeated lifecycle stability.

The standalone NDK workflow verifies the ARM64 ELF output. A separate workflow packages it into a diagnostic APK. Neither workflow compiles game code, translates x86 instructions, provides Windows APIs, or ports Direct3D 9.

## Work required before claiming an Android PC-game port

### A. Executable and CPU strategy
- [x] Inspect the supplied `SHIFT2U.exe` PE32 headers, x86 machine type, entry point, sections/permissions, normal imports, exports, relocation metadata, and TLS callbacks; see [static inventory](game-build-notes/shift2u-static-inventory.md).
- [ ] Inventory the complete installation's PE modules and resolve actual dynamically loaded DLLs; the supplied DLL bundle is incomplete.
- [x] Statically inspect the supplied PE entrypoints and identify the main EXE/activation DLL runtime-protection stubs and XTEA-family transform pattern.
- [x] Trace the static activation handoff and identify the zero-fill runtime-state region consumed by the main EXE's transform stub.
- [ ] Establish the exact authorized PC runtime/build and document post-initialization module/API behavior at a high level; do not bypass activation or store secrets/decrypted commercial code.
- [ ] Analyze the recovered game code's control flow, x87/SSE use, exception behavior, and indirect branches.
- [x] Implement a bounded x86-32 → AArch64 translator proof of concept for MOV/ADD/SUB/XOR immediate operations and RET; host unit tests verify exact AArch64 instruction words.
- [ ] Verify generated-code execution on physical Android ARM64 hardware; the diagnostic APK now runs a harmless fixed sample.
- [ ] Evaluate production x86-to-ARM64 translation/recompilation on an authorized representative game-code sample.
- [ ] Audit x87/SSE, exception, callback, indirect-branch, and multithreading requirements.
- [ ] Define Windows API compatibility or subsystem replacement strategy.
- [x] Integrate a tiny translated-code smoke test into the Android ARM64 diagnostic app; CI builds and packages the app, but device execution is still pending.
- [ ] Verify the smoke-test result on a physical Android ARM64 device.

### B. Windows runtime and middleware
- [ ] Inventory Win32 APIs imported and dynamically resolved.
- [ ] Audit filesystem, registry, memory mapping, thread, synchronization, timer, and process assumptions.
- [ ] Identify exact PhysX version and ABI; determine whether physics can be replaced or adapted.
- [ ] Inventory FMOD 4.32 calls, codecs, soundbanks, and audio threading.
- [ ] Identify Bink video use and a practical Android playback/skip strategy.
- [ ] Check all third-party licensing and redistribution constraints before integration.

### C. Graphics
- [x] Add a native Vulkan loader/instance/physical-device/graphics-queue diagnostic probe.
- [x] Run the Vulkan diagnostic on a physical Mali-G615 MC6 Android device and record GPU/driver output.
- [ ] Inventory the game's Direct3D 9.0c API and shader model 3.0 usage.
- [ ] Evaluate an Android-compatible D3D9-to-Vulkan translation path.
- [ ] If translation is unsuitable, define the renderer replacement boundary.
- [x] Create an Android surface and present a clear-color test frame on physical hardware.
- [ ] Test render-target formats, depth/stencil, shader behavior, synchronization, and lifecycle.
- [ ] Stress-test surface resize, destroy/recreate, and Activity pause/resume cycles on physical Android hardware.

### D. Assets, audio, and input
- [x] Validate seven supplied PC BFF archives as the observed v3 little-endian metadata variant; check 4,120 XMem entries, 6,391 blocks, declared sizes, and stored CRCs.
- [x] Build reproducible metadata-only BFF inventory and raw-entry extraction tools.
- [x] Extract type-0 stored entries and raw type-2 XMem entries with complemented stored-CRC and size checks.
- [x] Compare all 4,120 XMem entries / 6,391 blocks from seven supplied BFF archives byte-for-byte between the Go decoder and independent OpenAssetTools reference.
- [x] Implement bounded type-1 zlib decoding in the Android BFF reader and cover valid, empty, malformed, truncated, size-mismatch, bad-Adler32, and trailing-data streams with synthetic host tests. The seven supplied archive inventories contain stored/XMem entries; no real type-1 sample has yet been verified. Type-3 Oodle decoding and a complete installation inventory remain pending.
- [ ] Select Android audio output and adapt/replace FMOD-dependent systems.
- [ ] Map controller input through Android gamepad APIs.
- [ ] Design optional touch controls and UI scaling.
- [ ] Handle audio focus, controller disconnects, and app pause/resume.

### E. Packaging and validation
- [x] Build native libraries for arm64-v8a in CI.
- [x] Package a diagnostic Android app shell in CI.
- [x] Install and run the diagnostic APK on a physical Android device (Mali-G615 MC6).
- [x] Build and link the Go XMem decoder as an Android ARM64 C-shared library; JNI synthetic XMem/LZX sample is included, and Android NDK + APK CI both pass.
- [ ] Verify the Go C-shared decode result on a physical Android device; measure library size, startup cost, peak memory, and throughput.
- [x] Implement the first Android BFF v3 asset-reader path in the diagnostic app: SAF file import, bounds-checked metadata parsing, type-0 reads, type-1 zlib decode (with a 16 MiB diagnostic selection cap), type-2 Go XMem JNI decode, complemented stored-CRC validation, and a bounded 64 MiB decoded-entry LRU cache. Synthetic host tests cover zlib edge cases; the UI reports and decodes the smallest bounded zlib entry when present. Host JVM tests pass against all seven supplied archives; the smallest XMem entry in each archive also decodes end-to-end through Java -> JNI -> Go C-shared. No type-1 entries were found in the supplied archive inventory.
- [ ] Verify SAF import and real BFF XMem decode on a physical Android device; profile memory and decode throughput.
- [ ] Extend the prototype to production asset streaming, async resource lifetime, real type-1 archive validation, additional BFF variants, and type-3 Oodle decoding.
- [ ] Package only original project code and legally distributable dependencies.
- [ ] Test on real ARM64 devices and multiple GPU vendors.
- [ ] Record minimum Android API, CPU ISA, Vulkan requirements, memory use, and limitations.

## Feasibility gates

Before a full Android game build is claimed:
1. the exact PE executable and dependency graph are understood;
2. a CPU translation/recompilation approach executes a representative test on Android ARM64;
3. Windows and middleware dependencies have a credible Android implementation/replacement plan;
4. a Vulkan surface test frame is presented on a physical device;
5. the game's D3D9 and asset-loading paths are understood well enough to begin integration.

## Current conclusion

The PC version is now the primary source target. Static inspection confirms the supplied main executable is PE32/x86, identifies a partial static import list, and maps a protection/activation handoff to a zero-fill runtime-state region; runtime values and exact activation behavior remain unknown. The complete dynamic dependency graph and exact game build remain unresolved. All 4,120 type-2 XMem entries in seven supplied BFF archives now pass byte-for-byte comparison between the Go decoder and an independent OpenAssetTools reference (6,391 blocks; zero failures). Type-1 zlib is implemented and synthetically tested in the Android reader, but no real type-1 entry was found in the seven supplied archive inventories; type-3 Oodle entries and other archive variants remain unverified. The Android NDK/Vulkan probe has verified one physical-device presentation path, and the diagnostic app now has a host-tested BFF v3 reader connected to the Go XMem JNI decoder. The SAF import/decode path has not yet been exercised on a physical Android device; it remains a diagnostic asset-reader prototype, not a production game asset pipeline or game port.
