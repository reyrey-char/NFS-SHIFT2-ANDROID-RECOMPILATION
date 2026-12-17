#define _FILE_OFFSET_BITS 64
#define _POSIX_C_SOURCE 200809L
#include <sys/types.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdarg.h>
#include "system.h"
#include "lzx.h"

struct mem_file {
    struct mspack_file base;
    const unsigned char *input;
    size_t input_len, input_pos;
    unsigned char *output;
    size_t output_len, output_cap;
};

static int mem_read(struct mspack_file *file, void *buffer, int bytes) {
    struct mem_file *f = (struct mem_file *)file;
    if (!f || !buffer || bytes < 0) return -1;
    size_t available = f->input_len - f->input_pos;
    size_t count = available < (size_t)bytes ? available : (size_t)bytes;
    if (count != (size_t)bytes) return -1;
    if (count) memcpy(buffer, f->input + f->input_pos, count);
    f->input_pos += count;
    return (int)count;
}
static int mem_write(struct mspack_file *file, void *buffer, int bytes) {
    struct mem_file *f = (struct mem_file *)file;
    if (!f || !buffer || bytes < 0) return -1;
    size_t need = f->output_len + (size_t)bytes;
    if (need > f->output_cap) {
        size_t cap = f->output_cap ? f->output_cap : 65536;
        while (cap < need) cap *= 2;
        void *p = realloc(f->output, cap);
        if (!p) return -1;
        f->output = (unsigned char *)p;
        f->output_cap = cap;
    }
    memcpy(f->output + f->output_len, buffer, (size_t)bytes);
    f->output_len = need;
    return bytes;
}
static void *mem_alloc(struct mspack_system *system, size_t bytes) {
    (void)system; return malloc(bytes);
}
static void mem_free(void *p) { free(p); }
static void mem_copy(void *src, void *dest, size_t bytes) {
    memcpy(dest, src, bytes);
}
static void mem_message(struct mspack_file *file, const char *format, ...) {
    (void)file;
    va_list ap; va_start(ap, format); vfprintf(stderr, format, ap);
    va_end(ap); fputc('\n', stderr);
}
static struct mspack_system system_api = {
    .read = mem_read, .write = mem_write, .message = mem_message,
    .alloc = mem_alloc, .free = mem_free, .copy = mem_copy, .null_ptr = NULL
};

static uint16_t be16(const unsigned char *p) {
    return (uint16_t)(((uint16_t)p[0] << 8) | p[1]);
}
static int read_all(const char *path, unsigned char **data, size_t *length) {
    FILE *f = fopen(path, "rb");
    if (!f) return -1;
    if (fseek(f, 0, SEEK_END) || (*length = (size_t)ftell(f), fseek(f, 0, SEEK_SET))) {
        fclose(f); return -1;
    }
    *data = (unsigned char *)malloc(*length ? *length : 1);
    if (!*data || fread(*data, 1, *length, f) != *length) {
        free(*data); fclose(f); return -1;
    }
    fclose(f); return 0;
}
static int write_all(const char *path, const unsigned char *data, size_t length) {
    FILE *f = fopen(path, "wb");
    if (!f) return -1;
    int ok = fwrite(data, 1, length, f) == length && fclose(f) == 0;
    return ok ? 0 : -1;
}

