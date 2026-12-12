#include "face.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>

int main(void) {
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
