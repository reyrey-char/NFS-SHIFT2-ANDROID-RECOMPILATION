# Full XMem byte-comparison report

This report records the local decoder comparison completed on 2026-12-17. See [XMem/LZX block-state investigation](../XMEM_LZX_BLOCK_STATE.md) for decoder lifecycle and checksum-scope analysis.

**4,120 / 4,120 XMem entries byte-identical.**

The repository Go decoder (Go 1.26.12, pinned MIT go-lzx v1.0.0, 17-bit LZX window, Intel/E8 disabled) decoded every type-2 entry. Each output was compared byte-for-byte against a separately built OpenAssetTools LZX reference at commit e1e410b13757eaf7eb5fa8fce69d08928da4bab1.

| Archive | XMem entries | Blocks compared | Output bytes | Ordered output digest |
|---|---:|---:|---:|---|
| AC_Cobra_427.bff | 129 | 403 | 10,364,986 | 210b35e5b1e007253e70368d257762df6caf091b7b62176aa27cc9cdfbcfb365 |
| AUDIOMOVIES.bff | 33 | 90 | 2,400,888 | 37e71637c1059cdfa8bd6c1f7a2ab43858007361edcf77e95c21a34787520113 |
| Alpental.bff | 1,023 | 1,143 | 10,277,269 | e812b915ccb723fff54178d6c8c240907884f9da9e67d00a4da22315b3677db0 |
| MenuSetup.bff | 31 | 170 | 4,800,469 | 8a5d29768833f41f4e014d96f47481f940836dde3a0fb5393bbd100e0e3994b9 |
| MenuTextures.bff | 48 | 810 | 25,355,901 | b76fe75dbfaa8a5ea8cadc9637aba7aec66cbc2c4769aceb62a81018fb260868 |
| Menu_Background.bff | 27 | 315 | 9,553,216 | 7034e04a0443e7a33ffc9327ca180c66be9b98d4c859b05ee7f3607bc88eb948 |
| Shaders.bff | 2,829 | 3,460 | 66,027,728 | a53485fa060392017959b2865dd688a8c5299e82cc7c9b075c63dc995b66f950 |
| **Total** | **4,120** | **6,391** | **128,780,457** | — |

**Failures:** zero. For every entry, the Go CLI verified the BFF index's complemented IEEE CRC32 against the complete stored compressed XMem entry; both decoders reported the same block count; both outputs had the BFF-declared size; and the complete output byte arrays were identical.

The per-archive ordered digest is computed in BFF entry-index order by updating SHA-256 with each XMem entry's little-endian 32-bit entry index, little-endian 32-bit decoded length, and complete decoded output bytes. It is a reproducibility fingerprint, not a checksum stored in the BFF.



## Reproduction and boundaries

- Project decoder: tools/xmemlzx, Go 1.26.12, github.com/kentalee/go-lzx v1.0.0, 17-bit window, Intel/E8 disabled.
- Independent reference: OpenAssetTools LZX harness at commit e1e410b13757eaf7eb5fa8fce69d08928da4bab1; source/license kept outside this repository.
- Each BFF entry was passed through both decoders independently. The Go CLI checked the complemented IEEE CRC32 of the stored compressed XMem input against the BFF index before output comparison.
- Every decoded output matched the declared BFF size and the other decoder's complete output bytes.
- The ordered output digest uses little-endian entry index and decoded length followed by the full decoded bytes, in BFF index order.

No proprietary BFF archives, XMem payloads, decoded assets, or GPL reference source/binaries are committed. Results do not cover other archive variants, editions, platforms, or BFF type-1/type-3 compression.
