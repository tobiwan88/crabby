#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "cJSON.h"
#include "esp_heap_caps.h"
#include "esp_http_client.h"
#include "esp_log.h"
#include "head.h"
#include "sdkconfig.h"

static const char *TAG = "agent";
enum { MAX_REPLY = 1500000 };  // About 45 s of speech.

// Reply: u32 little-endian JSON length, JSON, then 16 kHz mono PCM16.
static uint8_t *request(const char *path, const char *type, const char *mood, const void *body, size_t size, size_t *got) {
    char url[192], auth[96];
    if (snprintf(url, sizeof url, "%s%s", CONFIG_CRABBY_AGENT_URL, path) >= (int)sizeof url ||
        snprintf(auth, sizeof auth, "Bearer %s", CONFIG_CRABBY_AGENT_TOKEN) >= (int)sizeof auth)
        return NULL;
    esp_http_client_config_t cfg = {.url = url, .method = HTTP_METHOD_POST, .timeout_ms = 60000};
    esp_http_client_handle_t http = esp_http_client_init(&cfg);
    if (!http) return NULL;
    esp_http_client_set_header(http, "Authorization", auth);
    esp_http_client_set_header(http, "Content-Type", type);
    if (mood) esp_http_client_set_header(http, "X-Mood", mood);
    uint8_t *reply = NULL;
    size_t sent = 0, have = 0;
    if (esp_http_client_open(http, (int)size) == ESP_OK) {
        while (sent < size) {
            int n = esp_http_client_write(http, (const char *)body + sent, (int)(size - sent));
            if (n <= 0) break;
            sent += (size_t)n;
        }
        int64_t length = sent == size ? esp_http_client_fetch_headers(http) : -1;
        if (esp_http_client_get_status_code(http) == 200 && length >= 4 && length <= MAX_REPLY)
            reply = heap_caps_malloc((size_t)length, MALLOC_CAP_SPIRAM);
        while (reply && have < (size_t)length) {
            int n = esp_http_client_read(http, (char *)reply + have, (int)((size_t)length - have));
            if (n <= 0) break;
            have += (size_t)n;
        }
        if (!reply || have != (size_t)length) {
            ESP_LOGW(TAG, "%s failed, status %d", path, esp_http_client_get_status_code(http));
            free(reply);
            reply = NULL;
        }
    }
    esp_http_client_cleanup(http);
    *got = have;
    return reply;
}

static void post_name(const cJSON *json, const char *key, ev_type type) {
    const cJSON *item = cJSON_GetObjectItem(json, key);
    if (!cJSON_IsString(item) || !item->valuestring[0]) return;
    event e = {.type = type};
    strlcpy(e.name, item->valuestring, sizeof e.name);
    post(e);
}

bool agent_turn(const int16_t *pcm, size_t samples, const char *mood) {
    if (!CONFIG_CRABBY_AGENT_URL[0] || !CONFIG_CRABBY_AGENT_TOKEN[0]) return false;
    size_t size = 0;
    uint8_t *reply = request("/turn", "audio/L16;rate=16000", mood, pcm, samples * sizeof *pcm, &size);
    for (int hop = 0; reply && hop < 4; ++hop) {
        uint32_t n = (uint32_t)reply[0] | (uint32_t)reply[1] << 8 | (uint32_t)reply[2] << 16 | (uint32_t)reply[3] << 24;
        cJSON *json = n <= size - 4 ? cJSON_ParseWithLength((char *)reply + 4, n) : NULL;
        const cJSON *photo = cJSON_GetObjectItem(json, "photo");
        if (cJSON_IsString(photo)) {
            char path[64];
            int len = snprintf(path, sizeof path, "/photo?turn=%s", photo->valuestring);
            cJSON_Delete(json);
            free(reply);
            uint8_t *jpeg = NULL;
            size_t bytes = 0;
            eyes_jpeg(&jpeg, &bytes);  // An empty body tells the server there is no picture.
            reply = len < (int)sizeof path ? request(path, "image/jpeg", NULL, jpeg ? jpeg : (uint8_t *)"", bytes, &size) : NULL;
            free(jpeg);
            continue;
        }
        bool ok = json != NULL;
        const cJSON *item;
        cJSON_ArrayForEach(item, cJSON_GetObjectItem(json, "acts"))
            if (cJSON_IsNumber(item) && item->valueint > ACT_NONE && item->valueint < ACT_COUNT)
                post((event){.type = EV_ACT, .value = item->valueint});
        post_name(json, "enroll", EV_ENROLL);
        post_name(json, "forget", EV_FORGET);
        size_t at = 4 + n;
        if (ok && at < size) {
            memmove(reply, reply + at, size - at);  // Aligns the samples.
            audio_play((int16_t *)reply, (size - at) / 2);
        }
        cJSON_Delete(json);
        free(reply);
        return ok;
    }
    free(reply);
    return false;
}
