#include "chirp.h"
#include "persona.h"
#include <assert.h>
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

int main(void) {
    persona p;
    char js[256];
    persona_init(&p, NULL, 1000);
    // A shy hatchling dodges strangers once, then stays calm.
    assert(persona_sense(&p, SENSE_FACE, STRANGER, 1000) == ACT_SIDESTEP);
    assert(persona_sense(&p, SENSE_FACE, STRANGER, 3000) == ACT_NONE);
    // The owner is enrolled, greeted once, and again after ten minutes.
    int owner = persona_add(&p, "Mia", 7);
    assert(owner == 0 && persona_face(&p, 7) == owner && persona_face(&p, 8) == STRANGER);
    assert(persona_sense(&p, SENSE_FACE, owner, 4000) == ACT_WAVE);
    assert(persona_sense(&p, SENSE_FACE, owner, 5000) == ACT_NONE);
    assert(persona_sense(&p, SENSE_FACE, owner, 5000 + 600000) == ACT_WAVE);
    // Listening means standing still, but being lifted still tucks the legs.
    uint32_t t = 700000;
    assert(persona_sense(&p, SENSE_WAKE, 0, t) == ACT_FREEZE);
    assert(persona_sense(&p, SENSE_LOUD, 0, t) == ACT_NONE && persona_sense(&p, SENSE_PET, 0, t) == ACT_NONE);
    assert(persona_tick(&p, t + 60000) == ACT_NONE);
    assert(persona_sense(&p, SENSE_LIFT, 0, t) == ACT_TUCK);
    persona_listened(&p, t);
    // Noise startles, repetition does not.
    assert(persona_sense(&p, SENSE_LOUD, 0, t + 1) == ACT_FREEZE);
    assert(persona_sense(&p, SENSE_LOUD, 0, t + 2) == ACT_NONE);
    // Petting builds trust with the person present.
    persona_sense(&p, SENSE_FACE, owner, t + 3);
    float before = p.c.people[owner].trust;
    assert(persona_sense(&p, SENSE_PET, 0, t + 4) == ACT_WIGGLE && p.c.people[owner].trust > before);
    assert(persona_sense(&p, SENSE_NEAR, 0, t + 5) == ACT_PEEK);
    // People leave, boredom makes Crabby look around, an empty battery makes it sleep.
    int peeks = 0;
    for (uint32_t s = 1; s < 600; ++s) peeks += persona_tick(&p, t + s * 1000) == ACT_PEEK;
    assert(p.present == NOBODY && peeks > 0 && peeks < 20);
    t += 600000;
    assert(persona_sense(&p, SENSE_LOW_BATTERY, 0, t) == ACT_SULK);
    assert(persona_tick(&p, t + 20000) == ACT_SLEEP);
    // Save and restore. Damage hatches a new character.
    persona q;
    persona_init(&q, &p.c, 0);
    assert(!memcmp(&q.c, &p.c, sizeof q.c));
    character bad = p.c;
    bad.joy = NAN;
    persona_init(&q, &bad, 0);
    assert(persona_find(&q, "Mia") < 0);
    memset(bad.people[1].name, 'x', NAME_LEN);
    bad.joy = .5f;
    persona_init(&q, &bad, 0);
    assert(persona_find(&q, "Mia") < 0);
    // Names: quoting, UTF-8 cut on a character boundary, re-enrolment, full table, forgetting.
    persona_init(&p, NULL, 0);
    assert(persona_add(&p, "a\"\\b", 1) == 0 && persona_json(&p, js, sizeof js) && strstr(js, "a\\\"\\\\b"));
    assert(persona_add(&p, "aaaaaaaaaaaaaaö", 2) == 1 && strlen(p.c.people[1].name) == 14);
    assert(persona_add(&p, "a\"\\b", 9) == 0 && p.c.people[0].face_id == 9 && persona_add(&p, "", 3) == -1);
    for (int i = 2; i < PEOPLE; ++i) { char n[3] = {'n', (char)('0' + i), 0}; assert(persona_add(&p, n, (uint16_t)(20 + i)) == i); }
    assert(persona_add(&p, "late", 99) == -1);
    persona_forget(&p, 0);
    assert(persona_face(&p, 9) == STRANGER && persona_add(&p, "late", 99) == 0);
    assert(!persona_json(&p, js, 20));
    // Any order of events, including a clock wrap, keeps every trait in range.
    srand(1);
    t = UINT32_MAX - 500000;
    persona_init(&p, NULL, t);
    persona_add(&p, "Mia", 7);
    for (int i = 0; i < 200000; ++i) {
        t += (uint32_t)rand() % 3000;
        int r = rand() % 10;
        enum act a = r < 7 ? persona_sense(&p, (enum sense)r, rand() % 12 - 3, t) : r < 9 ? persona_tick(&p, t) : ACT_NONE;
        if (r == 9) persona_listened(&p, t);
        assert((unsigned)a < ACT_COUNT && p.present >= NOBODY && p.present < PEOPLE);
        const float v[] = {p.c.energy, p.c.curiosity, p.c.courage, p.c.joy, p.c.people[0].trust};
        for (int k = 0; k < 5; ++k) assert(v[k] >= 0 && v[k] <= 1);
    }
    puts("persona: greeting, stillness, habituation, trust, persistence, 200000 random events OK");
    static int16_t pcm[CHIRP_MAX];
    for (int a = 0; a <= ACT_COUNT; ++a) {
        size_t n = chirp((enum act)a, 1, pcm);
        int peak = 0;
        for (size_t i = 0; i < n; ++i) peak = abs(pcm[i]) > peak ? abs(pcm[i]) : peak;
        assert(a == ACT_NONE || a == ACT_COUNT ? !n : n > 500 && peak > 4000 && peak < 12000 && abs(pcm[0]) < 200);
    }
    puts("chirp: every act audible, bounded, click-free start OK");
}
