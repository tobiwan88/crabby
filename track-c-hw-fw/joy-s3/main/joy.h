#ifndef CRABBY_JOY_H
#define CRABBY_JOY_H
#include <stdbool.h>
#include <stddef.h>
enum { JOY_CHANNELS = 22, JOY_FRAMES = 1200, JOY_HZ = 50 };
// Absolute radians in motion.h map_angles order. No I/O.
bool joy_frame(size_t frame, float out[JOY_CHANNELS]);
#endif
