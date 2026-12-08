#include "py/dynruntime.h"
#include "port.h"

// Root both buffers in the module dictionary for as long as native pointers exist.
mp_obj_t nes_buffers;
int nes_loaded;

static mp_obj_t core_load(mp_obj_t rom_obj, mp_obj_t image_obj) {
    mp_buffer_info_t rom, pixels;
    mp_get_buffer_raise(rom_obj, &rom, MP_BUFFER_READ);
    mp_get_buffer_raise(image_obj, &pixels, MP_BUFFER_WRITE);
    if (pixels.len != NES_FRAME_BYTES)
        mp_raise_ValueError("Expected a 256x240 RGB565 buffer");
    const char *error = nes_load(rom.buf, rom.len, pixels.buf);
    if (error != NULL) {
        nes_loaded = 0;
        mp_raise_ValueError(error);
    }
    mp_obj_subscr(nes_buffers, MP_OBJ_NEW_SMALL_INT(0), rom_obj);
    mp_obj_subscr(nes_buffers, MP_OBJ_NEW_SMALL_INT(1), image_obj);
    nes_loaded = 1;
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_2(core_load_obj, core_load);

static void require_loaded(void) {
    if (!nes_loaded)
        mp_raise_ValueError("Load a ROM first");
}

static mp_obj_t core_frame(mp_obj_t buttons) {
    require_loaded();
    mp_int_t pad = mp_obj_get_int(buttons);
    if (pad < 0 || pad > 255)
        mp_raise_ValueError("Button mask must be 0..255");
    nes_frame(pad);
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_1(core_frame_obj, core_frame);

static mp_obj_t core_sram(void) {
    require_loaded();
    return mp_obj_new_bytes(nes_sram(), NES_SRAM_BYTES);
}
static MP_DEFINE_CONST_FUN_OBJ_0(core_sram_obj, core_sram);

static mp_obj_t core_restore(mp_obj_t data_obj) {
    require_loaded();
    mp_buffer_info_t data;
    mp_get_buffer_raise(data_obj, &data, MP_BUFFER_READ);
    if (data.len != NES_SRAM_BYTES)
        mp_raise_ValueError("Battery save must contain 8192 bytes");
    nes_restore_sram(data.buf);
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_1(core_restore_obj, core_restore);

static mp_obj_t core_dirty(void) { return mp_obj_new_bool(nes_sram_dirty()); }
static MP_DEFINE_CONST_FUN_OBJ_0(core_dirty_obj, core_dirty);
static mp_obj_t core_saved(void) { nes_saved(); return mp_const_none; }
static MP_DEFINE_CONST_FUN_OBJ_0(core_saved_obj, core_saved);

void nes_vlog(const char *format, va_list args) {
    mp_vprintf(&mp_plat_print, format, args);
}

mp_obj_t mpy_init(mp_obj_fun_bc_t *self, size_t n_args, size_t n_kw, mp_obj_t *args) {
    MP_DYNRUNTIME_INIT_ENTRY
    mp_obj_t roots[] = {mp_const_none, mp_const_none};
    nes_buffers = mp_obj_new_list(2, roots);
    nes_loaded = 0;
    mp_store_global(MP_QSTR__buffers, nes_buffers);
    mp_store_global(MP_QSTR_load, MP_OBJ_FROM_PTR(&core_load_obj));
    mp_store_global(MP_QSTR_frame, MP_OBJ_FROM_PTR(&core_frame_obj));
    mp_store_global(MP_QSTR_sram, MP_OBJ_FROM_PTR(&core_sram_obj));
    mp_store_global(MP_QSTR_restore, MP_OBJ_FROM_PTR(&core_restore_obj));
    mp_store_global(MP_QSTR_dirty, MP_OBJ_FROM_PTR(&core_dirty_obj));
    mp_store_global(MP_QSTR_saved, MP_OBJ_FROM_PTR(&core_saved_obj));
    MP_DYNRUNTIME_INIT_EXIT
}
