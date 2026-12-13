#ifndef CRABBY_DRIVE_H
#define CRABBY_DRIVE_H
#include <stdbool.h>
#include <stdint.h>

enum gesture { NORMAL, STARTLE, DRUM, WAVE_CLAW };
typedef struct {
    float velocity[3], up[2];
    unsigned phase, age, gesture;
} drive_state;
// At 50 Hz. Body +X left, +Y rear in mm/s, positive yaw turns left in rad/s.
// Hold a gesture command for its duration. Release to NORMAL before repeating.
// Zero-initialize upright. Output is absolute radians in map_angles order.
bool drive_plan(drive_state *s, const float request[3], unsigned gesture,
                float out[22], float features[5]);
bool drive_frame(drive_state *s, const float request[3], unsigned gesture,
                 const float imu[6], float out[22]);
#endif
