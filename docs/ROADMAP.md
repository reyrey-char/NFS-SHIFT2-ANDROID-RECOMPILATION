# Technical roadmap

The primary source target is now **Need for Speed: Shift 2 Unleashed (PC)** and the runtime target remains **Android ARM64**. This is a research plan, not a claim that the game has been ported.

## Phase 0 — project hygiene
- [x] Create repository documentation.
- [x] Add a minimal GitHub Actions scaffold check.
- [x] Give scaffold, APK, and standalone NDK workflows independent concurrency groups.
- [x] Ignore local game dumps and generated artifacts.
- [x] Select the PC release as the primary source target.
- [ ] Add contributor guide and issue templates.

## Phase 1 — legally sourced PC input and static analysis
- [ ] Obtain the PC game through a lawful source and keep installer/game files outside Git.
- [ ] Record exact edition, patch level, language/region, file sizes, SHA-256 hashes, and tool versions.
- [x] Identify and statically inspect the supplied `SHIFT2U.exe`; verify PE32/x86 architecture and record its SHA-256 and metadata-only PE report. The exact edition/patch and complete installation module set remain unknown.
- [ ] Inventory every PE module in the complete game installation; the supplied DLL ZIP contains only eight localized GDFBinary DLLs and `activation.x86.dll`.
- [x] Add a metadata-only PE32/PE32+ header and normal-import inventory tool with synthetic unit tests.
- [x] Extend the metadata-only PE inspector to inventory normal and delay-load imports, with synthetic tests.
- [x] Inventory PE exports, base-relocation metadata, and TLS callback RVAs with synthetic tests.
- [x] Record the supplied executable's normal imports, exports, delay-import absence, relocation/TLS metadata, dynamic-loader API imports, and embedded DLL-name candidates.
- [ ] Resolve actual dynamically loaded module targets and the complete runtime dependency graph from the full installation or runtime tracing.
- [x] Add static PE import hints for APIs commonly used to load or resolve DLLs dynamically.
- [x] Record PE section permission flags, per-section entropy, and embedded ASCII/UTF-16LE DLL-name candidates, explicitly treating strings as unverified load candidates.
- [x] Disassemble the exact PE entry points and identify runtime protection stubs in `SHIFT2U.exe` and `activation.x86.dll`, including dynamic API resolution, `VirtualProtect` transitions, and a 32-round XTEA-family transform.
- [x] Trace the main executable's static handoff to `activation.x86.dll` ordinal 1 and identify the zero-fill runtime-state region later consumed as four transform words; runtime values/semantics remain unverified.
- [ ] Establish the exact authorized PC runtime/build and document post-initialization module/API behavior at a high level; do not patch activation checks or store activation secrets/decrypted commercial code.
- [ ] Analyze recovered, authorized executable behavior for control flow, x87/SSE use, exception behavior, and indirect branches.
- [x] Add a conservative signature-only BFF inventory tool based on the public Shift-family QuickBMS script; do not infer platform or endianness from the signature alone.
- [x] Record metadata-only reconnaissance for seven supplied BFF archives (AUDIOMOVIES, AC_Cobra_427, Alpental, MenuSetup, MenuTextures, Menu_Background, Shaders).
- [x] Parse and bounds-check version-3 BFF index/name metadata against all seven supplied archives; retain metadata-only JSON output.
- [x] Extract type-0 stored entries and raw type-2 XMem entries with complemented stored-CRC verification and size checks; add strict type-1 zlib decoding with synthetic host tests for valid, empty, malformed, truncated, short/oversized, bad-Adler32, and trailing-data streams. The seven supplied archive inventories show stored/XMem entries but no verified real type-1 sample; type-3 Oodle decoding remains pending.
- [x] Validate all type-2 XMem entries in seven supplied BFF archives with the Go decoder and an independent reference, byte-for-byte.
- [x] Extract and inspect TYPE=2 payloads from AC Cobra and Alpental, including 33-block Alpental SGB and 42-block Cobra 427 FSB entries; verify exact declared output totals and five trailing zero bytes directly from both extracted payloads (decompression and byte-for-byte reference comparison now pass for these two entries).
- [x] Validate the v3 metadata parser against seven user-supplied PC archives; all indexes/names/bounds pass and no payload ranges overlap.
- [x] Validate stored XMem framing and complemented BFF CRC metadata across all 4,120 XMem entries in those seven archives: 6,391 blocks, exact declared output totals, one five-zero-byte extended suffix per entry, and zero stored-CRC mismatches. This is not a decompression result.
- [x] Compare the project Go ChunkDecoder against an independent OpenAssetTools LZX reference for all 4,120 type-2 entries in the seven supplied BFF archives: 6,391 blocks and 128,780,457 output bytes are byte-identical with zero failures. This does not cover other BFF variants or builds.
- [x] Research a stateful LZX block-decoder reference and identify libmspack as an algorithm candidate; document that its internal `lzxd_*` API is outside the public `mspack.h` interface and needs a compliant integration route.
- [x] Add and test a metadata-preserving XMem block-header stripping utility to prepare candidate LZX decoder input (does not decompress or verify CRC).
- [x] Add and test a synthetic CAB adapter that maps candidate XMem blocks to CAB LZX CFDATA records for a public-API decoder experiment (compatibility remains unverified).
- [x] Run the synthetic CABs through Termux cabextract and confirm exact output lengths for Alpental SGB and Cobra 427 FSB (CAB parsing succeeds; both BFF CRC32 checks fail, so decompression compatibility remains unverified).
- [x] Audit CHMLib/vgmstream and Xenia LZX candidates, including API and license constraints; no candidate approved for runtime integration yet.
- [x] Confirm QuickBMS uses Microsoft's XMem API on Windows and delegates to libmspack LZX on non-Windows; identify window-17 / reset-interval-0 direct-stream configuration references.
- [x] Add an isolated direct LZX diagnostic harness using external libmspack source (regular/DELTA modes, configurable zero padding, output CRC/size, input-consumption and Intel/E8 reporting); no third-party source vendored.
- [x] Run the direct libmspack harness against both multi-block samples: reset interval 0 produces exact lengths but wrong CRCs; 16-frame reset fails at 512 KiB with invalid-reset warnings. Padding and reset-interval hypotheses are ruled out for this decoder configuration.
- [x] Correct the LZX experiment model after inspecting QuickBMS's non-Windows callback: add an input mode that parses original XMem block headers lazily and preserves read boundaries; subsequent CRC tests produced exact output lengths but wrong CRCs, proving read-boundary preservation alone is insufficient.
- [x] Research the NFS-relevant OpenAssetTools XMem path: one persistent LZX context is called once per XMem block, with a fresh bit-reader per call; identify the five-byte extended-block suffix.
- [x] Add an offline XMem/LZX validator using the MIT-licensed go-lzx ChunkDecoder, strict framing checks, explicit five-byte trailer preservation/reporting, and synthetic cross-XMem-chunk state tests.
- [x] Audit QuickBMS raw-BFF whole-stream padding separately from its special XCOMPRESS per-sub-block padding; model OpenAssetTools' up-to-two-byte adjacent lookahead and complete independent native reference-output validation for the two recovered samples.
- [x] Audit go-lzx bit-refill widths against XMem lookahead for the configured 17-bit window: Huffman lookahead is at most 16 bits, match-offset extra bits at most 15, and the 3-bit block type plus 24-bit block length needs one additional 16-bit word after the initial refill. The only 32-bit read is the optional Intel file-size field at stream start; both supplied samples have its marker clear. Two actual lookahead bytes therefore cover ordinary chunk-boundary refills; independent byte-for-byte output comparison now passes for both samples.
- [x] Re-audit the attached Alpental/Cobra raw samples locally: 33/42 blocks, exact declared output totals, and five zero trailer bytes after the final extended payload; keep proprietary samples outside Git.
- [x] Establish the provenance and checksum scope of CRC32 `cbcbbd42` and `6529a98d`: each BFF index value is the one's complement of IEEE CRC32 over its complete stored compressed XMem entry, not the decoded output.
- [x] Decode Alpental SGB and Cobra 427 FSB with go-lzx and an independent OpenAssetTools LZX reference; compare the complete output byte arrays and verify identical SHA-256 values for both samples.
- [x] Select and validate the Android runtime decoder route: build the MIT Go XMem decoder as an Android ARM64 C-shared library, link it through JNI, and pass the synthetic Android build/package checks.
- [ ] Identify game configuration, save-data, and user-data paths.

