# Motion and electronics

- [Mainboard](ecad-1s/README.md), 1S only. The connector and channel map is [pinout.csv](ecad-1s/pinout.csv).
- [Motion library](motion/motion.h): millimetres, radians, microseconds. No servo output or calibration is implemented on target yet.

```sh
bash .agents/skills/esp32-firmware/scripts/host_test.sh track-c-hw-fw/motion   # from the repository root
```

The tests cover virtual geometry, gait phases, pulse validation and a fake clock. They do not cover collision, torque, balance or electrical behaviour.
