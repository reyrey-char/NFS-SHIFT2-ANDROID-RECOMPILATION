#define _FILE_OFFSET_BITS 64
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "lzx.h"

static uint16_t be16(const uint8_t *p) {
    return (uint16_t)(((uint16_t)p[0] << 8) | p[1]);
}
static int read_all(const char *path, uint8_t **data, size_t *length) {
    FILE *f = fopen(path, "rb");
    if (!f) return -1;
    if (fseek(f, 0, SEEK_END) != 0) { fclose(f); return -1; }
    long n = ftell(f);
    if (n < 0 || fseek(f, 0, SEEK_SET) != 0) { fclose(f); return -1; }
    *length = (size_t)n;
    *data = (uint8_t *)malloc(*length ? *length : 1);
    if (!*data || fread(*data, 1, *length, f) != *length) {
        free(*data); fclose(f); return -1;
    }
    fclose(f);
    return 0;
}
static int write_all(const char *path, const uint8_t *data, size_t length) {
    FILE *f = fopen(path, "wb");
    if (!f) return -1;
    size_t n = fwrite(data, 1, length, f);
    int close_rc = fclose(f);
    return n == length && close_rc == 0 ? 0 : -1;
}

int main(int argc, char **argv) {
    if (argc != 4) {
        fprintf(stderr, "usage: %s input.xmem output.bin expected-output-size\n", argv[0]);
        return 2;
    }
    char *end = NULL;
    unsigned long expected = strtoul(argv[3], &end, 10);
    if (!end || *end || expected == 0 || expected > SIZE_MAX) {
        fprintf(stderr, "invalid expected output size\n");
        return 2;
    }
    uint8_t *input = NULL;
    size_t input_len = 0;
    if (read_all(argv[1], &input, &input_len) != 0) {
        perror("read input");
        return 2;
    }
    uint8_t *output = (uint8_t *)malloc((size_t)expected);
    if (!output) { perror("malloc output"); free(input); return 2; }
    struct lzx_state *state = lzx_init(17);
    if (!state) { fprintf(stderr, "lzx_init failed\n"); free(input); free(output); return 1; }

    size_t pos = 0, out_pos = 0;
    unsigned blocks = 0;
    int status = 0;
    while (pos < input_len) {
        size_t header = 0, suffix = 0;
        uint32_t src_size = 0, dst_size = 0;
        if (input[pos] == 0xff) {
            if (input_len - pos < 5) {
                fprintf(stderr, "truncated extended header at %zu\n", pos); status = 1; break;
            }
            dst_size = be16(input + pos + 1);
            src_size = be16(input + pos + 3);
            header = 5;
            suffix = 5;
        } else {
            if (input_len - pos < 2) {
                fprintf(stderr, "truncated short header at %zu\n", pos); status = 1; break;
            }
            src_size = be16(input + pos);
            dst_size = 0x8000;
            header = 2;
        }
        if (!src_size || !dst_size || src_size > input_len - pos - header) {
            fprintf(stderr, "invalid block %u at %zu\n", blocks, pos); status = 1; break;
        }
        size_t payload = pos + header;
        size_t payload_end = payload + src_size;
        if (suffix > input_len - payload_end) {
            fprintf(stderr, "truncated extended suffix at %zu\n", payload_end); status = 1; break;
        }
        if (dst_size > expected - out_pos) {
            fprintf(stderr, "output overflow at block %u\n", blocks); status = 1; break;
        }

        /* Match OpenAssetTools: one LZX state per entry, a fresh bit reader
         * inside lzx_decompress() for each XMem payload, and the next two
         * real stream bytes available as legal lookahead. */
        int rc = lzx_decompress(state, input + payload, output + out_pos,
                                (int)src_size, (int)dst_size);
        if (rc != DECR_OK) {
            fprintf(stderr, "lzx_decompress block=%u rc=%d\n", blocks, rc);
            status = 1; break;
        }
        out_pos += dst_size;
        blocks++;
        pos = payload_end + suffix;
    }
    if (!status && pos != input_len) {
        fprintf(stderr, "unconsumed input: %zu bytes\n", input_len - pos); status = 1;
    }
    if (!status && out_pos != expected) {
        fprintf(stderr, "output bytes=%zu expected=%lu\n", out_pos, expected); status = 1;
    }
    if (!status && write_all(argv[2], output, out_pos) != 0) {
        perror("write output"); status = 1;
    }
    if (!status) {
        printf("decoder=openassettools-wine-lzx\nblocks=%u\noutput_bytes=%zu\n", blocks, out_pos);
    }
    lzx_teardown(state);
    free(input);
    free(output);
    return status;
}
