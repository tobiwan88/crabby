#pragma once
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include "acts.h"
#ifdef __cplusplus
extern "C" {
#endif

// XIAO ESP32S3 Sense. D0-D2 drive the MAX98357A, D6/D7 the body UART.
enum {
    PIN_AMP_BCLK = 1, PIN_AMP_WS = 2, PIN_AMP_DATA = 3,
    PIN_MIC_CLK = 42, PIN_MIC_DATA = 41,
    PIN_BODY_TX = 43, PIN_BODY_RX = 44,
    PIN_LED = 21,  // Active low. Lit whenever sound or a picture is being recorded.
    MIC_HZ = 16000
};

typedef enum { EV_WAKE, EV_SPEECH, EV_LOUD, EV_FACE, EV_REPLY_DONE, EV_ACT, EV_ENROLL, EV_FORGET, EV_BODY } ev_type;
typedef struct {
    ev_type type;
    int value;       // Face id, act, or recorded samples.
    int16_t *pcm;    // EV_SPEECH: owned by the receiver.
    char name[16];
} event;
void post(event e);
void recording(bool on);

// Microphone, wake word, end of speech, loudspeaker.
bool audio_start(void);
void audio_play(const int16_t *pcm, size_t samples);  // Blocks. The microphone is deaf meanwhile.

// Camera and faces. Pictures never leave eyes_* except through eyes_jpeg.
bool eyes_start(void);
bool eyes_jpeg(uint8_t **jpeg, size_t *size);  // Caller frees.
int eyes_enroll(void);                         // Face id, or -1 without exactly one face.
void eyes_forget(int face_id);

// One spoken turn. Blocks. Posts acts and enrolment, then plays the answer.
bool agent_turn(const int16_t *pcm, size_t samples, const char *mood_json);
#ifdef __cplusplus
}
#endif
