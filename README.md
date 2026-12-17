# NFS SHIFT 2 PC → Android (ARM64)

An experimental research project to investigate a native Android port of **Need for Speed: Shift 2 Unleashed (PC)**.

> **Status: Android ARM64 diagnostic APK and Vulkan clear-color presentation verified on physical Mali-G615 MC6 hardware.** This is a platform milestone only; the PC game executable and assets have not yet been analyzed, and there is no x86-to-ARM64 game translation pipeline, Windows compatibility runtime, Direct3D 9 renderer port, or playable build.

## Goal

Use the **PC release as the primary game-code and asset reference**, then investigate a native Android ARM64 implementation. The target is not simply to run the Windows game in a Windows emulator. The project will evaluate whether the PC executable can be translated/recompiled or whether selected engine systems must be replaced with Android-native implementations.

## Current PC-version facts

Public technical documentation identifies the Windows executable as **32-bit x86**, the graphics API as **Direct3D 9.0c**, and middleware including **PhysX**, **FMOD 4.32**, and **Bink Video**. These are initial research leads and must be verified against the exact legally obtained PC build before implementation. See [PCGamingWiki](https://www.pcgamingwiki.com/wiki/Shift_2_Unleashed).

The PC asset ecosystem is also a practical advantage for offline inspection: game archives use BFF containers. A public QuickBMS script supports Shift 1 and Shift 2 BFF archives and identifies the `PAK ` signature with automatic endianness handling; platform-specific byte order still needs verification against the exact PC build. This does not mean the PC executable or engine is easy to port.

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
- `android/native/` — minimal CMake native compile/link probe and JNI bridge.
- `app/` — Java Android diagnostic shell, restricted to ARM64.
- Gradle root files — reproducible Android application build configuration.
- `docs/` — research notes, file-format findings, compatibility matrix, and design.
- `scripts/inspect_pe.py` — local metadata-only PE executable/import inventory tool.
- `scripts/inspect_bff.py` — local BFF signature inventory; does not parse or extract archive contents.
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

The scaffold workflow validates repository documents. The Android NDK workflow validates a minimal ARM64 shared-library compile/link path, and the APK workflow packages the diagnostic shell. The XMem validator has also been run locally against the proprietary Alpental and Cobra samples. Both decoded outputs compare byte-for-byte equal to an independently built OpenAssetTools LZX reference; the original samples and decoded assets remain outside Git and CI. None of these workflows analyzes or recompiles the PC game. The exact PC build, PE imports, middleware dependencies, CPU translation strategy, and renderer path remain unknown until the game files are inspected locally.

## Research documents

- [Technical research and architecture](docs/TECHNICAL_RESEARCH.md)
- [Game input and local analysis checklist](docs/INPUT_CHECKLIST.md)
- [Local PC executable analysis tool](docs/LOCAL_PC_ANALYSIS.md)
- [Project roadmap](docs/ROADMAP.md)
- [Android platform feasibility and porting gaps](docs/ANDROID_PORTING_GAPS.md)
- [Android application shell](docs/ANDROID_APP_SHELL.md)
- [Android Vulkan architecture and GFX milestones](docs/ANDROID_VULKAN_ARCHITECTURE_PLAN.md)
- [XMem/LZX block-state investigation](docs/XMEM_LZX_BLOCK_STATE.md)
