/*
 * Standalone diagnostic harness for libmspack's internal LZX decoder.
 *
 * This file contains only project-owned glue. It includes the internal
 * lzxd.h API from a separately obtained libmspack source checkout at build
 * time; no libmspack source is copied into this repository.
 */
#define _FILE_OFFSET_BITS 64

#include <errno.h>
#include <inttypes.h>
#include <limits.h>
#include <stdarg.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/types.h>

#include <mspack.h>
#include <lzx.h>

struct memory_file {
    struct mspack_file base;
    const unsigned char *input;
    size_t input_size;
    size_t input_pos;
    unsigned char *output;
    size_t output_capacity;
    size_t output_pos;
    size_t bytes_read;
    int xmem_block_framing;
    size_t block_remaining;
    size_t source_bytes_consumed;
    size_t blocks_read;
    uint64_t declared_block_output_total;
    int framing_error;
};

static int memory_read(struct mspack_file *file, void *buffer, int bytes)
{
    struct memory_file *memory = (struct memory_file *) file;
    size_t remaining;
    size_t count;

    if (bytes < 0) return -1;
    if (bytes == 0) return 0;

    if (memory->xmem_block_framing) {
        if (memory->block_remaining == 0) {
            size_t header_size;
            size_t compressed_size;
            uint64_t uncompressed_size = UINT64_C(32768);

            if (memory->input_pos >= memory->input_size) return 0;
            if (memory->input[memory->input_pos] == 0xff) {
                uint16_t uncompressed_size;
                if (memory->input_size - memory->input_pos < 5) {
                    memory->framing_error = 1;
                    return -1;
                }
                uncompressed_size =
                    (uint16_t)(((uint16_t) memory->input[memory->input_pos + 1] << 8) |
                               memory->input[memory->input_pos + 2]);
                compressed_size =
                    ((size_t) memory->input[memory->input_pos + 3] << 8) |
                    memory->input[memory->input_pos + 4];
                header_size = 5;
                if (uncompressed_size == 0) {
                    memory->framing_error = 1;
                    return -1;
                }
            } else {
                if (memory->input_size - memory->input_pos < 2) {
                    memory->framing_error = 1;
                    return -1;
                }
                compressed_size =
                    ((size_t) memory->input[memory->input_pos] << 8) |
                    memory->input[memory->input_pos + 1];
                header_size = 2;
            }

            /* A zero-sized short header is the stream terminator/padding. */
            memory->input_pos += header_size;
            memory->source_bytes_consumed += header_size;
            if (compressed_size == 0) return 0;
            if (compressed_size > memory->input_size - memory->input_pos) {
                memory->framing_error = 1;
                return -1;
            }
            memory->block_remaining = compressed_size;
            memory->declared_block_output_total += uncompressed_size;
            memory->blocks_read++;
        }

        count = (size_t) bytes;
        if (count > memory->block_remaining) count = memory->block_remaining;
        memcpy(buffer, memory->input + memory->input_pos, count);
        memory->input_pos += count;
        memory->block_remaining -= count;
        memory->bytes_read += count;
        memory->source_bytes_consumed += count;
        return (int) count;
    }

    remaining = memory->input_size - memory->input_pos;
    count = (size_t) bytes;
    if (count > remaining) count = remaining;
    if (count) {
        memcpy(buffer, memory->input + memory->input_pos, count);
        memory->input_pos += count;
        memory->bytes_read += count;
        memory->source_bytes_consumed += count;
    }
    return (int) count;
}

static int memory_write(struct mspack_file *file, void *buffer, int bytes)
{
    struct memory_file *memory = (struct memory_file *) file;
    size_t count;

    if (bytes < 0) return -1;
    count = (size_t) bytes;
    if (count > memory->output_capacity - memory->output_pos) return 0;
    if (count) {
        memcpy(memory->output + memory->output_pos, buffer, count);
        memory->output_pos += count;
    }
    return (int) count;
}

static void *memory_alloc(struct mspack_system *system, size_t bytes)
{
    (void) system;
    return malloc(bytes ? bytes : 1);
}

static void memory_free(void *pointer)
{
    free(pointer);
}

static void memory_copy(void *source, void *destination, size_t bytes)
{
    memcpy(destination, source, bytes);
}

static void memory_message(struct mspack_file *file, const char *format, ...)
{
    va_list args;
    (void) file;
    va_start(args, format);
    vfprintf(stderr, format, args);
    fputc('\n', stderr);
    va_end(args);
}

