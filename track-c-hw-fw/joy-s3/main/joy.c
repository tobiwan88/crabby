#include "joy.h"
#include <stdint.h>
#include "joy_data.h"

_Static_assert(sizeof(score) == JOY_FRAMES * JOY_CHANNELS * sizeof(int16_t), "score dimensions");
_Static_assert(sizeof(weights) == JOY_CHANNELS * 2 * JOY_CHANNELS, "model dimensions");

bool joy_frame(size_t frame, float out[JOY_CHANNELS]) {
    if (!out || frame >= JOY_FRAMES) return false;
    size_t next = frame + 1 < JOY_FRAMES ? frame + 1 : frame;
    float x[2*JOY_CHANNELS];
    for (size_t j=0; j<JOY_CHANNELS; ++j) {
        x[j] = score[frame][j] * 0.0001f * input_scale[j];
        x[j+JOY_CHANNELS] = (score[next][j]-score[frame][j]) * 0.001f * input_scale[j+JOY_CHANNELS];
    }
    for (size_t j=0; j<JOY_CHANNELS; ++j) {
        float sum = 0;
        for (size_t i=0; i<2*JOY_CHANNELS; ++i) sum += weights[j][i] * x[i];
        float residual = bias[j] + sum * row_scale[j];
        if (residual > 0.12f) residual = 0.12f;
        if (residual < -0.12f) residual = -0.12f;
        out[j] = score[frame][j] * 0.0001f + gain * residual + trim[j];
    }
    return true;
}
