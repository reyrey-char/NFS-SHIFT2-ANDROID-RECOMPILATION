package main

import (
	"flag"
	"fmt"
	"hash/crc32"
	"io"
	"os"
	"path/filepath"
	"strconv"
	"strings"

	lzx "github.com/kentalee/go-lzx"
)

type xmemBlock struct {
	Payload    []byte
	Lookahead  []byte
	Trailer    []byte
	OutputSize int
	Extended   bool
}

func bffStoredCRC32(data []byte) uint32 {
	return ^crc32.ChecksumIEEE(data)
}

// parseXMemBlocks parses raw XMem framing. Extended blocks carry a five-byte
// suffix after their compressed payload; it is skipped, never decoded.
func parseXMemBlocks(data []byte) ([]xmemBlock, error) {
	blocks := make([]xmemBlock, 0)
	for offset := 0; offset < len(data); {
		headerSize := 2
		suffixSize := 0
		outputSize := 0x8000
		var compressedSize int

		if data[offset] == 0xff {
			if len(data)-offset < 5 {
				return nil, fmt.Errorf("truncated extended header at offset %d", offset)
			}
			headerSize = 5
			suffixSize = 5
			outputSize = int(data[offset+1])<<8 | int(data[offset+2])
			compressedSize = int(data[offset+3])<<8 | int(data[offset+4])
		} else {
			if len(data)-offset < 2 {
				return nil, fmt.Errorf("truncated short header at offset %d", offset)
			}
			compressedSize = int(data[offset])<<8 | int(data[offset+1])
		}

		if compressedSize == 0 {
			return nil, fmt.Errorf("zero compressed size at offset %d", offset)
		}
		if outputSize == 0 {
			return nil, fmt.Errorf("zero output size at offset %d", offset)
		}

		payloadStart := offset + headerSize
		if compressedSize > len(data)-payloadStart {
			return nil, fmt.Errorf("compressed payload overruns input at offset %d", offset)
		}
		suffixStart := payloadStart + compressedSize
		lookaheadEnd := suffixStart + 2
		if lookaheadEnd > len(data) {
			lookaheadEnd = len(data)
		}
		if suffixSize > len(data)-suffixStart {
			return nil, fmt.Errorf("truncated %d-byte extended suffix at offset %d", suffixSize, offset)
		}

		blocks = append(blocks, xmemBlock{
			Payload:    data[payloadStart:suffixStart],
			Lookahead:  data[suffixStart:lookaheadEnd],
			Trailer:    data[suffixStart : suffixStart+suffixSize],
			OutputSize: outputSize,
			Extended:   suffixSize != 0,
		})
		offset = suffixStart + suffixSize
	}
	if len(blocks) == 0 {
		return nil, fmt.Errorf("input contains no XMem blocks")
	}
	return blocks, nil
}

