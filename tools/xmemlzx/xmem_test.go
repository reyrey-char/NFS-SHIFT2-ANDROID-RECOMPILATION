package main

import (
	"bytes"
	"encoding/binary"
	"os"
	"testing"

	lzx "github.com/kentalee/go-lzx"
)

func TestRunAcceptsArgumentsWithOrWithoutExecutable(t *testing.T) {
	for _, includeExecutable := range []bool{false, true} {
		args := []string{"-in", "/path/that/does/not/exist", "-out", "unused", "-expected-size", "1"}
		if includeExecutable {
			args = append([]string{os.Args[0]}, args...)
		}

		var stdout, stderr bytes.Buffer
		code := run(args, &stdout, &stderr)
		if code != 1 {
			t.Fatalf("run(includeExecutable=%t) exit = %d, want 1; stderr=%q", includeExecutable, code, stderr.String())
		}
		if !bytes.Contains(stderr.Bytes(), []byte("read input:")) {
			t.Fatalf("run(includeExecutable=%t) did not reach input read; stderr=%q", includeExecutable, stderr.String())
		}
	}
}

func TestParseXMemShortAndExtendedBlocks(t *testing.T) {
	input := []byte{
		0x00, 0x02, 0xaa, 0xbb, // short: 2 compressed, 32 KiB output
		0xff, 0x00, 0x03, 0x00, 0x02, 0xcc, 0xdd, // extended: 3 output, 2 compressed
		0, 0, 0, 0, 0, // mandatory extended suffix
	}
	blocks, err := parseXMemBlocks(input)
	if err != nil {
		t.Fatalf("parseXMemBlocks() error = %v", err)
	}
	if len(blocks) != 2 {
		t.Fatalf("got %d blocks, want 2", len(blocks))
	}
	if blocks[0].OutputSize != 0x8000 || blocks[0].Extended || !bytes.Equal(blocks[0].Payload, []byte{0xaa, 0xbb}) {
		t.Fatalf("short block parsed incorrectly: %+v", blocks[0])
	}
	if blocks[1].OutputSize != 3 || !blocks[1].Extended || !bytes.Equal(blocks[1].Payload, []byte{0xcc, 0xdd}) {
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
	input := append(encodeExtendedXMemBlock(firstPayload, 3), encodeExtendedXMemBlock(secondPayload, 3)...)
	input = append(input, encodeExtendedXMemBlock(thirdPayload, 3)...)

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
		if _, err = decoder.DecodeTo(block.Payload, block.OutputSize, &output); err != nil {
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
