#ifndef CRABBY_MOTION_H
#define CRABBY_MOTION_H
#include <stdbool.h>
#include <stdint.h>

enum { LEGS = 6, CHANNELS = 22 };
enum { HEAD_STREAMING_MA = 350 };  // XIAO webcam peak (Seeed), not measured here
enum leg { LF, LM, LR, RF, RM, RR };
enum gait { TRIPOD, WAVE };
typedef struct { double coxa, femur, tibia; } links_mm;
typedef struct { double x, y, z; } vec3;
typedef struct { double yaw, elevation, knee; } joints_rad;
typedef struct {
    double zero_rad[CHANNELS], signed_us_per_rad[CHANNELS];
    int16_t trim_us[CHANNELS];
    uint16_t center_us[CHANNELS], min_us[CHANNELS], max_us[CHANNELS];
} calibration;
typedef struct { bool armed; uint32_t last_valid_ms; } watchdog;

// World foot to local target, fixed yaw. Body transform R_y(ry) R_x(rx).
// hip is a body-frame point. Azimuth is CCW from body +X.
vec3 local_target(vec3 foot_world, vec3 origin_world, double rx, double ry,
                  vec3 hip, double azimuth);
// Local x outward, y 90 degrees CCW from x, z up. Knee is positive flexion.
bool leg_ik(links_mm links, vec3 foot, joints_rad *out);
// Level floor. The requested contact is vertically below the cylindrical sole center.
// The caller checks that the contact remains on the finite arc.
bool sole_ik(links_mm links, vec3 contact, double radius, joints_rad *out);
// Planar stride vector in local frame. Cycle is a fraction in [0,1).
bool step_offset(enum gait gait, enum leg leg, double cycle, double dx_mm,
                 double dy_mm, double lift_mm, vec3 *out);
// Arm pairs are indexed L then R, yaw then pitch. Legs are indexed by enum leg.
void map_angles(const joints_rad legs[LEGS], const double arms[4], double out[CHANNELS]);
// Logical slots 0..15 PCA, 16..21 tibias. Reject the entire frame on error.
bool pulse_frame(const calibration *cal, const double angles[CHANNELS],
                 uint16_t out[CHANNELS]);
// An expired lease latches off until an explicit external re-arm.
bool lease_tick(watchdog *wd, uint32_t now_ms, uint32_t timeout_ms, bool valid_frame);
// Bench-only admission for new moves. Caller retains active reservations,
// supplies the predicted minimum loaded input and handles faults by disabling outputs.
// budget_ma is the validated 5 V rail limit. A zero budget forbids starts.
// head_ma is the present draw of the head on J8, from the same rail. Pass
// HEAD_STREAMING_MA while the camera streams, or while its state is unknown.
uint32_t a1_grant_starts(uint32_t pending, uint32_t active, unsigned input_mv,
                         unsigned budget_ma, unsigned head_ma, bool armed);
// Gait speed in percent of normal for the measured input voltage. Slower below
// 3.7 V, down to 50 at 3.3 V. Zero below that: do not move.
unsigned pace_percent(unsigned input_mv);
#endif
