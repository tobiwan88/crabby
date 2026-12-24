#include "persona.h"
#include <math.h>
#include <stdio.h>
#include <string.h>

enum { VERSION = 1, AWAY_MS = 20000, REGREET_MS = 600000, STARTLE_MS = 10000, IDLE_MS = 15000 };

static float unit(float x) { return x < 0 ? 0 : x > 1 ? 1 : x; }
static void nudge(float *x, float by) { *x = unit(*x + by); }
static bool valid(float x) { return isfinite(x) && x >= 0 && x <= 1; }

void persona_init(persona *p, const character *saved, uint32_t now_ms) {
    memset(p, 0, sizeof *p);
    bool ok = saved && saved->version == VERSION && valid(saved->energy) && valid(saved->curiosity) &&
              valid(saved->courage) && valid(saved->joy);
    for (int i = 0; ok && i < PEOPLE; ++i)
        ok = valid(saved->people[i].trust) && memchr(saved->people[i].name, 0, NAME_LEN);
    if (ok) p->c = *saved;
    else p->c = (character){.version = VERSION, .energy = .8f, .curiosity = .5f, .courage = .3f, .joy = .5f};
    p->present = NOBODY;
    p->now_ms = p->idle_ms = now_ms;
}

int persona_find(const persona *p, const char *name) {
    for (int i = 0; name[0] && i < PEOPLE; ++i)
        if (!strncmp(p->c.people[i].name, name, NAME_LEN - 1)) return i;
    return -1;
}

int persona_face(const persona *p, uint16_t face_id) {
    for (int i = 0; i < PEOPLE; ++i)
        if (p->c.people[i].name[0] && p->c.people[i].face_id == face_id) return i;
    return STRANGER;
}

int persona_add(persona *p, const char *name, uint16_t face_id) {
    if (!name[0]) return -1;
    int slot = persona_find(p, name);
    for (int i = 0; slot < 0 && i < PEOPLE; ++i)
        if (!p->c.people[i].name[0]) slot = i;
    if (slot < 0) return -1;
    person *who = &p->c.people[slot];
    if (!who->name[0]) {
        // Copy whole UTF-8 characters only.
        size_t n = strlen(name);
        if (n > NAME_LEN - 1) for (n = NAME_LEN - 1; n && ((unsigned char)name[n] & 0xc0) == 0x80;) --n;
        memcpy(who->name, name, n);
        who->name[n] = 0;
        who->trust = .5f;
    }
    who->face_id = face_id;
    p->present = slot;
    return slot;
}

void persona_forget(persona *p, int slot) {
    if (slot < 0 || slot >= PEOPLE) return;
    memset(&p->c.people[slot], 0, sizeof(person));
    p->greeted[slot] = false;
    if (p->present == slot) p->present = STRANGER;
}

static float trust(const persona *p) { return p->present >= 0 ? p->c.people[p->present].trust : 0; }

static enum act face(persona *p, int who, uint32_t now) {
    if (who < STRANGER || who >= PEOPLE || (who >= 0 && !p->c.people[who].name[0])) who = STRANGER;
    p->present = who;
    p->seen_ms = now;
    int slot = who < 0 ? PEOPLE : who;
    if (p->greeted[slot] && now - p->greeted_ms[slot] < REGREET_MS) return ACT_NONE;
    p->greeted[slot] = true;
    p->greeted_ms[slot] = now;
    if (who < 0) return p->c.courage < .6f ? ACT_SIDESTEP : ACT_PEEK;
    nudge(&p->c.people[who].trust, .02f);
    nudge(&p->c.joy, .1f);
    return p->c.people[who].trust >= .5f ? ACT_WAVE : ACT_PEEK;
}

