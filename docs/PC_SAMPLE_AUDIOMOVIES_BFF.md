# First inspected PC BFF sample: AUDIOMOVIES

**Status: sample inspected at byte/string level; archive index and payload layout are not yet parsed.**

## Provenance

- User supplied one extracted file from the PC Shift 2 ISO: `AUDIOMOVIES.bff`.
- The full ISO and extracted game data remain outside this repository.
- No copyrighted archive payload or extracted media is committed.

## File metadata

- File name: `AUDIOMOVIES.bff`
- Size: 1,963,094 bytes
- SHA-256: `0f2f59f9552312c9b78cff9d812656257900e954ef40124951b2269cf9d9becc`
- First four bytes (hex): `20 4B 41 50`
- First four bytes (ASCII): ` KAP`
- Header contains the ASCII label `AUDIOMOVIES` at offset `0x18`.

## Strings observed

Readable strings include:

- `Moray.xml`
- `audiomovies\node_0_in.bik`
- `audiomovies\node_0_out.bik`
- `audiomovies\node_0_to_node_1.bik`
- `audiomovies\node_0_to_node_7.bik`
- Similar `node_N` transition movie names through node 7.
- `audiomovies\pstomainmenu.bik`

These strings suggest the archive is associated with menu/cinematic video content. This is a content hint only; it does not establish the complete archive entry list, compression, offsets, or extractability.

## Format conclusions

- The observed leading bytes match the previously documented reversed-signature candidate `" KAP"`.
- This single sample does **not** justify changing the project's conservative BFF classification or inferring endianness/platform from the signature.
- The existing signature-only BFF inventory tool remains intentionally non-parsing.
- No archive index parser or extractor has been implemented from this sample.

## Next reverse-engineering steps

1. Compare this sample with at least one other PC `.bff` file (preferably a vehicle or texture archive).
2. Map the fixed header fields and candidate index region using multiple samples.
3. Identify candidate entry records and verify offsets/sizes against the file boundary.
4. Confirm whether the apparent Bink filenames are stored in the index, an embedded XML/manifest, or another metadata block.
5. Implement a read-only index validator only after the layout is supported by multiple independent samples.
