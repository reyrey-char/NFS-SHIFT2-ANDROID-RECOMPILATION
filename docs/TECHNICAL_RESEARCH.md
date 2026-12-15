# Technical research: NFS Shift 2 PC → Android ARM64

**Status:** initial feasibility research. No PC game executable has been analyzed in this project yet.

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

- Exact PC edition, patch level, PE machine type, entry point, imports, and dynamically loaded modules.
- Whether the executable uses packers, anti-tamper, activation modules, or runtime code generation.
- x87/SSE instruction usage and CPU translation feasibility.
- Windows API surface and assumptions about process memory, threads, files, registry, and timing.
- PhysX ABI/version and feasibility of replacing the physics layer.
- FMOD/Bink interfaces, codec requirements, and licensing constraints.
- D3D9 feature usage, shader bytecode, render-target formats, and renderer integration boundary.
- BFF archive variants and the relationship between asset data and runtime systems.
- Actual memory and performance requirements on target Android devices.

## 8. Decision

Proceed with PC executable and asset reconnaissance first. Keep the CPU translation strategy and D3D9 graphics strategy open until the actual game build has been inspected. Preserve the existing Android ARM64 NDK and Vulkan diagnostic work. Do not claim a playable build or performance improvement before device testing.

## Sources checked

- PCGamingWiki: https://www.pcgamingwiki.com/wiki/Shift_2_Unleashed
- NFS archive format notes: https://github.com/Open-Source-Modding/open-source-modding.github.io/blob/main/docs/nfs/nfs-formats.md
- Monkey Tool: https://github.com/zimex25/Monkey-Tool
- Android Vulkan implementation: https://source.android.com/docs/core/graphics/implement-vulkan
- Android Vulkan overview: https://developer.android.com/games/develop/vulkan/overview
