# Android Vulkan Architecture Plan for NFS Shift 2 PC

## Purpose

This document defines the Android graphics investigation for the **PC release** of NFS Shift 2. Public technical documentation identifies Direct3D 9.0c as the PC graphics API; the exact device features and shader behavior must be verified against the actual game build.

## Three distinct graphics components

1. **Game renderer / graphics backend** — original PC game code issues Direct3D 9 calls and manages resources, shaders, render state, and presentation.
2. **Android Vulkan loader** — platform-provided `libvulkan.so`, which exposes Vulkan entry points.
3. **GPU Vulkan driver** — supplied by the Android device's GPU vendor.

A Vulkan-capable Android device does not automatically support Direct3D 9. A translation layer or a replacement renderer is still required.

## Candidate integration paths

### Path A — D3D9-to-Vulkan translation

Investigate whether a translation layer can be built for Android/Bionic and support the exact Direct3D 9 behavior used by Shift 2.

Questions to answer:
- Does it support the game's shader model 3.0 bytecode and required D3D9 state?
- Can its dependencies be compiled for Android NDK/ARM64?
- Does it assume a desktop window system, Win32 APIs, or filesystem/process behavior?
- Can it create and manage an Android Vulkan surface and swapchain?
- Is its license compatible with the project?

No D3D9 translation layer has been selected or integrated.

### Path B — native Vulkan renderer replacement

Reverse engineer the engine's rendering boundary and implement an Android Vulkan backend. This requires identifying:
- vertex/index buffers, textures, formats, and resource lifetime;
- render states, render targets, depth/stencil, and resolve behavior;
- shader model 3.0 semantics and shader conversion;
- scene submission, synchronization, and presentation;
- post-processing, shadows, reflections, cockpit rendering, and UI.

This may provide better control over mobile integration but is a substantial engine-reimplementation effort.

## GFX-0 — Runtime capability probe

The current native probe:
- queries the Vulkan loader API version;
- creates a minimal Vulkan instance;
- enumerates physical devices;
- reports GPU vendor/device/API/driver information;
- checks for a graphics queue family;
- checks/enables `VK_KHR_surface` and `VK_KHR_android_surface` when available;
- reports per-device `VK_KHR_swapchain` support;
- enumerates concrete surface formats/color spaces and present modes;
- reports surface extent limits, image-count bounds, supported usage flags, and transforms.

The probe creates an Android surface, queries per-device present support and surface capabilities, creates a logical device when the required queue/extension/configuration checks pass, then creates a compatible swapchain, acquires an image, submits a render-pass clear, and presents one diagnostic frame. All Vulkan objects are released before the JNI call returns.

Acceptance: CI builds the ARM64 native library, and a physical Android device produces a readable capability report.

## GFX-1 — Android window and presentation

- [x] Obtain an `ANativeWindow` from a valid Android surface in the diagnostic APK.
- [x] Enable `VK_KHR_surface` and `VK_KHR_android_surface` and create/destroy `VkSurfaceKHR`.
- [x] Query graphics/present queue availability, surface capabilities, surface format count, and present-mode count.
- [x] Enumerate concrete surface formats and present modes.
- [x] Recommend a compatible surface format, FIFO baseline present mode, and graphics/present queue-family pair; report color-attachment usage and composite-alpha capabilities.
- [x] Create/destroy a logical device with `VK_KHR_swapchain` enabled and retrieve the selected graphics/present queues.
- [x] Create a surface-compatible swapchain, query its image count, and destroy it cleanly.
- [x] Acquire a swapchain image, submit a render-pass clear, synchronize with semaphores/fence, and present a clear-color test frame.
- [x] Recreate the Vulkan instance/surface/device/swapchain and present a fresh diagnostic frame after surface-size changes, surface recreation, and Activity resume. This is a synchronous full rebuild rather than an in-place swapchain handoff; out-of-date results are reported and a subsequent lifecycle callback retries.

Physical-device result (2026-12-17): verified on Mali-G615 MC6 (device API 1.3.247). Logical-device creation, swapchain creation (1100 × 288, five images), and `vkQueuePresentKHR` all returned `VK_SUCCESS` (0); the diagnostic dark-blue frame is visible in the app. This is a platform test, not a port of the game's renderer. Lifecycle recreation is implemented but repeated resize/destroy/resume stress testing remains unverified.

## GFX-2 — Frame pacing and profiling

- Measure CPU/GPU frame time, present timing, memory use, and thermal behavior.
- Use Android Frame Pacing / Swappy where appropriate.
- Compare frame-time distributions, not only average FPS.
- Keep a device/driver compatibility matrix.

## GFX-3 — Shift 2 PC renderer integration

Only after the PC executable and renderer behavior have been inspected:
- map the actual D3D9 calls and resource usage;
- choose D3D9 translation or renderer replacement based on evidence;
- validate shader model 3.0 conversion and visual correctness;
- test assets, post-processing, and presentation scene by scene.

## Performance rules

- Vulkan does not automatically guarantee higher FPS.
- Avoid software Vulkan implementations for performance-critical gameplay.
- Do not force unsupported extensions or undocumented driver settings.
- Optimize only against repeatable measurements on physical Android hardware.

## Current constraints

- The project currently has an Android diagnostic shell, not a completed renderer.
- The PC game's D3D9 behavior has not yet been inspected from its executable.
- Vulkan surface, swapchain, and one clear-color frame have been verified on physical Mali-G615 MC6 hardware; lifecycle-recreation stress testing remains outstanding.
- No game executable or assets are stored in this repository.

## References

- PC technical notes: https://www.pcgamingwiki.com/wiki/Shift_2_Unleashed
- Android Vulkan implementation: https://source.android.com/docs/core/graphics/implement-vulkan
- Android Vulkan overview: https://developer.android.com/games/develop/vulkan/overview
- Android Vulkan extensions: https://developer.android.com/ndk/guides/graphics/extensions
- Android Vulkan design notes: https://developer.android.com/ndk/guides/graphics/design-notes
