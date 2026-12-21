# Supplied PC executable and BFF static inventory

**Date:** 2026-12-17  
**Target:** NFS Shift 2 PC source → Android ARM64  
**Scope:** metadata-only PE inspection, BFF metadata/framing checks, and byte-for-byte XMem decoder comparison. No game code was executed; no proprietary binary, compressed payload, or decoded asset is included in this repository commit.

## Input identity

| File | Size | SHA-256 |
|---|---:|---|
| `SHIFT2U.exe` | 26,385,168 bytes | `64ac584c0e19e9d6460e72d6d4d29b1747955ea972954429a8a473a7111d2724` |
| `NFSSHIFT2U_DLL.zip` | 4,843,358 bytes | `19040d6271113878cec18ddc15cad25493cfd79c7ce03dadd9a0d83514c14aea` |

Inspection used GNU `objdump` 2.44 and a read-only PE reader. BFF/XMem checks used the repository's v3 parser/Go decoder and a separate OpenAssetTools reference harness. Original files, reference binaries, and decoded assets remain outside Git.

## Main executable

| Field | Observed value |
|---|---|
| Format / machine | PE32 / Intel x86 (`0x014C`) |
| Image base | `0x00400000` |
| Entry-point RVA | `0x00FF7049` (section `9i0Ttv6h`) |
| Image size | `0x01E36000` |
| Subsystem | Windows GUI |
| COFF characteristics | `0x0103` (executable, 32-bit, relocations stripped) |
| Linker version | 9.0 |
| COFF timestamp | 0 |
| Sections | 9 |
| Normal imports | 26 descriptors, 29 symbol/ordinal entries |
| Delay imports | None |
| Exports | 20 address-table entries, 16 named |
| Base relocations | Directory absent; relocations marked stripped |
| TLS | Directory at RVA `0x00A5972C`; callback table empty |

### Sections

| Name | RVA | Virtual size | Raw size | Characteristics |
|---|---:|---:|---:|---|
| `.text` | `0x001000` | 10,031,104 | 10,028,544 | `0x60000020` RX code |
| `.rdata` | `0x992000` | 888,832 | 888,320 | `0x40000040` R data |
| `.data` | `0xA6B000` | 1,261,568 | 237,568 | `0xC0000040` RW data |
| `.tls` | `0xB9F000` | 4,096 | 512 | `0xC0000040` RW data |
| `.rsrc` | `0xBA0000` | 290,816 | 290,304 | `0x40000040` R data |
| `yrVZ2xw` | `0xBE7000` | 65,536 | 0 | `0xC0000080` RW uninitialized |
| `HM` | `0xBF7000` | 4,194,304 | 0 | `0xE00000A0` RWX uninitialized |
| `9i0Ttv6h` | `0xFF7000` | 14,934,016 | 14,931,456 | `0x60000020` RX code; contains entry point |
| `asyQa` | `0x1E35000` | 4,096 | 2,048 | `0x40000040` R data |

The unusual section names, writable/executable uninitialized `HM` section, stripped relocations, and entry-point stub warrant control-flow/runtime investigation. They do not alone prove a specific packer/protector or self-modifying code.

### Normal imports

| DLL | Imported symbol(s) |
|---|---|
| `d3d9.dll` | `D3DPERF_EndEvent` |
| `MSACM32.dll` | `acmStreamPrepareHeader` |
| `WSOCK32.dll` | ordinal 108 |
| `KERNEL32.dll` | `SwitchToThread` |
| `USER32.dll` | `GetClientRect` |
| `GDI32.dll` | `DeleteDC` |
| `ADVAPI32.dll` | `RegCloseKey` |
| `SHELL32.dll` | `SHCreateDirectoryExA` |
| `ole32.dll` | `CLSIDFromString` |
| `PhysXLoader.dll` | `NxCreatePhysicsSDK` |
| `CRYPT32.dll` | `CertGetNameStringA` |
| `imagehlp.dll` | `ImageEnumerateCertificates` |
| `WINTRUST.dll` | `WinVerifyTrust` |
| `WINMM.dll` | `waveInGetPosition` |
| `XINPUT1_3.dll` | ordinal 5 |
| `SHLWAPI.dll` | `SHEnumKeyExW` |
| `VERSION.dll` | `GetFileVersionInfoW` |
| `dbghelp.dll` | `SymCleanup` |
| `d3dx9_42.dll` | `D3DXVec3Transform` |
| `DINPUT8.dll` | `DirectInput8Create` |
| `binkw32.dll` | `_BinkSetFrameRate@8` |
| `OLEAUT32.dll` | ordinal 2 |
| `WS2_32.dll` | ordinal 57 |
| `IPHLPAPI.DLL` | `GetAdaptersAddresses` |
| `kernel32.dll` | `VirtualProtect`, `LoadLibraryA`, `GetProcAddress`, `GetModuleHandleA` |
| `activation.x86.dll` | ordinal 1 |

