# XMem LZX validator

A metadata-bounded diagnostic tool for raw XMem-compressed BFF entries. It uses
the MIT-licensed `github.com/kentalee/go-lzx` `ChunkDecoder` as an independent
implementation candidate; no third-party decoder source is vendored.

The parser handles:
- short XMem headers: big-endian compressed size and 32 KiB output;
- extended headers: `FF`, big-endian output size, big-endian compressed size;
- the five-byte suffix after every extended block.

The decoder keeps one LZX context for the entry and supplies each XMem payload
as a separate chunk. This resets the bit reader at every XMem boundary while
retaining LZX history and block state. The decoder receives only the compressed
payload; go-lzx supplies two virtual zero bytes for a final 16-bit bitstream
refill. QuickBMS' Windows native-XMem path instead temporarily zeroes 16 bytes
after each payload before calling XMemDecompress. The two approaches avoid
exposing the next header or suffix, but they are different API contracts; the
two-byte Go padding is the amount required by go-lzx's own word reader.

Build and test:

```sh
cd tools/xmemlzx
go test ./...
go build -o xmemlzx .
```

Decode a locally extracted BFF entry (keep game data outside Git):

```sh
./xmemlzx -in cobra-427.fsb.xmem -out cobra-427.fsb \
  -expected-size 1371328 -expected-crc32 6529a98d
```

The CRC values in the examples (`6529a98d` for Cobra and `cbcbbd42` for
Alpental) are confirmed values stored in the supplied BFF index metadata:
`audio\\cars\\cobra_427.fsb` and `tracks\\alpental\\alpental.sgb`.
Their checksum scope is still unverified: the inventory proves the index
records the values, but does not prove whether they cover decoded output,
compressed bytes, or another representation. Treat them as expected output
CRC candidates, not as independent reference-output proof, until a known-good
decompressor output matches. The declared output sizes are `1371328` bytes for
Cobra and `1061564` bytes for Alpental.

CI also smoke-tests the built executable with valid flags and a deliberately
missing input file, ensuring argument parsing reaches file I/O rather than
printing usage.

This is an offline asset-validation utility, not yet an Android runtime
integration.
