# PC sample analysis: Alpental.bff

**Status:** read-only byte/string reconnaissance of one user-supplied PC ISO sample. No archive index has been parsed and no assets have been extracted or decoded.

## File identity

| Field | Value |
|---|---|
| Filename | `Alpental.bff` |
| Size | 5,184,378 bytes |
| SHA-256 | `555be7fd1c018619bbc09d38545c0336c1b62a4853c75c687aaaf447b3f55a8c` |
| First four bytes | `20 4B 41 50` |
| First four bytes (ASCII) | ` KAP` |
| Readable archive label | `Alpental` |

The first four bytes match the reversed-looking ` KAP` candidate already observed in other supplied samples. This alone does not establish archive endianness, platform variant, or index layout. The public Shift-family QuickBMS script's `PAK ` signature must not be silently equated with these bytes; the discrepancy remains open.

## Readable asset references observed

The file contains many readable path/name references under `tracks\\alpental\\`, including:

- Geometry/model references with `.meb` suffixes, such as `alpental_trackedge...`, `alpental_treewall...`, `alpental_twall...`, `hud_map.meb`, and `fakeraceline_loda...`.
- Material references with `.bmt` suffixes, including `ideal_line.bmt`, `grid1.bmt`, `finishline.bmt`, and `skid_rg.bmt`.
- Environment and event-object references with `.vhf` suffixes.
- Configuration/data references including `alpental.env.xml`, `alpental.xml`, `alpental.sgb`, `alpental.trd`, and `alpental.bml`.
- Environment audio/crowd references `tracks\\_data\\audio\\alpental.lsd` and `tracks\\_data\\crowds\\alpental.lod`.

These are strings present in the binary, not proof that each referenced resource is stored as a standalone entry in this archive or that its format has been decoded.

## Preliminary interpretation

This sample provides strong evidence that the track archive references a broad scene asset set: track-edge geometry, walls/barriers, trees, lights, grid/start/finish elements, skid marks, HUD map, event objects, environment configuration, and audio/crowd data.

A raw printable-string scan found hundreds of `.meb`-looking references and dozens of `.bmt`-looking references. These counts are heuristic string matches, not verified archive entry counts.

## Comparison with other supplied samples

- `AUDIOMOVIES.bff`: supplied earlier; previously observed first four bytes `20 4B 41 50`.
- `AC_Cobra_427.bff`: supplied earlier; previously observed first four bytes `20 4B 41 50`.
- `Alpental.bff`: current sample; first four bytes `20 4B 41 50`.

The shared four-byte prefix across three differently named content archives is useful evidence for a common family/container candidate, but it is not enough to implement an extractor.

## Not yet established

- Archive index/table structure, entry count, offsets, sizes, alignment, and compression.
- Whether the visible strings are index records, embedded manifests, or another metadata region.
- Byte order and exact platform/build variant.
- Internal formats of `.meb`, `.bmt`, `.vhf`, `.sgb`, `.trd`, `.bml`, `.lsd`, and `.lod`.
- Whether the referenced assets are all present in this archive.

## Next engineering step

Compare the first several hundred bytes and file tails of multiple BFF samples, then inspect candidate offsets and repeated record patterns. Build a parser only after the index layout is supported by at least two independent samples and bounds-checked against the full file. Keep copyrighted game data and extracted assets outside Git; commit only metadata, hashes, and project-owned tooling.
