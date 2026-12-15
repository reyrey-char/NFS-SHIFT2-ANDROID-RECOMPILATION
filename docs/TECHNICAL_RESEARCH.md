# Technical research: Xbox 360 → Android ARM64

**Status:** feasibility research. No game executable has been analyzed yet.

## Findings

### 1. The target is a distinct title

This repository targets **Need for Speed: Shift 2 Unleashed (Xbox 360)**. A public case study exists for the first **Need for Speed: SHIFT**, but that is a different game and cannot be treated as a ready-made Shift 2 port.

- First SHIFT recompilation case listing: https://github.com/reacher-z/awesome-rea/blob/e5ef36c8c68c9eb8a928d188a338d8f3bbefd8a2/docs/cases/game-3.md
- The same listing identifies an Xbox 360 NFS Carbon project targeting Android ARM64. This is useful as a platform precedent, not proof of Shift 2 compatibility.

### 2. Candidate CPU recompilation technology

**ReXGlue** is the first candidate to evaluate. Its public SDK describes ahead-of-time translation of Xbox 360 PowerPC code in an XEX into C++, then linking generated code with a host runtime that replaces console services.

- SDK: https://github.com/rexglue/rexglue-sdk
- Documentation: https://docs.rexglue.com/
- Getting started: https://docs.rexglue.com/getting-started/

Important platform correction from the current official documentation: ReXGlue is experimental and its documented presets are Windows, Linux and macOS, with ARM64 presets for Windows, Linux and macOS. The documented Linux ARM64 target is NOT the Android NDK target. The docs describe Vulkan graphics on supported desktop host targets, not a ready-made Android backend. Therefore ReXGlue is a candidate for investigation, not an Android-ready SDK. An Android port would require a separate Android NDK/CMake toolchain integration and validation of all runtime dependencies, platform APIs, graphics/input/audio/storage backends, and APK packaging.

**XenonRecomp** is a useful lower-level reference, but its own README explicitly says it only generates C++ and does not provide a runtime:
https://github.com/hedge-dev/xenonrecomp

### 3. Android precedent

A public NFS Carbon Xbox 360 project is listed as targeting Android ARM64:
https://github.com/reacher-z/awesome-rea/blob/e5ef36c8c68c9eb8a928d188a338d8f3bbefd8a2/docs/cases/game-3.md

An Android port of Sonic Unleashed Recompiled is an architectural reference for Android application integration, touch/controller input, audio, storage, Vulkan/GPU-driver considerations, and user-supplied game files:
https://github.com/sansnope/unleashedrecomp-android

The ReXGlue documentation currently lists platform presets for Windows, Linux and macOS (including ARM64 presets), but not Android. Its Linux ARM64 preset must not be presented as Android support. See the official platform and build documentation:
- https://docs.rexglue.com/
- https://docs.rexglue.com/getting-started/
- https://docs.rexglue.com/reference/cmake/

These projects are architectural references only. Their game-specific code, executable metadata, patches, and assets cannot be assumed to work with Shift 2.

## Proposed architecture

```text
Lawfully obtained Xbox 360 disc image / extracted files
                    |
                    v
        Local extraction and validation
                    |
                    v
         XEX metadata and import analysis
                    |
                    v
          PowerPC static recompilation
                    |
                    v
           Generated C++ translation
                    |
                    v
     Shift 2-specific Xbox 360 compatibility runtime
          |          |          |          |
        Kernel     Graphics    Audio      Input
          |          |          |          |
          +----------+----------+----------+
                             |
                             v
                  Android ARM64 application
                       + Vulkan backend
```

This is a target architecture, not an implemented pipeline. The renderer may require substantial Xenos GPU work; simply compiling generated C++ for ARM64 is not enough to render the game. Android support is a separate porting task because the documented ReXGlue presets do not currently include Android.

## Major unknowns to resolve from the actual title

- Which executable/module is the game entry point, and are there additional XEX modules?
- XEX version, title ID, base address, imports, exports, and title-update requirements.
- PowerPC instruction coverage, function-boundary discovery, jump tables, exception use, and indirect calls.
- Xbox kernel/XAM functions and hardware interfaces actually used by the game.
- Xenos command processor, EDRAM, render-target resolve, texture formats, and shader translation requirements.
- Audio codec / XMA paths, controller handling, filesystem assumptions, timing, and threading.
- Memory footprint and performance on target Android devices.

## Decision

Proceed with a **ReXGlue-based feasibility evaluation**, while keeping the runtime and Android integration as separate workstreams. Do not vendor or pin an SDK revision until a small reproducible build experiment confirms its license, toolchain, and target requirements.

## Sources checked

- ReXGlue SDK: https://github.com/rexglue/rexglue-sdk
- ReXGlue documentation: https://docs.rexglue.com/
- XenonRecomp: https://github.com/hedge-dev/xenonrecomp
- NFS SHIFT / NFS Carbon recompilation case index: https://github.com/reacher-z/awesome-rea/blob/e5ef36c8c68c9eb8a928d188a338d8f3bbefd8a2/docs/cases/game-3.md
- Unleashed Recompiled Android: https://github.com/sansnope/unleashedrecomp-android
