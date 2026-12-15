# Android Vulkan Architecture Plan for NFS Shift 2

## Purpose

This document translates the GTA V Android library observations into a conservative implementation plan for the NFS Shift 2 Xbox 360 recompilation project. GTA V binaries are reference material only; they are not runtime dependencies.

## Three distinct graphics components

1. **Game renderer / graphics backend** — the game's own code that creates resources, pipelines, command buffers, submits work, and presents frames.
2. **Android Vulkan loader** — the platform-provided `libvulkan.so`. It exposes Vulkan entry points and dispatches calls to the appropriate implementation.
3. **GPU Vulkan driver** — supplied by the device's GPU vendor and integrated into the Android system image. It performs hardware-specific work.

Do not confuse a game's Vulkan wrapper or a compatibility library with the actual GPU driver. Do not package or replace Android's system Vulkan loader or vendor driver with a library extracted from GTA V.

## Interpreting the GTA V archive conservatively

- Vulkan symbols in `libgtav.so` and `libgt61.so` are evidence of Vulkan API usage, not proof of the exact renderer architecture or a reusable renderer.
- `libfzvulkan.so` remains a candidate game-side Vulkan integration, dispatch, or helper library. Its precise role is not established without ELF dependency and symbol-table analysis.
- `libd4ext.so` contains strings that suggest compatibility/shader handling. Treat these as investigation leads, not verified behavior or proven performance optimizations.
- Hook libraries may intercept loading, allocation, or file access. They should not be transplanted into NFS Shift 2 without a demonstrated need and a complete compatibility review.

## Proposed NFS Android graphics milestones

### GFX-0 — Runtime capability probe

Use the Android NDK Vulkan headers and link against the platform Vulkan library. At runtime:

- Check that Vulkan is available; do not rely only on Android package feature flags.
- Call `vkEnumerateInstanceVersion` where available and choose an API version no higher than the device reports.
- Enumerate instance extensions and layers.
- Create a minimal Vulkan instance.
- Enumerate physical devices; if none are returned, report Vulkan unavailable.
- Query `VkPhysicalDeviceProperties`, `VkPhysicalDeviceFeatures`, memory heaps/types, queue families, and device extensions.
- Log vendor ID, device ID, driver version, API version, and device name.
- Never assume an Adreno GPU; support device discovery generically.

Acceptance: CI builds the ARM64 native library, and a real Android device produces a readable capability report without crashing.

### GFX-1 — Android window and presentation

After GFX-0 succeeds:

- Obtain an `ANativeWindow` from a valid Android surface.
- Enable `VK_KHR_surface` and `VK_KHR_android_surface` as appropriate.
- Create `VkSurfaceKHR`, query surface capabilities/formats/present modes, and verify a graphics+present queue path.
- Create and recreate a swapchain correctly across surface size/lifecycle changes.
- Implement acquire, submit, synchronization, and present with explicit error handling.

Acceptance: a minimal clear-color frame is presented on a physical device. This is a platform test, not a port of the game's renderer.

### GFX-2 — Frame pacing and profiling

- Measure CPU frame time, GPU frame time where available, present timing, memory use, and thermal behavior.
- Use Android Frame Pacing / Swappy where appropriate.
- Test pre-rotation and swapchain configuration instead of assuming one setting is fastest.
- Compare frame-time distributions, not just average FPS.
- Keep a device/driver compatibility matrix.

Acceptance: repeatable baseline measurements exist for target devices before optimization claims are made.

### GFX-3 — Game renderer integration

Only after the Xbox 360 executable has been legally obtained and analyzed:

- Identify the original graphics API and renderer assumptions from the XEX/recompiled code.
- Determine whether the original renderer can be translated, replaced, or adapted.
- Map render state, shaders, textures, buffers, render targets, synchronization, and presentation into an Android backend.
- Convert/translate shader programs only after the original shader format and semantics are understood.
- Validate visual correctness scene by scene.

A working Vulkan probe or clear-color test does not mean the Xbox 360 game renderer has been ported.

## Shader compatibility strategy

- Query device features, limits, formats, and extensions before selecting shader paths.
- Compile or translate shaders to SPIR-V using a documented toolchain once the original shader source/bytecode and semantics are known.
- Validate SPIR-V and test shader variants on actual target drivers.
- Provide feature-based fallbacks; do not blindly lower a SPIR-V version or remove capabilities based only on strings found in another APK.
- Cache compiled pipelines/shaders carefully and invalidate caches when driver/device compatibility keys change.

## Performance rules

- Vulkan does not automatically guarantee higher FPS. It can reduce driver CPU overhead, but a renderer can still be GPU-bound, memory-bound, synchronization-bound, or limited by shader complexity.
- Avoid software Vulkan implementations for performance-critical gameplay; detect and report CPU Vulkan devices.
- Do not force unsupported extensions or undocumented driver settings.
- Optimize only against repeatable measurements on the target Android hardware.

## Current project constraints

- The project currently has an Android diagnostic shell, not a completed Vulkan renderer.
- The current probe checks coarse Vulkan feature availability only; GFX-0 still needs native Vulkan instance/device enumeration.
- No NFS Shift 2 Xbox 360 ISO/XEX is available in the project yet. Therefore game-specific renderer integration cannot responsibly begin.
- The GTA V archive is a reference sample and must not be added to the APK or public repository as a runtime dependency.

## References

- Android Vulkan implementation architecture: https://source.android.com/docs/core/graphics/implement-vulkan
- Android Vulkan overview: https://developer.android.com/games/develop/vulkan/overview
- Native engine Vulkan support: https://developer.android.com/games/develop/vulkan/native-engine-support
- Android Vulkan extensions: https://developer.android.com/ndk/guides/graphics/extensions
- Android Vulkan design notes: https://developer.android.com/ndk/guides/graphics/design-notes
