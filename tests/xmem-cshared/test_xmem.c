#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

#include "libxmemlzx.h"

int main(void) {
    uint8_t sample[] = {
        0xff, 0x00, 0x03, 0x00, 0x13,
        0x00, 0x30, 0x30, 0x00, 0x01, 0x00, 0x00, 0x00,
        0x01, 0x00, 0x00, 0x00, 0x01, 0x00, 0x00, 0x00,
        0x61, 0x62, 0x63, 0x00, 0x00, 0x00, 0x00, 0x00,
    };
    uint8_t output[8] = {0};
    size_t output_length = 0;
    const uint32_t stored_crc32 = 0x41d9acfcU;

    if (XMemDecoderVersion() != 1U) {
        fprintf(stderr, "unexpected XMem C ABI version\n");
        return 1;
    }
    int status = XMemDecode(sample, sizeof(sample), output, sizeof(output),
                            &output_length, 3, stored_crc32);
    if (status != 0 || output_length != 3 || memcmp(output, "abc", 3) != 0) {
        fprintf(stderr, "synthetic XMem decode failed: status=%d length=%zu\n",
                status, output_length);
        return 1;
    }

    output_length = 99;
    status = XMemDecode(sample, sizeof(sample), output, sizeof(output),
                        &output_length, 3, stored_crc32 ^ 1U);
    if (status != -3 || output_length != 0) {
        fprintf(stderr, "stored CRC rejection failed: status=%d length=%zu\n",
                status, output_length);
        return 1;
    }

    output_length = 99;
    status = XMemDecode(sample, sizeof(sample), output, 2,
                        &output_length, 3, stored_crc32);
    if (status != -2 || output_length != 0) {
        fprintf(stderr, "output capacity rejection failed: status=%d length=%zu\n",
                status, output_length);
        return 1;
    }

    puts("Go XMem C-shared ABI smoke test passed.");
    return 0;
}