int main(int argc, char **argv) {
    if (argc != 4) {
        fprintf(stderr, "usage: %s input.xmem output.bin expected-output-size\n", argv[0]);
        return 2;
    }
    unsigned char *data = NULL;
    size_t length = 0;
    if (read_all(argv[1], &data, &length)) {
        perror("read input"); return 2;
    }
    char *end = NULL;
    unsigned long expected = strtoul(argv[3], &end, 10);
    if (!end || *end || expected == 0) {
        fprintf(stderr, "invalid expected output size\n"); free(data); return 2;
    }

    struct mem_file in = {0}, out = {0};
    struct lzxd_stream *decoder = lzxd_init(&system_api, &in.base, &out.base,
                                            17, 0, 131072, (off_t)expected, 0);
    if (!decoder) {
        fprintf(stderr, "lzxd_init failed\n"); free(data); return 1;
    }

    size_t pos = 0, total_out = 0;
    unsigned blocks = 0;
    int status = 0;
    while (pos < length) {
        size_t header = 0, compressed = 0, output = 0, suffix = 0;
        if (data[pos] == 0xff) {
            if (length - pos < 5) { fprintf(stderr, "truncated extended header at %zu\n", pos); status = 1; break; }
            output = be16(data + pos + 1);
            compressed = be16(data + pos + 3);
            header = 5; suffix = 5;
        } else {
            if (length - pos < 2) { fprintf(stderr, "truncated short header at %zu\n", pos); status = 1; break; }
            compressed = be16(data + pos);
            output = 32768; header = 2;
        }
        if (!compressed || !output || compressed > length - pos - header) {
            fprintf(stderr, "invalid block %u at %zu\n", blocks, pos); status = 1; break;
        }
        size_t payload = pos + header;
        size_t payload_end = payload + compressed;
        if (suffix > length - payload_end) {
            fprintf(stderr, "truncated extended suffix at %zu\n", payload_end); status = 1; break;
        }
        size_t lookahead = length - payload_end;
        if (lookahead > 2) lookahead = 2;
        /* Give libmspack the real XMem lookahead, then a bounded zero guard.
         * Its legacy readbits helper requests 16-bit words and signals EOF only
         * after the guard has been consumed. */
        /* libmspack's read callback must satisfy the full input-buffer read.
         * Supply one complete 128 KiB buffer per XMem chunk and zero-pad only
         * after the real payload plus the two bytes of contiguous lookahead. */
        const size_t input_buffer_size = 131072;
        if (compressed + lookahead > input_buffer_size) {
            fprintf(stderr, "block=%u compressed input exceeds decoder buffer\\n", blocks);
            status = 1; break;
        }
        size_t chunk_len = input_buffer_size;
        unsigned char *chunk = (unsigned char *)malloc(chunk_len);
        if (!chunk) { fprintf(stderr, "out of memory\n"); status = 1; break; }
        memcpy(chunk, data + payload, compressed + lookahead);
        memset(chunk + compressed + lookahead, 0, 256);
        in.input = chunk;
        in.input_len = chunk_len;
        in.input_pos = 0;

        size_t before = out.output_len;
        int rc = lzxd_decompress(decoder, (off_t)output);
        free(chunk);
        if (rc != MSPACK_ERR_OK) {
            fprintf(stderr, "lzxd_decompress block=%u rc=%d bits_left=%u input_end=%u\n",
                    blocks, rc, decoder->bits_left, decoder->input_end);
            status = 1; break;
        }
        size_t produced = out.output_len - before;
        if (produced != output) {
            fprintf(stderr, "block=%u produced=%zu expected=%zu\n", blocks, produced, output);
            status = 1; break;
        }
        total_out += produced;
        blocks++;

        /* XMem restarts the bit reader per block but retains all LZX state. */
        decoder->i_ptr = decoder->i_end = decoder->inbuf;
        decoder->bit_buffer = 0;
        decoder->bits_left = 0;
        decoder->input_end = 0;
        pos = payload_end + suffix;
    }
    if (!status && pos != length) {
        fprintf(stderr, "unconsumed input: %zu bytes\n", length - pos); status = 1;
    }
    if (!status && total_out != expected) {
        fprintf(stderr, "total output=%zu expected=%lu\n", total_out, expected); status = 1;
    }
    if (!status && write_all(argv[2], out.output, out.output_len)) {
        perror("write output"); status = 1;
    }
    if (!status) {
        fprintf(stdout, "decoder=libmspack-lzxd-chunk-reset\nblocks=%u\noutput_bytes=%zu\n", blocks, total_out);
    }
    lzxd_free(decoder);
    free(data); free(out.output);
    return status;
}
