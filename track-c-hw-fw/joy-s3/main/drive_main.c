#include "drive.h"
#include "esp_timer.h"
#include "esp_log.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"

// Synthetic input benchmark only. No servo outputs or peripheral initialization.
void app_main(void) {
    const float imu[6] = {0,0,9.81f,0,0,0};
    const float commands[][3] = {{0,-15,0},{0,-30,0},{0,20,0},{42,0,0},{-42,0,0},
                                  {0,0,.3f},{0,0,-.3f},{-1,0,0},{0,0,0},{0,0,0}};
    drive_state state = {0};
    int64_t worst = 0;
    float out[22], checksum = 0;
    TickType_t wake = xTaskGetTickCount();
    for (unsigned i=0; i<sizeof(commands)/sizeof(commands[0]); i++) {
        for (int f=0; f<200; f++) {
            int64_t start = esp_timer_get_time();
            if (!drive_frame(&state, commands[i], i<7 ? NORMAL : i-6, imu, out)) {
                ESP_LOGE("drive","rejected frame");
                return;
            }
            int64_t elapsed = esp_timer_get_time()-start;
            if (elapsed>worst) worst = elapsed;
            for (int j=0; j<22; j++) checksum += out[j];
            vTaskDelayUntil(&wake, pdMS_TO_TICKS(20));
        }
    }
    ESP_LOGI("drive","max %lld us / 20000 us, checksum %.4f",(long long)worst,checksum);
}