The two Kernel32 descriptors differ only by case. D3D9's normal import table exposes only `D3DPERF_EndEvent`; it does not show the complete renderer call surface.

### Dynamic module leads

The executable imports `LoadLibraryA`, `GetProcAddress`, `GetModuleHandleA`, and `VirtualProtect`. Embedded strings include `dbxLive32.dll`, `avrt.dll`, `dsound.dll`, `wmvcore.dll`, `wnaspi32.dll`, `nvapi.dll`, and `mscoree.dll`. These are unverified filename candidates, not proof of successful loading or runtime use. The CLR runtime header is absent, so the `mscoree.dll` string alone does not establish managed-code execution. FMOD error text and source paths containing `fmodexsrc43204` / `v4.32.04` provide strong evidence that FMOD Ex 4.32.04 code is included, but exact runtime subsystems and codecs still need tracing.

## Supplied DLL bundle

The ZIP contains eight localized `GDFBinary.*.dll` files and `activation.x86.dll`. All nine are PE32/x86. GDFBinary files import only Kernel32 and have no export table; `activation.x86.dll` imports Windows system DLLs and has two exports. This is not the full game runtime DLL set.

| DLL | Size | SHA-256 |
|---|---:|---|
| `GDFBinary.de.dll` | 887,568 | `e1942848ca429e92c1b82dafe66f72e4646331d6f97d7499cd0c4aa94145b35b` |
| `GDFBinary.en-uk.dll` | 887,568 | `3703606ff2f8a594d47f4b01a4a111fb6e3c3502538bad7f7e1ae9a15bd58853` |
| `GDFBinary.en-us.dll` | 887,568 | `9c0dec174ba1aa8396689cede3289ad9a3140a9da51256f33f928fd49d79475e` |
| `GDFBinary.es.dll` | 887,568 | `fbdb6291b6f04bc5f8d9b094c1c39f41176837041baa50d03b4e5fc330ba08b5` |
| `GDFBinary.fr-fr.dll` | 887,056 | `ed45a4551cfd29800573f62985f403a44401727aaff47f8e1034377357338931` |
| `GDFBinary.it.dll` | 887,568 | `1b8594002571ae538a9398dbb52c6c3de6ea63dc45be43d8cc78bddb890177dc` |
| `GDFBinary.pl.dll` | 885,312 | `9efc75086820b1578f4bcc952610b607a0388bb7a862af9a9b9fecc215334720` |
| `GDFBinary.ru.dll` | 887,568 | `f5a7375f21472540dddbd391a05daf11a79228da4303de9b321edd8f0ac3cf24` |
| `activation.x86.dll` | 2,010,096 | `769decd6ea496d017eb9da065b07b999c08aee2a258f4d6f26efcdb5e5c212bb` |

### Additional PE detail from the supplied DLL bundle

A second read-only pass with GNU `objdump` 2.44 compared the section layout and import tables of all nine extracted DLLs. The eight localized GDFBinary modules share the same PE32 machine type, image base (`0x10000000`), entry-point RVA (`0x122B`), section layout, and byte-identical raw `.text`, `.data`, and `.reloc` sections. Their `.rdata` and `.rsrc` sections differ, consistent with localized metadata/resources layered over a shared code image; this is not proof that the files are interchangeable. Each imports Kernel32 only and has no export table. The import set includes thread/process identity, TLS, heap, synchronization, locale/environment, timing, dynamic-library, console, and exception/runtime support APIs.

The activation DLL has eight import descriptors: Kernel32 (including `CompareStringW`), User32 (`MessageBoxA`), Shell32 (`SHGetFolderPathA`), Ole32 (`CoCreateInstance`), OleAut32 ordinal 2, Ws2_32 ordinal 111, Advapi32 (`DeregisterEventSource`), and a second case-variant Kernel32 descriptor (`VirtualProtect`, `LoadLibraryA`, `GetProcAddress`, `GetModuleHandleA`). Its two exports are ordinal-only; the export names are absent. The ordinal imports remain unresolved and should not be guessed from their numbers.

