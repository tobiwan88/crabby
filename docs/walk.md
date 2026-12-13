# Crabby A2 walking experiment

## U3 and the sensor frame

The [assembly BOM](../manufacturing/JLCPCB-A2/BOM.csv) specifies ST LSM6DS3TR-C, C967633. The [placement file](../manufacturing/JLCPCB-A2/CPL.csv) places U3 on top at (32.5, 27.5) mm, rotation 0°. KiCad 10.0.7 ERC, DRC, schematic parity and native vs Cruncher netlist comparison passed on 2026-12-12. The extracted SDA, SCL and INT1 nets reach U1 GPIO8, GPIO9 and GPIO10 respectively. CS is high and SA0 low for I²C address 0x6A. See the [pin map](../track-c-hw-fw/ecad-1s/pinout.csv) and [ST datasheet](https://www.st.com/resource/en/datasheet/lsm6ds3tr-c.pdf).

No approved intent file or physical PCBA was tested. Existing U3 spacing and X-ray items remain in [the DFM notes](../track-c-hw-fw/ecad-1s/JLCPCB.md). No ECAD changes were made.

The CAD sensor centre is (0, −2.5, 56.05) mm. The simulation assumes a calibrated body-frame signal, X left, Y rear, Z up. Validate identity, axis mapping, bias and timing on hardware. No sensor driver or actuator output is enabled in the benchmark.

## Reproduce

Use the assembly and mass exports from the [CAD dance setup](animations.md#freudentanz--cad-to-esp32-s3). Run the following from the root with the project environment and ffmpeg. Regenerate the physics model after any configuration or CAD change.

```sh
uv pip install --python .venv/bin/python -r track-b-sim/requirements-walk.txt
.venv/bin/python track-b-sim/joy_sim.py
.venv/bin/python track-b-sim/walk_train.py
.venv/bin/python track-b-sim/walk_tune.py
.venv/bin/python track-b-sim/walk_eval.py
.venv/bin/python track-b-sim/walk_video.py
# Activated ESP-IDF environment
cd track-c-hw-fw/joy-s3
idf.py -B build-walk -DCRABBY_WALK=ON -DIDF_TARGET=esp32s3 build
```

The training script checks a three-second stand and creates four firmware IK reference cycles, 20 mm stride, 8 mm lift and 2 s period. The PPO actor learns a residual on the six hip elevations. It receives direction XY, phase sine and cosine, two estimated vertical components and two gyro rates. A complementary filter integrates gyro and blends normalized acceleration near 1 g. The actor has two tanh outputs mixed according to the six neutral foot locations. State and velocity from MuJoCo contribute to reward only. See [training settings](../config/walk.json). The critic stays on the host.

Training used seed 42, 28,800 steps and 36 PPO updates with six passes each. Selection used seed 3100. Seeds 3101–3106 selected gains 1.5, 0, 1.5, 1.5 for forward, reverse, left and right. Reverse retains gait-phase correction and ignores IMU features because the positive gains tested reduced its validation score. Repeating training produced identical actor bytes.

## Paired tests

Twelve fresh seeds 7000–7011 per direction and mode varied friction, servo gain, latency, sensor noise and short external torques. Each trial starts independently, settles for 200 ms and walks for four seconds on level ground. The C runner receives simulated readings on the host. The baseline uses only the reference gait. The ablation uses the same quantized actor with constant upright sensor readings. Tilt is the small-angle RMS estimate from the horizontal components of vertical, averaged across trials. A fall is counted once per trial if upright projection drops below 0.7 or base Z below −18 mm.

| Direction | Base tilt | Fixed IMU input | Tuned feedback | Speed | Absolute cross-track drift |
|---|---:|---:|---:|---:|---:|
| Forward | 0.402° | 0.287° | 0.175° | 20.74 mm/s | 0.53 mm |
| Backward | 0.278° | 0.140° | 0.140° | 20.84 mm/s | 0.52 mm |
| Left | 0.334° | 0.225° | 0.211° | 21.09 mm/s | 0.08 mm |
| Right | 0.340° | 0.192° | 0.165° | 21.15 mm/s | 0.21 mm |

No falls occurred in any of the three sets of 48 trials. Tuned tilt averaged 0.173° versus 0.211° with fixed IMU input. Absolute lateral drift rose from 0.312 to 0.335 mm. The largest torque sampled at 50 Hz in tuned trials was 0.0444 Nm. Intra-frame peaks may be higher. Servo estimates and sole-only contacts remain provisional. Direction changes, startup transitions, terrain and physical stability are untested.

The INT8 actor uses 16 weight bytes plus scales and constants. Four int16 gait tables use 17,600 bytes. The largest observed C vs float command difference was 0.012°. The ESP32-S3 build times synthetic input only. The video shows four C replays from seed 7000 followed by two independent open-loop sketches. Diagonal walking is inspired by [land crab locomotion](https://polypedal.berkeley.edu/publications/014_Herreid_EnergeticsandLocomotion_BioloftheLandCrab_1988.pdf). The slow rise and faster return of one claw follow the [fiddler crab courtship description](https://onlinelibrary.wiley.com/doi/full/10.1002/ece3.2510). Neither sketch was trained or cleared for hardware.

The [continuous drive and gesture benchmark](drive.md) adds a common velocity-conditioned policy, transitions, turns and uneven ground.