## Phase 2 — CPU and Windows runtime feasibility
- [x] Implement a bounded straight-line x86-32 → AArch64 translator proof of concept for MOV/ADD/SUB/XOR immediate operations and RET, with host unit tests.
- [ ] Verify generated AArch64 code execution on a physical Android ARM64 device; the diagnostic APK now runs a harmless startup sample.
- [ ] Evaluate production x86-to-ARM64 static translation/recompilation candidates against authorized, representative game code.
- [ ] Determine support for x87/SSE instructions, exceptions, self-modifying code, indirect branches, callbacks, and multithreading.
- [ ] Inventory Win32 APIs actually imported or dynamically resolved by the game.
- [ ] Decide which APIs need an Android/Bionic compatibility shim and which engine systems should be replaced.
- [ ] Audit PhysX version/ABI and whether a legally usable ARM64-compatible implementation is available.
- [ ] Identify FMOD 4.32 and Bink dependencies and define replacement/adapter options.

## Phase 3 — graphics and game systems
- [ ] Confirm Direct3D 9.0c usage and enumerate the actual device, shader, resource, and presentation calls.
- [ ] Evaluate a D3D9-to-Vulkan translation layer versus replacing the renderer with a native Vulkan backend.
- [ ] Inventory shader model 3.0 bytecode, render targets, texture formats, depth/stencil, and synchronization behavior.
- [ ] Design audio, input/gamepad, filesystem, timing, threading, and lifecycle adapters.
- [ ] Inspect BFF/archive and asset formats; build offline extract/validation tooling where appropriate.

