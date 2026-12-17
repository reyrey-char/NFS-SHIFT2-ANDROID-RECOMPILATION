# PC game input and local analysis checklist

This project uses the **PC release** as its primary source target. Game files must remain local; this repository does not distribute the game.

## Before analysis

- [ ] Obtain the PC game through a lawful source.
- [ ] Keep the installer and extracted game files outside this Git repository.
- [ ] Do not upload executables, copyrighted assets, activation material, or full game archives to GitHub Actions.
- [ ] Record the exact edition/store, patch level, language/region, and installation source.
- [ ] Back up the untouched installation before analysis.

## Local inventory to record (metadata only)

- [ ] File names, sizes, and SHA-256 hashes.
- [x] Main executable identified and locally inspected: `SHIFT2U.exe` (PE32/x86; SHA-256 recorded in `docs/game-build-notes/shift2u-static-inventory.md`).
- [x] Record PE machine type, entry point, image base, section table/permissions, and subsystem for the supplied executable.
- [x] Record normal imports, delay-import absence, exports, relocation metadata, and TLS callback metadata for the supplied executable.
- [x] Record embedded DLL-name strings as static candidates; this does not prove runtime loading.
- [x] Inspect the main executable and activation DLL entrypoint stubs; identify runtime protection and `VirtualProtect` transitions.
- [ ] Capture post-initialization code and resolved module imports from the exact PC runtime.
- [ ] Inventory every PE module in the full installation and resolve actual dynamic module loads.
- [ ] Confirm exact edition/store, patch level, language/region, and complete runtime dependency/middleware versions.
- [x] Validate metadata and stored XMem framing for seven BFF archives (4,120 XMem entries; see static inventory report).
- [ ] Configuration and save-data paths.
- [ ] Tool names/versions and reproducible analysis steps.

## Safe report format

Create a text-only report under `docs/game-build-notes/` containing:
- game edition/build and patch level;
- extraction method and tool versions;
- file inventory (names, sizes, hashes only);
- PE metadata and import list;
- middleware/dependency inventory;
- BFF/archive metadata;
- errors and reproducible analysis steps.

Do not include:
- executable or DLL contents/binary fragments;
- activation keys, credentials, or private account data;
- copyrighted audio, textures, models, video, or other game assets;
- complete proprietary archives.

## Why this is required

The exact executable architecture and dependency graph determine whether x86-to-ARM64 translation is viable and which Windows, graphics, physics, audio, and video components need replacement. Until the actual PC build is inspected, a Shift 2-specific translation configuration or runtime shim would be guesswork.
