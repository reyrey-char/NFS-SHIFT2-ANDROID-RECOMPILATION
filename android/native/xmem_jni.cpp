#include <cstdint>
#include <cstdio>
#include <new>
#include <vector>
#include <jni.h>
#include "xmemlzx.h"
extern "C" JNIEXPORT jbyteArray JNICALL
Java_org_nfs2_probe_MainActivity_nativeDecodeXMem(JNIEnv* env, jclass, jbyteArray input, jlong expected_size, jlong expected_crc32) {
#if defined(NFS2_HAS_GO_XMEM_DECODER)
    if (input == nullptr) {
        jclass exception_class = env->FindClass("java/lang/IllegalArgumentException");
        if (exception_class != nullptr) env->ThrowNew(exception_class, "XMem input must not be null.");
        return nullptr;
    }
    const jsize input_length = env->GetArrayLength(input);
    constexpr jlong max_input_size = 512LL * 1024LL * 1024LL;
    constexpr jlong max_output_size = 512LL * 1024LL * 1024LL;
    if (input_length <= 0 || input_length > max_input_size || expected_size <= 0 ||
            expected_size > max_output_size || expected_crc32 < 0 || expected_crc32 > 0xffffffffLL) {
        jclass exception_class = env->FindClass("java/lang/IllegalArgumentException");
        if (exception_class != nullptr) env->ThrowNew(exception_class, "XMem input size, output size, or CRC is outside supported bounds.");
        return nullptr;
    }
    try {
        std::vector<std::uint8_t> input_bytes(static_cast<std::size_t>(input_length));
        env->GetByteArrayRegion(input, 0, input_length, reinterpret_cast<jbyte*>(input_bytes.data()));
        if (env->ExceptionCheck()) return nullptr;
        std::vector<std::uint8_t> output(static_cast<std::size_t>(expected_size));
        std::size_t output_length = 0;
        const int status = XMemDecode(input_bytes.data(), input_bytes.size(), output.data(), output.size(),
                &output_length, static_cast<std::uint64_t>(expected_size), static_cast<std::uint32_t>(expected_crc32));
        if (status != 0 || output_length != output.size()) {
            char message[160]{};
            std::snprintf(message, sizeof(message), "Go XMem decoder failed (status %d, output %zu/%zu bytes).", status, output_length, output.size());
            jclass exception_class = env->FindClass("java/io/IOException");
            if (exception_class != nullptr) env->ThrowNew(exception_class, message);
            return nullptr;
        }
        jbyteArray result = env->NewByteArray(static_cast<jsize>(output_length));
        if (result == nullptr) return nullptr;
        env->SetByteArrayRegion(result, 0, static_cast<jsize>(output_length), reinterpret_cast<const jbyte*>(output.data()));
        return env->ExceptionCheck() ? nullptr : result;
    } catch (const std::bad_alloc&) {
        jclass exception_class = env->FindClass("java/lang/OutOfMemoryError");
        if (exception_class != nullptr) env->ThrowNew(exception_class, "Insufficient memory for the requested XMem entry.");
        return nullptr;
    }
#else
    jclass exception_class = env->FindClass("java/lang/IllegalStateException");
    if (exception_class != nullptr) env->ThrowNew(exception_class, "Go XMem decoder is not linked into this native build.");
    return nullptr;
#endif
}
