#include "drive.h"
#include "motion.h"
#include "drive_geometry.h"
#include <math.h>

static float smooth(float u) {
    u = fminf(1, fmaxf(0, u));
    return u*u*(3-2*u);
}

bool drive_plan(drive_state *s, const float request[3], unsigned gesture,
                float out[22], float features[5]) {
    if (!s || !request || !out || !features || gesture > WAVE_CLAW) return false;
    for (int i=0; i<3; i++)
        if (!isfinite(request[i]) || fabsf(request[i])>1000) return false;
    drive_state next = *s;
    if (gesture != s->gesture) next.age = 0;
    next.gesture = gesture;
    float t = next.age / 50.f;
    if (next.age < 1000) next.age++;
    float goal[3] = {request[0], request[1], request[2]};
    float duck = 0;
    double arms[4] = {-6, -8, 6, -8};
    if (gesture == STARTLE) {
        duck = 5*(smooth(t/.20f)-smooth((t-.85f)/.5f));
        goal[0] = (request[0]<0 ? -1 : 1) * (t>=.20f && t<1.38f ? max_speed : 0);
        goal[1] = goal[2] = 0;
        arms[1] = arms[3] = -8-3*duck;
    } else if (gesture == DRUM) {
        for (int j=0; j<2; j++) {
            float u = t-.18f*j;
            if (u>0 && u<2.88f) arms[2*j+1] += 11*(1-cosf(6.2831853f*u/.36f));
        }
    } else if (gesture == WAVE_CLAW && t<3.6f) {
        float u = fmodf(t, 1.8f);
        arms[0] += 8*(smooth(u/.38f)-smooth((u-1.05f)/.42f));
        arms[1] -= 20*(smooth(u/1.26f)-smooth((u-1.26f)/.44f));
    }
    // A common envelope bounds foot excursion even for a simultaneous turn and translation.
    float norm = hypotf(goal[0],goal[1])/max_speed + fabsf(goal[2])/max_yaw;
    float delta[3];
    for (int i=0; i<3; i++) delta[i] = goal[i]/fmaxf(1,norm)-s->velocity[i];
    float slew = (hypotf(delta[0],delta[1])/max_speed + fabsf(delta[2])/max_yaw)*ramp_ticks;
    for (int i=0; i<3; i++) {
        next.velocity[i] += delta[i]/fmaxf(1,slew);
        features[i] = next.velocity[i]/(i==2 ? max_yaw : max_speed);
    }
    float amplitude = fminf(1, 3*(hypotf(features[0],features[1])+fabsf(features[2])));
    double phase = (double)s->phase/cycle_ticks;
    features[3] = amplitude*sinf(6.2831853f*phase);
    features[4] = amplitude*cosf(6.2831853f*phase);
    next.phase = amplitude>0 ? (s->phase+1)%cycle_ticks : 0;
    joints_rad q[6];
    for (int i=0; i<6; i++) {
        double x = stride[0]*next.velocity[0]-stride[2]*next.velocity[2]*feet[i][1];
        double y = stride[1]*next.velocity[1]+stride[2]*next.velocity[2]*feet[i][0];
        double c = feet[i][2], sn = feet[i][3];
        vec3 p;
        if (!step_offset(TRIPOD,i,phase,(c*x+sn*y)*cycle_ticks/100.,
                         (c*y-sn*x)*cycle_ticks/100.,amplitude*lift,&p)) return false;
        p.x += links.coxa + links.femur;
        p.z += duck - links.tibia;
        if (!leg_ik(links,p,&q[i])) return false;
    }
    for (int i=0; i<4; i++) arms[i] *= .017453292519943295;
    double slots[22];
    map_angles(q,arms,slots);
    for (int i=0; i<22; i++) out[i] = slots[i];
    *s = next;
    return true;
}
