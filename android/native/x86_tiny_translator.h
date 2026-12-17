#pragma once

#include <cstddef>
#include <cstdint>
#include <vector>

namespace nfs2::cpu {

enum class TranslateError {
    kNone,
    kInvalidInput,
    kTruncatedImmediate,
    kAccumulatorUninitialized,
    kUnsupportedOpcode,
    kMissingReturn,
    kTrailingBytes,
};

struct TranslationResult {
    std::vector<std::uint32_t> aarch64_words;
    TranslateError error = TranslateError::kNone;
    std::size_t error_offset = 0;

    bool ok() const { return error == TranslateError::kNone; }
};

// Translates a deliberately small, straight-line x86-32 subset to AArch64.
// Supported: MOV EAX,imm32; ADD/SUB/XOR EAX,imm32; RET.
TranslationResult translate_x86_32(const std::uint8_t* code, std::size_t length);
const char* translate_error_name(TranslateError error);

}  // namespace nfs2::cpu
