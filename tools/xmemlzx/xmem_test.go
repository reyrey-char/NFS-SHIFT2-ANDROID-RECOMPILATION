package main

import (
	"bytes"
	"encoding/binary"
	"fmt"
	"hash/crc32"
	"os"
	"path/filepath"
	"strings"
	"testing"

	lzx "github.com/kentalee/go-lzx"
)

func TestRunAcceptsArgumentsWithOrWithoutExecutable(t *testing.T) {
	tests := []struct {
		name  string
		argv0 string
	}{
		{name: "without executable"},
		{name: "absolute executable path", argv0: "/data/data/com.termux/files/home/tools/xmemlzx"},
		{name: "relative executable path", argv0: "./xmemlzx"},
		{name: "bare executable name", argv0: "xmemlzx"},
	}
	for _, test := range tests {
		t.Run(test.name, func(t *testing.T) {
			args := []string{"-in", "/path/that/does/not/exist", "-out", "unused", "-expected-size", "1"}
			if test.argv0 != "" {
				args = append([]string{test.argv0}, args...)
			}

			var stdout, stderr bytes.Buffer
			code := run(args, &stdout, &stderr)
			if code != 1 {
				t.Fatalf("run() exit = %d, want 1; stderr=%q", code, stderr.String())
			}
			if !bytes.Contains(stderr.Bytes(), []byte("read input:")) {
				t.Fatalf("run() did not reach input read; stderr=%q", stderr.String())
			}
		})
	}
	// A positional argument that is not an executable must not be silently
	// discarded as argv[0].
	var stdout, stderr bytes.Buffer
	code := run([]string{"unexpected", "-in", "/missing", "-out", "unused", "-expected-size", "1"}, &stdout, &stderr)
	if code != 2 {
		t.Fatalf("run() with unexpected positional argument exit = %d, want 2; stderr=%q", code, stderr.String())
	}
}

func TestParseXMemShortAndExtendedBlocks(t *testing.T) {
	input := []byte{
		0x00, 0x02, 0xaa, 0xbb, // short: 2 compressed, 32 KiB output
		0xff, 0x00, 0x03, 0x00, 0x02, 0xcc, 0xdd, // extended: 3 output, 2 compressed
		0x4c, 0x71, 0xc8, 0x84, 0x1d, // preserve non-zero suffix bytes
	}
	blocks, err := parseXMemBlocks(input)
	if err != nil {
		t.Fatalf("parseXMemBlocks() error = %v", err)
	}
	if len(blocks) != 2 {
		t.Fatalf("got %d blocks, want 2", len(blocks))
	}
	if blocks[0].OutputSize != 0x8000 || blocks[0].Extended || !bytes.Equal(blocks[0].Payload, []byte{0xaa, 0xbb}) || !bytes.Equal(blocks[0].Lookahead, []byte{0xff, 0x00}) {
		t.Fatalf("short block parsed incorrectly: %+v", blocks[0])
	}
	if blocks[1].OutputSize != 3 || !blocks[1].Extended || !bytes.Equal(blocks[1].Payload, []byte{0xcc, 0xdd}) || !bytes.Equal(blocks[1].Trailer, []byte{0x4c, 0x71, 0xc8, 0x84, 0x1d}) || !bytes.Equal(blocks[1].Lookahead, []byte{0x4c, 0x71}) {
		t.Fatalf("extended block parsed incorrectly: %+v", blocks[1])
	}
}

func TestParseXMemRejectsMalformedInput(t *testing.T) {
	tests := []struct {
		name string
		data []byte
	}{
		{"empty", nil},
		{"short header", []byte{0x01}},
		{"extended header", []byte{0xff, 0x00, 0x01, 0x00}},
		{"zero short payload", []byte{0x00, 0x00}},
		{"zero extended output", []byte{0xff, 0x00, 0x00, 0x00, 0x01, 0xaa, 0, 0, 0, 0, 0}},
		{"zero extended compressed", []byte{0xff, 0x00, 0x01, 0x00, 0x00, 0, 0, 0, 0, 0}},
		{"short payload overrun", []byte{0x00, 0x02, 0xaa}},
		{"extended payload overrun", []byte{0xff, 0x00, 0x01, 0x00, 0x02, 0xaa}},
		{"extended suffix truncated", []byte{0xff, 0x00, 0x01, 0x00, 0x01, 0xaa, 0, 0}},
	}
	for _, test := range tests {
		t.Run(test.name, func(t *testing.T) {
			if _, err := parseXMemBlocks(test.data); err == nil {
				t.Fatal("parseXMemBlocks() succeeded, want error")
			}
		})
	}
}

