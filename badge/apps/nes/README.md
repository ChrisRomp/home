# NES

NES plays small NROM and MMC1 games using a native MicroPython emulator while keeping the Badger launcher and firmware.

## Status

This is an experimental native app. Native loading, ROM decoding, battery-SRAM
APIs, reopening ROMs, and the RGB565 display path have been exercised on a GitHub
Badger 2350 running MicroPython 1.29.0-preview (2026-10-13 build).
The complete app currently draws approximately 18-23 frames per second,
depending on the game and control mode, so games run slower than the original
60 Hz console.

The browser simulator cannot execute the ARM-native `nescore.mpy`. Check native
compatibility and controls when using a different firmware build. No firmware
image is included or required.

## Games

Put your own `.nes` files in `roms/`. They are deliberately excluded from Git.
There are no bundled or downloadable commercial ROMs in the source repository.
The emulator reads the files at launch; `convert_roms.py` is not needed.

This small build supports NTSC iNES mapper 0 (NROM) and mapper 1 (MMC1),
up to 256 KiB of PRG ROM and 128 KiB of CHR ROM for MMC1, or 32 KiB of PRG
and 8 KiB of CHR for NROM. CHR RAM is supported. NES 2.0, other mappers,
four-screen VRAM, larger PRG RAM, and alternative consoles are rejected.
Audio output and full save states are not implemented.

Battery-backed 8 KiB SRAM is saved under `/state/nes/` every five seconds when
changed, when returning to the ROM picker, and on the launcher's exit callback.
An abrupt reset or power loss can
lose recent progress. Save failures are printed and shown on the picker;
corrupt saves are not silently replaced.

## Controls

Use the capacitive gamepad with the badge inverted and the D-pad on the left.
Up/Down choose a ROM; tap the printed **A** pad or press physical Enter to play.
There is no accelerometer steering, calibration, or control-mode selector.
The firmware handles automatic display rotation and logical D-pad directions
in either orientation; the app neither locks orientation nor swaps directions.

| Badge control | Action |
| --- | --- |
| Touch D-pad / physical arrows | NES D-pad |
| Printed A pad / physical Enter | NES A |
| Printed B pad | NES B |
| Printed Select pad | NES Select |
| Printed Start pad | NES Start |
| Hold Select + Start pads together for one second | Save and return to ROM picker |
| Physical Home button | Return to the Badger launcher |

The printed labels are **not** the firmware's UI action names: Select is
`BUTTON_MENU`, Start is `BUTTON_HOME`, B is `BUTTON_SELECT`, and A is
`BUTTON_BACK`. The action pads use `badge.touched()`; the physical Enter and
Home switches use `badge.buttons` so a Start-pad touch is not treated as an
exit, and touching B does not also send A. The physical Home interrupt remains
owned by the launcher.

The side indicators show the actual NES A/B/Start/Select and D-pad bits sent to
the emulator, which helps distinguish an idle title/demo screen from an input
problem. Short presses are retained until the next emulated frame.

No external controller, network, or credentials are needed.
The 256x240 framebuffer is centred at native size on the 320x240 screen.
The app does not change CPU clocks/voltage, take over core 1, or drive GPIO.

## Building

Sources are in [`../../../tools/nes`](../../../tools/nes). Install an ARM GNU
embedded toolchain **including its C/C++ standard-library headers**; the bare
Homebrew `arm-none-eabi-gcc` formula alone is insufficient.

Use the upstream Pimoroni MicroPython headers and native linker:

```sh
git clone https://github.com/pimoroni/micropython.git /path/to/micropython
git -C /path/to/micropython checkout 41d1e007537f9b15cf13a9436228dd59d6485eca
python3 -m pip install -r tools/nes/requirements.txt
make -C tools/nes MPY_DIR=/path/to/micropython ARCH=armv7m
make -C tools/nes MPY_DIR=/path/to/micropython ARCH=armv7m install
```

This produces an MPY v6 ARM Thumb-2 module, not an ELF/UF2 firmware image.
The build links `bindings.o` first: the native linker's ARM startup trampoline
assumes that the first object contains `mpy_init`. `check_native.py` verifies the
jump against the compiled initializer before the module can be installed.
The exact native ABI must still be checked on other firmware versions;
bytecode-only `.mpy` apps on the disk do not establish native compatibility.

Host-side checks (the C++ harness needs a host compiler, not the ARM compiler):

```sh
python3 -m unittest discover -s tests -p test_nes.py
python3 .github/skills/hyb26-skill/scripts/validate_app.py badge/apps/nes
c++ -std=c++17 -O1 -g -DNDEBUG -fsanitize=address,undefined \
  -fno-sanitize-recover=all -Itools/nes/infones -include tools/nes/compat.h \
  tools/nes/test_core.cpp tools/nes/port.cpp tools/nes/mappers.cpp \
  tools/nes/infones/InfoNES.cpp tools/nes/infones/K6502.cpp \
  tools/nes/infones/InfoNES_pAPU.cpp -o /tmp/test-nes-core
/tmp/test-nes-core
# Optionally append paths to your own .nes files to exercise each for 600 frames.
```

These checks do not execute the native module inside the badge's MicroPython
runtime and do not establish hardware compatibility or real-time performance.

## Installing later

After native compatibility testing, copy this complete directory into
`BADGER/apps/nes/` using USB Disk Mode. Preserve the existing firmware, startup
script, and all other apps. Verify custom icon support as described in
[`hardware/USB_SERIAL.md`](../../../hardware/USB_SERIAL.md), eject safely, and
reset to test the normal launcher path. Do not run `tufty-nes`'s flash script.
If using the skill's generic `deploy_app.py`, also copy `nescore.mpy` explicitly:
that helper deliberately excludes `.mpy` files. Apply the backed-up menu icon
patch only if the installed menu does not support custom icons.

## Source and licence

The InfoNES core is adapted from
[`lalomorales22/tufty-nes`](https://github.com/lalomorales22/tufty-nes)
commit `799ecf25022d5216773c8b80fcf995950aa70f4e`, derived from
[`xrip/pico-nes`](https://github.com/xrip/pico-nes) and InfoNES.
The emulator and this adapter are distributed under GPL-3.0; see `LICENSE`
and the corresponding source in `tools/nes/`. ROMs have their own licences
and are not covered by the emulator licence.

The port removes the standalone Pico entry point and hardware drivers, uses a
single-frame callback and RGB565 buffer, keeps only mappers 0/1, and exposes
battery SRAM. Fixed-width types, sequenced CPU operand reads, and read-only
lookup tables make the core portable and compatible with native MPY linking.
Pulse dividers also respect the NES low-period mute rule instead of dividing
by zero when a game silences a channel.
