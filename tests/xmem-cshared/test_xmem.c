#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include "libxmemlzx.h"

static int expect_status(int actual, int expected, size_t output_length, const char *label) {
    if (actual != expected || output_length != 0) {
        fprintf(stderr, "%s: status=%d expected=%d output_length=%zu\n",
                label, actual, expected, output_length);
        return 1;
    }
    return 0;
}

int main(void) {
    const uint8_t sample[] = {
        0xff, 0x00, 0x03, 0x00, 0x13,
        0x00, 0x30, 0x30, 0x00, 0x01, 0x00, 0x00, 0x00,
        0x01, 0x00, 0x00, 0x00, 0x01, 0x00, 0x00, 0x00,
        0x61, 0x62, 0x63, 0x00, 0x00, 0x00, 0x00, 0x00,
    };
    const uint8_t malformed[] = {0x00, 0x00};
    uint8_t output[8] = {0};
    size_t output_length = 0;
    const uint32_t stored_crc32 = 0x41d9acfcU;

    if (XMemDecoderVersion() != 1U) return 1;
    int status = XMemDecode((uint8_t *)sample, sizeof(sample), output, sizeof(output),
                            &output_length, 3, stored_crc32);
    if (status != 0 || output_length != 3 || memcmp(output, "abc", 3) != 0) {
        fprintf(stderr, "synthetic XMem decode failed: status=%d length=%zu\n", status, output_length);
        return 1;
    }

    output_length = 99;
    status = XMemDecode((uint8_t *)sample, sizeof(sample), output, sizeof(output),
                        &output_length, 3, stored_crc32 ^ 1U);
    if (expect_status(status, -3, output_length, "stored CRC rejection")) return 1;

    output_length = 99;
    status = XMemDecode((uint8_t *)sample, sizeof(sample), output, 2,
                        &output_length, 3, stored_crc32);
    if (expect_status(status, -2, output_length, "output capacity rejection")) return 1;

    output_length = 99;
    status = XMemDecode((uint8_t *)sample, sizeof(sample), output, sizeof(output),
                        &output_length, 4, stored_crc32);
    if (expect_status(status, -6, output_length, "declared output size rejection")) return 1;

    output_length = 99;
    status = XMemDecode((uint8_t *)malformed, sizeof(malformed), output, sizeof(output),
                        &output_length, 1, 0xbe26ed00U);
    if (expect_status(status, -4, output_length, "malformed framing rejection")) return 1;

    output_length = 99;
    status = XMemDecode(NULL, sizeof(sample), output, sizeof(output),
                        &output_length, 3, stored_crc32);
    if (expect_status(status, -1, output_length, "null input rejection")) return 1;

    puts("Go XMem C-shared ABI tests passed (decode, CRC, capacity, size, framing, null input).");
    return 0;
}