## Phase 4 — Android integration
- [x] Build a minimal Android NDK ARM64 native library.
- [x] Build a diagnostic Android ARM64 APK in CI.
- [x] Add a native Vulkan loader/instance/device diagnostic probe, including Android surface and swapchain extension discovery.
- [x] Add Android `SurfaceView` / `ANativeWindow` probing, create/destroy `VkSurfaceKHR`, enumerate surface formats/present modes, recommend a configuration, create a logical device, and create/query/destroy a swapchain (NDK CI passed on commit 9f7276b1).
- [x] Install and run the diagnostic APK on a physical Android device (Mali-G615 MC6; Vulkan API 1.3.247).
- [x] Integrate the tiny x86→AArch64 translation smoke test into the ARM64 diagnostic APK; CI compile/package is not device-execution proof.
- [ ] Confirm the generated-code result on physical Android ARM64 hardware.
- [x] Build and link the Go XMem decoder as an Android ARM64 C-shared library; JNI synthetic XMem/LZX sample is included, and Android NDK + APK CI both pass.
- [ ] Verify the Go C-shared decode result on a physical Android ARM64 device; measure library size, startup cost, peak memory, and throughput.
- [x] Implement the first Android BFF v3 asset-reader path: Storage Access Framework import, bounds-checked metadata/index parsing, type-0 reads, type-1 zlib decode (16 MiB diagnostic selection cap), type-2 XMem JNI decode, stored-CRC verification, and a bounded 64 MiB decoded-entry LRU cache. Synthetic host tests cover zlib edge cases, and the UI reports/decodes the smallest bounded zlib entry when present; no type-1 entries were found in the supplied archive inventory. End-to-end host JVM tests decode the smallest XMem entry from all seven supplied archives through Java -> JNI -> Go C-shared; physical-device execution and production streaming remain pending.
- [x] Add synthetic ISO-9660 host-JVM tests for a valid empty root directory, a root directory extent outside the declared logical volume, and descriptor cleanup after constructor failure; the shared Java/JNI host test script passed in XMem LZX CI on commit `72280c1`.
- [x] Create a logical device/swapchain and submit/present a clear-color test frame in the diagnostic probe.
- [x] Rebuild Vulkan presentation resources after surface-size changes, surface recreation, and Activity resume (implementation complete; physical-device verification pending).
- [x] Validate one clear-color frame presentation on physical Android hardware (`vkQueuePresentKHR` returned `VK_SUCCESS`).
- [ ] Stress-test surface resize, destroy/recreate, and Activity pause/resume cycles on physical Android hardware.
- [ ] Integrate only the game systems that have passed the preceding feasibility gates.

## Phase 5 — validation
- [ ] Add automated tests for project-owned parsers, shims, and runtime components.
- [ ] Compare behavior against the original PC game where legally available.
- [ ] Track crashes, missing APIs, rendering differences, performance, thermal behavior, and device compatibility.

## Decision gates

Do not start a full game build until:
1. the exact PC executable and module layout are understood;
2. a CPU translation/recompilation approach is demonstrated on a small representative code sample;
3. Windows and middleware dependencies have a credible Android implementation/replacement plan;
4. the graphics path has rendered a test frame on a physical Android device;
5. asset loading and game-data access are understood.

## Target distinction

The PC version is the **primary source/reference**. The Android ARM64 device is the **only intended runtime target**. Running the Windows executable through a desktop compatibility stack or emulator is not, by itself, the project's completion criterion.

## CI policy

- Scaffold checks, APK builds, standalone NDK builds, and XMem decoder tests use separate workflows/concurrency groups.
- Workflows download a GitHub API source tarball rather than using `actions/checkout`, because this repository uses SHA-256 Git object IDs and the runner checkout client previously failed with an SHA-1/SHA-256 algorithm mismatch.
- Keep installers, game executables, copyrighted assets, activation material, and user data out of Git and CI artifacts.


## Progress accounting — snapshot 2026-12-17

Use weighted phase completion rather than the raw percentage of checked boxes. Each phase has a fixed project weight; items within that phase share the phase weight equally.

| Phase | Weight | Completed | Phase completion |
|---|---:|---:|---:|
| Phase 0 — project hygiene | 5% | 5 / 6 | 83.3% |
| Phase 1 — PC input and static analysis | 20% | 35 / 42 | 83.3% |
| Phase 2 — CPU and Windows runtime feasibility | 25% | 1 / 8 | 12.5% |
| Phase 3 — graphics and game systems | 20% | 0 / 5 | 0% |
| Phase 4 — Android integration | 15% | 11 / 15 | 73.3% |
| Phase 5 — validation | 15% | 0 / 3 | 0% |

**Weighted roadmap completion: 35.0%.** The unweighted checkbox count is 65.8%, but it is not used because small research tasks and major integration gates do not represent equal project effort.

This is a roadmap-work completion metric, not playable-game readiness. **Playable game build: 0%** — the PC game executable is not yet translated, integrated, or running on Android. The Android APK is still a diagnostic probe. Physical-device verification of the SAF BFF reader and Go C-shared XMem decode path remains pending; production asset streaming and broader archive variants are not complete.

Keep the phase weights fixed for this roadmap revision. If scope or weights change, record the reason and recalculate the snapshot rather than silently changing the percentage.
