#include <cstdint>
#include <jni.h>

#if !defined(__ANDROID__)
#error "This proof-of-concept must be compiled with the Android NDK."
#endif

static_assert(sizeof(void*) == 8, "Expected a 64-bit Android target.");

extern "C" __attribute__((visibility("default")))
std::uint32_t nfs2_android_probe_version() {
    return 1;
}

extern "C" __attribute__((visibility("default")))
const char* nfs2_android_probe_target() {
#if defined(__aarch64__)
    return "Android ARM64 (arm64-v8a)";
#else
    return "Android target (unexpected ABI)";
#endif
}

extern "C" JNIEXPORT jstring JNICALL
Java_org_nfs2_probe_MainActivity_nativeTarget(JNIEnv* env, jclass) {
    return env->NewStringUTF(nfs2_android_probe_target());
}
