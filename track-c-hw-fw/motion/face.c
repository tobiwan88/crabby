#include "face.h"
#include <string.h>

bool face_init(void *ctx, face_write_fn write_bus) {
    // WEO012864DWPP3N00F00 section 6.2. Same commands in SSD1315 table 1-1.
    static const uint8_t commands[] = {
        0x00, 0xae, 0xd5, 0x80, 0xa8, 0x3f, 0xd3, 0x00, 0x40,
        0x8d, 0x14,  // Charge pump from J2.6, VCC 7.5 V
        0xad, 0x30,  // Internal IREF 30 uA, no resistor at J2.26
        0xa1, 0xc8, 0xda, 0x12, 0x81, 0x2f, 0xd9, 0x22, 0xdb, 0x30,
        0xa4, 0xa6, 0xaf
    };
    _Static_assert(sizeof commands <= 32, "shared bus transfer budget");
    return write_bus && write_bus(ctx, 0x3c, commands, sizeof commands);
}

static void light(uint8_t *frame, int x, int y) {
    if ((unsigned)x < 128 && (unsigned)y < 64)
        frame[x + 128 * (y / 8)] |= (uint8_t)(1u << (y % 8));
}

static int sq(int x) { return x * x; }

void face_render(uint8_t frame[1024], int gaze, bool blink, bool surprised) {
    memset(frame, 0, 1024);
    gaze = gaze < -6 ? -6 : gaze > 6 ? 6 : gaze;
    for (int side = -1; side <= 1; side += 2) {
        for (int x = -15; x <= 15; ++x) {
            for (int y = -20; y <= 20; ++y) {
                int end = y < -4 ? y + 4 : y > 4 ? y - 4 : 0;
                bool lit = sq(x) + sq(end) <= 225 &&
                           sq(x + 5) + sq(y + 7) > 25 &&
                           sq(x - 6) + sq(y - 4) > 6;
                if (blink) lit = sq(y - sq(x) / 40) <= 4;
                if (lit) light(frame, 64 + side * 33 + gaze + x, 29 + y);
            }
        }
    }
    for (int x = -10; x <= 10; ++x)
        for (int y = -9; y <= 9; ++y)
            if (surprised ? sq(x) + sq(y) <= 36 : sq(y + sq(x) / 16) <= 4)
                light(frame, 64 + x, 44 + y);
}
