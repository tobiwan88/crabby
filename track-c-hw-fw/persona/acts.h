#ifndef CRABBY_ACTS_H
#define CRABBY_ACTS_H
// The whole vocabulary between head and body. Never joint angles. Values are wire format.
enum act {
    ACT_NONE, ACT_FREEZE, ACT_TUCK, ACT_WAVE, ACT_PEEK, ACT_WIGGLE, ACT_SULK, ACT_SLEEP,
    ACT_SIDESTEP, ACT_COME_CLOSER, ACT_DANCE, ACT_COUNT
};
#endif