static int load_file(const char *path, unsigned char **data, size_t *size)
{
    FILE *file = fopen(path, "rb");
    long length;
    size_t count;

    if (!file) {
        fprintf(stderr, "cannot open input '%s': %s\n", path, strerror(errno));
        return -1;
    }
    if (fseek(file, 0, SEEK_END) != 0 || (length = ftell(file)) < 0 ||
        fseek(file, 0, SEEK_SET) != 0) {
        fprintf(stderr, "cannot determine input length: %s\n", strerror(errno));
        fclose(file);
        return -1;
    }
    *size = (size_t) length;
    *data = (unsigned char *) malloc(*size ? *size : 1);
    if (!*data) {
        fprintf(stderr, "out of memory loading input\n");
        fclose(file);
        return -1;
    }
    count = fread(*data, 1, *size, file);
    if (count != *size || ferror(file)) {
        fprintf(stderr, "short read from input '%s'\n", path);
        free(*data);
        *data = NULL;
        fclose(file);
        return -1;
    }
    fclose(file);
    return 0;
}

static int save_file(const char *path, const unsigned char *data, size_t size)
{
    FILE *file = fopen(path, "wb");
    size_t count;

    if (!file) {
        fprintf(stderr, "cannot open output '%s': %s\n", path, strerror(errno));
        return -1;
    }
    count = fwrite(data, 1, size, file);
    {
        int close_result = fclose(file);
        if (count != size || close_result != 0) {
            fprintf(stderr, "failed writing output '%s'\n", path);
            return -1;
        }
    }
    return 0;
}

static uint32_t crc32_bytes(const unsigned char *data, size_t size)
{
    uint32_t crc = UINT32_C(0xffffffff);
    size_t i;
    int bit;

    for (i = 0; i < size; i++) {
        crc ^= data[i];
        for (bit = 0; bit < 8; bit++) {
            uint32_t mask = (uint32_t) -(int32_t) (crc & 1U);
            crc = (crc >> 1) ^ (UINT32_C(0xedb88320) & mask);
        }
    }
    return crc ^ UINT32_C(0xffffffff);
}

static int parse_u64(const char *text, uint64_t *value)
{
    char *end = NULL;
    unsigned long long parsed;

    if (!text || !*text || *text == '-') return -1;
    errno = 0;
    parsed = strtoull(text, &end, 10);
    if (errno || !end || *end) return -1;
    *value = (uint64_t) parsed;
    return 0;
}

static void usage(const char *program)
{
    fprintf(stderr,
        "Usage: %s --input STREAM --output FILE --expected-size N [options]\n"
        "Options:\n"
        "  --window-bits N          LZX window bits (default: 17)\n"
        "  --reset-interval N       LZX reset interval in frames (default: 0)\n"
        "  --input-buffer N         Decoder input buffer bytes (default: 262144)\n"
        "  --mode regular|delta     LZX stream mode (default: regular)\n"
        "  --input-framing raw|xmem-blocks  Preserve XMem block headers (default: raw)\n"
        "  --extra-zero-padding N   Append N zero bytes to decoder input (default: 0)\n",
        program);
}

