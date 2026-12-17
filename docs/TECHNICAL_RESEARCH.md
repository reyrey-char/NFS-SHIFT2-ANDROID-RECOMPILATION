# Technical research: NFS Shift 2 PC → Android ARM64

**Status:** first-pass static analysis has inspected the supplied `SHIFT2U.exe` and seven PC BFF archives. CPU translation, full dependency tracing, Windows compatibility, renderer integration, and playable Android execution remain unproven.

## 1. Primary target and verified research leads

The primary source target is now the **Windows PC release** of Need for Speed: Shift 2 Unleashed. The intended runtime remains Android ARM64.

Public technical documentation reports:
- Windows executable: 32-bit Intel x86 (PE32).
- Graphics API: Direct3D 9.0c.
- Physics middleware: PhysX.
- Audio middleware: FMOD API 4.32.
- Cutscenes: Bink Video.

Source: [PCGamingWiki — Shift 2 Unleashed](https://www.pcgamingwiki.com/wiki/Shift_2_Unleashed).

Treat these as initial leads, not immutable facts: verify the exact executable, patch level, loaded modules, and imports from the user's legally obtained PC copy before designing around them.

## 1.1 First-pass inspection of supplied PC files (2026-12-17)

The supplied `SHIFT2U.exe` is 26,385,168 bytes, SHA-256 `64ac584c0e19e9d6460e72d6d4d29b1747955ea972954429a8a473a7111d2724`, and is confirmed PE32 / Intel x86 (machine `0x014C`). It has nine sections, image base `0x00400000`, entry-point RVA `0x00FF7049`, no delay-import directory, no base-relocation directory (the COFF header marks relocations stripped), and a TLS directory with an empty callback table. The executable has 26 normal import descriptors (29 symbol/ordinal entries), including `PhysXLoader.dll!NxCreatePhysicsSDK`, `binkw32.dll!_BinkSetFrameRate@8`, `DINPUT8!DirectInput8Create`, and `XINPUT1_3.dll` ordinal 5. The D3D9 normal import is only `D3DPERF_EndEvent`; do not infer the full renderer API surface from the import table.

The image imports `LoadLibraryA`, `GetProcAddress`, `GetModuleHandleA`, and `VirtualProtect`. Embedded module-name strings include `dbxLive32.dll`, `avrt.dll`, `dsound.dll`, `wmvcore.dll`, `wnaspi32.dll`, `nvapi.dll`, and `mscoree.dll`; these are candidates for further code/reference tracing, not proof that the modules are loaded. FMOD Ex 4.32.04 source-path strings and FMOD error text are present, consistent with FMOD code being linked into the executable, but exact runtime usage still needs tracing. The PE also has a nonstandard executable section layout, including a 4 MiB writable/executable uninitialized section; investigate before selecting a static recompilation approach.

The supplied `NFSSHIFT2U_DLL.zip` contains eight localized `GDFBinary.*.dll` files and `activation.x86.dll`, all PE32/x86. This is not the complete game runtime DLL set. The exact edition, patch level, and full installation directory remain unrecorded. See [the metadata-only inventory](game-build-notes/shift2u-static-inventory.md).

### Protected entrypoints and section entropy

Disassembly was started at the actual PE entry-point RVAs rather than at the beginning of the containing sections. Both the main executable (`SHIFT2U.exe`, entry RVA `0x00FF7049`) and `activation.x86.dll` (entry RVA `0x004BA049`) contain runtime protection stubs. The activation DLL checks for `DLL_PROCESS_ATTACH`, changes a large in-image region to `PAGE_EXECUTE_READWRITE` using a dynamically resolved `VirtualProtect`, applies a 32-round XTEA-family stream transform, and restores the previous page protection. The main executable's stub calls ordinal 1 from `activation.x86.dll` through IAT RVA `0x01E353DD`. It passes a pointer to the zero-fill-only `yrVZ2xw` section (RVA `0x00BE7000`) and a pointer to an embedded 32-character activation-related string (value omitted). The subsequent transform setup reads four 32-bit words from RVA `0x00BE7030`, which is zero-filled in the on-disk image; the runtime values and the activation export's exact behavior are not statically established. The activation DLL export directory reports internal module name `protect.dll` with two ordinal-only exports; ordinal 1 points to RVA `0x00001610` in a near-maximum-entropy `.text` section, so linear disassembly of that file-backed target is not reliable. This is evidence of a protection/activation layer; no vendor attribution is established.

Per-section Shannon entropy reinforces the finding but is not conclusive on its own. In the main executable, `.text` and `9i0Ttv6h` are approximately 8.0000 bits/byte and `.data` is 7.9993. In the activation DLL, `.text` is 7.9996 and `ZU` is 7.9999. The DLL also contains a 4 MiB virtual-only code section. These observations make direct static recompilation of the on-disk image unsafe to assume: the runtime-initialized code and resolved imports must be captured or otherwise reconstructed first. The transform's main-executable key derivation and the complete post-initialization image remain unresolved.

Seven supplied BFF archives have passed v3 metadata checks and full XMem validation: all 4,120 type-2 entries (6,391 blocks; 128,780,457 output bytes) decode to their declared sizes and compare byte-for-byte equal between the project's Go ChunkDecoder and an independent OpenAssetTools LZX reference. All BFF stored-input CRCs match; no payload overlaps or decode failures were found. This validates the supplied seven archives, not other BFF variants or Android runtime integration. See [the full comparison report](game-build-notes/xmem-byte-comparison-all-entries.md).

## 2. Why PC is a better starting point than Xbox 360

The PC version avoids the Xbox 360-specific PowerPC instruction set, XEX container, Xbox kernel/XAM APIs, and Xenos GPU command path. It also has a more accessible Windows executable and PC asset/modding ecosystem.

It is not automatically easy to port:
- The expected x86 executable still differs from Android ARM64.
- Windows APIs and desktop process assumptions need translation, shims, or replacement.
- Direct3D 9.0c is not an Android-native graphics API.
- PhysX, FMOD, and Bink versions/ABIs may not have suitable Android ARM64 binaries.
- The game may rely on undocumented engine behavior, timing, filesystem layouts, or CPU-specific code.

The practical advantage is a simpler source platform and asset inspection path, not a ready-made Android port.

## 3. CPU execution strategy — open decision

Evaluate these options only after inspecting the PE executable and its dependencies:

1. **Static recompilation / binary translation:** translate x86 machine code to ARM64 ahead of time. Must handle instruction coverage, x87/SSE state, flags, exceptions, indirect branches, callbacks, imports, relocations, and multithreading. No candidate is selected or proven yet.
2. **Compatibility runtime:** run x86 code through a user-mode translation/runtime stack on Android. This may accelerate a prototype but does not meet the native-port goal by itself and may retain substantial Windows compatibility overhead.
3. **Selective engine replacement:** reimplement or replace subsystems such as rendering, audio, input, filesystem, and platform services, while reusing only components whose interfaces and behavior can be established.

Do not assume Xbox 360 tools such as ReXGlue or XenonRecomp apply to this PC executable. They target PowerPC/XEX workflows and are no longer the project's primary CPU path.

## 4. Graphics strategy

The PC version is documented as using Direct3D 9.0c. Two candidate approaches need evaluation:

- **D3D9 compatibility/translation layer:** map the game's D3D9 calls and shader behavior onto Vulkan. Verify whether the selected implementation can be built for Android/Bionic and whether it supports the game's required D3D9 features.
- **Native renderer replacement:** recover the engine's resource, shader, render-state, and scene behavior, then implement a new Android Vulkan renderer. This is a larger reverse-engineering task but offers more control over mobile lifecycle and performance.

Neither approach is implemented. A successful Vulkan loader probe only proves that the Android system exposes Vulkan; it does not translate D3D9 calls or render the game.

## 5. Asset and middleware investigation

PC modding documentation and tools indicate a BFF archive ecosystem. The public QuickBMS script explicitly lists Need for Speed: Shift and Shift 2 and uses an automatic-endian `"PAK "` signature check. Two user-supplied PC samples (`AC_Cobra_427.bff` and `Alpental.bff`) were directly inspected: both begin with bytes `20 4B 41 50` (ASCII `" KAP"`), expose version low-byte 3 when interpreted little-endian, and satisfy the script's version-3 metadata layout. Their index sizes equal entry_count × 0x2A, and their name references resolve to bounded length-prefixed strings. This is now direct evidence for the observed PC sample variant, rather than a signature-only guess. The parser intentionally supports only this observed version-3 little-endian variant with format flag 0.\n\n- QuickBMS format script: https://aluigi.altervista.org/bms/nfsshift.bms\n- QuickBMS index: https://aluigi.altervista.org/quickbms.htm

- Format notes: https://github.com/Open-Source-Modding/open-source-modding.github.io/blob/main/docs/nfs/nfs-formats.md
- A public tool called Monkey Tool lists Shift 2 among supported game profiles and supports browsing/extracting game assets: https://github.com/zimex25/Monkey-Tool

These are research leads; independently verify tool provenance, supported build variants, and output correctness. Do not commit extracted commercial game assets.

Middleware items to inventory:
- PhysX runtime and the exact version/API used.
- FMOD 4.32 calls, codecs, soundbank layout, and audio threading.
- Bink video decoding and whether cutscenes can be replaced by a supported Android decoder or omitted during an early prototype.

## 6. Proposed architecture

```text
Lawfully obtained PC game installation
                 |
                 v
       PE32 executable + DLL inventory
                 |
                 v
    Imports / runtime / asset inspection
                 |
          +------+------+
          |             |
          v             v
  x86 CPU strategy   Game data/BFF tools
  (open decision)    (offline analysis)
          |             |
          v             |
 Android-compatible platform/runtime shims
          |
          +-------------------------------+
          |               |               |
          v               v               v
     D3D9 strategy     PhysX/audio      Input/files/
   (Vulkan mapping)    adapters         threading
          |               |               |
          +---------------+---------------+
                          |
                          v
                Android ARM64 application
                     + Vulkan backend
```

This is a proposed architecture, not implemented software. The Android NDK/Vulkan diagnostic shell is a separate foundation already built in CI.

## 7. Known unknowns

- Exact PC edition/patch level, complete PE module inventory, and actual dynamically loaded modules.
- Whether the executable uses packers, anti-tamper, activation modules, or runtime code generation.
- x87/SSE instruction usage and CPU translation feasibility.
- Windows API surface and assumptions about process memory, threads, files, registry, and timing.
- PhysX ABI/version and feasibility of replacing the physics layer.
- FMOD/Bink interfaces, codec requirements, and licensing constraints.
- D3D9 feature usage, shader bytecode, render-target formats, and renderer integration boundary.
- BFF variants outside the seven supplied v3 archives and the relationship between asset data and runtime systems.
- Actual memory and performance requirements on target Android devices.

## 8. Decision

Continue PC executable and asset reconnaissance with the complete installation inventory and dynamic dependency tracing. Keep the CPU translation strategy and D3D9 graphics strategy open until control-flow-aware executable analysis and the renderer call surface are understood. Preserve the existing Android ARM64 NDK and Vulkan diagnostic work. Do not claim a playable build or performance improvement before device testing.

## Sources checked

- PCGamingWiki: https://www.pcgamingwiki.com/wiki/Shift_2_Unleashed
- NFS archive format notes: https://github.com/Open-Source-Modding/open-source-modding.github.io/blob/main/docs/nfs/nfs-formats.md
- Monkey Tool: https://github.com/zimex25/Monkey-Tool
- Android Vulkan implementation: https://source.android.com/docs/core/graphics/implement-vulkan
- Android Vulkan overview: https://developer.android.com/games/develop/vulkan/overview
