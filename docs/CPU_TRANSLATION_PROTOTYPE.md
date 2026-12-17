# Tiny x86-32 → AArch64 translation proof

## Purpose

This is a deliberately small, testable CPU-translation proof of concept. It establishes that a bounded subset of x86-32 instructions can be decoded into AArch64 instructions and that the Android ARM64 diagnostic app can attempt to execute the generated code using a write-then-execute memory transition.

It is **not** a game translator, a dynamic recompilation engine, or evidence that Shift 2's protected executable can run on Android.

## Supported input subset

The translator accepts one straight-line function made from:

| x86-32 encoding | Semantics | AArch64 output |
|---|---|---|
| `B8 imm32` | `MOV EAX, imm32` | `MOVZ/MOVK W0` |
| `05 imm32` | `ADD EAX, imm32` | `MOVZ/MOVK W1; ADD W0,W0,W1` |
| `2D imm32` | `SUB EAX, imm32` | `MOVZ/MOVK W1; SUB W0,W0,W1` |
| `35 imm32` | `XOR EAX, imm32` | `MOVZ/MOVK W1; EOR W0,W0,W1` |
| `C3` | `RET` | `RET` |

The parser rejects unknown opcodes, truncated immediates, arithmetic before EAX is initialized, missing RET, and bytes after RET. The subset deliberately excludes flags, memory operands, branches, calls, stack operations, x87/SSE, exceptions, and threading.

## Verification layers

1. Host CMake/CTest unit tests verify the parser's accepted encodings, exact AArch64 words, and malformed-input rejection.
2. The Android diagnostic app translates a fixed harmless x86 byte sequence, writes generated AArch64 code into anonymous RW memory, flushes the instruction cache, changes the mapping to RX (never RWX), and calls it.
3. The sample computes `(40 + 2 - 1) XOR 0xAAAAAAAA`, expected result `0xAAAAAA83`. The app reports both actual and expected values, or the memory-protection error if execution is unavailable.

A successful CI build proves compilation and packaging only. The generated-code execution result still requires launching the APK on a physical Android ARM64 device.

## Next feasibility gate

Do not expand the supported instruction set based on guesswork. First establish the exact authorized PC build and obtain a representative, legally usable instruction sample whose runtime semantics are understood. Then add instructions only with tests for flags, register widths, control flow, memory access, and calling conventions. No activation bypass or proprietary decrypted code belongs in this project.
