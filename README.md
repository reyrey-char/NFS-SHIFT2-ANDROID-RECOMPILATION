# NFS SHIFT 2 Xbox 360 → Android (ARM64)

An experimental research project to investigate a native Android port of **Need for Speed: Shift 2 Unleashed (Xbox 360)**.

> **Status: research scaffold + CI-verified Android ARM64 diagnostic builds; real-device Vulkan behavior is not yet verified.** This repository does not yet contain the game executable, game assets, a PowerPC recompiler pipeline, an Xbox 360 compatibility runtime, or a game renderer. No playable build is claimed.

## Goal

Research whether the Xbox 360 version can be brought to Android ARM64 through static recompilation and compatibility-layer work, rather than running the game inside an Xbox 360 emulator.

## Planned work

1. Document and inspect legally obtained Xbox 360 game files locally. Do not commit ISO files, copyrighted game assets, keys, or firmware to this repository.
2. Identify the executable format, CPU code, imports, and required system libraries.
3. Evaluate a PowerPC-to-C/C++ recompilation workflow and its limitations.
4. Design the Xbox 360 API/runtime compatibility layer required by the title.
5. Investigate graphics translation to a suitable Android graphics API (likely Vulkan), plus audio, input, storage, and threading.
6. Build and test native Android ARM64 components.
7. Package only when the required implementation exists.

## Repository layout

- `.github/workflows/` — scaffold checks, Android NDK probe, and Android APK build CI.
- `android/native/` — minimal CMake native compile/link probe and JNI bridge.
- `app/` — Java Android diagnostic shell, restricted to ARM64.
- Gradle root files — reproducible Android application build configuration.
- `docs/` — research notes, file-format findings, compatibility matrix, and design.
- `scripts/` — future reproducible inspection and build helpers.
- `src/` — future original project code and compatibility components.
- `tests/` — future tests for project-owned code.

## Android ARM64 diagnostic builds

- The standalone NDK workflow uses Android NDK r27c and CMake to compile and link `libnfs2_android_probe.so` for `arm64-v8a`, then verifies the output is ELF64/AArch64.
- The Android APK workflow packages the native library into a diagnostic APK and checks the APK's package and ARM64 native library.
- The native probe queries the Android Vulkan loader version, creates a minimal Vulkan instance, enumerates physical devices, reports GPU vendor/device/API/driver information, and checks for a graphics queue family.
- The Java activity displays the native Vulkan report. It does not create an Android surface or swapchain and does not render a frame.
- Latest confirmed NDK run: [workflow run 49551281693](https://github.com/reyrey-char/NFS-SHIFT2-ANDROID-RECOMPILATION/actions/runs/49551281693) — success; artifact: `android-arm64-ndk-probe`.
- Confirmed APK build: [workflow run 49550704717](https://github.com/reyrey-char/NFS-SHIFT2-ANDROID-RECOMPILATION/actions/runs/49550704717) — success; artifact: `nfs2-android-arm64-probe-apk`.
- The APK and native library still need to be installed/run on a physical Android device. CI compilation alone does not verify the device's Vulkan driver or presentation path.

## CI workflow isolation

Scaffold checks, APK builds, and standalone NDK builds use separate concurrency groups so a documentation check cannot cancel a native build and vice versa. The workflows download a GitHub API source tarball instead of using `actions/checkout`, because this repository uses SHA-256 Git object IDs and the runner checkout client previously failed on the SHA-1/SHA-256 mismatch.

## Legal / distribution boundary

Use game data dumped from a copy you are legally entitled to use, subject to local law. This repository is for original tooling, documentation, and compatibility code; do not upload or redistribute the commercial game ISO, executable, assets, console keys, or firmware.

## Current limitations

The scaffold workflow validates repository documents. The Android NDK workflow attempts a minimal ARM64 shared-library compile/link check. Neither workflow is a game recompilation or Android APK build. A real game build requires the executable format, toolchain, runtime architecture, and source layout to be established.

## Research documents

- [Technical research and architecture](docs/TECHNICAL_RESEARCH.md)
- [Game input and local analysis checklist](docs/INPUT_CHECKLIST.md)
- [Project roadmap](docs/ROADMAP.md)
- [Android platform feasibility and porting gaps](docs/ANDROID_PORTING_GAPS.md)
- [Android application shell](docs/ANDROID_APP_SHELL.md)
- [Android Vulkan architecture and GFX milestones](docs/ANDROID_VULKAN_ARCHITECTURE_PLAN.md)
