set(core ../../persona)
idf_component_register(SRCS "main.cpp" "audio.c" "eyes.cpp" "agent.c" "${core}/persona.c" "${core}/link.c" "${core}/chirp.c"
                       INCLUDE_DIRS "." "${core}"
                       PRIV_REQUIRES esp_driver_i2s esp_driver_gpio esp_driver_uart esp_http_client esp_wifi nvs_flash spiffs esp_timer)
