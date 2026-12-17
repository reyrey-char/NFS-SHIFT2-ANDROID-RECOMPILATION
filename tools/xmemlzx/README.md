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
payload plus up to two actual bytes immediately following it. For ordinary
short blocks these are the next XMem header bytes; after extended blocks they
are the first two bytes of the five-byte suffix. This mirrors the custom
OpenAssetTools LZX reader, whose 16-bit refill may advance up to two bytes past
the declared compressed payload before its boundary check.

QuickBMS' Windows path has two distinct cases: the special
`XCOMPRESS_FILE_IDENTIFIER_LZXNATIVE` wrapper zeroes 16 bytes after each
individually framed sub-block, while the raw XMem path used by Shift BFF entries
passes the entire stream to `XMemDecompress` and appends 16 zero bytes only at
the end of the whole stream. The per-sub-block zeroing rule must not be applied
to raw BFF XMem entries.

go-lzx also appends two virtual zero bytes after every supplied chunk. The
source audit supports the two-byte real lookahead allowance for the configured
17-bit window: Huffman lookahead is at most 16 bits, match-offset extra bits
are at most 15 bits, and the 3-bit block type plus 24-bit block length needs
only one additional 16-bit refill after the first word. The only 32-bit read
is the optional Intel file-size field at stream start; both supplied samples
have its marker clear. This is a source-level bound. Independent OpenAssetTools decoding has since confirmed byte-for-byte equality for seven real entries spanning FSB, DDS, MEB, BML, and SGB; see `docs/XMEM_LZX_BLOCK_STATE.md` for hashes and scope.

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
Alpental) are the BFF index CRCs. For these BFF v3 entries, the stored value is
the bitwise complement of IEEE CRC32 over the compressed bytes as stored in
the archive (`^crc32.ChecksumIEEE(input)`). This is verified against both
recovered samples: Cobra's compressed-stream CRC32 is `9ad65672` and its
complement is `6529a98d`; Alpental's is `343442bd` and its complement is
`cbcbbd42`. Accordingly, `-expected-crc32` validates the stored compressed
input, while `output_crc32` reports the decoded output checksum separately. The Go decoder produced output CRC32 `666d4daf` for Cobra and `1522755a` for Alpental. An independent OpenAssetTools LZX reference produced byte-for-byte identical output for all seven samples, including additional FSB, DDS, MEB, and BML entries; full SHA-256 values are recorded in `docs/XMEM_LZX_BLOCK_STATE.md`. This proves compatibility for these seven entries, not every stream in the archives.
The declared output sizes are `1371328` bytes for
Cobra and `1061564` bytes for Alpental.

CI also smoke-tests the built executable with valid flags and a deliberately
missing input file, ensuring argument parsing reaches file I/O rather than
printing usage.

This is an offline asset-validation utility, not yet an Android runtime
integration.
