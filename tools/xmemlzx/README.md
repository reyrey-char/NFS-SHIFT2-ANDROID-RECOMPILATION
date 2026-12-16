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
retaining LZX history and block state.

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

A zero exit status with `crc_match=true` is required before this decoder can be
considered compatible with the known sample. The Alpental target is
`1061564` bytes and CRC32 `cbcbbd42`.

CI also smoke-tests the built executable with valid flags and a deliberately
missing input file, ensuring argument parsing reaches file I/O rather than
printing usage.

This is an offline asset-validation utility, not yet an Android runtime
integration.
