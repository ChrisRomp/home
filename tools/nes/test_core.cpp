#include "port.h"
#include "InfoNES.h"
#include "InfoNES_pAPU.h"
#include <cstdio>
#include <cstdlib>
#include <fstream>
#include <iterator>
#include <set>
#include <string>
#include <vector>

extern DWORD ApuC1Freq, ApuC2Freq, ApuC1Skip, ApuC2Skip, ApuPulseMagic;
extern BYTE ApuC1b, ApuC2b;
extern int32_t ApuC1SweepPhase, ApuC2SweepPhase;

#define CHECK(condition) do { \
    if (!(condition)) { \
        std::fprintf(stderr, "FAIL line %d: %s\n", __LINE__, #condition); \
        return 1; \
    } \
} while (0)

void nes_vlog(const char *format, va_list args) {
    std::vfprintf(stderr, format, args);
}

int main(int argc, char **argv) {
    std::vector<uint8_t> pixels(NES_FRAME_BYTES);
    std::vector<uint8_t> rom(16 + 16384 + 8192);
    std::memcpy(rom.data(), "NES\x1a", 4);
    rom[4] = rom[5] = 1;
    // An original three-byte JMP loop exercises a whole emulated frame.
    rom[16] = 0x4c;
    rom[17] = 0x00;
    rom[18] = 0x80;
    rom[16 + 0x3ffc] = 0x00;
    rom[16 + 0x3ffd] = 0x80;
    CHECK(nes_load(rom.data(), 3, pixels.data()) != nullptr);
    CHECK(nes_load(rom.data(), rom.size() - 1, pixels.data()) != nullptr);
    rom[6] = 0x20;
    CHECK(nes_load(rom.data(), rom.size(), pixels.data()) != nullptr);
    rom[6] = 0;
    rom[7] = 8;
    CHECK(nes_load(rom.data(), rom.size(), pixels.data()) != nullptr);
    rom[7] = 0;
    rom[9] = 1;
    CHECK(nes_load(rom.data(), rom.size(), pixels.data()) != nullptr);
    rom[9] = 0;
    CHECK(nes_load(rom.data(), rom.size(), pixels.data()) == nullptr);
    for (DWORD period = 0; period < 8; ++period) {
        ApuC1Freq = ApuC2Freq = period;
        ApuC1b = ApuC2b = 0x89;
        ApuC1SweepPhase = ApuC2SweepPhase = 1;
        InfoNES_pAPUVsync();
        CHECK(ApuC1Skip == 0 && ApuC2Skip == 0);
    }
    ApuC1Freq = ApuC2Freq = 100;
    ApuC1b = ApuC2b = 0x81;
    ApuC1SweepPhase = ApuC2SweepPhase = 1;
    InfoNES_pAPUVsync();
    CHECK(ApuC1Skip == ApuPulseMagic / 75 && ApuC2Skip == ApuPulseMagic / 75);
    CHECK(nes_load(rom.data(), rom.size(), pixels.data()) == nullptr);
    for (int i = 0; i < 120; ++i)
        nes_frame(0x81);
    CHECK(PAD1_Latch == 0x81);
    std::vector<uint8_t> save(NES_SRAM_BYTES, 0x5a);
    nes_restore_sram(save.data());
    CHECK(std::memcmp(nes_sram(), save.data(), save.size()) == 0);
    CHECK(!nes_sram_dirty());
    CHECK(nes_load(rom.data(), rom.size(), pixels.data()) == nullptr);
    for (size_t i = 0; i < save.size(); ++i)
        CHECK(nes_sram()[i] == 0);

    for (int arg = 1; arg < argc; ++arg) {
        std::ifstream file(argv[arg], std::ios::binary);
        CHECK(file.good());
        std::vector<uint8_t> game((std::istreambuf_iterator<char>(file)), {});
        const char *error = nes_load(game.data(), game.size(), pixels.data());
        if (error)
            std::fprintf(stderr, "%s: %s\n", argv[arg], error);
        CHECK(error == nullptr);
        for (int frame = 0; frame < 600; ++frame) {
            const uint8_t pad = frame >= 120 && frame < 125 ? 8 :
                                frame >= 300 && frame < 500 ? 0x81 : 0;
            nes_frame(pad);
        }
        std::set<uint16_t> colors;
        for (size_t i = 0; i < pixels.size(); i += 2)
            colors.insert(pixels[i] | (pixels[i + 1] << 8));
        CHECK(colors.size() > 3);
        std::printf("%s: 600 frames, %zu colors, mapper %d\n",
                    argv[arg], colors.size(), MapperNo);
        if (const char *directory = std::getenv("NES_TEST_FRAMES")) {
            std::ofstream output(std::string(directory) + "/nes-" + std::to_string(arg) + ".ppm",
                                 std::ios::binary);
            output << "P6\n256 240\n255\n";
            for (size_t i = 0; i < pixels.size(); i += 2) {
                const uint16_t rgb = pixels[i] | (pixels[i + 1] << 8);
                output.put(((rgb >> 11) & 31) * 255 / 31);
                output.put(((rgb >> 5) & 63) * 255 / 63);
                output.put((rgb & 31) * 255 / 31);
            }
            CHECK(output.good());
        }
        // Reopening a ROM must fully reset its CPU, PPU, mapper and audio state.
        CHECK(nes_load(game.data(), game.size(), pixels.data()) == nullptr);
        for (int frame = 0; frame < 120; ++frame)
            nes_frame(0);
    }
    std::puts("Core checks passed");
    return 0;
}
