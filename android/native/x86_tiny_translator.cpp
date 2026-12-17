#include "x86_tiny_translator.h"

namespace nfs2::cpu {
namespace {

constexpr std::uint32_t kMovzW0 = 0x52800000U;
constexpr std::uint32_t kMovzW1 = 0x52800001U;
constexpr std::uint32_t kMovkW1Lsl16 = 0x72A00001U;
constexpr std::uint32_t kMovkW0Lsl16 = 0x72A00000U;
constexpr std::uint32_t kAddW0W0W1 = 0x0B010000U;
constexpr std::uint32_t kSubW0W0W1 = 0x4B010000U;
constexpr std::uint32_t kEorW0W0W1 = 0x4A010000U;
constexpr std::uint32_t kRet = 0xD65F03C0U;

std::uint32_t read_u32_le(const std::uint8_t* code, std::size_t offset) {
    return static_cast<std::uint32_t>(code[offset]) |
        (static_cast<std::uint32_t>(code[offset + 1]) << 8U) |
        (static_cast<std::uint32_t>(code[offset + 2]) << 16U) |
        (static_cast<std::uint32_t>(code[offset + 3]) << 24U);
}

void emit_mov_imm(std::vector<std::uint32_t>& output,
                  std::uint32_t value, bool accumulator) {
    const std::uint32_t low = value & 0xFFFFU;
    const std::uint32_t high = value >> 16U;
    if (accumulator) {
        output.push_back(kMovzW0 | (low << 5U));
        if (high != 0) {
            output.push_back(kMovkW0Lsl16 | (high << 5U));
        }
    } else {
        output.push_back(kMovzW1 | (low << 5U));
        if (high != 0) {
            output.push_back(kMovkW1Lsl16 | (high << 5U));
        }
    }
}

}  // namespace

TranslationResult translate_x86_32(const std::uint8_t* code, std::size_t length) {
    TranslationResult result;
    if (code == nullptr || length == 0) {
        result.error = TranslateError::kInvalidInput;
        return result;
    }

    bool accumulator_initialized = false;
    std::size_t cursor = 0;
    while (cursor < length) {
        const std::size_t opcode_offset = cursor;
        const std::uint8_t opcode = code[cursor++];
        if (opcode == 0xC3U) {
            if (cursor != length) {
                result.error = TranslateError::kTrailingBytes;
                result.error_offset = cursor;
                result.aarch64_words.clear();
                return result;
            }
            result.aarch64_words.push_back(kRet);
            return result;
        }

        if (opcode != 0xB8U && opcode != 0x05U &&
            opcode != 0x2DU && opcode != 0x35U) {
            result.error = TranslateError::kUnsupportedOpcode;
            result.error_offset = opcode_offset;
            result.aarch64_words.clear();
            return result;
        }
        if (length - cursor < 4U) {
            result.error = TranslateError::kTruncatedImmediate;
            result.error_offset = opcode_offset;
            result.aarch64_words.clear();
            return result;
        }
        if (opcode != 0xB8U && !accumulator_initialized) {
            result.error = TranslateError::kAccumulatorUninitialized;
            result.error_offset = opcode_offset;
            result.aarch64_words.clear();
            return result;
        }

        const std::uint32_t immediate = read_u32_le(code, cursor);
        cursor += 4U;
        if (opcode == 0xB8U) {
            emit_mov_imm(result.aarch64_words, immediate, true);
            accumulator_initialized = true;
        } else {
            emit_mov_imm(result.aarch64_words, immediate, false);
            switch (opcode) {
                case 0x05U:
                    result.aarch64_words.push_back(kAddW0W0W1);
                    break;
                case 0x2DU:
                    result.aarch64_words.push_back(kSubW0W0W1);
                    break;
                case 0x35U:
                    result.aarch64_words.push_back(kEorW0W0W1);
                    break;
                default:
                    result.error = TranslateError::kUnsupportedOpcode;
                    result.error_offset = opcode_offset;
                    result.aarch64_words.clear();
                    return result;
            }
        }
    }

    result.error = TranslateError::kMissingReturn;
    result.error_offset = length;
    result.aarch64_words.clear();
    return result;
}

const char* translate_error_name(TranslateError error) {
    switch (error) {
        case TranslateError::kNone: return "none";
        case TranslateError::kInvalidInput: return "invalid input";
        case TranslateError::kTruncatedImmediate: return "truncated immediate";
        case TranslateError::kAccumulatorUninitialized: return "EAX used before MOV";
        case TranslateError::kUnsupportedOpcode: return "unsupported opcode";
        case TranslateError::kMissingReturn: return "missing RET";
        case TranslateError::kTrailingBytes: return "bytes after RET";
    }
    return "unknown error";
}

}  // namespace nfs2::cpu
