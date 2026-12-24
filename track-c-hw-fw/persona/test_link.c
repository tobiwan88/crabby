#include "link.h"
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static int feed(link_rx *rx, const uint8_t *p, size_t n, link_msg *m) {
    int got = 0;
    while (n--) got += link_feed(rx, *p++, m);
    return got;
}

int main(void) {
    link_rx rx = {0};
    link_msg m;
    uint8_t f[LINK_FRAME];
    act_request r;
    body_state s = {true, false, true, 3812, 455}, back;
    size_t n = link_encode(&(link_msg){.type = LINK_ACT, .seq = 9, .len = LINK_DATA + 1}, f);
    assert(!n);
    link_msg a = link_act(9, (act_request){ACT_WAVE, 1500}), b = link_state(200, s);
    n = link_encode(&a, f);
    assert(feed(&rx, f, n, &m) == 1 && m.seq == 9 && link_read_act(&m, &r) && r.act == ACT_WAVE && r.ms == 1500);
    n = link_encode(&b, f);
    assert(feed(&rx, f, n, &m) == 1 && link_read_state(&m, &back) && back.armed && !back.lifted && back.petted &&
           back.battery_mv == 3812 && back.tof_mm == 455 && !link_read_act(&m, &r));
    // Every single-bit error is rejected.
    for (size_t bit = 0; bit < n * 8; ++bit) {
        f[bit / 8] ^= (uint8_t)(1 << bit % 8);
        link_rx fresh = {0};
        assert(!feed(&fresh, f, n, &m));
        f[bit / 8] ^= (uint8_t)(1 << bit % 8);
    }
    // Boot log noise and fake sync bytes in front lose at most the frame they swallow.
    srand(2);
    int got = 0;
    for (int i = 0; i < 20000; ++i) {
        for (int k = rand() % 30; k; --k) (void)link_feed(&rx, (uint8_t)(rand() % 4 ? rand() : 0xc7), &m);
        uint8_t zeros[LINK_FRAME] = {0};
        feed(&rx, zeros, sizeof zeros, &m);
        assert(feed(&rx, f, n, &m) == 1 && link_read_state(&m, &back) && back.battery_mv == 3812);
        ++got;
    }
    assert(got == 20000);
    puts("link: round trip, all single-bit errors, resync after noise OK");

    act_slot slot = {0};
    body_state ok = {true, false, false, 3900, 800}, x;
    assert(act_admit(&slot, &ok, (act_request){ACT_NONE, 1}, 0) == ACT_UNKNOWN);
    assert(act_admit(&slot, &ok, (act_request){ACT_COUNT, 1}, 0) == ACT_UNKNOWN);
    assert(act_admit(&slot, &ok, (act_request){255, 1}, 0) == ACT_UNKNOWN);
    x = ok; x.armed = false;
    for (int act = 1; act < ACT_COUNT; ++act) {
        act_slot tmp = {0};
        enum verdict v = act_admit(&tmp, &x, (act_request){(uint8_t)act, 500}, 0);
        assert(v == (act == ACT_FREEZE || act == ACT_TUCK ? ACT_OK : ACT_DISARMED));
    }
    x = ok; x.lifted = true;
    assert(act_admit(&slot, &x, (act_request){ACT_DANCE, 500}, 0) == ACT_LIFTED);
    x = ok; x.battery_mv = 3500;
    assert(act_admit(&slot, &x, (act_request){ACT_SIDESTEP, 500}, 0) == ACT_LOW_BATTERY);
    x = ok; x.tof_mm = 0;
    assert(act_admit(&slot, &x, (act_request){ACT_COME_CLOSER, 500}, 0) == ACT_BLOCKED);
    x.tof_mm = 199;
    assert(act_admit(&slot, &x, (act_request){ACT_COME_CLOSER, 500}, 0) == ACT_BLOCKED);
    assert(slot.act == ACT_NONE);
    // Durations are bounded, a running act blocks others, a halt always wins, clocks may wrap.
    uint32_t t = UINT32_MAX - 1000;
    assert(act_admit(&slot, &ok, (act_request){ACT_DANCE, 65535}, t) == ACT_OK && slot.ms == 5000);
    assert(act_admit(&slot, &ok, (act_request){ACT_WAVE, 500}, t + 4999) == ACT_BUSY);
    assert(act_admit(&slot, &ok, (act_request){ACT_FREEZE, 0}, t + 10) == ACT_OK && slot.act == ACT_FREEZE && slot.ms == 200);
    assert(act_admit(&slot, &ok, (act_request){ACT_WAVE, 500}, t + 210) == ACT_OK);
    puts("body gate: allowlist, arming, lift, battery, obstacle, bounds, halt priority OK");
}
