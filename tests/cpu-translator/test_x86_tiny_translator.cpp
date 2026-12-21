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

    // Cover immediate boundaries where MOVZ/MOVK emission changes shape.
    constexpr std::array<std::uint8_t, 6> low_only = {
        0xB8, 0x34, 0x12, 0x00, 0x00, 0xC3
    };
    const auto low_result = translate_x86_32(low_only.data(), low_only.size());
    CHECK(low_result.ok());
    CHECK(low_result.aarch64_words.size() == 2);
    CHECK(low_result.aarch64_words[0] == 0x52824680U);
    CHECK(low_result.aarch64_words[1] == 0xD65F03C0U);

    constexpr std::array<std::uint8_t, 6> high_only = {
        0xB8, 0x00, 0x00, 0x34, 0x12, 0xC3
    };
    const auto high_result = translate_x86_32(high_only.data(), high_only.size());
    CHECK(high_result.ok());
    CHECK(high_result.aarch64_words.size() == 3);
    CHECK(high_result.aarch64_words[0] == 0x52800000U);
    CHECK(high_result.aarch64_words[1] == 0x72A24680U);
    CHECK(high_result.aarch64_words[2] == 0xD65F03C0U);

    constexpr std::array<std::uint8_t, 6> zero_immediate = {
        0xB8, 0x00, 0x00, 0x00, 0x00, 0xC3
    };
    const auto zero_result = translate_x86_32(
        zero_immediate.data(), zero_immediate.size());
    CHECK(zero_result.ok());
    CHECK(zero_result.aarch64_words.size() == 2);
    CHECK(zero_result.aarch64_words[0] == 0x52800000U);
    CHECK(zero_result.aarch64_words[1] == 0xD65F03C0U);

    const std::array<std::uint8_t, 1> ret_only = {0xC3};
    CHECK(translate_x86_32(ret_only.data(), ret_only.size()).ok());
    CHECK(translate_x86_32(nullptr, 0).error == TranslateError::kInvalidInput);

    const std::array<std::uint8_t, 3> truncated = {0xB8, 1, 2};
    const auto truncated_result = translate_x86_32(
        truncated.data(), truncated.size());
    CHECK(truncated_result.error == TranslateError::kTruncatedImmediate);
    CHECK(truncated_result.error_offset == 0);
    CHECK(truncated_result.aarch64_words.empty());

    const std::array<std::uint8_t, 5> unsupported = {0x90, 0, 0, 0, 0};
    const auto unsupported_result = translate_x86_32(
        unsupported.data(), unsupported.size());
    CHECK(unsupported_result.error == TranslateError::kUnsupportedOpcode);
    CHECK(unsupported_result.error_offset == 0);

    const std::array<std::uint8_t, 5> read_before_write = {0x05, 1, 0, 0, 0};
    const auto read_before_write_result = translate_x86_32(
        read_before_write.data(), read_before_write.size());
    CHECK(read_before_write_result.error == TranslateError::kAccumulatorUninitialized);
    CHECK(read_before_write_result.error_offset == 0);

    const std::array<std::uint8_t, 5> no_return = {0xB8, 1, 0, 0, 0};
    const auto no_return_result = translate_x86_32(no_return.data(), no_return.size());
    CHECK(no_return_result.error == TranslateError::kMissingReturn);
    CHECK(no_return_result.error_offset == no_return.size());

    const std::array<std::uint8_t, 7> trailing_after_ret = {
        0xB8, 1, 0, 0, 0, 0xC3, 0x90
    };
    const auto trailing_result = translate_x86_32(
        trailing_after_ret.data(), trailing_after_ret.size());
    CHECK(trailing_result.error == TranslateError::kTrailingBytes);
    CHECK(trailing_result.error_offset == 6);
    CHECK(trailing_result.aarch64_words.empty());
    return 0;
}
