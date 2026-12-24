#include "motion.h"
#include <math.h>
#include <string.h>

vec3 local_target(vec3 p, vec3 o, double rx, double ry, vec3 h, double az) {
    double x = p.x-o.x, y = p.y-o.y, z = p.z-o.z;
    double bx = cos(ry)*x - sin(ry)*z - h.x;
    double zr = sin(ry)*x + cos(ry)*z;
    double by = cos(rx)*y + sin(rx)*zr - h.y;
    double bz = -sin(rx)*y + cos(rx)*zr - h.z;
    return (vec3){cos(az)*bx + sin(az)*by, -sin(az)*bx + cos(az)*by, bz};
}

bool leg_ik(links_mm l, vec3 p, joints_rad *out) {
    if (!out || !(l.coxa > 0 && l.femur > 0 && l.tibia > 0)) return false;
    double r = hypot(p.x, p.y) - l.coxa;
    double d = hypot(r, p.z);
    if (!(r > 0 && d > fabs(l.femur-l.tibia) && d < l.femur+l.tibia)) return false;
    double c = (d*d - l.femur*l.femur - l.tibia*l.tibia) / (2*l.femur*l.tibia);
    if (!(c > -1 && c < 1)) return false;
    double k = acos(c);
    double a = atan2(p.z, r) + atan2(l.tibia*sin(k), l.femur+l.tibia*c);
    *out = (joints_rad){atan2(p.y,p.x), a, k};
    return true;
}

bool sole_ik(links_mm l, vec3 contact, double radius, joints_rad *out) {
    if (!(radius > 0 && radius < l.tibia)) return false;
    l.tibia -= radius;
    contact.z += radius;
    return leg_ik(l, contact, out);
}

bool step_offset(enum gait gait, enum leg leg, double cycle, double dx,
                 double dy, double lift, vec3 *out) {
    // Rank in swing order, indexed by LF LM LR RF RM RR.
    static const int tripod[] = {0,1,0,1,0,1};
    static const int wave[] = {0,4,2,3,1,5};
    if (!out || (unsigned)leg >= LEGS || (gait != TRIPOD && gait != WAVE)
        || !(cycle >= 0 && cycle < 1 && lift >= 0)
        || !isfinite(dx) || !isfinite(dy) || !isfinite(lift)) return false;
    int groups = gait == TRIPOD ? 2 : LEGS;
    int rank = gait == TRIPOD ? tripod[leg] : wave[leg];
    double t = cycle * groups - rank;
    if (t < 0) t += groups;
    double shift, z = 0;
    if (t < 1) {
        shift = t*t*(3-2*t) - 0.5;
        z = lift * 16*t*t*(1-t)*(1-t);
    } else {
        shift = 0.5 - (t-1)/(groups-1);
    }
    *out = (vec3){shift*dx, shift*dy, z};
    return true;
}

void map_angles(const joints_rad legs[LEGS], const double arms[4], double out[CHANNELS]) {
    for (int i=0; i<LEGS; ++i) {
        out[2*i] = legs[i].yaw;
        out[2*i+1] = legs[i].elevation;
        out[16+i] = legs[i].knee;
    }
    for (int i=0; i<4; ++i) out[12+i] = arms[i];
}

bool pulse_frame(const calibration *cal, const double angles[CHANNELS],
                 uint16_t out[CHANNELS]) {
    uint16_t staged[CHANNELS];
    if (!cal || !angles || !out) return false;
    for (int i = 0; i < CHANNELS; ++i) {
        double gain = cal->signed_us_per_rad[i];
        double center = cal->center_us[i] + cal->trim_us[i];
        double pulse = center + gain * (angles[i] - cal->zero_rad[i]);
        if (!cal->min_us[i] || cal->min_us[i] >= cal->max_us[i] || gain == 0
            || !(center >= cal->min_us[i] && center <= cal->max_us[i])
            || !(pulse >= cal->min_us[i] && pulse <= cal->max_us[i])) return false;
        staged[i] = (uint16_t)lround(pulse);
    }
    memcpy(out, staged, sizeof staged);
    return true;
}

bool lease_tick(watchdog *wd, uint32_t now, uint32_t timeout, bool valid) {
    if (!wd || !wd->armed) return false;
    if (now - wd->last_valid_ms >= timeout) wd->armed = false;
    if (wd->armed && valid) wd->last_valid_ms = now;
    return wd->armed;
}

// Call after frame validation and lease_tick. Keep every moving or loaded channel
// reserved until the host explicitly reports that its current has settled.
uint32_t a1_grant_starts(uint32_t pending, uint32_t active, unsigned input_mv,
                         unsigned budget_ma, unsigned head_ma, bool armed) {
    const uint32_t mask = (UINT32_C(1) << CHANNELS) - 1;
    if (!armed || input_mv < 3300 || input_mv > 4250 ||
        ((pending | active) & ~mask) || (pending & active)) return 0;
    // A2 bench policy only. The 5 A input ceiling does not qualify the pack or leads.
    // 85% efficiency and 5.19 V high rail. budget_ma may further derate.
    unsigned cap = (5000u * input_mv / 100u * 85u) / 5190u;
    if (budget_ma < cap) cap = budget_ma;
    // Bench profile allows one loaded channel across both PWM controllers.
    // 500 mA logic, 50 mA idle per servo and 600 mA starting are estimates.
    const unsigned ma = 500 + (CHANNELS - 1) * 50 + 600;
    if (active || head_ma > cap || (ma + head_ma) * 5 > cap * 4) return 0;
    return pending & (0u - pending);  // lowest pending bit only
}

unsigned pace_percent(unsigned input_mv) {
    if (input_mv < 3300) return 0;
    return input_mv >= 3700 ? 100 : 50 + (input_mv - 3300) / 8;
}
