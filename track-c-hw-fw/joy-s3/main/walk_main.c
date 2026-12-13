#include "walk.h"
#include "esp_timer.h"
#include "esp_log.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"

// Timing only, synthetic upright input and no peripheral output.
void app_main(void) {
    float out[22], checksum = 0;
    const float sample[6] = {0, 0, 9.81f, 0, 0, 0};
    int64_t worst = 0;
    TickType_t wake = xTaskGetTickCount();
    for (int dir=0; dir<4; dir++) {
        walk_state state = {0};
        for (int tick=0; tick<200; tick++) {
            int64_t start = esp_timer_get_time();
            if (!walk_frame(&state, dir, tick, sample, out)) return;
            int64_t elapsed = esp_timer_get_time()-start;
            if (elapsed>worst) worst = elapsed;
            for (int i=0; i<22; i++) checksum += out[i];
            vTaskDelayUntil(&wake, pdMS_TO_TICKS(20));
        }
    }
    ESP_LOGI("walk", "max %lld us / 20000 us, checksum %.4f", (long long)worst, checksum);
}
