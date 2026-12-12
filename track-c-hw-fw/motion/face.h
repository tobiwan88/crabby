#ifndef CRABBY_FACE_H
#define CRABBY_FACE_H
#include <stdint.h>
#include <stdbool.h>

// SSD1306 page order. Gaze is clamped to +/-6 pixels. Advance at the pose timestamp.
void face_render(uint8_t frame[1024], int gaze, bool blink, bool surprised);
#endif
