#pragma once
#include <stddef.h>
#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#endif
uint32_t XMemDecoderVersion(void);
int XMemDecode(uint8_t* input, size_t input_len,
               uint8_t* output, size_t output_capacity, size_t* output_length,
               uint64_t expected_output_size, uint32_t expected_stored_crc32);
#ifdef __cplusplus
}
#endif
