# Android platform feasibility and porting gaps

**Status: partial proof-of-concept scaffold added; CI result not yet verified.** This document prevents confusing a Linux ARM64 build with an Android build.

## Verified SDK platform scope

The current official ReXGlue documentation lists build presets for:
- Windows x86-64 and ARM64
- Linux x86-64 and ARM64
- macOS x86-64 and ARM64

It does **not** list an Android preset. The Linux ARM64 preset is not interchangeable with Android NDK/Bionic. A successful Linux ARM64 build would only prove that some code can be built for a Linux ARM64 host.

Official references:
- https://docs.rexglue.com/
- https://docs.rexglue.com/getting-started/
- https://docs.rexglue.com/reference/cmake/

## Android NDK proof-of-concept

A deliberately small native library has been added under `android/native/`. The workflow `.github/workflows/android-ndk-probe.yml` is configured to:
- install Android NDK r27c (version `27.2.12479018`);
- configure CMake for `arm64-v8a` and Android API 24;
- compile and link a harmless C++ shared library;
- verify that the output is ELF64/AArch64 and upload it as a CI artifact.

This checks the Android NDK compiler and linker path only. It does **not** create an APK, launch code on a device, test Vulkan, compile ReXGlue, or contain any Need for Speed game code. The workflow must complete successfully before this milestone can be marked verified.

## Work required before claiming Android support

### A. Toolchain and build system
- [x] Add a minimal Android NDK/CMake arm64-v8a compile/link probe (CI result pending).
- [ ] Verify the probe workflow succeeds.
- [ ] Identify all ReXGlue dependencies and whether they can be built with the Android NDK.
- [ ] Audit use of Linux-only APIs, glibc, dynamic loading, filesystem paths, sockets, threads, and synchronization.
- [ ] Replace or abstract incompatible host APIs using Android/Bionic-compatible implementations.
- [ ] Prove a minimal SDK/runtime target can compile and link for arm64-v8a.

### B. Runtime and process model
- [ ] Determine whether the host runtime assumes desktop process behavior, signals, memory mapping, executable permissions, or unrestricted file access.
- [ ] Define Android app lifecycle integration (pause, resume, focus loss, shutdown).
- [ ] Define asset delivery and user-provided game-data paths without bundling copyrighted files.
- [ ] Validate guest memory mapping and address translation on Android devices.

### C. Graphics
- [ ] Confirm the Xenos GPU backend can be built for Android.
- [ ] Audit Vulkan extensions/features and shader toolchain dependencies.
- [ ] Define surface creation/recreation through Android NativeActivity or an Android application shell.
- [ ] Test render-target, EDRAM emulation/resolve, texture formats, shaders, and synchronization on target mobile GPUs.

### D. Audio and input
- [ ] Select an Android audio output backend and verify any Xbox 360 audio codec paths needed by the title.
- [ ] Map controller input through Android gamepad APIs.
- [ ] Design optional touch controls and UI scaling.
- [ ] Handle audio focus, Bluetooth controller disconnects, and app lifecycle changes.

### E. Packaging and validation
- [ ] Build native libraries for arm64-v8a.
- [ ] Package an Android app shell with required native libraries and permissions.
- [ ] Test on real ARM64 devices and multiple GPU vendors.
- [ ] Record minimum Android API level, CPU ISA requirements, Vulkan feature requirements, memory use, and known limitations.

## Feasibility gates

Before a full Android game build is claimed, the project must:
1. compile and link the required runtime dependencies with the Android NDK;
2. load and execute a harmless test module in the intended process model;
3. create a Vulkan surface and render a test frame;
4. handle app pause/resume and input/audio initialization.

Only after these gates pass should the project add a full Android APK workflow. The current probe is an initial compiler/linker check, not completion of these gates.

## Current conclusion

ReXGlue is a promising Xbox 360 PowerPC/XEX recompilation candidate, but its documented ARM64 Linux preset is not Android support. Android is a distinct engineering port involving Bionic/NDK, lifecycle, graphics surface, audio, input, storage, and packaging. No game-specific compatibility or performance claim can be made before the Shift 2 executable is legally obtained and analyzed.
