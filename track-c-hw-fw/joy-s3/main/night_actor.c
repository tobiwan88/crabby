#include "night_actor.h"
#include "night_weights.h"
#include <math.h>

_Static_assert(sizeof(night_hidden)==32*20 && sizeof(night_skip)==8*20 &&
               sizeof(night_out)==8*32, "unexpected policy dimensions");

bool night_actor(const float x[20], float actions[8]) {
    if (!x || !actions) return false;
    float h[32], y[8];
    for (int i=0; i<20; ++i)
        if (!isfinite(x[i])) return false;
    for (int i=0; i<32; ++i) {
        float sum=0;
        for (int j=0; j<20; ++j) sum+=night_hidden[i][j]*x[j];
        h[i]=tanhf(sum*night_hidden_scale[i]+night_hidden_bias[i]);
    }
    for (int i=0; i<8; ++i) {
        float direct=0, sum=0;
        for (int j=0; j<20; ++j) direct+=night_skip[i][j]*x[j];
        for (int j=0; j<32; ++j) sum+=night_out[i][j]*h[j];
        y[i]=tanhf(direct*night_skip_scale[i]+night_skip_bias[i]+sum*night_out_scale[i]+night_out_bias[i]);
        if (!isfinite(y[i])) return false;
    }
    for (int i=0; i<8; ++i) actions[i]=y[i];
    return true;
}
