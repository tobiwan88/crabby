#ifndef CRABBY_LINK_H
#define CRABBY_LINK_H
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include "acts.h"

// Head/body UART. Frame: C7, payload length, type, sequence, payload, CRC-16/CCITT-FALSE LE.
enum { LINK_BAUD = 115200, LINK_DATA = 16, LINK_FRAME = LINK_DATA + 6 };
enum link_type { LINK_ACT = 1, LINK_RESULT, LINK_STATE };
typedef struct { uint8_t type, seq, len, data[LINK_DATA]; } link_msg;
typedef struct { uint8_t buf[LINK_FRAME]; size_t n; } link_rx;

size_t link_encode(const link_msg *m, uint8_t out[LINK_FRAME]);  // 0 if invalid.
// Feed one byte. True when *out holds a checked frame. Resynchronises after noise.
bool link_feed(link_rx *rx, uint8_t byte, link_msg *out);

typedef struct { uint8_t act; uint16_t ms; } act_request;
typedef struct {
    bool armed, lifted, petted;
    uint16_t battery_mv, tof_mm;  // tof_mm 0 means no valid reading.
} body_state;
link_msg link_act(uint8_t seq, act_request r);
bool link_read_act(const link_msg *m, act_request *r);
link_msg link_state(uint8_t seq, body_state s);
bool link_read_state(const link_msg *m, body_state *s);

// Runs on the mainboard. The head and the language model only ever ask.
enum verdict { ACT_OK, ACT_UNKNOWN, ACT_DISARMED, ACT_LIFTED, ACT_LOW_BATTERY, ACT_BLOCKED, ACT_BUSY };
typedef struct { uint8_t act; uint32_t start_ms, ms; } act_slot;
// On ACT_OK the bounded request is stored in *slot. FREEZE and TUCK always win.
enum verdict act_admit(act_slot *slot, const body_state *s, act_request r, uint32_t now_ms);
bool act_running(const act_slot *slot, uint32_t now_ms);
#endif
