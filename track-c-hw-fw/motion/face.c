#include "face.h"
#include <string.h>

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
