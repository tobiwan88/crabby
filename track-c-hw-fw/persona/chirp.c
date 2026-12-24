#include "chirp.h"
#include <math.h>

typedef struct { short from_hz, to_hz, ms, gap_ms; } note;

size_t chirp(enum act a, float joy, int16_t out[CHIRP_MAX]) {
    static const note songs[ACT_COUNT][4] = {
        [ACT_FREEZE] = {{900, 1500, 60, 0}},
        [ACT_TUCK] = {{1400, 500, 120, 20}, {1000, 400, 100, 0}},
        [ACT_WAVE] = {{700, 1300, 90, 30}, {900, 1700, 90, 30}, {1300, 2100, 140, 0}},
        [ACT_PEEK] = {{600, 1100, 140, 0}},
        [ACT_WIGGLE] = {{1200, 1600, 50, 25}, {1200, 1600, 50, 25}, {1500, 2200, 90, 0}},
        [ACT_SULK] = {{600, 350, 260, 60}, {450, 280, 300, 0}},
        [ACT_SLEEP] = {{420, 260, 380, 0}},
        [ACT_SIDESTEP] = {{1800, 1500, 15, 45}, {1800, 1500, 15, 45}, {1800, 1500, 15, 0}},
        [ACT_COME_CLOSER] = {{800, 1200, 80, 40}, {800, 1200, 80, 0}},
        [ACT_DANCE] = {{800, 1200, 80, 40}, {1000, 1500, 80, 40}, {1200, 1800, 80, 40}, {1600, 900, 140, 0}},
    };
    if ((unsigned)a >= ACT_COUNT) return 0;
    joy = joy >= 0 && joy <= 1 ? joy : .5f;
    size_t n = 0;
    float phase = 0;
    for (int k = 0; k < 4 && songs[a][k].ms; ++k) {
        const note *s = &songs[a][k];
        size_t len = (size_t)s->ms * CHIRP_HZ / 1000, gap = (size_t)s->gap_ms * CHIRP_HZ / 1000;
        if (n + len + gap > CHIRP_MAX) break;
        for (size_t i = 0; i < len; ++i) {
            float t = (float)i / (float)len;
            float hz = ((float)s->from_hz + (float)(s->to_hz - s->from_hz) * t * t) * (.85f + .3f * joy);
            phase = fmodf(phase + 6.2831853f * hz / CHIRP_HZ, 6.2831853f);
            float env = sinf(3.1415927f * t);  // Starts and ends at zero, so no pops.
            out[n++] = (int16_t)(9000 * env * (sinf(phase) + .25f * sinf(2 * phase)));
        }
        for (size_t i = 0; i < gap; ++i) out[n++] = 0;
    }
    return n;
}
