# Android application shell

**Status: diagnostic APK and native library build successfully in CI; physical-device execution is pending.**

The root Gradle project and `:app` module provide a minimal Java Android application shell. It is restricted to `arm64-v8a`, uses Android API 24 as its minimum, and links the native CMake library under `android/native/`.

When launched, the activity:
- loads `libnfs2_android_probe.so`;
- displays the native target string returned through JNI;
- queries the Vulkan loader API version;
- creates a minimal Vulkan instance and enumerates physical devices;
- displays each detected device's name, vendor/device IDs, API/driver versions, and whether an inspected queue family supports graphics.

The probe does not create an Android surface or swapchain, test presentation support, compile shaders, or render a frame. The activity has not yet been verified on a physical Android device.

## Build

The Android application workflow installs Android SDK platform 35, Build Tools 36.0.0, NDK 27.2.12479018, CMake 3.22.1, and Gradle 9.6.0. Android Gradle Plugin 9.5.0 requires Gradle 9.6.0 and JDK 17 according to the official release notes.

Expected debug APK path:
`app/build/outputs/apk/debug/app-debug.apk`

The workflow uploads the APK as a CI artifact if the build succeeds. No game executable, game assets, keys, firmware, or third-party proprietary runtime is included.

## Next validation

1. Install the CI APK on a physical ARM64 Android device.
2. Confirm JNI library loading and inspect the Vulkan report for the device's actual GPU/driver.
3. Extend the probe with extension, feature, memory, and present-queue queries.
4. Create an Android Vulkan surface and swapchain.
5. Render a simple test frame before attempting any game runtime integration.

References:
- https://developer.android.com/build/releases/agp-9-5-0-release-notes
- https://developer.android.com/ndk/guides/cmake
- https://developer.android.com/ndk/guides/abis
