# Crabby continuous drive and gestures

The 50 Hz C interface in [drive.h](../track-c-hw-fw/joy-s3/main/drive.h) uses one state per robot. Initialize upright with zero state. Keep the same state across commands. Supply body-frame X (left), Y (rear) in mm/s and yaw (left turn positive) in rad/s. IMU samples are body-frame acceleration in m/s² and angular velocity in rad/s. Output is absolute joint angles in [firmware order](../track-c-hw-fw/README.md).

The C planner limits the sum of normalized translation and absolute yaw to one. The individual limits are 42 mm/s and 0.35 rad/s. A full-range speed change takes 18 ticks, a full reversal 36 ticks. Tripod offsets use the commanded local velocity at each foot, including the tangential component of rotation. The calibrated stride factors are in [drive.json](../config/drive.json). A stop request ramps to neutral and is unsuitable for emergency shutdown.

The common PPO actor takes three ramped velocity targets, two amplitude-weighted phase features, two filtered vertical components and two gyro rates. Two tanh outputs adjust hip elevations to stabilize the rigid chassis and display. The policy has 18 INT8 weights plus scales. IK, phase, speed ramps, claw movement and gesture sequencing are programmed. Command tracking is evaluated using simulator state. The actor has no measured translational velocity, absolute heading or terrain map. Timed turns remain subject to slip.

## Commands

| Request [X,Y,yaw] | Mode | Result |
|---|---|---|
| [0,−20,0] or [0,20,0] | NORMAL | Forward or reverse |
| [±42,0,0] | NORMAL | Lateral sprint with acceleration ramp |
| [0,0,±0.30] | NORMAL | Turn on the spot, hold 3.5 s then request zero for 0.5 s for the tested turn |
| [0,−18,±0.16] | NORMAL | Walking curve |
| [±1,0,0] | STARTLE | 5 mm crouch target and short lateral escape, sign selects side |
| [0,0,0] | DRUM | Eight alternating cycles per claw over about three seconds |
| [0,0,0] | WAVE_CLAW | Two asymmetric waves of the left claw over 3.6 s |

Hold the mode for the gesture and send NORMAL before triggering it again. Waving and drumming use arm pitch and yaw. Neither models striking a surface. STARTLE is an explicit input without event detection. The stabilization correction runs in all modes. The video shows independent scenarios, with uninterrupted transitions within each scenario.

## Reproduce

Use the [CAD exports](animations.md#freudentanz--cad-to-esp32-s3), project requirements, [training requirements](../track-b-sim/requirements-walk.txt), host C compiler, ffmpeg and existing macOS video fonts. Run from the repository root.

```sh
.venv/bin/python track-b-sim/joy_sim.py
.venv/bin/python track-b-sim/walk_train.py --drive
.venv/bin/python track-b-sim/drive_eval.py
.venv/bin/python track-b-sim/drive_check.py
.venv/bin/python track-b-sim/drive_video.py
# Activated ESP-IDF environment
cd track-c-hw-fw/joy-s3
idf.py -B build-drive -DCRABBY_DRIVE=ON -DIDF_TARGET=esp32s3 build
```

Training generates drive_geometry.h and evaluation generates drive_weights.h. The separate drive build leaves the original four-direction and dance benchmarks available. The IDF application uses synthetic upright readings to time inference. It has no IMU driver, calibrated servo outputs or actuator enable. Hardware timing, mounting alignment, servo response, power and noise remain unverified.

## Simulation results

Each training run used 42 batches of 8 × 150 steps, seed 184, checkpoint selection on 3100–3103. The first run averaged roughly 50° for a 60° turn on seeds 8100–8105. After stride calibration the actor was trained again. Final evaluation used fresh seeds 8400–8405, with two independent profiles each at 0, 1.5 and 3 mm peak-to-valley. Terrain is a smoothed 33 × 33 height field covering 800 × 800 mm. Each trial also randomizes friction, servo gain, latency, IMU noise and external disturbances using [walk.json](../config/walk.json). Only the six sole cylinders contact terrain.

The 12 scenarios each run with six seeds and three controller variants. There were no falls in any of the 216 short trials. The 72 trials with sensor feedback averaged 0.194° RMS inclination, compared with 0.228° with constant upright input and 0.291° without the policy. On the 3 mm profiles these numbers were 0.246°, 0.288° and 0.332°. The fall threshold is upright projection below 0.7 or base Z below −18 mm. Peak torque sampled at 50 Hz was 0.0495 Nm. The highest C versus float command error was 0.0067°.

Mean turns reached +60.36° and −60.16°. Mean lateral cruise speeds were 42.8 and 43.1 mm/s. The startle moved about 47 mm sideways. On the reversal test the measured body-frame forward speeds were 14.8, 32.9 and −24.2 mm/s at targets 15, 32 and −24. The S-curve reached about ±0.14 rad/s at ±0.16 requested. These are averages over defined motion windows, not guarantees of position accuracy.

Results in track-a-cad/out/drive include training.json, evaluation.json, cad_check.json and recorded NPZ trajectories. The separate FCL screen on all 2,550 frames from seed 8402 found no intersections across rigid CAD groups. It does not cover wiring, swept volumes between frames, or all possible commands.
