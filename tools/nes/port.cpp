#include "port.h"
#include "InfoNES.h"
#include "InfoNES_System.h"

uint8_t *nes_pixels;
uint8_t nes_pad;
WORD nes_line[NES_WIDTH];

const BYTE NesPalette[64] = {
    0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15,
    16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31,
    32, 33, 34, 35, 36, 37, 38, 39, 40, 41, 42, 43, 44, 45, 46, 47,
    48, 49, 50, 51, 52, 53, 54, 55, 56, 57, 58, 59, 60, 61, 62, 63
};

#define RGB(r, g, b) (((r & 248) << 8) | ((g & 252) << 3) | (b >> 3))
const uint16_t nes_palette[64] = {
    RGB(124,124,124), RGB(0,0,252), RGB(0,0,188), RGB(68,40,188),
    RGB(148,0,132), RGB(168,0,32), RGB(168,16,0), RGB(136,20,0),
    RGB(80,48,0), RGB(0,120,0), RGB(0,104,0), RGB(0,88,0),
    RGB(0,64,88), 0, 0, 0,
    RGB(188,188,188), RGB(0,120,248), RGB(0,88,248), RGB(104,68,252),
    RGB(216,0,204), RGB(228,0,88), RGB(248,56,0), RGB(228,92,16),
    RGB(172,124,0), RGB(0,184,0), RGB(0,168,0), RGB(0,168,68),
    RGB(0,136,136), 0, 0, 0,
    RGB(248,248,248), RGB(60,188,252), RGB(104,136,252), RGB(152,120,248),
    RGB(248,120,248), RGB(248,88,152), RGB(248,120,88), RGB(252,160,68),
    RGB(248,184,0), RGB(184,248,24), RGB(88,216,84), RGB(88,248,152),
    RGB(0,232,216), RGB(120,120,120), 0, 0,
    RGB(252,252,252), RGB(164,228,252), RGB(184,184,248), RGB(216,184,248),
    RGB(248,184,248), RGB(248,164,192), RGB(240,208,176), RGB(252,224,168),
    RGB(248,216,120), RGB(216,248,120), RGB(184,248,184), RGB(184,248,216),
    RGB(0,252,252), RGB(248,216,248), 0, 0
};

const char *nes_load(const uint8_t *data, size_t length, uint8_t *pixels) {
    if (length < 16 || data[0] != 'N' || data[1] != 'E' ||
        data[2] != 'S' || data[3] != 0x1a)
        return "Not an iNES ROM";
    if ((data[7] & 12) == 8)
        return "NES 2.0 ROMs are not supported";
    if (data[9] & 1)
        return "This build supports NTSC ROMs only";
    const unsigned mapper = (data[6] >> 4) | (data[7] & 240);
    if (mapper > 1)
        return "Only NROM (0) and MMC1 (1) are supported";
    const unsigned prg = data[4], chr = data[5];
    if (!prg || (prg & (prg - 1)) || (chr && (chr & (chr - 1))))
        return "Unsupported ROM bank layout";
    if ((mapper == 0 && (prg > 2 || chr > 1)) ||
        (mapper == 1 && (prg < 2 || prg > 16 || chr > 16)))
        return "ROM exceeds this small build's bank limits";
    if ((data[7] & 3) || (data[6] & 8) || data[8] > 1)
        return "Unsupported console, four-screen VRAM, or PRG RAM";
    const size_t trainer = (data[6] & 4) ? 512 : 0;
    const size_t needed = 16 + trainer + prg * 16384 + chr * 8192;
    if (length < needed)
        return "Truncated ROM";

    memcpy(&NesHeader, data, 16);
    memset(NesHeader.byReserve, 0, sizeof(NesHeader.byReserve));
    memset(SRAM, 0, SRAM_SIZE);
    if (trainer)
        memcpy(SRAM + 0x1000, data + 16, trainer);
    ROM = const_cast<BYTE *>(data + 16 + trainer);
    VROM = chr ? ROM + prg * 16384 : nullptr;
    nes_pixels = pixels;
    nes_pad = 0;
    SRAMwritten = false;
    memset(pixels, 0, NES_FRAME_BYTES);
    memset(nes_line, 0, sizeof(nes_line));
    InfoNES_Init();
    if (InfoNES_Reset() != 0)
        return "Could not reset emulator";
    return nullptr;
}

void nes_frame(uint8_t pad) {
    nes_pad = pad;
    // LoadFrame yields at vblank; the next call resumes the same CPU/PPU state.
    InfoNES_Cycle();
}

const uint8_t *nes_sram(void) { return SRAM; }
void nes_restore_sram(const uint8_t *data) {
    memcpy(SRAM, data, SRAM_SIZE);
    SRAMwritten = false;
}
int nes_sram_dirty(void) { return SRAMwritten; }
void nes_saved(void) { SRAMwritten = false; }

void InfoNES_PreDrawLine(int) { InfoNES_SetLineBuffer(nes_line, NES_WIDTH); }
void InfoNES_PostDrawLine(int line) {
    uint8_t *out = nes_pixels + line * NES_WIDTH * 2;
    for (int x = 0; x < NES_WIDTH; ++x) {
        const uint16_t pixel = nes_palette[nes_line[x] & 63];
        *out++ = pixel & 255;
        *out++ = pixel >> 8;
    }
}
int InfoNES_LoadFrame() { return -1; }
void InfoNES_PadState(DWORD *one, DWORD *two, DWORD *system) {
    *one = nes_pad;
    *two = *system = 0;
}
void InfoNES_ReleaseRom() { ROM = VROM = nullptr; }
int InfoNES_ReadRom(const char *) {
    InfoNES_Error("Use nescore.load() to supply ROM data");
    return -1;
}
int InfoNES_Menu() {
    InfoNES_Error("Use the Python ROM picker");
    return 1;
}
int InfoNES_Video() { return InfoNES_Reset(); }

void InfoNES_MessageBox(const char *format, ...) {
    va_list args;
    va_start(args, format);
    nes_vlog(format, args);
    va_end(args);
}
void InfoNES_Error(const char *format, ...) {
    va_list args;
    va_start(args, format);
    nes_vlog(format, args);
    va_end(args);
}

// Emulate sound registers/timing, but the badge has no audio output.
void InfoNES_SoundInit() {}
int InfoNES_SoundOpen(int, int) { return 0; }
void InfoNES_SoundClose() {}
int InfoNES_GetSoundBufferSize() { return 735; }
void InfoNES_SoundOutput(int, const BYTE *, const BYTE *, const BYTE *,
                        const BYTE *, const BYTE *) {}