func run(args []string, stdout, stderr io.Writer) int {
	// Accept both conventional flag arguments and argument slices that
	// accidentally include argv[0]. Executable names are either paths or
	// the validator's command name; ordinary positional arguments remain
	// available for the NArg() validation below.
	if len(args) > 0 && !strings.HasPrefix(args[0], "-") &&
		(strings.ContainsRune(args[0], os.PathSeparator) || filepath.Base(args[0]) == "xmemlzx") {
		args = args[1:]
	}
	flags := flag.NewFlagSet("xmemlzx", flag.ContinueOnError)
	flags.SetOutput(stderr)
	inputPath := flags.String("in", "", "input raw XMem stream")
	outputPath := flags.String("out", "", "decoded output file")
	expectedSize := flags.Uint64("expected-size", 0, "expected decoded size from BFF metadata (required)")
	expectedCRC := flags.String("expected-crc32", "", "optional BFF stored CRC32 in hexadecimal")
	windowBits := flags.Int("window-bits", 17, "LZX window bits (default 17)")
	if err := flags.Parse(args); err != nil {
		if err == flag.ErrHelp {
			return 0
		}
		return 2
	}
	if *inputPath == "" || *outputPath == "" || *expectedSize == 0 || flags.NArg() != 0 {
		fmt.Fprintln(stderr, "usage: xmemlzx -in STREAM -out FILE -expected-size N [-expected-crc32 HEX] [-window-bits 17]")
		return 2
	}
	if *windowBits < 15 || *windowBits > 21 {
		fmt.Fprintln(stderr, "window-bits must be between 15 and 21")
		return 2
	}

	var expectedCRCValue uint64
	if *expectedCRC != "" {
		parsed, err := strconv.ParseUint(*expectedCRC, 16, 32)
		if err != nil {
			fmt.Fprintf(stderr, "invalid expected-crc32 %q: %v\n", *expectedCRC, err)
			return 2
		}
		expectedCRCValue = parsed
	}

	input, err := os.ReadFile(*inputPath)
	if err != nil {
		fmt.Fprintf(stderr, "read input: %v\n", err)
		return 1
	}
	blocks, err := parseXMemBlocks(input)
	if err != nil {
		fmt.Fprintf(stderr, "parse XMem: %v\n", err)
		return 1
	}

	var declaredTotal uint64
	var compressedTotal uint64
	for i, block := range blocks {
		if declaredTotal > ^uint64(0)-uint64(block.OutputSize) {
			fmt.Fprintln(stderr, "declared output size overflow")
			return 1
		}
		declaredTotal += uint64(block.OutputSize)
		compressedTotal += uint64(len(block.Payload))
		if i == 0 && block.Extended {
			fmt.Fprintln(stderr, "warning: first XMem block is extended")
		}
	}
	if declaredTotal != *expectedSize {
		fmt.Fprintf(stderr, "declared block output total %d does not match expected size %d\n", declaredTotal, *expectedSize)
		return 1
	}

	outFile, err := os.Create(*outputPath)
	if err != nil {
		fmt.Fprintf(stderr, "create output: %v\n", err)
		return 1
	}
	hash := crc32.NewIEEE()
	writer := io.MultiWriter(outFile, hash)
	decoder, err := lzx.NewChunkDecoder(lzx.Config{
		WindowBits: *windowBits,
		IntelE8:    lzx.IntelE8Disabled,
	})
	if err != nil {
		fmt.Fprintf(stderr, "initialize LZX decoder: %v\n", err)
		_ = outFile.Close()
		return 1
	}

	var actualTotal uint64
	for i, block := range blocks {
		// OpenAssetTools' XMem wrapper passes the payload pointer and srcSize to
		// its LZX decoder. Its 16-bit refill can read up to two contiguous bytes
		// beyond srcSize, so provide the real suffix/next-header bytes here.
		// go-lzx additionally appends two virtual zero bytes after this input.
		// That is more permissive than OpenAssetTools if it needs >2 bytes
		// beyond srcSize; keep this as an unverified decoder limitation.
		chunkInput := make([]byte, 0, len(block.Payload)+len(block.Lookahead))
		chunkInput = append(chunkInput, block.Payload...)
		chunkInput = append(chunkInput, block.Lookahead...)
		written, decodeErr := decoder.DecodeTo(chunkInput, block.OutputSize, writer)
		actualTotal += uint64(written)
		if decodeErr != nil {
			fmt.Fprintf(stderr, "decode XMem block %d/%d (out=%d): %v\n", i+1, len(blocks), block.OutputSize, decodeErr)
			_ = outFile.Close()
			return 1
		}
		if written != int64(block.OutputSize) {
			fmt.Fprintf(stderr, "XMem block %d wrote %d bytes, expected %d\n", i+1, written, block.OutputSize)
			_ = outFile.Close()
			return 1
		}
	}
	if err := outFile.Close(); err != nil {
		fmt.Fprintf(stderr, "close output: %v\n", err)
		return 1
	}

	actualCRC := hash.Sum32()
	storedCRC := bffStoredCRC32(input)
	fmt.Fprintf(stdout, "decoder=go-lzx-chunkdecoder\n")
	fmt.Fprintf(stdout, "window_bits=%d\n", *windowBits)
	fmt.Fprintf(stdout, "xmem_blocks=%d\n", len(blocks))
	fmt.Fprintf(stdout, "compressed_payload_bytes=%d\n", compressedTotal)
	for i, block := range blocks {
		if len(block.Trailer) > 0 {
			fmt.Fprintf(stdout, "block_%d_trailer_hex=%x\n", i+1, block.Trailer)
		}
	}
	fmt.Fprintf(stdout, "declared_output_size=%d\n", declaredTotal)
	fmt.Fprintf(stdout, "actual_output_size=%d\n", actualTotal)
	fmt.Fprintf(stdout, "output_crc32=%08x\n", actualCRC)
	fmt.Fprintf(stdout, "stored_crc32=%08x\n", storedCRC)
	if *expectedCRC != "" {
		match := uint64(storedCRC) == expectedCRCValue
		fmt.Fprintf(stdout, "expected_crc32=%08x\n", uint32(expectedCRCValue))
		fmt.Fprintf(stdout, "stored_crc32_match=%t\n", match)
		if !match {
			return 1
		}
	}
	if actualTotal != *expectedSize {
		fmt.Fprintf(stderr, "actual output size %d does not match expected size %d\n", actualTotal, *expectedSize)
		return 1
	}
	return 0
}

func main() {
	os.Exit(run(os.Args, os.Stdout, os.Stderr))
}
