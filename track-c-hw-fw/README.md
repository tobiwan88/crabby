# C.R.A.B.B.Y. motion and electronics interface

**[Crabby A3 · 1S only](ecad-1s/README.md)** · 3.7 V nominal, 4.20 V charge target.

**Motion library and separate inference benchmark.** See the [ESP32-S3 dance benchmark](../docs/animations.md#freudentanz--cad-to-esp32-s3). No board driver, wire protocol, flashing, servo output or fitted calibration is present. The ESP32-S3 map below is the working Rev A design. Verify routing and header orientation by continuity before connecting a servo.

From the repository root, run `bash .agents/skills/esp32-firmware/scripts/host_test.sh track-c-hw-fw/motion`. The Makefile reads link lengths from [crabby.json](../config/crabby.json). The portable C11 API in [motion.h](motion/motion.h) uses millimetres, radians and microseconds. The tests exercise virtual geometry, inverse rotations, gait phases, pulse validation and a fake clock. They do not model self-collision, torque, a loaded foot, balance or electrical behavior.

## A3 bench command admission

Call `a1_grant_starts` only after a valid calibrated frame and a live watchdog lease. Supply a lower bound for the post-step input in mV and the bench-qualified 5 V budget in mA. Use zero for either if unknown. Hold the returned bit in the active mask until the load has settled. Keep loaded axes reserved. Queue the remaining bits and use the latest target on release. The first bench profile grants one start across both banks and reserves 25% above estimated total demand. On any fault disable the outputs independently. A zero grant only inhibits new commands. Physical current limiting, startup inrush and uncommanded stalls remain hardware concerns. No target firmware is installed.

## Connector and logical channel map

View from above with the face nearest you. **L is the robot’s left (+X, viewer right, header center x = 60 mm). R is the robot’s right (−X, viewer left, header center x = 5 mm).** Header coordinates are measured from the board’s front corner on the viewer’s left. Front is −Y, rear +Y, up +Z. Each header starts at the front. Across each row, from the nearest board edge inward, use GND, 5 V, signal. Slots are indexes into calibration and angle arrays. P denotes PCA9685 output, D denotes LEDC channel.

| Rows | L slots | L outputs | R slots | R outputs |
|---|---|---|---|---|
| 1–3 front coxa, femur, tibia | 0, 1, 16 | P0, P1, D0 GPIO4 | 6, 7, 19 | P6, P7, D3 GPIO12 |
| 4–6 middle | 2, 3, 17 | P2, P3, D1 GPIO5 | 8, 9, 20 | P8, P9, D4 GPIO13 |
| 7–9 rear | 4, 5, 18 | P4, P5, D2 GPIO6 | 10, 11, 21 | P10, P11, D5 GPIO14 |
| 10–11 arm yaw, pitch | 12, 13 | P12, P13 | 14, 15 | P14, P15 |

I²C0 on GPIO8/9 serves PCA (0x40), IMU (0x6A) and the auxiliary 4-pin J5. FACE C uses one pre-crimped 6-pin cable from J7 to FACE J1. Pins 1–6 carry GND, 3V3, SCL, SDA, INT and LPn. GPIO18/17/15/16 provide those four signals. R51/R52 pull SDA/SCL up to 3V3. Both the VL53L8CX (0x29) and OLED (0x3C) share this second bus. Call [face_init](motion/face.h) through the bus owner once the [Rev C supplies and reset](ecad-face/JLCPCB.md) have settled. The portable callback has host coverage only. IMU INT1 uses GPIO10, battery ADC GPIO1, PCA active-low OE GPIO11 with external pull-up, boot GPIO0 and native USB D−/D+ GPIO19/20. Keep GPIO35–37 unused on N16R8.

## Motion pipeline

1. Set each neutral world contact using its CAD hip plus the outward azimuth rotated local vector (coxa + femur, 0, −tibia). Use hip pitch-axis elevation as the local Z datum. Each leg frame has +X outward, +Y counterclockwise from outward and +Z up. Project the same world stride into each frame before calling `step_offset` or centrally add offsets to world contacts before `local_target`. Apply each offset only once.
2. Use a single cycle clock. Tripod alternates LF, LR, RM with LM, RF, RR. Wave swings one foot at a time in order LF, RM, LR, RF, LM, RR. The current model uses linear stance, smoothstep swing and a quartic lift. Limit acceleration at transitions in the target planner. Start with wave on a supported fixture. Do not infer stability from stance count.
3. For crouch and lean, change body origin and X/Y tilt while holding stance contacts fixed. `local_target` undoes the body rotation and hip azimuth. `leg_ik` rejects singular or unreachable targets and returns yaw, femur elevation and positive knee flexion. Nominal angles are 0°, 0°, 90°. Use `map_angles` to combine all six solutions with left yaw/pitch and right yaw/pitch. Claws are passive.
4. For each channel record horn datum, center, signed gain, trim and measured pulse bounds. Use an unloaded, supported joint with conservative manufacturer limits after explicit approval. Mirror by gain sign. Store a versioned, checksummed calibration by harness slot in NVS or Zephyr settings. Reject missing or stale records. `pulse_frame` computes center + trim_us[i] + signed gain × (angle − datum). Reject the whole frame if any joint fails. Also enforce measured clearance, rate, period and load limits before committing on target.
5. Keep outputs inhibited at startup. Arm explicitly after self-test with a fresh timestamp. Refresh the 100 ms example lease only on new, valid authorized commands. An independent periodic task calls `lease_tick` even during packet loss. On expiry, driver fault or bad voltage, latch a fault, drive OE high, stop all six LEDC outputs low and require explicit re-arm. Add a hardware watchdog for task failure. OE covers only the PCA. Signal suppression does not guarantee torque removal or a safe standing pose. Test reset and missing-signal behavior unloaded.

## Proposed ESP-IDF scheduling

Use FreeRTOS with one writer per peripheral. Use bounded queues, coalesce stale pose commands and keep communications and display below motion priority. Start at 50 Hz only after validating the servo refresh range. Use timer-driven commands, with a shared timestamp for face and motion keyframes. Do not clock servo edges in a task.

* The [ESP32-S3 LEDC peripheral](https://docs.espressif.com/projects/esp-idf/en/v5.5/esp32s3/api-reference/peripherals/ledc.html) offers eight low-speed channels. Configure one timer for the six tibias. Stage duties before updating. For the other joints set the [PCA9685](https://www.nxp.com/docs/en/data-sheet/PCA9685.pdf) auto-increment and output-on-STOP mode and write all 16 counters together. Calibrate its oscillator against measured period. At exactly 50 Hz one count is 4.88 µs. Independent clocks drift, so verify inter-bank skew by scope. Stagger pulse starts and measure actual current.
* At 400 kHz, 66 bytes including address and register take at least 1.49 ms with ACKs. A 1024-byte OLED buffer alone needs 23.04 ms, longer than the 20 ms motion frame. Use a priority bus owner, dirty tiles and transfers of at most 32 data bytes, approximately 0.77 ms including address and control before overhead. Target under 2 ms for each PCA write and skip face tiles on overruns. Measure worst cases under BLE load. These are budgets, not measured latencies.
* INT1 timestamps tap and wake events. Read and filter gravity in a task and gate gestures by contact phase and cooldown. A tap triggers a blink, then an arm wave. A sustained tilt shifts the pupils and requests a bounded compensating lean. A startled expression can interrupt idle blinking. Use monochrome 128 × 64 sprites, reserve a fault pattern and drop gestures before reducing gait margin. Calibrate the ADC divider against a meter under load. Inhibit motion while charging, using an explicit service mode if USB presence is unavailable.

## Nordic bring-up alternative

Port the same library to Zephyr/nRF Connect SDK. Keep BLE, pose generation, IMU and display on the M33. Verify the exact package, module pins and FLPR access against [Nordic pin planning](https://academy.nordicsemi.com/courses/nrf54l-series-express-course/lessons/lesson-2-power-domains-event-system-and-gpio/topic/gpio-ports-and-pin-planning/) and [SDK support](https://nrfconnectdocs.nordicsemi.com/ncs/latest/nrf/app_dev/device_guides/nrf54l/vpr_flpr.html). Require 22 independently reachable outputs after USB, debug, sensors, power monitoring and optional audio. A GPIO count alone cannot qualify this design.

Prototype a double-buffered list of sorted timer edges with per-port set/clear masks. Swap only complete frames at rollover, expire stale frames locally and verify worst-case jitter with USB, BLE and inference active. Retain the expander until pin ownership, SDK target support, signal levels and timing are proven. Use the [LM20B Axon NPU](https://www.nordicsemi.com/Products/nRF54LM20B) for optional gesture classification only after an IMU baseline works. Wake word also requires the PDM microphone and a qualified model. Inference may request bounded gestures only.

The [face renderer](motion/face.c) builds a 1024-byte SSD1306 page buffer for gaze, blink, smile and surprise. Supply the expression flags from the shared pose clock. The OLED transport and IMU driver remain open.

See the [four-direction walking policy and IMU tests](../docs/walk.md) for the optional ESP32-S3 benchmark.
