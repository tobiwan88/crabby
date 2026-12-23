// Crabby's head: senses and character. The mainboard decides whether an act is safe.
#include <atomic>
#include <cstdlib>
#include <cstring>
#include "driver/gpio.h"
#include "driver/uart.h"
#include "esp_event.h"
#include "esp_heap_caps.h"
#include "esp_log.h"
#include "esp_timer.h"
#include "esp_wifi.h"
#include "freertos/FreeRTOS.h"
#include "freertos/queue.h"
#include "freertos/task.h"
#include "nvs_flash.h"
#include "head.h"
extern "C" {
#include "chirp.h"
#include "link.h"
#include "persona.h"
}

static const char *TAG = "head";
static QueueHandle_t events, turns, sounds;
static persona self;
static body_state body;  // Written by the main loop only.
static std::atomic<int> recorders;

struct turn { int16_t *pcm; int samples; char mood[256]; };

static uint32_t now_ms() { return (uint32_t)(esp_timer_get_time() / 1000); }

extern "C" void post(event e) {
    // Speech carries memory, so it may wait. Anything else is dropped when the loop is behind.
    if (xQueueSend(events, &e, e.type == EV_SPEECH ? portMAX_DELAY : 0) != pdTRUE) ESP_LOGW(TAG, "event %d dropped", e.type);
}

extern "C" void recording(bool on) {
    int users = on ? ++recorders : --recorders;
    gpio_set_level((gpio_num_t)PIN_LED, users <= 0);
}

static void save() {
    nvs_handle_t h;
    if (nvs_open("crabby", NVS_READWRITE, &h) != ESP_OK) return;
    if (nvs_set_blob(h, "character", &self.c, sizeof self.c) == ESP_OK) nvs_commit(h);
    nvs_close(h);
}

static void load() {
    character c;
    size_t size = sizeof c;
    nvs_handle_t h;
    bool ok = false;
    if (nvs_open("crabby", NVS_READONLY, &h) == ESP_OK) {
        ok = nvs_get_blob(h, "character", &c, &size) == ESP_OK && size == sizeof c;
        nvs_close(h);
    }
    persona_init(&self, ok ? &c : nullptr, now_ms());
}

static void act(enum act a) {
    if (a == ACT_NONE) return;
    static uint8_t seq;
    uint8_t frame[LINK_FRAME];
    link_msg m = link_act(seq++, act_request{(uint8_t)a, 1500});
    uart_write_bytes(UART_NUM_1, frame, link_encode(&m, frame));
    ESP_LOGI(TAG, "act %d", a);
    if (!self.listening) xQueueSend(sounds, &a, 0);  // Freezing to listen is silent.
}

static void sound_task(void *) {
    auto *pcm = (int16_t *)heap_caps_malloc(CHIRP_MAX * sizeof(int16_t), MALLOC_CAP_SPIRAM);
    assert(pcm);
    enum act a;
    for (;;)
        if (xQueueReceive(sounds, &a, portMAX_DELAY)) audio_play(pcm, chirp(a, self.c.joy, pcm));
}

static void turn_task(void *) {
    static turn t;
    for (;;) {
        if (!xQueueReceive(turns, &t, portMAX_DELAY)) continue;
        event e = {};
        e.type = EV_REPLY_DONE;
        e.value = agent_turn(t.pcm, t.samples, t.mood);
        free(t.pcm);
        post(e);
    }
}

static void body_task(void *) {
    link_rx rx = {};
    uint8_t byte;
    for (;;) {
        link_msg m;
        if (uart_read_bytes(UART_NUM_1, &byte, 1, portMAX_DELAY) != 1 || !link_feed(&rx, byte, &m)) continue;
        body_state s;
        if (!link_read_state(&m, &s)) continue;
        event e = {};
        e.type = EV_BODY;
        static_assert(sizeof s <= sizeof e.name);
        memcpy(e.name, &s, sizeof s);
        post(e);
    }
}

static void body_changed(const body_state &s, uint32_t now) {
    body_state old = body;
    body = s;
    if (s.lifted && !old.lifted) act(persona_sense(&self, SENSE_LIFT, 0, now));
    if (s.petted && !old.petted) act(persona_sense(&self, SENSE_PET, 0, now));
    bool near = s.tof_mm && s.tof_mm < 250, was = old.tof_mm && old.tof_mm < 300;
    if (near && !was) act(persona_sense(&self, SENSE_NEAR, 0, now));
    if (s.battery_mv && s.battery_mv < 3500 && (!old.battery_mv || old.battery_mv >= 3500))
        act(persona_sense(&self, SENSE_LOW_BATTERY, 0, now));
}

