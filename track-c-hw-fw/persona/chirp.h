#ifndef CRABBY_CHIRP_H
#define CRABBY_CHIRP_H
#include <stddef.h>
#include <stdint.h>
#include "acts.h"
enum { CHIRP_HZ = 16000, CHIRP_MAX = 12000 };
// Clicks and bubbles for one act. joy 0..1 raises the pitch. Returns samples written, 0 = silent.
size_t chirp(enum act a, float joy, int16_t out[CHIRP_MAX]);
#endif
