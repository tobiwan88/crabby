#include <mutex>
#include "esp_camera.h"
#include "esp_log.h"
#include "esp_spiffs.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "head.h"
#include "human_face_detect.hpp"
#include "human_face_recognition.hpp"

static const char *TAG = "eyes";
static std::mutex busy;  // Camera, detector and database are used by two tasks.
static HumanFaceDetect *detector;
static HumanFaceRecognizer *faces;

static bool open_camera() {
    camera_config_t c = {};
    c.pin_pwdn = c.pin_reset = -1;
    c.pin_xclk = 10; c.pin_sccb_sda = 40; c.pin_sccb_scl = 39;
    c.pin_d7 = 48; c.pin_d6 = 11; c.pin_d5 = 12; c.pin_d4 = 14;
    c.pin_d3 = 16; c.pin_d2 = 18; c.pin_d1 = 17; c.pin_d0 = 15;
    c.pin_vsync = 38; c.pin_href = 47; c.pin_pclk = 13;
    c.xclk_freq_hz = 20000000;
    c.pixel_format = PIXFORMAT_RGB565;
    c.frame_size = FRAMESIZE_QVGA;
    c.fb_count = 2;
    c.fb_location = CAMERA_FB_IN_PSRAM;
    c.grab_mode = CAMERA_GRAB_LATEST;
    return esp_camera_init(&c) == ESP_OK;
}

static dl::image::img_t view(camera_fb_t *f) {
    return {f->buf, (uint16_t)f->width, (uint16_t)f->height, dl::image::DL_IMAGE_PIX_TYPE_RGB565BE};
}

// Face id, 0 for an unknown face, -1 for an empty picture.
static int look() {
    std::lock_guard<std::mutex> hold(busy);
    camera_fb_t *f = esp_camera_fb_get();
    if (!f) return -1;
    auto img = view(f);
    auto &found = detector->run(img);
    int id = -1;
    if (!found.empty()) {
        auto best = faces->recognize(img, found);
        id = best.empty() ? 0 : best[0].id;
    }
    esp_camera_fb_return(f);
    return id;
}

static void watch(void *) {
    int last = -1, streak = 0;
    for (;;) {
        vTaskDelay(pdMS_TO_TICKS(700));
        int id = look();
        streak = id == last ? streak + 1 : 1;
        last = id;
        if (id >= 0 && streak >= 2) {  // Two looks in a row must agree.
            event e = {};
            e.type = EV_FACE;
            e.value = id;
            post(e);
        }
    }
}

bool eyes_start() {
    esp_vfs_spiffs_conf_t fs = {.base_path = "/faces", .partition_label = "faces", .max_files = 2,
                                .format_if_mount_failed = true};
    if (esp_vfs_spiffs_register(&fs) != ESP_OK || !open_camera()) return false;
    detector = new HumanFaceDetect();
    faces = new HumanFaceRecognizer("/faces/face.db");
    return xTaskCreatePinnedToCore(watch, "watch", 8192, nullptr, 2, nullptr, 1) == pdPASS;
}

bool eyes_jpeg(uint8_t **jpeg, size_t *size) {
    if (!detector) return false;
    std::lock_guard<std::mutex> hold(busy);
    recording(true);
    camera_fb_t *f = esp_camera_fb_get();
    bool ok = f && frame2jpg(f, 80, jpeg, size);
    if (f) esp_camera_fb_return(f);
    recording(false);
    return ok;
}

int eyes_enroll() {
    if (!detector) return -1;
    std::lock_guard<std::mutex> hold(busy);
    recording(true);
    int id = -1;
    if (camera_fb_t *f = esp_camera_fb_get()) {
        auto img = view(f);
        auto &found = detector->run(img);
        // Exactly one face, so nobody in the background is stored by accident.
        if (found.size() == 1 && faces->enroll(img, found) == ESP_OK) {
            auto best = faces->recognize(img, found);
            if (!best.empty()) id = best[0].id;
        }
        esp_camera_fb_return(f);
    }
    recording(false);
    ESP_LOGI(TAG, "enrolled as %d", id);
    return id;
}

void eyes_forget(int face_id) {
    if (!faces || face_id <= 0) return;
    std::lock_guard<std::mutex> hold(busy);
    faces->delete_feat((uint16_t)face_id);
}
