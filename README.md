# NFS SHIFT 2 Xbox 360 → Android (ARM64)

An experimental research project to investigate a native Android port of **Need for Speed: Shift 2 Unleashed (Xbox 360)**.

> **Status: preparation / research scaffold only.** This repository does not yet contain the game executable, game assets, a PowerPC recompiler pipeline, an Xbox 360 compatibility runtime, or an Android renderer. No playable build is claimed.

## Goal

Research whether the Xbox 360 version can be brought to Android ARM64 through static recompilation and compatibility-layer work, rather than running the game inside an Xbox 360 emulator.

## Planned work

1. Document and inspect legally obtained Xbox 360 game files locally. Do not commit ISO files, copyrighted game assets, keys, or firmware to this repository.
2. Identify the executable format, CPU code, imports, and required system libraries.
3. Evaluate a PowerPC-to-C/C++ recompilation workflow and its limitations.
4. Design the Xbox 360 API/runtime compatibility layer required by the title.
5. Investigate graphics translation to a suitable Android graphics API (likely Vulkan), plus audio, input, storage, and threading.
6. Build and test native Android ARM64 components.
7. Package only when the required implementation exists.

## Repository layout (planned)

- `.github/workflows/` — CI and serialized workflow queue.
- `docs/` — research notes, file-format findings, compatibility matrix, and design.
- `scripts/` — reproducible inspection and build helper scripts.
- `src/` — original project code and compatibility components.
- `tests/` — tests for project-owned code.

Directories will be added with their first real files. This scaffold intentionally does not invent game-specific build commands or dependencies before the executable and research results are available.

## CI queue

The starter workflow uses one repository-wide concurrency group with `queue: max`:
- at most one run in the group executes at a time;
- up to 100 runs may wait;
- extra runs are canceled when the queue is full.

GitHub documents FIFO processing based on when a run starts waiting, while noting that actual start timing can vary, so strict dispatch-order FIFO is not guaranteed. See [GitHub Actions concurrency documentation](https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/control-workflow-concurrency).

## Legal / distribution boundary

Use game data dumped from a copy you are legally entitled to use, subject to local law. This repository is for original tooling, documentation, and compatibility code; do not upload or redistribute the commercial game ISO, executable, assets, console keys, or firmware.

## Current limitations

The initial CI job only validates that the scaffold is present. It is **not** a recompilation or Android APK build. A real build pipeline can only be added after the executable format, toolchain, runtime architecture, and source layout have been established.


## Research documents

- [Technical research and architecture](docs/TECHNICAL_RESEARCH.md)
- [Game input and local analysis checklist](docs/INPUT_CHECKLIST.md)
- [Project roadmap](docs/ROADMAP.md)

The CI scaffold check verifies these documents exist. It does not download or build the game.

- [Android platform feasibility and porting gaps](docs/ANDROID_PORTING_GAPS.md)
