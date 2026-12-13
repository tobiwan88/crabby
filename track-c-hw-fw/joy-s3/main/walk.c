#include "walk.h"
#include <math.h>
#include <stdint.h>
#include "walk_data.h"

static float limit(float x, float bound) {
    return fmaxf(-bound, fminf(bound, x));
}

bool walk_frame(walk_state *s, enum walk_direction dir, size_t tick,
                const float imu[6], float out[22]) {
    if (!s || !imu || !out || (unsigned)dir >= 4) return false;
    for (int i=0; i<6; i++)
        if (!isfinite(imu[i])) return false;
    float x = s->up[0], y = s->up[1];
    if (!isfinite(x) || !isfinite(y)) return false;
    float u[2] = {x + (y*imu[5]-imu[4])/50, y + (imu[3]-x*imu[5])/50};
    float norm = sqrtf(imu[0]*imu[0]+imu[1]*imu[1]+imu[2]*imu[2]);
    for (int i=0; i<2; i++) {
        if (norm>7 && norm<13) u[i] += .035f*(imu[i]/norm-u[i]);
        s->up[i] = limit(u[i], .4f);
    }
    size_t f = tick % WALK_N;
    float phase = 6.28318530718f*f/WALK_N;
    float obs[8] = {directions[dir][0], directions[dir][1], sinf(phase), cosf(phase),
                    limit(40*s->up[0],3), limit(40*s->up[1],3),
                    limit(2*imu[3],3), limit(2*imu[4],3)};
    for (int i=4; i<8; i++) obs[i] *= imu_gain[dir];
    float a[2] = {0};
    for (int j=0; j<2; j++) {
        for (int i=0; i<8; i++) a[j] += policy[j][i]*obs[i];
        a[j] = tanhf(a[j]*scale[j]);
    }
    for (int j=0; j<22; j++) out[j] = gait[dir][f][j]*.0001f;
    for (int i=0; i<6; i++) out[2*i+1] += hip_scale*(mix[i][0]*a[0]+mix[i][1]*a[1]);
    return true;
}
