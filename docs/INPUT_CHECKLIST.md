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
- [ ] Main executable name (public references identify `SHIFT2U.exe`; verify locally).
- [ ] PE machine type, PE32/PE32+ format, entry point, image base, sections, and subsystem.
- [ ] Imported and delay-loaded DLLs/functions.
- [ ] Dynamically loaded modules, if discoverable through static analysis.
- [ ] Runtime dependencies and middleware versions (PhysX, FMOD, Bink, etc.).
- [ ] BFF archive names, sizes, magic values, and format variants.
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
