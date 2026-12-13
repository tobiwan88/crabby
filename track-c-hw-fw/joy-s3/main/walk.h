#ifndef CRABBY_WALK_H
#define CRABBY_WALK_H
#include <stdbool.h>
#include <stddef.h>

enum walk_direction { WALK_FORWARD, WALK_BACKWARD, WALK_LEFT, WALK_RIGHT };
typedef struct { float up[2]; } walk_state;

// One fresh 50 Hz sample in body coordinates, XYZ m/s² followed by XYZ rad/s.
// Zero-initialize state when upright. Output is 22 absolute radians in map_angles order.
// Use one continuous gait per trial. Transitions and sensor calibration are external.
bool walk_frame(walk_state *state, enum walk_direction direction, size_t tick,
                const float imu[6], float out[22]);
#endif
