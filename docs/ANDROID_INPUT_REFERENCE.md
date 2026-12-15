# Android touch-control reference findings

**Status: reference APK inspected; no control code has been ported or integrated.**

## Reference

- Project: [RanggaCasper/MostWanted-Android](https://github.com/RanggaCasper/MostWanted-Android)
- User-provided APK: `MostWanted-1.4.0.apk` (inspected locally; the APK itself is not committed).
- The repository describes an unofficial native Android port of the Xbox Black Edition of Need for Speed: Most Wanted.
- Its README describes an ARM64 build using a static Xbox x86-to-C++ recompilation pipeline, Vulkan rendering, and SDL3 for windowing, input, and audio.
- The upstream project is GPL-3.0. Any direct reuse or derivative distribution of its code must be reviewed for GPL-3.0 obligations. This project currently treats it as an architectural/UI reference, not as code copied into this repository.

## APK inspection

The supplied APK contains:

- `lib/arm64-v8a/libSDL3.so`
- `lib/arm64-v8a/libarchive-jni.so`
- `lib/arm64-v8a/libc++_shared.so`
- `lib/arm64-v8a/libmain.so`
- Touch artwork under `assets/touch/`

The touch artwork includes A/B/X/Y, Back, Start, D-pad directions, LT/RT, wheel, stick ring/knob, a shift control, and a reset-car control.

String/symbol inspection of `libmain.so` found touch-related symbols for:

- loading touch artwork and drawing/pumping touch events;
- editing control layout;
- stepping control size and opacity;
- steering mode selection and steering adjustment;
- tilt/gyro steering;
- mapping touch controls to a gamepad input structure;
- SDL3 gamepad and joystick input.

These are static inspection findings. They do not establish exact runtime behavior or prove that the implementation can be transplanted into the Shift 2 codebase.

## Applicable design ideas for Shift 2 Android

Use the reference to guide an original Android input layer with:

1. Configurable on-screen steering (wheel, virtual stick, or tilt).
2. Throttle and brake controls, with optional clutch/shift controls if Shift 2 input mapping requires them.
3. Remappable action buttons and a D-pad where useful for menus.
4. Drag-to-reposition and resize controls.
5. Adjustable opacity and control scale.
6. SDL-compatible external gamepad support, with touch controls hidden or reduced while a gamepad is active.
7. Persisted layout/settings, separated from game assets and save data.

The exact Shift 2 mapping must be established from the PC game's input configuration and runtime input/API analysis. Do not assume the Most Wanted button mapping is suitable for Shift 2.

## Important architecture boundary

MostWanted-Android targets an Xbox executable and uses XboxXBE-Recomp plus its own game/runtime host. Shift 2 PC uses a Windows PE executable and has a different engine/API boundary. Its Xbox recompilation pipeline and game-specific code are therefore not a drop-in porting solution for Shift 2 PC.

The reusable research value is the Android host/input design pattern (SDL3, touch overlay, layout editor, controller handling), subject to license review if source code is reused. The visual assets in the reference APK are not copied into this repository.

## Next work

- Inspect the exact Shift 2 PC input configuration and identify the game's input actions.
- Define a project-owned input abstraction before integrating an SDL3 touch overlay.
- Keep the Android input/UI layer independent from the Windows/x86 compatibility and graphics work.
- Validate touch, physical gamepad, pause/resume, orientation, and layout persistence on a real ARM64 device.
