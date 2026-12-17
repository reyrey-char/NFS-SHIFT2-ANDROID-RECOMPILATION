#include "x86_tiny_translator.h"

#include <array>
#include <cstdint>
#include <iostream>

using nfs2::cpu::TranslateError;
using nfs2::cpu::translate_x86_32;

#define CHECK(condition) do { \
    if (!(condition)) { \
        std::cerr << "check failed at line " << __LINE__ << ": " #condition << "\\n"; \
        return 1; \
    } \
} while (false)

int main() {
    constexpr std::array<std::uint8_t, 21> sample = {
        0xB8, 40, 0, 0, 0,
        0x05, 2, 0, 0, 0,
        0x2D, 1, 0, 0, 0,
        0x35, 0xAA, 0xAA, 0xAA, 0xAA,
        0xC3,
    };
    const auto translated = translate_x86_32(sample.data(), sample.size());
    CHECK(translated.ok());
    constexpr std::array<std::uint32_t, 9> expected = {
        0x52800500U, 0x52800041U, 0x0B010000U,
        0x52800021U, 0x4B010000U, 0x52955541U,
        0x72B55541U, 0x4A010000U, 0xD65F03C0U,
    };
    CHECK(translated.aarch64_words.size() == expected.size());
    for (std::size_t i = 0; i < expected.size(); ++i) {
        CHECK(translated.aarch64_words[i] == expected[i]);
    }

    const std::array<std::uint8_t, 1> ret_only = {0xC3};
    CHECK(translate_x86_32(ret_only.data(), ret_only.size()).ok());
    CHECK(translate_x86_32(nullptr, 0).error == TranslateError::kInvalidInput);

    const std::array<std::uint8_t, 3> truncated = {0xB8, 1, 2};
    CHECK(translate_x86_32(truncated.data(), truncated.size()).error ==
           TranslateError::kTruncatedImmediate);

    const std::array<std::uint8_t, 5> unsupported = {0x90, 0, 0, 0, 0};
    CHECK(translate_x86_32(unsupported.data(), unsupported.size()).error ==
           TranslateError::kUnsupportedOpcode);

    const std::array<std::uint8_t, 5> read_before_write = {0x05, 1, 0, 0, 0};
    CHECK(translate_x86_32(read_before_write.data(), read_before_write.size()).error ==
           TranslateError::kAccumulatorUninitialized);

    const std::array<std::uint8_t, 5> no_return = {0xB8, 1, 0, 0, 0};
    CHECK(translate_x86_32(no_return.data(), no_return.size()).error ==
           TranslateError::kMissingReturn);

    const std::array<std::uint8_t, 7> trailing_after_ret = {
        0xB8, 1, 0, 0, 0, 0xC3, 0x90
    };
    CHECK(translate_x86_32(trailing_after_ret.data(), trailing_after_ret.size()).error ==
           TranslateError::kTrailingBytes);
    return 0;
}
