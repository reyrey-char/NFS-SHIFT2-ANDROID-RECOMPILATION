# Android platform feasibility and porting gaps — PC source target

**Status: Android ARM64 NDK library and diagnostic APK builds are CI-verified; physical-device execution and game-runtime support remain unverified.** The primary game source is the PC release. This document separates Android platform proof from game compatibility work.

## Known PC-side requirements to verify

Public technical documentation reports a 32-bit x86 Windows executable, Direct3D 9.0c, PhysX, FMOD 4.32, and Bink Video for Shift 2. Verify these details against the exact local PC build before selecting libraries or writing shims:
https://www.pcgamingwiki.com/wiki/Shift_2_Unleashed

## Android NDK proof-of-concept

A deliberately small native library under `android/native/`:
- builds with Android NDK r27c and CMake for `arm64-v8a`;
- links the Android Vulkan loader;
- checks and enables `VK_KHR_surface` plus `VK_KHR_android_surface` when both are available;
- creates a minimal Vulkan instance and enumerates physical devices;
- reports GPU/API/driver details and per-device `VK_KHR_swapchain` availability;
- checks for a graphics queue family.

This is extension discovery only; it does not create an Android surface, query present support, create a logical device/swapchain, or present a frame.

The standalone NDK workflow verifies the ARM64 ELF output. A separate workflow packages it into a diagnostic APK. Neither workflow compiles game code, translates x86 instructions, provides Windows APIs, or ports Direct3D 9.

## Work required before claiming an Android PC-game port

### A. Executable and CPU strategy
- [ ] Inspect PE32 executable headers, machine type, entry point, sections, imports, relocations, and loaded DLLs.
- [ ] Evaluate x86-to-ARM64 translation/recompilation on a representative code sample.
- [ ] Audit x87/SSE, exception, callback, indirect-branch, and multithreading requirements.
- [ ] Define Windows API compatibility or subsystem replacement strategy.
- [ ] Prove a harmless translated test module can compile, link, and execute on Android ARM64.

### B. Windows runtime and middleware
- [ ] Inventory Win32 APIs imported and dynamically resolved.
- [ ] Audit filesystem, registry, memory mapping, thread, synchronization, timer, and process assumptions.
- [ ] Identify exact PhysX version and ABI; determine whether physics can be replaced or adapted.
- [ ] Inventory FMOD 4.32 calls, codecs, soundbanks, and audio threading.
- [ ] Identify Bink video use and a practical Android playback/skip strategy.
- [ ] Check all third-party licensing and redistribution constraints before integration.

### C. Graphics
- [x] Add a native Vulkan loader/instance/physical-device/graphics-queue diagnostic probe.
- [ ] Run the Vulkan diagnostic on physical Android devices and record GPU/driver output.
- [ ] Inventory the game's Direct3D 9.0c API and shader model 3.0 usage.
- [ ] Evaluate an Android-compatible D3D9-to-Vulkan translation path.
- [ ] If translation is unsuitable, define the renderer replacement boundary.
- [ ] Create an Android surface and present a test frame.
- [ ] Test render-target formats, depth/stencil, shader behavior, synchronization, and lifecycle.

### D. Assets, audio, and input
- [ ] Inventory PC BFF archives and confirm the exact format variants.
- [ ] Build reproducible metadata-only asset inventory tools.
- [ ] Select Android audio output and adapt/replace FMOD-dependent systems.
- [ ] Map controller input through Android gamepad APIs.
- [ ] Design optional touch controls and UI scaling.
- [ ] Handle audio focus, controller disconnects, and app pause/resume.

### E. Packaging and validation
- [x] Build native libraries for arm64-v8a in CI.
- [x] Package a diagnostic Android app shell in CI.
- [ ] Install and run the diagnostic APK on a physical Android device.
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

The PC version is now the primary source target. It avoids Xbox 360-specific PowerPC/XEX and Xenos work, but it introduces a 32-bit x86-to-ARM64 execution problem and Windows/Direct3D 9 compatibility work. The Android NDK/Vulkan probe is a useful foundation only; it is not a game port.