static void handle(const event &e) {
    uint32_t now = now_ms();
    switch (e.type) {
    case EV_WAKE: act(persona_sense(&self, SENSE_WAKE, 0, now)); break;
    case EV_LOUD: act(persona_sense(&self, SENSE_LOUD, 0, now)); break;
    case EV_FACE: act(persona_sense(&self, SENSE_FACE, e.value ? persona_face(&self, e.value) : STRANGER, now)); break;
    case EV_SPEECH: {
        turn t = {e.pcm, e.value, ""};
        if (e.pcm && persona_json(&self, t.mood, sizeof t.mood) && xQueueSend(turns, &t, 0) == pdTRUE) break;
        free(e.pcm);
        persona_listened(&self, now);
        break;
    }
    case EV_REPLY_DONE:
        persona_listened(&self, now);
        if (!e.value) act(ACT_PEEK);  // Offline or failed: still show that it heard you.
        save();
        break;
    case EV_ACT: act((enum act)e.value); break;
    case EV_ENROLL: {
        int old = persona_find(&self, e.name), previous = old < 0 ? 0 : self.c.people[old].face_id;
        int id = eyes_enroll();
        int slot = id > 0 ? persona_add(&self, e.name, id) : -1;
        if (slot < 0) { eyes_forget(id); act(ACT_SULK); break; }
        eyes_forget(previous);  // One face per person.
        act(ACT_WAVE);
        save();
        break;
    }
    case EV_FORGET: {
        int slot = persona_find(&self, e.name);
        if (slot < 0) break;
        eyes_forget(self.c.people[slot].face_id);
        persona_forget(&self, slot);
        save();
        break;
    }
    case EV_BODY: {
        body_state s;
        memcpy(&s, e.name, sizeof s);
        body_changed(s, now);
        break;
    }
    }
}

static void on_wifi(void *, esp_event_base_t base, int32_t id, void *) {
    if (base == WIFI_EVENT && (id == WIFI_EVENT_STA_START || id == WIFI_EVENT_STA_DISCONNECTED)) esp_wifi_connect();
    if (base == IP_EVENT && id == IP_EVENT_STA_GOT_IP) ESP_LOGI(TAG, "online");
}

static void wifi_start() {
    if (!CONFIG_CRABBY_WIFI_SSID[0]) return;
    ESP_ERROR_CHECK(esp_netif_init());
    esp_netif_create_default_wifi_sta();
    wifi_init_config_t init = WIFI_INIT_CONFIG_DEFAULT();
    ESP_ERROR_CHECK(esp_wifi_init(&init));
    ESP_ERROR_CHECK(esp_event_handler_register(WIFI_EVENT, ESP_EVENT_ANY_ID, on_wifi, nullptr));
    ESP_ERROR_CHECK(esp_event_handler_register(IP_EVENT, IP_EVENT_STA_GOT_IP, on_wifi, nullptr));
    wifi_config_t cfg = {};
    strlcpy((char *)cfg.sta.ssid, CONFIG_CRABBY_WIFI_SSID, sizeof cfg.sta.ssid);
    strlcpy((char *)cfg.sta.password, CONFIG_CRABBY_WIFI_PASSWORD, sizeof cfg.sta.password);
    ESP_ERROR_CHECK(esp_wifi_set_mode(WIFI_MODE_STA));
    ESP_ERROR_CHECK(esp_wifi_set_config(WIFI_IF_STA, &cfg));
    ESP_ERROR_CHECK(esp_wifi_start());
}

extern "C" void app_main() {
    esp_err_t err = nvs_flash_init();
    if (err == ESP_ERR_NVS_NO_FREE_PAGES || err == ESP_ERR_NVS_NEW_VERSION_FOUND) {
        ESP_ERROR_CHECK(nvs_flash_erase());
        err = nvs_flash_init();
    }
    ESP_ERROR_CHECK(err);
    ESP_ERROR_CHECK(esp_event_loop_create_default());
    gpio_set_direction((gpio_num_t)PIN_LED, GPIO_MODE_OUTPUT);
    gpio_set_level((gpio_num_t)PIN_LED, 1);
    events = xQueueCreate(16, sizeof(event));
    turns = xQueueCreate(1, sizeof(turn));
    sounds = xQueueCreate(4, sizeof(enum act));
    uart_config_t uart = {};
    uart.baud_rate = LINK_BAUD;
    uart.data_bits = UART_DATA_8_BITS;
    ESP_ERROR_CHECK(uart_driver_install(UART_NUM_1, 512, 512, 0, nullptr, 0));
    ESP_ERROR_CHECK(uart_param_config(UART_NUM_1, &uart));
    ESP_ERROR_CHECK(uart_set_pin(UART_NUM_1, PIN_BODY_TX, PIN_BODY_RX, -1, -1));
    gpio_pullup_en((gpio_num_t)PIN_BODY_RX);  // Quiet on the desk without a body.
    load();
    wifi_start();
    // Each sense is optional, so a missing part never stops the others.
    if (!audio_start()) ESP_LOGE(TAG, "deaf: check microphone and model partition");
    if (!eyes_start()) ESP_LOGE(TAG, "blind: check camera");
    xTaskCreate(sound_task, "sound", 4096, nullptr, 4, nullptr);
    xTaskCreate(turn_task, "turn", 8192, nullptr, 3, nullptr);
    xTaskCreate(body_task, "body", 3072, nullptr, 5, nullptr);
    uint32_t ticked = now_ms(), saved = ticked;
    for (;;) {
        event e;
        if (xQueueReceive(events, &e, pdMS_TO_TICKS(200))) handle(e);
        uint32_t now = now_ms();
        if (now - ticked >= 1000) {
            ticked = now;
            act(persona_tick(&self, now));
        }
        if (now - saved >= 1800000) {  // Every 30 minutes, to spare the flash.
            saved = now;
            save();
        }
    }
}