These findings narrow the supplied bundle's static dependency surface but do not establish which GDF language module or activation exports are reached in a normal game launch. They also do not resolve the full game installation's missing modules or the runtime-loaded module graph.

### Configuration and profile-path string triage

A read-only ASCII string scan of the supplied executable found game-data/configuration identifiers including `vehicles/damage.xml`, `Audio/GameAudioSettings.xml`, `Render/ViewSettings.xml`, `GraphicsConfig.xml`, `Properties/UnlockableItems.xml`, and multiple campaign/track/vehicle XML names. It also found profile/save-related tokens including `PROFILES\\`, `UserProfiles`, `NucleusAccount.xml`, `SaveGame`, and `Profiles/Liveries.xml`.

These strings identify likely logical asset names and profile-related code paths, but they do not reveal a verified Windows base directory or the actual save-data location. The scan did not establish a concrete `AppData`, `Documents`, or `Saved Games` path. Runtime API arguments, registry values, and the exact game installation are still needed before recording a real filesystem mapping. Keep configuration asset paths separate from user profile/save paths.

## Seven BFF archives and XMem framing

All seven archives passed v3 metadata bounds/name/payload validation. No payload overlaps were found. Every XMem entry passed framing checks; its declared block output total matched the BFF uncompressed size, and the complemented IEEE CRC32 of its stored bytes matched the BFF index CRC.

| Archive | Size | SHA-256 | Entries | XMem entries | Blocks | Declared output bytes |
|---|---:|---|---:|---:|---:|---:|
| `AC_Cobra_427.bff` | 5,630,062 | `d53651ef169404ec3556f78e19266bb30689cf3127cb9847c2de018d85a541d0` | 131 | 129 | 403 | 10,364,986 |
| `AUDIOMOVIES.bff` | 1,963,094 | `0f2f59f9552312c9b78cff9d812656257900e954ef40124951b2269cf9d9becc` | 33 | 33 | 90 | 2,400,888 |
| `Alpental.bff` | 5,184,378 | `555be7fd1c018619bbc09d38545c0336c1b62a4853c75c687aaaf447b3f55a8c` | 1,023 | 1,023 | 1,143 | 10,277,269 |
| `MenuSetup.bff` | 421,354 | `c23977c3b28bf6b9b67daa1ed833e54280bc2ac96e164554e6131ee244060474` | 37 | 31 | 170 | 4,800,469 |
| `MenuTextures.bff` | 3,814,384 | `866202444fd153e802eb487c6ece9a68bb369ff4569b049dd6b0a5cb808bff97` | 48 | 48 | 810 | 25,355,901 |
| `Menu_Background.bff` | 2,070,639 | `54c3883d4edfa1eb75cdea604663f96d4f522c29dab80e3fe8089e51b11a34ac` | 28 | 27 | 315 | 9,553,216 |
| `Shaders.bff` | 15,668,292 | `160e094b8006af4c9f7c8012eef2affabe49a49e20970aacf63ae13ce4dc9b85` | 2,829 | 2,829 | 3,460 | 66,027,728 |

**Aggregate:** 4,120 XMem entries, 6,391 blocks, 128,780,457 declared output bytes, zero stored-CRC mismatches, and zero payload overlaps. Each XMem entry contains exactly one extended block; all 4,120 extended-block suffixes are five zero bytes.

All 4,120 type-2 entries were decoded by the project Go ChunkDecoder and an independent OpenAssetTools LZX reference. Every output matched the BFF-declared size, every stored-input CRC matched its BFF index value, and the complete output byte arrays were identical. Total: 6,391 blocks and 128,780,457 decoded bytes, zero failures. This is validation of these seven supplied archives, not all possible BFF variants or game editions.

Per-archive output digests are recorded in [the full comparison report](xmem-byte-comparison-all-entries.md). Each digest is computed in BFF entry-index order over the little-endian entry index, decoded length, and full decoded bytes for each XMem entry.

## Remaining blockers

1. Record the exact PC edition, patch level, and complete installation inventory.
2. Resolve dynamic DLL candidates by code-reference tracing and, if possible, runtime module tracing.
3. Analyze entry-point/control flow, x87/SSE, executable/writable sections, exception behavior, indirect branches, and threading.
4. Evaluate x86-to-ARM64 translation/recompilation on representative code; no approach is selected or proven.
5. Inventory exact PhysX ABI, FMOD subsystems/codecs, Bink usage, and D3D9 call surface.
6. Extend XMem validation to other BFF versions, flags, platforms, and game editions not represented by the seven supplied archives.
7. Select an Android-compatible decoder/runtime integration path and test it on physical Android hardware.

