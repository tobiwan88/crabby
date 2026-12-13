#include "drive.h"
#include "drive_weights.h"
#include <math.h>

static float clamp(float x, float bound) {
    return fmaxf(-bound, fminf(bound,x));
}

bool drive_frame(drive_state *s, const float request[3], unsigned gesture,
                 const float imu[6], float out[22]) {
    if (!s || !imu || !out) return false;
    for (int i=0; i<6; i++)
        if (!isfinite(imu[i])) return false;
    float x = s->up[0], y = s->up[1];
    if (!isfinite(x) || !isfinite(y)) return false;
    float obs[9];
    if (!drive_plan(s, request, gesture, out, obs)) return false;
    float u[2] = {x + (y*imu[5]-imu[4])/50, y + (imu[3]-x*imu[5])/50};
    float norm = sqrtf(imu[0]*imu[0]+imu[1]*imu[1]+imu[2]*imu[2]);
    for (int i=0; i<2; i++) {
        if (norm>7 && norm<13) u[i] += .035f*(imu[i]/norm-u[i]);
        s->up[i] = clamp(u[i],.4f);
        obs[5+i] = clamp(40*s->up[i],3);
        obs[7+i] = clamp(2*imu[3+i],3);
    }
    float action[2] = {0};
    for (int j=0; j<2; j++) {
        for (int i=0; i<9; i++) action[j] += actor[j][i]*obs[i];
        action[j] = tanhf(action[j]*scale[j]);
    }
    for (int i=0; i<6; i++) out[2*i+1] += hip_mix[i][0]*action[0]+hip_mix[i][1]*action[1];
    return true;
}
