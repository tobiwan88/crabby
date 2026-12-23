#include <math.h>
#include <stdlib.h>
#include <string.h>
#include "driver/i2s_pdm.h"
#include "driver/i2s_std.h"
#include "esp_afe_sr_models.h"
#include "esp_check.h"
#include "esp_heap_caps.h"
#include "esp_log.h"
#include "freertos/FreeRTOS.h"
#include "freertos/semphr.h"
#include "head.h"
#include "model_path.h"

static const char *TAG = "audio";
enum { MAX_SAMPLES = 10 * MIC_HZ, END_MS = 800, NO_SPEECH_MS = 4000, LOUD_RMS = 6000 };

static i2s_chan_handle_t mic, amp;
static SemaphoreHandle_t amp_lock;
static const esp_afe_sr_iface_t *afe;
static esp_afe_sr_data_t *front;
static volatile bool deaf;

static void feed(void *arg) {
    (void)arg;
    int n = afe->get_feed_chunksize(front);
    int16_t *buf = heap_caps_malloc(n * sizeof *buf, MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT);
    assert(buf);
    float quiet = 200;
    TickType_t last = 0;
    for (;;) {
        size_t got = 0;
        if (i2s_channel_read(mic, buf, n * sizeof *buf, &got, portMAX_DELAY) != ESP_OK || got != n * sizeof *buf) continue;
        if (deaf) memset(buf, 0, got);
        int64_t sum = 0;
        for (int i = 0; i < n; ++i) sum += (int32_t)buf[i] * buf[i];
        float rms = sqrtf((float)sum / (float)n);
        // A bang: far above the running room level.
        if (!deaf && rms > LOUD_RMS && rms > 8 * quiet && xTaskGetTickCount() - last > pdMS_TO_TICKS(2000)) {
            last = xTaskGetTickCount();
            post((event){.type = EV_LOUD});
        }
        if (!deaf) quiet += (rms - quiet) * .01f;
        afe->feed(front, buf);
    }
}

static void listen(void *arg) {
    (void)arg;
    int16_t *speech = NULL;
    int used = 0, silent = 0;
    bool heard = false;
    for (;;) {
        afe_fetch_result_t *r = afe->fetch(front);
        if (!r || r->ret_value == ESP_FAIL) continue;
        if (!speech) {
            if (r->wakeup_state != WAKENET_DETECTED || deaf) continue;
            speech = heap_caps_malloc(MAX_SAMPLES * sizeof *speech, MALLOC_CAP_SPIRAM);
            if (!speech) { ESP_LOGE(TAG, "no memory for speech"); continue; }
            used = silent = 0;
            heard = false;
            afe->disable_wakenet(front);
            recording(true);
            post((event){.type = EV_WAKE});
            continue;
        }
        int n = r->data_size / (int)sizeof(int16_t);
        if (n > MAX_SAMPLES - used) n = MAX_SAMPLES - used;
        memcpy(speech + used, r->data, n * sizeof *speech);
        used += n;
        if (r->vad_state == VAD_SPEECH) { heard = true; silent = 0; }
        else silent += n;
        int limit = (heard ? END_MS : NO_SPEECH_MS) * (MIC_HZ / 1000);
        if (silent < limit && used < MAX_SAMPLES) continue;
        recording(false);
        if (!heard) { free(speech); speech = NULL; used = 0; }
        post((event){.type = EV_SPEECH, .pcm = speech, .value = used});  // The receiver frees it.
        speech = NULL;
        afe->enable_wakenet(front);
    }
}

void audio_play(const int16_t *pcm, size_t samples) {
    if (!amp || !samples) return;
    xSemaphoreTake(amp_lock, portMAX_DELAY);
    deaf = true;
    size_t done;
    i2s_channel_enable(amp);
    i2s_channel_write(amp, pcm, samples * sizeof *pcm, &done, portMAX_DELAY);
    static const int16_t tail[MIC_HZ / 10];  // Push the last samples out of the DMA buffers.
    i2s_channel_write(amp, tail, sizeof tail, &done, portMAX_DELAY);
    i2s_channel_disable(amp);
    deaf = false;
    xSemaphoreGive(amp_lock);
}

static esp_err_t open_ports(void) {
    i2s_chan_config_t c = I2S_CHANNEL_DEFAULT_CONFIG(I2S_NUM_0, I2S_ROLE_MASTER);  // Only port 0 has PDM input.
    ESP_RETURN_ON_ERROR(i2s_new_channel(&c, NULL, &mic), TAG, "mic");
    i2s_pdm_rx_config_t pdm = {
        .clk_cfg = I2S_PDM_RX_CLK_DEFAULT_CONFIG(MIC_HZ),
        .slot_cfg = I2S_PDM_RX_SLOT_DEFAULT_CONFIG(I2S_DATA_BIT_WIDTH_16BIT, I2S_SLOT_MODE_MONO),
        .gpio_cfg = {.clk = PIN_MIC_CLK, .din = PIN_MIC_DATA},
    };
    ESP_RETURN_ON_ERROR(i2s_channel_init_pdm_rx_mode(mic, &pdm), TAG, "pdm");
    c = (i2s_chan_config_t)I2S_CHANNEL_DEFAULT_CONFIG(I2S_NUM_1, I2S_ROLE_MASTER);
    c.auto_clear = true;
    ESP_RETURN_ON_ERROR(i2s_new_channel(&c, &amp, NULL), TAG, "amp");
    i2s_std_config_t std = {
        .clk_cfg = I2S_STD_CLK_DEFAULT_CONFIG(MIC_HZ),
        .slot_cfg = I2S_STD_PHILIPS_SLOT_DEFAULT_CONFIG(I2S_DATA_BIT_WIDTH_16BIT, I2S_SLOT_MODE_MONO),
        .gpio_cfg = {.mclk = I2S_GPIO_UNUSED, .bclk = PIN_AMP_BCLK, .ws = PIN_AMP_WS, .dout = PIN_AMP_DATA,
                     .din = I2S_GPIO_UNUSED},
    };
    ESP_RETURN_ON_ERROR(i2s_channel_init_std_mode(amp, &std), TAG, "std");
    return i2s_channel_enable(mic);
}

bool audio_start(void) {
    amp_lock = xSemaphoreCreateMutex();
    if (!amp_lock || open_ports() != ESP_OK) return false;
    srmodel_list_t *models = esp_srmodel_init("model");
    afe_config_t *cfg = models ? afe_config_init("M", models, AFE_TYPE_SR, AFE_MODE_LOW_COST) : NULL;
    if (!cfg || !cfg->wakenet_model_name) {
        ESP_LOGE(TAG, "no wake word model in flash");
        return false;
    }
    cfg->aec_init = false;  // The microphone is muted during playback instead.
    cfg->vad_init = true;
    cfg->memory_alloc_mode = AFE_MEMORY_ALLOC_MORE_PSRAM;
    afe = esp_afe_handle_from_config(cfg);
    front = afe ? afe->create_from_config(cfg) : NULL;
    ESP_LOGI(TAG, "wake word %s", cfg->wakenet_model_name);
    afe_config_free(cfg);
    return front && xTaskCreatePinnedToCore(feed, "feed", 6144, NULL, 6, NULL, 0) == pdPASS &&
           xTaskCreatePinnedToCore(listen, "listen", 6144, NULL, 5, NULL, 1) == pdPASS;
}
