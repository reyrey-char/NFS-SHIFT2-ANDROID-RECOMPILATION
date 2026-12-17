# NFS SHIFT 2 PC → Android (ARM64)

An experimental research project to investigate a native Android port of **Need for Speed: Shift 2 Unleashed (PC)**.

> **Status: Android ARM64 diagnostic APK and Vulkan clear-color presentation verified on physical Mali-G615 MC6 hardware; first-pass static inspection of the supplied PC executable and seven BFF archives is also complete.** Static entrypoint analysis also mapped the main executable's activation-DLL handoff and zero-fill runtime-state region; post-initialization behavior remains unverified and blocks CPU-translation decisions. These are research/platform milestones only. There is still no x86-to-ARM64 game translation pipeline, Windows compatibility runtime, Direct3D 9 renderer port, or playable build.

## Goal

Use the **PC release as the primary game-code and asset reference**, then investigate a native Android ARM64 implementation. The target is not simply to run the Windows game in a Windows emulator. The project will evaluate whether the PC executable can be translated/recompiled or whether selected engine systems must be replaced with Android-native implementations.

## Current PC-version facts

The supplied `SHIFT2U.exe` has now been confirmed as **PE32 / Intel x86** (SHA-256 `64ac584c0e19e9d6460e72d6d4d29b1747955ea972954429a8a473a7111d2724`). Its static imports include PhysXLoader, Bink, XInput, DirectInput, and D3DX9; the D3D9 import table exposes only `D3DPERF_EndEvent`, so the renderer call surface may require dynamic-resolution analysis. FMOD Ex 4.32.04 source-path strings are present. This is a first-pass inventory, not a complete runtime dependency graph: the exact edition/patch and full installation directory have not been established. Public reference: [PCGamingWiki](https://www.pcgamingwiki.com/wiki/Shift_2_Unleashed).

The PC asset ecosystem is also a practical advantage for offline inspection: seven supplied archives have been confirmed as the observed little-endian v3 BFF variant (` KAP`, format flag 0). All 4,120 type-2 XMem entries across those seven archives have now been decoded by the project Go decoder and compared byte-for-byte with an independent OpenAssetTools reference (6,391 blocks; zero failures). Other BFF variants and compression types remain unverified. Other archive variants may still exist.

## Planned work

1. Obtain a lawful PC copy and keep the installer/game files outside Git.
2. Inventory the exact edition/build, executable architecture, PE imports, DLL dependencies, BFF archives, and data formats.
3. Evaluate x86-to-ARM64 static translation/recompilation options and determine which engine/runtime dependencies can be replaced.
4. Inventory Windows APIs and middleware actually used by the game: Direct3D 9, PhysX, FMOD, Bink, input, filesystem, threading, and timing.
5. Design an Android-native runtime and graphics path, investigating Direct3D 9-to-Vulkan translation versus a renderer replacement.
6. Build and test Android ARM64 components independently before attempting game integration.
7. Package only when the required implementation exists.

## Repository layout

- `.github/workflows/` — scaffold checks, Android NDK probe, Android APK build, and isolated XMem decoder tests.
- `android/native/` — Android ARM64 Vulkan probe, JNI bridge, bounded x86-32 → AArch64 translation proof, and Go XMem decoder C-shared integration.
- `app/` — Java Android diagnostic shell, restricted to ARM64; includes a bounds-checked BFF v3 reader and SAF import/decode probe.
- Gradle root files — reproducible Android application build configuration.
- `docs/` — research notes, file-format findings, compatibility matrix, and design.
- `scripts/inspect_pe.py` — local metadata-only PE executable/import inventory tool.
- `scripts/inspect_bff.py` — conservative BFF signature inventory.
- `scripts/inspect_bff_v3.py` — bounds-checked metadata parser for the observed v3 archive variant.
- `scripts/extract_bff_entry.py` — extracts type-0 stored entries with size/CRC verification or raw type-2 XMem payloads with stored-CRC verification; does not decompress XMem.
- `scripts/build_android_xmem_decoder.sh` — builds the pinned Go XMem decoder as an Android ARM64 C-shared library for the diagnostic APK.
- `scripts/test_bff_java.sh` — host-JVM tests for the Android BFF v3 reader and synthetic stored/XMem entry handling.
- `tools/xmemlzx/` — offline chunk-aware XMem/LZX validator (MIT decoder dependency; no game assets included).
- `src/` — future original project code and compatibility components.
- `tests/` — synthetic PE parser tests and future tests for project-owned code.

## Android ARM64 diagnostic builds

- The standalone NDK workflow uses Android NDK r27c and CMake to compile and link `libnfs2_android_probe.so` for `arm64-v8a`, then verifies the output is ELF64/AArch64.
- The Android APK workflow packages the native library into a diagnostic APK and checks the APK's package and ARM64 native library.
- The native probe creates an Android `VkSurfaceKHR`, queries surface capabilities and queue presentation support, creates a logical device and swapchain, acquires an image, submits a render-pass clear, and presents one dark-blue diagnostic frame.
- Physical-device verification: Mali-G615 MC6; Vulkan device API 1.3.247; logical device creation `VK_SUCCESS`; swapchain creation `VK_SUCCESS` at 1100 × 288 with five images; clear-color presentation `VK_SUCCESS` (`vkQueuePresentKHR` result 0). This verifies one frame on this device, not game rendering or lifecycle recreation.
- Latest completed NDK build: [workflow run 50035402893](https://github.com/reyrey-char/NFS-SHIFT2-ANDROID-RECOMPILATION/actions/runs/50035402893) — success; artifact: `android-arm64-ndk-probe`.
- Latest completed APK build: [workflow run 50035099069](https://github.com/reyrey-char/NFS-SHIFT2-ANDROID-RECOMPILATION/actions/runs/50035099069) — success; artifact: `nfs2-android-arm64-probe-apk` (1,025,453 bytes; expires 2027-03-17).
- The current documentation follow-up commit `ada67850` has scaffold, XMem/LZX, and NDK workflows passing; its APK workflow [50035402874](https://github.com/reyrey-char/NFS-SHIFT2-ANDROID-RECOMPILATION/actions/runs/50035402874) is building.
- Surface-size/recreation/resume handling is implemented, but still needs repeated physical-device lifecycle testing.

## CI workflow isolation

Scaffold checks, APK builds, standalone NDK builds, and XMem decoder tests use separate concurrency groups so a documentation check cannot cancel a native build and vice versa. The workflows download a GitHub API source tarball instead of using `actions/checkout`, because this repository uses SHA-256 Git object IDs and the runner checkout client previously failed on the SHA-1/SHA-256 mismatch.

## Legal / distribution boundary

Use game data from a copy you are legally entitled to use, subject to local law. This repository is for original tooling, documentation, and compatibility code; do not upload or redistribute the commercial game installer, executable, assets, activation material, or copyrighted data.

## Current limitations

The scaffold workflow validates repository documents. The Android NDK and APK workflows built the native JNI probe and Go XMem decoder as ARM64 shared libraries, linked them, and packaged both libraries; both workflows passed. The APK includes a synthetic Go decoder call through JNI. The XMem validator has been run locally against all type-2 entries in seven supplied BFF archives: 4,120 entries, 6,391 blocks, and 128,780,457 output bytes compare byte-for-byte equal between the project's Go ChunkDecoder and an independent OpenAssetTools LZX reference, with zero failures. The Go CLI also verifies each complemented BFF stored-input CRC. This proves compatibility for these seven archives only; other BFF variants, type-1 zlib/type-3 Oodle entries, physical-device execution of the synthetic XMem smoke test and new SAF BFF reader remain unverified. A first Android BFF v3 reader is now implemented and host-tested against all seven supplied archives; it supports type-0 stored entries and type-2 XMem through JNI. Host tests decode the smallest XMem entry from all seven supplied archives through the Java -> JNI -> Go path. Type-1 zlib, type-3 Oodle, physical-device execution, production streaming, and other BFF variants remain unverified. The supplied `SHIFT2U.exe` has also received a metadata-only PE pass; the supplied DLL ZIP contains only localized GDFBinary resources and `activation.x86.dll`, not the complete runtime dependency set. A tiny x86-32 → AArch64 translator now covers only `MOV EAX,imm32`, `ADD/SUB/XOR EAX,imm32`, and `RET`; host tests verify exact emitted words, and the Android probe APK attempts to execute one harmless translated sample using RW→RX memory. This is a feasibility smoke test only, not a game-code translator; its physical-device execution result remains pending. None of these workflows translates or recompiles the PC game. The exact edition/patch, complete dynamic module graph, x86 CPU requirements, Windows compatibility strategy, and renderer path remain unresolved.

## Research documents

- [Tiny x86-32 → AArch64 translation proof](docs/CPU_TRANSLATION_PROTOTYPE.md)
- [Android Go XMem decoder integration](docs/ANDROID_XMEM_DECODER_INTEGRATION.md)
- [Android BFF asset-reader prototype](docs/ANDROID_BFF_ASSET_READER.md)
- [Full XMem byte-comparison report](docs/game-build-notes/xmem-byte-comparison-all-entries.md)
- [Technical research and architecture](docs/TECHNICAL_RESEARCH.md)
- [Game input and local analysis checklist](docs/INPUT_CHECKLIST.md)
- [Local PC executable analysis tool](docs/LOCAL_PC_ANALYSIS.md)
- [Project roadmap](docs/ROADMAP.md)
- [Android platform feasibility and porting gaps](docs/ANDROID_PORTING_GAPS.md)
- [Android application shell](docs/ANDROID_APP_SHELL.md)
- [Android Vulkan architecture and GFX milestones](docs/ANDROID_VULKAN_ARCHITECTURE_PLAN.md)
- [XMem/LZX block-state investigation](docs/XMEM_LZX_BLOCK_STATE.md)
