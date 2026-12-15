# Technical roadmap

This is a research plan, not a claim that these components are implemented.

## Phase 0 — project hygiene
- [x] Create repository documentation.
- [x] Add a minimal GitHub Actions scaffold check.
- [x] Give scaffold, APK, and standalone NDK workflows independent concurrency groups to prevent unrelated builds from canceling one another.
- [x] Ignore local game dumps and generated artifacts.
- [ ] Add contributor guide and issue templates.

## Phase 1 — legally sourced input and static analysis
- Obtain the game through a lawful source and dump/extract it using an appropriate, owner-controlled process.
- Keep ISO, executable, firmware, keys, and copyrighted assets outside Git.
- Record hashes, file sizes, container structure, executable metadata, and tool versions.
- Identify executable format, PowerPC code regions, imports, and external dependencies.

## Phase 2 — feasibility study
- Evaluate candidate Xbox 360 PowerPC static-recompilation tools against the actual executable.
- Determine whether generated C/C++ can be built for Android ARM64.
- Inventory Xbox 360 kernel / XAM / graphics / audio / input APIs used by the title.
- Create a compatibility matrix with evidence for each required function.

## Phase 3 — runtime and platform layer
- Implement only the compatibility APIs demonstrated to be required.
- Design threading, synchronization, virtual memory, file access, timing, and input.
- Investigate graphics command translation and shader handling for Android Vulkan.
- Investigate audio and controller/touch input mapping.

## Phase 4 — Android integration
- Build native ARM64 libraries with a reproducible NDK toolchain.
- Add an Android application shell only after a native entry point and runtime exist.
- Test on real devices and document GPU/driver requirements.

## Phase 5 — validation
- Add automated tests for project-owned components.
- Compare behavior against the original game where legally available.
- Track crashes, missing APIs, rendering differences, performance, and device compatibility.

## Decision gates
Do not start a full game build until:
1. the executable is understood and can be processed reproducibly;
2. a meaningful portion of required CPU code can be recompiled;
3. the runtime/API requirements are inventoried;
4. the graphics path has a technically credible plan.

## CI policy

- Scaffold checks, Android APK builds, and standalone NDK builds use separate concurrency groups so one workflow does not cancel unrelated validation.
- The workflows download a GitHub API source tarball rather than using `actions/checkout`, because this repository uses SHA-256 Git object IDs and the runner checkout client previously failed with an SHA-1/SHA-256 algorithm mismatch.
- Keep ISO/XEX files, firmware, keys, and copyrighted game assets out of Git and CI artifacts.
