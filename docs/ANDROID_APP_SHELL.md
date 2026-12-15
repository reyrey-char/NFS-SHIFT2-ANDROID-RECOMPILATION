# Android application shell

**Status: source scaffold added; APK build and device execution are pending CI verification.**

The root Gradle project and `:app` module provide a minimal Java Android application shell. It is restricted to `arm64-v8a`, uses Android API 24 as its minimum, and links the native CMake library under `android/native/`.

When launched, the activity:
- loads `libnfs2_android_probe.so`;
- displays the native target string returned through JNI;
- checks whether Android reports the Vulkan hardware-level feature.

This feature check is only a coarse capability signal. It does not create a Vulkan instance or surface, enumerate a physical GPU, compile shaders, or render a frame.

## Build

The Android application workflow installs Android SDK platform 35, Build Tools 36.0.0, NDK 27.2.12479018, CMake 3.22.1, and Gradle 9.6.0. Android Gradle Plugin 9.5.0 requires Gradle 9.6.0 and JDK 17 according to the official release notes.

Expected debug APK path:
`app/build/outputs/apk/debug/app-debug.apk`

The workflow uploads the APK as a CI artifact if the build succeeds. No game executable, game assets, keys, firmware, or third-party proprietary runtime is included.

## Next validation

1. Confirm the APK builds in CI.
2. Install it on a physical ARM64 Android device.
3. Confirm JNI library loading and target string.
4. Query Vulkan instance/device capabilities and create an Android Vulkan surface.
5. Render a simple test frame before attempting any game runtime integration.

References:
- https://developer.android.com/build/releases/agp-9-5-0-release-notes
- https://developer.android.com/ndk/guides/cmake
- https://developer.android.com/ndk/guides/abis