int main(int argc, char **argv)
{
    const char *input_path = NULL;
    const char *output_path = NULL;
    const char *mode = "regular";
    const char *input_framing = "raw";
    uint64_t expected_size = 0, window_bits = 17, reset_interval = 0;
    uint64_t input_buffer = 262144, extra_padding = 0;
    unsigned char *input_data = NULL;
    unsigned char *output_data = NULL;
    size_t input_size = 0, supplied_input_size;
    size_t output_capacity;
    size_t i;
    int is_delta = 0, decode_result;
    struct memory_file input_file = {0};
    struct memory_file output_file = {0};
    struct mspack_system system = {0};
    struct lzxd_stream *decoder;
    uint32_t crc;

    for (i = 1; i < (size_t) argc; i++) {
        const char *option = argv[i];
        const char *value;
        uint64_t *target = NULL;

        if (!strcmp(option, "--help") || !strcmp(option, "-h")) {
            usage(argv[0]);
            return 0;
        }
        if (!strcmp(option, "--input") || !strcmp(option, "--output") ||
            !strcmp(option, "--expected-size") || !strcmp(option, "--window-bits") ||
            !strcmp(option, "--reset-interval") || !strcmp(option, "--input-buffer") ||
            !strcmp(option, "--mode") || !strcmp(option, "--input-framing") ||
            !strcmp(option, "--extra-zero-padding")) {
            if (++i >= (size_t) argc) {
                usage(argv[0]);
                return 2;
            }
            value = argv[i];
        } else {
            usage(argv[0]);
            return 2;
        }

        if (!strcmp(option, "--input")) input_path = value;
        else if (!strcmp(option, "--output")) output_path = value;
        else if (!strcmp(option, "--mode")) mode = value;
        else if (!strcmp(option, "--input-framing")) input_framing = value;
        else {
            if (!strcmp(option, "--expected-size")) target = &expected_size;
            else if (!strcmp(option, "--window-bits")) target = &window_bits;
            else if (!strcmp(option, "--reset-interval")) target = &reset_interval;
            else if (!strcmp(option, "--input-buffer")) target = &input_buffer;
            else if (!strcmp(option, "--extra-zero-padding")) target = &extra_padding;
            if (parse_u64(value, target) != 0) {
                fprintf(stderr, "invalid numeric value for %s: %s\n", option, value);
                return 2;
            }
        }
    }

    if (!input_path || !output_path || !expected_size ||
        expected_size > SIZE_MAX || expected_size > (uint64_t) LLONG_MAX ||
        window_bits > INT_MAX || reset_interval > INT_MAX ||
        input_buffer > INT_MAX || extra_padding > SIZE_MAX ||
        (strcmp(mode, "regular") && strcmp(mode, "delta")) ||
        (strcmp(input_framing, "raw") && strcmp(input_framing, "xmem-blocks"))) {
        usage(argv[0]);
        return 2;
    }
    is_delta = !strcmp(mode, "delta");

    if (load_file(input_path, &input_data, &input_size) != 0) return 1;
    if ((size_t) extra_padding > SIZE_MAX - input_size) {
        fprintf(stderr, "input padding size overflow\n");
        free(input_data);
        return 1;
    }
    supplied_input_size = input_size + (size_t) extra_padding;
    if (extra_padding) {
        unsigned char *grown = (unsigned char *) realloc(input_data, supplied_input_size);
        if (!grown) {
            fprintf(stderr, "out of memory adding input padding\n");
            free(input_data);
            return 1;
        }
        input_data = grown;
        memset(input_data + input_size, 0, (size_t) extra_padding);
    }

    output_capacity = (size_t) expected_size;
    output_data = (unsigned char *) calloc(output_capacity ? output_capacity : 1, 1);
    if (!output_data) {
        fprintf(stderr, "out of memory allocating output\n");
        free(input_data);
        return 1;
    }

    input_file.input = input_data;
    input_file.input_size = supplied_input_size;
    input_file.xmem_block_framing = !strcmp(input_framing, "xmem-blocks");
    output_file.output = output_data;
    output_file.output_capacity = output_capacity;

    system.read = memory_read;
    system.write = memory_write;
    system.message = memory_message;
    system.alloc = memory_alloc;
    system.free = memory_free;
    system.copy = memory_copy;

    decoder = lzxd_init(&system,
                        (struct mspack_file *) &input_file,
                        (struct mspack_file *) &output_file,
                        (int) window_bits,
                        (int) reset_interval,
                        (int) input_buffer,
                        (off_t) expected_size,
                        (char) is_delta);
    if (!decoder) {
        fprintf(stderr, "lzxd_init failed (window=%" PRIu64 ", mode=%s)\n",
                window_bits, mode);
        free(output_data);
        free(input_data);
        return 1;
    }

    decode_result = lzxd_decompress(decoder, (off_t) expected_size);
    crc = crc32_bytes(output_data, output_file.output_pos);

    if (save_file(output_path, output_data, output_file.output_pos) != 0) {
        lzxd_free(decoder);
        free(output_data);
        free(input_data);
        return 1;
    }

    printf("decoder=libmspack-lzxd\n");
    printf("mode=%s\n", mode);
    printf("input_framing=%s\n", input_framing);
    printf("window_bits=%" PRIu64 "\n", window_bits);
    printf("reset_interval=%" PRIu64 "\n", reset_interval);
    printf("input_buffer=%" PRIu64 "\n", input_buffer);
    printf("source_input_size=%zu\n", input_size);
    printf("extra_zero_padding=%" PRIu64 "\n", extra_padding);
    printf("input_bytes_read=%zu\n", input_file.bytes_read);
    printf("source_bytes_consumed=%zu\n", input_file.source_bytes_consumed);
    printf("xmem_blocks_read=%zu\n", input_file.blocks_read);
    printf("declared_block_output_total=%" PRIu64 "\n",
           input_file.declared_block_output_total);
    printf("framing_error=%d\n", input_file.framing_error);
    printf("input_bytes_supplied=%zu\n", supplied_input_size);
    printf("expected_output_size=%" PRIu64 "\n", expected_size);
    printf("actual_output_size=%zu\n", output_file.output_pos);
    printf("output_crc32=%08" PRIx32 "\n", crc);
    printf("decode_result=%d\n", decode_result);
    printf("intel_header_read=%u\n", decoder->header_read);
    printf("intel_filesize=%d\n", decoder->intel_filesize);
    printf("intel_e8_symbol_seen=%u\n", decoder->intel_started);
    printf("intel_transform_eligible=%u\n",
           (decoder->intel_filesize != 0 && decoder->intel_started) ? 1U : 0U);
    printf("frames_decoded=%u\n", decoder->frame);
    printf("block_bytes_remaining=%u\n", decoder->block_remaining);

    lzxd_free(decoder);
    free(output_data);
    free(input_data);
    return (decode_result == MSPACK_ERR_OK &&
            output_file.output_pos == output_capacity) ? 0 : 1;
}
