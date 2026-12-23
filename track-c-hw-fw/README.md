# Motion and electronics

- [Mainboard](ecad-1s/README.md), 1S only. The connector and channel map is [pinout.csv](ecad-1s/pinout.csv).
- [Head](head-s3/README.md): microphone, camera, character and the link to a language model. No hardware test yet.
- [Motion library](motion/motion.h): millimetres, radians, microseconds. No servo output or calibration is implemented on target yet.

```sh
bash .agents/skills/esp32-firmware/scripts/host_test.sh track-c-hw-fw/motion   # from the repository root
bash .agents/skills/esp32-firmware/scripts/host_test.sh track-c-hw-fw/persona
```

The tests cover virtual geometry, gait phases, pulse validation and a fake clock. They do not cover collision, torque, balance or electrical behaviour.
