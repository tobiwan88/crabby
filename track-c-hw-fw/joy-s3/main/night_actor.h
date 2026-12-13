#ifndef CRABBY_NIGHT_ACTOR_H
#define CRABBY_NIGHT_ACTOR_H
#include <stdbool.h>

// Normalized features and residuals. Use only with the matching night_weights.h.
// Pure inference, no device access or PWM mapping.
bool night_actor(const float observation[20], float actions[8]);
#endif
