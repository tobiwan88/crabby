#include "joy.h"
#include "esp_timer.h"
#include "esp_log.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"

// Inference benchmark only. No PWM, I2C, or GPIO initialization.
void app_main(void) {
    float out[JOY_CHANNELS], checksum = 0;
    int64_t worst = 0;
    TickType_t wake = xTaskGetTickCount();
    for (size_t f=0; f<JOY_FRAMES; ++f) {
        int64_t start = esp_timer_get_time();
        if (!joy_frame(f, out)) return;
        int64_t elapsed = esp_timer_get_time() - start;
        if (elapsed > worst) worst = elapsed;
        for (size_t j=0; j<JOY_CHANNELS; ++j) checksum += out[j];
        vTaskDelayUntil(&wake, pdMS_TO_TICKS(1000/JOY_HZ));
    }
    ESP_LOGI("joy", "max %lld us / %d us, checksum %.4f", (long long)worst, 1000000/JOY_HZ, checksum);
}
