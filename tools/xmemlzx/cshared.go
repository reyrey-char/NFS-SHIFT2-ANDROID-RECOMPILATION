package main

/*
#include <stddef.h>
#include <stdint.h>
#include <string.h>
*/
import "C"

import (
	"bytes"
	"unsafe"

	lzx "github.com/kentalee/go-lzx"
)

const (
	maxCSharedInputSize  = 512 * 1024 * 1024
	maxCSharedOutputSize = 512 * 1024 * 1024
)

//export XMemDecoderVersion
func XMemDecoderVersion() C.uint32_t {
	return 1
}

//export XMemDecode
func XMemDecode(input *C.uint8_t, inputLen C.size_t,
	output *C.uint8_t, outputCap C.size_t, outputLen *C.size_t,
	expectedSize C.uint64_t, expectedCRC C.uint32_t) (status C.int) {
	defer func() {
		if recover() != nil {
			status = -10
			if outputLen != nil {
				*outputLen = 0
			}
		}
	}()
	if outputLen != nil {
		*outputLen = 0
	}
	if input == nil || inputLen == 0 || output == nil || outputLen == nil {
		return -1
	}
	if uint64(inputLen) > maxCSharedInputSize || uint64(expectedSize) == 0 ||
		uint64(expectedSize) > maxCSharedOutputSize || uint64(outputCap) < uint64(expectedSize) {
		return -2
	}

	inputBytes := C.GoBytes(unsafe.Pointer(input), C.int(inputLen))
	if bffStoredCRC32(inputBytes) != uint32(expectedCRC) {
		return -3
	}
	blocks, err := parseXMemBlocks(inputBytes)
	if err != nil {
		return -4
	}

	var declaredTotal uint64
	for _, block := range blocks {
		if declaredTotal > ^uint64(0)-uint64(block.OutputSize) {
			return -5
		}
		declaredTotal += uint64(block.OutputSize)
	}
	if declaredTotal != uint64(expectedSize) {
		return -6
	}

	decoder, err := lzx.NewChunkDecoder(lzx.Config{
		WindowBits: 17,
		IntelE8:    lzx.IntelE8Disabled,
	})
	if err != nil {
		return -7
	}
	var decoded bytes.Buffer
	decoded.Grow(int(expectedSize))
	for _, block := range blocks {
		chunkInput := make([]byte, 0, len(block.Payload)+len(block.Lookahead))
		chunkInput = append(chunkInput, block.Payload...)
		chunkInput = append(chunkInput, block.Lookahead...)
		written, decodeErr := decoder.DecodeTo(chunkInput, block.OutputSize, &decoded)
		if decodeErr != nil || written != int64(block.OutputSize) {
			return -8
		}
	}
	result := decoded.Bytes()
	if uint64(len(result)) != uint64(expectedSize) || len(result) == 0 {
		return -9
	}
	C.memcpy(unsafe.Pointer(output), unsafe.Pointer(&result[0]), C.size_t(len(result)))
	*outputLen = C.size_t(len(result))
	return 0
}
