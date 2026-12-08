#ifndef NES_COMPAT_H
#define NES_COMPAT_H

#include <stdint.h>
#include <stddef.h>
#include <string.h>

/* The app does not own firmware SRAM sections or hardware peripherals. */
#define __not_in_flash_func(name) name

#endif
