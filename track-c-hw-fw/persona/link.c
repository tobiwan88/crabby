#include "link.h"
#include <string.h>

enum { SYNC = 0xc7, MAX_MS = 5000, MIN_MS = 200, WALK_MV = 3600, CLEAR_MM = 200 };

static uint16_t crc16(const uint8_t *p, size_t n) {
    uint16_t c = 0xffff;
    while (n--) {
        c ^= (uint16_t)(*p++ << 8);
        for (int i = 0; i < 8; ++i) c = (uint16_t)(c & 0x8000 ? c << 1 ^ 0x1021 : c << 1);
    }
    return c;
}

size_t link_encode(const link_msg *m, uint8_t out[LINK_FRAME]) {
    if (m->len > LINK_DATA) return 0;
    out[0] = SYNC; out[1] = m->len; out[2] = m->type; out[3] = m->seq;
    memcpy(out + 4, m->data, m->len);
    uint16_t c = crc16(out + 1, m->len + 3u);
    out[4 + m->len] = (uint8_t)c;
    out[5 + m->len] = (uint8_t)(c >> 8);
    return m->len + 6u;
}

bool link_feed(link_rx *rx, uint8_t byte, link_msg *out) {
    rx->buf[rx->n++] = byte;
    while (rx->n) {
        size_t need = rx->n > 1 ? rx->buf[1] + 6u : 2;
        bool bad = rx->buf[0] != SYNC || (rx->n > 1 && rx->buf[1] > LINK_DATA);
        if (!bad && rx->n < need) return false;
        if (!bad) {
            uint16_t c = crc16(rx->buf + 1, need - 3);
            if (rx->buf[need - 2] == (uint8_t)c && rx->buf[need - 1] == c >> 8) {
                *out = (link_msg){.len = rx->buf[1], .type = rx->buf[2], .seq = rx->buf[3]};
                memcpy(out->data, rx->buf + 4, out->len);
                rx->n -= need;
                memmove(rx->buf, rx->buf + need, rx->n);
                return true;
            }
        }
        memmove(rx->buf, rx->buf + 1, --rx->n);  // Drop one byte and look for the next sync.
    }
    return false;
}

static void put16(uint8_t *p, uint16_t v) { p[0] = (uint8_t)v; p[1] = (uint8_t)(v >> 8); }
static uint16_t get16(const uint8_t *p) { return (uint16_t)(p[0] | p[1] << 8); }

link_msg link_act(uint8_t seq, act_request r) {
    link_msg m = {.type = LINK_ACT, .seq = seq, .len = 3, .data = {r.act}};
    put16(m.data + 1, r.ms);
    return m;
}
bool link_read_act(const link_msg *m, act_request *r) {
    if (m->type != LINK_ACT || m->len != 3) return false;
    *r = (act_request){m->data[0], get16(m->data + 1)};
    return true;
}
link_msg link_state(uint8_t seq, body_state s) {
    link_msg m = {.type = LINK_STATE, .seq = seq, .len = 5,
                  .data = {(uint8_t)(s.armed | s.lifted << 1 | s.petted << 2)}};
    put16(m.data + 1, s.battery_mv);
    put16(m.data + 3, s.tof_mm);
    return m;
}
bool link_read_state(const link_msg *m, body_state *s) {
    if (m->type != LINK_STATE || m->len != 5) return false;
    *s = (body_state){m->data[0] & 1, m->data[0] & 2, m->data[0] & 4, get16(m->data + 1), get16(m->data + 3)};
    return true;
}

bool act_running(const act_slot *slot, uint32_t now) {
    return slot->act != ACT_NONE && now - slot->start_ms < slot->ms;
}

enum verdict act_admit(act_slot *slot, const body_state *s, act_request r, uint32_t now) {
    if (r.act == ACT_NONE || r.act >= ACT_COUNT) return ACT_UNKNOWN;
    bool halt = r.act == ACT_FREEZE || r.act == ACT_TUCK;
    if (!halt) {
        bool walks = r.act == ACT_SIDESTEP || r.act == ACT_COME_CLOSER || r.act == ACT_DANCE;
        if (!s->armed) return ACT_DISARMED;
        if (s->lifted) return ACT_LIFTED;
        if (walks && s->battery_mv < WALK_MV) return ACT_LOW_BATTERY;
        if (r.act == ACT_COME_CLOSER && s->tof_mm < CLEAR_MM) return ACT_BLOCKED;  // 0: blind.
        if (act_running(slot, now)) return ACT_BUSY;
    }
    uint32_t ms = r.ms < MIN_MS ? MIN_MS : r.ms > MAX_MS ? MAX_MS : r.ms;
    *slot = (act_slot){r.act, now, ms};
    return ACT_OK;
}
