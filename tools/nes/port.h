#ifndef NES_PORT_H
#define NES_PORT_H

#include <stddef.h>
#include <stdint.h>
#include <stdarg.h>

#define NES_WIDTH 256
#define NES_HEIGHT 240
#define NES_FRAME_BYTES (NES_WIDTH * NES_HEIGHT * 2)
#define NES_SRAM_BYTES 8192

#ifdef __cplusplus
extern "C" {
#endif

const char *nes_load(const uint8_t *rom, size_t length, uint8_t *pixels);
void nes_frame(uint8_t pad);
const uint8_t *nes_sram(void);
void nes_restore_sram(const uint8_t *data);
int nes_sram_dirty(void);
void nes_saved(void);
void nes_vlog(const char *format, va_list args);

#ifdef __cplusplus
}
#endif
#endif