No installer, executable, DLL, BFF archive, XMem payload, decoded asset, or third-party decoder source is included in this repository.


## Entrypoint protection and section entropy findings

The entrypoints were disassembled from their actual PE entry-point addresses, not by assuming that a linear sweep from the beginning of the containing section reaches valid code.

### Main executable

- Entry-point RVA: `0x00FF7049` (preferred VA `0x013F7049`).
- The stub dispatches through the import thunk for `activation.x86.dll` ordinal 1 (IAT RVA `0x01E353DD`).
- The call passes a pointer to the zero-fill-only `yrVZ2xw` section (RVA `0x00BE7000`) and a pointer to a 32-character activation-related ASCII constant embedded at RVA `0x00FF7028`. The constant is intentionally not reproduced in this report.
- After that call, the transform setup reads four 32-bit words from RVA `0x00BE7030`—the first 16 bytes at offset `+0x30` inside the zero-fill-only section—as its key/state words. Those bytes are zero in the on-disk file; their runtime values and the activation routine's behavior are not established by static inspection.
- It contains API resolver references for `VirtualProtect`, `LoadLibraryA`, `GetProcAddress`, and `GetModuleHandleA`.
- The runtime transform requests page protection `0x40` (`PAGE_EXECUTE_READWRITE`) for a region beginning at RVA `0x00FF7222`, with length `0x00E3D313`, then restores the prior protection.
- The transform body uses a 32-round, two-word XTEA-family stream construction with delta `0x9E3779B9`; the loop generates two words that are XORed with successive 8-byte data blocks. This is a static algorithm identification, not a recovered runtime key or proof of the transformed region's final semantics.

### Activation module

- File: `activation.x86.dll`; PE32/x86; preferred image base `0x10000000`.
- Entry-point RVA: `0x004BA049`; the stub checks for `DLL_PROCESS_ATTACH`.
- It changes the protection of a region beginning at RVA `0x004BA1F3`, length `0x00143FAD`, to `PAGE_EXECUTE_READWRITE`, applies the same 32-round XTEA-family transform pattern, and restores the previous protection.
- Its export directory reports the internal module name `protect.dll` and two ordinal-only exports. The main executable imports ordinal 1 from this DLL; the export table maps ordinal 1 to RVA `0x00001610` in `.text`, whose raw bytes have near-maximum entropy. A linear disassembly of that on-disk export target is therefore not reliable evidence of its runtime behavior.
- The DLL entrypoint's own transform uses four 32-bit words embedded in its stub, but this report deliberately omits their values. Its high-entropy `.text` and the main executable's activation handoff mean the activation routine cannot be characterized from the static export target alone.
- This is strong evidence of a runtime protection/activation layer. It does not identify a specific DRM vendor or establish the legal/operational behavior of the activation system.

### Per-section Shannon entropy

Entropy is a triage signal, not proof of encryption or packing. Values are calculated over raw section bytes; virtual-only sections have no raw entropy value.

| Main executable section | Entropy (bits/byte) |
|---|---:|
| `.text` | 8.0000 |
| `.rdata` | 6.1625 |
| `.data` | 7.9993 |
| `.tls` | 0.0000 |
| `.rsrc` | 3.9993 |
| `yrVZ2xw` | N/A (no raw data) |
| `HM` | N/A (4 MiB virtual-only RWX section) |
| `9i0Ttv6h` | 8.0000 |
| `asyQa` | 3.6791 |

| Activation DLL section | Entropy (bits/byte) |
|---|---:|
| `.text` | 7.9996 |
| `.rdata` | 5.8324 |
| `.data` | 3.9115 |
| `.rsrc` | 4.7015 |
| `.reloc` | 7.9949 |
| `o5v` | N/A (64 KiB virtual-only section) |
| `XHmhFT` | N/A (4 MiB virtual-only code section) |
| `ZU` | 7.9999 |
| `5Hbf` | 5.9424 |

The high-entropy executable sections, runtime page-permission changes, dynamic API resolution, activation handoff, zero-fill runtime state, and transform stubs together indicate that the on-disk code is not a reliable representation of the code that executes after initialization. The next CPU-feasibility milestone is to establish the exact authorized runtime/build and document the post-initialization module/API behavior at a high level before choosing any translation approach. Do not patch out activation checks or place activation secrets, runtime keys, or decrypted commercial code in this repository.
