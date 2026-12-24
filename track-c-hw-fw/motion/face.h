#ifndef CRABBY_FACE_H
#define CRABBY_FACE_H
#include <stdint.h>
#include <stddef.h>
#include <stdbool.h>

// FACE C and FACE D, both SSD1315 command sets with internal IREF. Invoke after both OLED rails and the RC reset have settled.
// One bounded, synchronous I2C transaction. Address is 7-bit, data includes control.
typedef bool (*face_write_fn)(void *ctx, uint8_t address, const uint8_t *data, size_t count);
bool face_init(void *ctx, face_write_fn write_bus);

// SSD1306 page order. Gaze is clamped to +/-6 pixels. Advance at the pose timestamp.
void face_render(uint8_t frame[1024], int gaze, bool blink, bool surprised);
#endif
