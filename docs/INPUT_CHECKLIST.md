# Game input and local analysis checklist

This project does not distribute game files. Keep all game dumps and copyrighted data on your own device.

## Before analysis

- [ ] Obtain the game through a lawful source and keep proof of provenance.
- [ ] Extract or dump files using a lawful, owner-controlled process.
- [ ] Keep the original ISO and extracted game files outside this Git repository.
- [ ] Do not upload console keys, firmware, title keys, game executables, copyrighted assets, or full disc images to GitHub Actions.
- [ ] Record the exact edition/region, media type, and any title update used.

## Local inventory to record (metadata only)

- [ ] File names, sizes, and SHA-256 hashes.
- [ ] Container type (disc image, extracted folder, GOD package, etc.).
- [ ] Presence and names of XEX modules (do not commit the files).
- [ ] XEX metadata: title ID, version, base address, entry point, imports/exports.
- [ ] Presence of title updates or DLC required by the base game.

## Safe report format

Create a text-only report under `docs/game-build-notes/` containing:
- game edition / region (no serial/account identifiers);
- extraction tool name and version;
- file inventory (names, sizes, hashes only);
- XEX metadata and import list;
- errors and reproducible analysis steps.

Do not include:
- ISO/XEX contents or binary fragments;
- encryption keys, console secrets, or firmware;
- copyrighted audio, textures, models, video, or other game assets.

## Why this is required

The correct executable and module layout determine whether the chosen recompiler can analyze the title. Until the actual executable metadata is known, a Shift 2-specific recompiler configuration, function map, runtime shim, or Android package would be guesswork.