// This synthetic stream contains one uncompressed LZX block whose six raw
// output bytes are split across two independently framed XMem blocks. It
// verifies that ChunkDecoder resets its bit reader per XMem block while
// retaining the active LZX block and output state.
func TestDecodeAcrossXMemChunkBoundary(t *testing.T) {
	firstPayload := makeUncompressedLZXPrefix([]byte("abc"), 6, true)
	secondPayload := []byte("def")
	thirdPayload := makeUncompressedLZXPrefix([]byte("ghi"), 3, false)
	firstBlock := encodeExtendedXMemBlock(firstPayload, 3)
	secondBlock := encodeExtendedXMemBlock(secondPayload, 3)
	thirdBlock := encodeExtendedXMemBlock(thirdPayload, 3)
	// Non-zero suffix bytes are visible to compressed bitstream lookahead,
	// but must not be mistaken for raw bytes in an uncompressed LZX block.
	copy(firstBlock[len(firstBlock)-5:], []byte{0x91, 0x82, 0x73, 0x64, 0x55})
	copy(secondBlock[len(secondBlock)-5:], []byte{0xa1, 0xb2, 0xc3, 0xd4, 0xe5})
	copy(thirdBlock[len(thirdBlock)-5:], []byte{0xf1, 0xe2, 0xd3, 0xc4, 0xb5})
	input := append(firstBlock, secondBlock...)
	input = append(input, thirdBlock...)

	blocks, err := parseXMemBlocks(input)
	if err != nil {
		t.Fatalf("parseXMemBlocks() error = %v", err)
	}
	decoder, err := lzx.NewChunkDecoder(lzx.Config{WindowBits: 17, IntelE8: lzx.IntelE8Disabled})
	if err != nil {
		t.Fatalf("NewChunkDecoder() error = %v", err)
	}

	var output bytes.Buffer
	for i, block := range blocks {
		chunkInput := append(append([]byte(nil), block.Payload...), block.Lookahead...)
		if _, err = decoder.DecodeTo(chunkInput, block.OutputSize, &output); err != nil {
			t.Fatalf("DecodeTo(block %d) error = %v", i, err)
		}
	}
	if got, want := output.Bytes(), []byte("abcdefghi"); !bytes.Equal(got, want) {
		t.Fatalf("decoded output = %q, want %q", got, want)
	}
	if state := decoder.State(); state.DecodedBytes != 9 {
		t.Fatalf("decoded byte state = %d, want 9", state.DecodedBytes)
	}
}

func makeUncompressedLZXPrefix(firstRawBytes []byte, blockOutputSize int, includeStreamHeader bool) []byte {
	// The optional Intel header appears only once at the start of the logical stream.
	// Block header: type 3 (uncompressed), followed by a 24-bit output length.
	bits := make([]byte, 0, 4)
	writeBits := func(value uint32, count int) {
		for bit := count - 1; bit >= 0; bit-- {
			bits = append(bits, byte((value>>bit)&1))
		}
	}
	if includeStreamHeader {
		writeBits(0, 1)
	}
	writeBits(3, 3)
	writeBits(uint32(blockOutputSize), 24)
	for len(bits)%16 != 0 {
		bits = append(bits, 0)
	}
	stream := make([]byte, 0, 16+len(firstRawBytes))
	for offset := 0; offset < len(bits); offset += 16 {
		var word uint16
		for i := 0; i < 16; i++ {
			word = word<<1 | uint16(bits[offset+i])
		}
		stream = binary.LittleEndian.AppendUint16(stream, word)
	}
	for range 3 {
		stream = binary.LittleEndian.AppendUint32(stream, 1)
	}
	return append(stream, firstRawBytes...)
}

func encodeExtendedXMemBlock(payload []byte, outputSize int) []byte {
	out := []byte{0xff, byte(outputSize >> 8), byte(outputSize), byte(len(payload) >> 8), byte(len(payload))}
	out = append(out, payload...)
	return append(out, 0, 0, 0, 0, 0)
}

func TestBFFStoredCRC32UsesComplementedIEEEChecksum(t *testing.T) {
	const input = "123456789"
	if got, want := bffStoredCRC32([]byte(input)), uint32(0x340bc6d9); got != want {
		t.Fatalf("bffStoredCRC32(%q) = %08x, want %08x", input, got, want)
	}
	if got := crc32.ChecksumIEEE([]byte(input)); got != 0xcbf43926 {
		t.Fatalf("test vector IEEE CRC32 = %08x, want cbf43926", got)
	}
}

func TestRunValidatesBFFStoredCRCNotDecodedOutputCRC(t *testing.T) {
	input := encodeExtendedXMemBlock(makeUncompressedLZXPrefix([]byte("abc"), 3, true), 3)
	dir := t.TempDir()
	inputPath := filepath.Join(dir, "input.xmem")
	if err := os.WriteFile(inputPath, input, 0o600); err != nil {
		t.Fatal(err)
	}

	t.Run("accepts stored BFF CRC", func(t *testing.T) {
		outputPath := filepath.Join(dir, "valid.bin")
		var stdout, stderr bytes.Buffer
		expected := fmt.Sprintf("%08x", bffStoredCRC32(input))
		code := run([]string{"-in", inputPath, "-out", outputPath, "-expected-size", "3", "-expected-crc32", expected}, &stdout, &stderr)
		if code != 0 {
			t.Fatalf("run() exit = %d, stderr=%q stdout=%q", code, stderr.String(), stdout.String())
		}
		if !strings.Contains(stdout.String(), "stored_crc32_match=true") {
			t.Fatalf("stored CRC match was not reported: %q", stdout.String())
		}
		decoded, err := os.ReadFile(outputPath)
		if err != nil {
			t.Fatal(err)
		}
		if !bytes.Equal(decoded, []byte("abc")) {
			t.Fatalf("decoded output = %q, want abc", decoded)
		}
	})

	t.Run("rejects decoded-output CRC as BFF CRC", func(t *testing.T) {
		outputPath := filepath.Join(dir, "wrong-crc.bin")
		var stdout, stderr bytes.Buffer
		outputCRC := fmt.Sprintf("%08x", crc32.ChecksumIEEE([]byte("abc")))
		code := run([]string{"-in", inputPath, "-out", outputPath, "-expected-size", "3", "-expected-crc32", outputCRC}, &stdout, &stderr)
		if code != 1 {
			t.Fatalf("run() exit = %d, want 1; stdout=%q stderr=%q", code, stdout.String(), stderr.String())
		}
		if !strings.Contains(stdout.String(), "stored_crc32_match=false") {
			t.Fatalf("stored CRC mismatch was not reported: %q", stdout.String())
		}
	})
}