enum act persona_sense(persona *p, enum sense s, int who, uint32_t now) {
    p->now_ms = now;
    if (s == SENSE_LIFT) {  // Safety first, even while listening.
        nudge(&p->c.courage, trust(p) >= .5f ? .01f : -.05f);
        return ACT_TUCK;
    }
    if (p->listening) {  // Stay still so the servos do not drown the speaker.
        if (s == SENSE_FACE) face(p, who, now);
        return ACT_NONE;
    }
    p->idle_ms = now;
    switch (s) {
    case SENSE_WAKE:
        p->listening = true;
        nudge(&p->c.curiosity, .1f);
        return ACT_FREEZE;
    case SENSE_FACE: return face(p, who, now);
    case SENSE_LOUD: {
        bool again = p->loud_ms && now - p->loud_ms < STARTLE_MS;  // Gets used to it.
        p->loud_ms = now ? now : 1;
        if (again) return ACT_NONE;
        nudge(&p->c.courage, -.05f);
        return ACT_FREEZE;
    }
    case SENSE_NEAR:
        nudge(&p->c.curiosity, .05f);
        return trust(p) >= .5f || p->c.courage >= .6f ? ACT_PEEK : ACT_SIDESTEP;
    case SENSE_PET:
        nudge(&p->c.joy, .15f);
        nudge(&p->c.courage, .03f);
        if (p->present >= 0) nudge(&p->c.people[p->present].trust, .04f);
        return ACT_WIGGLE;
    case SENSE_LOW_BATTERY:
        p->c.energy = p->c.energy < .1f ? p->c.energy : .1f;
        return ACT_SULK;
    default: return ACT_NONE;
    }
}

void persona_listened(persona *p, uint32_t now) {
    p->listening = false;
    p->now_ms = p->idle_ms = now;
    nudge(&p->c.curiosity, -.1f);
    if (p->present >= 0) nudge(&p->c.people[p->present].trust, .01f);
}

enum act persona_tick(persona *p, uint32_t now) {
    float s = (float)(now - p->now_ms) / 1000;
    p->now_ms = now;
    if (s > 10) s = 10;
    nudge(&p->c.energy, -s / 7200);
    nudge(&p->c.curiosity, s / 600);
    nudge(&p->c.courage, s / 14400);
    p->c.joy += (.5f - p->c.joy) * s / 1800;
    if (p->present != NOBODY && now - p->seen_ms > AWAY_MS) p->present = NOBODY;
    if (p->listening || now - p->idle_ms < IDLE_MS) return ACT_NONE;
    p->idle_ms = now;
    if (p->c.energy < .15f) return ACT_SLEEP;
    if (p->c.curiosity > .7f) {
        nudge(&p->c.curiosity, -.3f);
        return ACT_PEEK;
    }
    return p->c.joy > .8f && p->present >= 0 ? ACT_WIGGLE : ACT_NONE;
}

static bool quote(char *out, size_t size, const char *s) {
    size_t n = 0;
    for (; *s; ++s) {
        unsigned char ch = (unsigned char)*s;
        if (ch < 0x20) continue;
        if (ch == '"' || ch == '\\') {
            if (n + 2 >= size) return false;
            out[n++] = '\\';
        }
        if (n + 1 >= size) return false;
        out[n++] = (char)ch;
    }
    out[n] = 0;
    return true;
}

size_t persona_json(const persona *p, char *out, size_t size) {
    char name[2 * NAME_LEN] = "";
    if (p->present >= 0 && !quote(name, sizeof name, p->c.people[p->present].name)) return 0;
    int n = snprintf(out, size,
                     "{\"energy\":%.2f,\"curiosity\":%.2f,\"courage\":%.2f,\"joy\":%.2f,"
                     "\"present\":\"%s\",\"name\":\"%s\",\"trust\":%.2f}",
                     p->c.energy, p->c.curiosity, p->c.courage, p->c.joy,
                     p->present == NOBODY ? "nobody" : p->present == STRANGER ? "stranger" : "known", name, trust(p));
    return n > 0 && (size_t)n < size ? (size_t)n : 0;
}
