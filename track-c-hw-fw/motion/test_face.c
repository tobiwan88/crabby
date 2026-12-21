#include "face.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>

static bool capture(void *ctx, uint8_t addr, const uint8_t *data, size_t n) {
    unsigned *calls = ctx;
    assert(addr == 0x3c && n == 26);
    assert(data[0] == 0 && data[1] == 0xae && data[n - 1] == 0xaf);
    const uint8_t power[] = {0x8d, 0x14, 0xad, 0x30};
    assert(!memcmp(data + 9, power, sizeof power));
    return ++*calls > 1; // First attempt NACKs.
}

int main(void) {
    unsigned calls = 0;
    assert(!face_init(&calls, NULL));
    assert(!face_init(&calls, capture) && calls == 1);
    assert(face_init(&calls, capture) && calls == 2);
    puts("FACE C init, NACK and retry OK (26 bytes, 608 us wire time at 400 kHz rounded up)");
    uint8_t a[1024], b[1024];
    face_render(a, 0, false, false);
    assert(a[31 + 128 * 3] & (1u << 5));
    assert(!(a[26 + 128 * 2] & (1u << 6)));
    face_render(b, 0, true, false);
    assert(memcmp(a, b, sizeof a));
    face_render(b, 0, false, true);
    assert(memcmp(a, b, sizeof a));
    face_render(a, 6, false, false);
    face_render(b, 999, false, false);
    assert(!memcmp(a, b, sizeof a));
    puts("OLED smile, highlights, blink, surprise and gaze clamp OK");
}
