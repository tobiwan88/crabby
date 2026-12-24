#ifndef CRABBY_PERSONA_H
#define CRABBY_PERSONA_H
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include "acts.h"

enum { PEOPLE = 8, NAME_LEN = 16, STRANGER = -1, NOBODY = -2 };
enum sense { SENSE_WAKE, SENSE_FACE, SENSE_LOUD, SENSE_NEAR, SENSE_LIFT, SENSE_PET, SENSE_LOW_BATTERY };

typedef struct {
    char name[NAME_LEN];  // Empty means a free slot.
    uint16_t face_id;
    float trust;          // 0..1
} person;

// Saved across reboots. Traits are 0..1.
typedef struct {
    uint32_t version;
    float energy, curiosity, courage, joy;
    person people[PEOPLE];
} character;

typedef struct {
    character c;
    int present;  // Slot, STRANGER or NOBODY.
    bool listening;
    uint32_t now_ms, seen_ms, loud_ms, idle_ms, greeted_ms[PEOPLE + 1];
    bool greeted[PEOPLE + 1];
} persona;

// Pass NULL or a damaged record to hatch a new character.
void persona_init(persona *p, const character *saved, uint32_t now_ms);
// who is a slot or STRANGER, used by SENSE_FACE only.
enum act persona_sense(persona *p, enum sense s, int who, uint32_t now_ms);
// Call about once per second. Returns an idle act or ACT_NONE.
enum act persona_tick(persona *p, uint32_t now_ms);
// Speech capture ended. The body may move again.
void persona_listened(persona *p, uint32_t now_ms);
int persona_add(persona *p, const char *name, uint16_t face_id);  // Slot or -1.
int persona_find(const persona *p, const char *name);
int persona_face(const persona *p, uint16_t face_id);  // Slot or STRANGER.
void persona_forget(persona *p, int slot);
// Compact JSON for the agent. Returns the length, or 0 if it does not fit.
size_t persona_json(const persona *p, char *out, size_t size);
#endif
