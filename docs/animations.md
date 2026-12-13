# Reference animations · 12 December 2026

Five loops for the current six-leg, 22-channel design: walk forward and crab walk (each in wave and tripod gait) and a small dance. They are **kinematic references**. They show what the firmware IK can reach on the current CAD and what the existing screens say about it. They are not tuned motion, and no servo has been commanded.

Build with `.venv/bin/python track-b-sim/animations.py`. It writes `track-a-cad/out/Animations.html` (open it in a browser) and `animations.json` (50 Hz, radians, slot order of `map_angles`). `track-b-sim/animations_cad.py` reruns the CAD mesh collision check on the same poses. It rebuilds the assembly, takes several minutes and leaves `sweep.json` untouched.

## The loops

| Loop | Gait | Cycle | Body speed | Notes |
|---|---|---|---|---|
| Walk forward | wave | 5 s | 5.8 mm/s | First loop for the instrumented fixture. Five feet always down. |
| Walk forward | tripod | 2 s | 24 mm/s | Three feet down. |
| Crab walk left | wave | 5 s | 5.8 mm/s | Body slides along +X. Right is direction 180° in `CLIPS`. |
| Crab walk left | tripod | 2 s | 24 mm/s | Highest hip load of the five. |
| Small dance | planted, taps | 9.6 s | in place | 16 beats at 100 BPM in four figures: hello bob, sideways shimmy, clack and wiggle, ripple and button. Face and effects (blink, ^^ eyes, hearts, sparkles) are render-only. |

Walks use 24 mm stride and 10 mm lift, against the 10 mm and 5 mm the original sweep covered. The dance moves the body over planted soles from a beat sheet (spline through keyed poses), taps one foot at a time so five feet are always down, and moves the claws up to 30° pitch and 12° inward. Outward claw yaw is capped at 3°: the CAD check found the mittens hit the front-leg cheeks beyond that.

## What was checked

The kinematic and load figures use the 319.5 g assembly estimate. The 396-pose CAD and harness results belong to the earlier demo assembly. Repeat that sweep before relying on them for A2.

| Screen | Result |
|---|---|
| IK reaches every frame, FK reproduces every sole target | yes, every frame of all five loops |
| CAD mesh collisions (`sweep.check`, every third frame, 396 poses) | none. Nearest approach is the existing 0.147 mm horn interface. |
| Servo lead budget after motion and 15 mm reserve | positive everywhere. Tightest is RF knee at 11.3 mm, down from 21.6 mm in the default sweep. |
| Sole contact offset on the R10 pad (limit 6.5 mm) | 4.6 to 5.3 mm. A stride above about 28 mm leaves the pad. |
| Peak joint speed | 127 to 312 °/s (dance knees), 17 to 42 % of the 750 °/s unloaded rating |
| Hip load, quasi-static vertical screen at 319.5 g | 0.265 to 0.451 kgf·cm against 0.8 stall. With the 1.5× allowance: wave 50 to 59 %, tripod 74 to 85 %, dance 56 %. |
| Static margin of the centre of mass to the support polygon | 28 to 39 mm |

## Findings worth acting on

1. **A real collision turned up and was fixed.** With outward claw yaw, the crab walk's front legs touched the mittens at the 24 mm stride. The sidestep loops now yaw the claws inward only (0° to −8°), inside the range the sweep had already covered. The forward walks keep their claw motion. The dance keeps outward yaw to 3° after a second hit of the same kind.
2. **Touchdown scuff.** The firmware swing ends with zero speed relative to the body, so a foot still moves with the body for a few frames after it reaches the floor (up to 0.2 mm per frame, about 10 mm/s in tripod). A swing curve that ends at the negative body velocity removes it.
3. **The tripod crab walk uses about 85 % of stall torque with the 1.5× allowance.** Treat both tripod loops as show gaits to enable only after the one-leg measurement in the [decisions](DECISIONS.md).

## Limits

* The torque screen is the same quasi-static vertical-load method as `budget.py`, with the centre of mass assumed at 45 mm. It leaves out friction, acceleration, impact, thermal derating and supply sag.
* The link capsule gap in the report is a coarse screen. It did not predict the claw collision, so rely on the CAD mesh check, which samples every third frame.
* Servo travel limits are unknown until calibration exists. The report lists the range each loop uses (yaw ±14° walking and ±21° dancing, hip −18° to +22°, knee 51° to 119°).
* Arm angles follow `sweep.py`: right-hand rotation about +Z for yaw and +X for pitch, so positive pitch lowers the claw. The calibration gain sign handles the mirror.
* Dance claw amplitudes exceed the original sweep, but the CAD check covers them (396 poses, no mesh collisions, rerun after the last dance change).
* Body tilt lifts one edge of the 13 mm pad. The solver lowers each sole until its lowest edge touches (under 0.01 mm residual), so the contact point can shift up to half a pad width.

## Rendered with the real CAD

* `track-b-sim/animations_blender.py --shot <name>` loads `Crabby.glb`, groups the shells into the same rigid links as `sweep.py` and keys each link to the solved 4×4 matrices (`blender_motion.json`). Eyes, feelers (a damped spring), hearts and sparkles are render-only extras. Shots: face, explode, hero, wave, tripod, crab, dance, rl, wink. Frames are transparent PNGs in `track-a-cad/out/frames/<shot>/`, with foot and body anchors for contact shadows.
* `track-b-sim/animations_demo.py` lays retro pop-art backdrops in the TRMK palette under those frames and adds Sora, Inter and Fira Code type, live joint traces, the foot-contact strip and 22-channel bars from `animations.json`. `track-b-sim/animations_audio.py` synthesizes the 100 BPM soundtrack. Output: `track-a-cad/out/Crabby-Demo.mp4`, 1920×1080, 25 fps, 50.4 s.
* The explode shot reuses the part offsets of `track-a-cad/render.py`. The overall size and mass shown (195 × 177 × 99 mm, 305 g) come from the CAD bounding box and the load screen at the time of rendering. Rerender after the battery pack or shells change.
* The RL shot is an illustration of the interface (joint targets out, joint and body-attitude observations in). The separate Freudentanz experiment below came later.
* The credits card names the tools the user listed as co-designers. Nothing in the repo verifies who contributed what.

## Freudentanz · CAD to ESP32-S3

The separate 40-beat score keeps the short film and reel intact. At 100 BPM it gives 1,200 targets at 50 Hz and 600 video frames at 25 fps. The 16-beat opening leads into answering claws, lateral taps, two foot waves, a bow and a two-claw finish.

Use the current assembly exports in `track-a-cad/out/` (Crabby.glb, polymer_cm3.json and loads.json) from the same configuration. Rebuild them after geometry changes. From the repository root with project requirements, ffmpeg and the existing macOS video fonts:

```sh
.venv/bin/python track-b-sim/joy_sim.py
.venv/bin/python track-b-sim/joy_learn.py
.venv/bin/python track-b-sim/joy_export.py
.venv/bin/python track-b-sim/joy_video.py
# Optional CAD rebuild and every-third-frame mesh check
.venv/bin/python track-b-sim/animations_cad.py --joy
# In an activated ESP-IDF environment
cd track-c-hw-fw/joy-s3
idf.py set-target esp32s3 build
```

Generated files live under `track-a-cad/out/joy_cad/`. Keep `crabby.xml` next to `meshes/` for the CAD view. `physics.xml` uses identical inertials without visual meshes. Initialize qpos from the first frame of `target.npz` and ctrl from its 22 joint angles. After initialization the base is free. The first seven qpos entries are XYZ in metres and a wxyz quaternion. The remaining radians are yaw, hip, knee for LF, LM, LR, RF, RM, RR, then left and right claw yaw and pitch. The channels array follows the separate firmware map.

### Mechanical assumptions

The importer uses sweep.py's rigid groups and converts the placed GLB geometry from Y-up mm to Z-up metres. It calculates the inertia tensor about each link centre using uniform-density parts and the parallel-axis theorem. The 375 parts form 23 bodies. The run used no bounding-box fallbacks. Printed volumes at 1.10 g/cm³, drives, horns, bearings, pack, board and display use the project mass ledger. Leads, protection and miscellaneous fixings are lumped at the PCB. The total is 319.45 g. See `cad.json` for the source hash and local tensors.

All 23 transforms and six sole centres are checked against the animation at every frame. The 3 s stand test measured 0.82 mm sag. Only sole cylinders collide with the plane. The separate CAD check found no colliding pairs in 400 sampled reference poses. Servo dynamics, latency, friction and mass distribution still need bench measurements. The modeled 0.07845 Nm torque limit was reached. No domain randomization or hardware trials were performed.

### Transfer and evaluation

B.U.N.N.Y. (local revision e19810b) inspired the 50 Hz C runner, column scaling followed by per-output INT8 weight quantization, and simulation replay. Crabby uses PWM commands without joint telemetry. The linear residual uses the 22 planned angles and 22 forward differences. Three iterations of ridge regression fit simulated errors on beats 1–32. A quarter-strength correction with −1° hip trim was chosen from training-segment trials to reduce drift. No IMU feedback or PPO is involved.

The exporter writes `track-c-hw-fw/joy-s3/main/joy_data.h`, compiles the C runner on the host, verifies all frames and replays its output in MuJoCo. The 968 weight bytes are separate from float scaling, biases, trim and the 52,800-byte int16 score. Maximum deviation from the equivalent float controller was 0.024°. ESP-IDF 6.1 built the 16 MB ESP32-S3 benchmark. It times inference and logs a checksum, with no servo output. Timing on silicon remains unmeasured.

The last eight beats continue from the training segment, including accumulated drift. Pixel error is mean absolute grayscale difference on decoded 360 × 240 frames under the same fixed MuJoCo camera. Lower is better. These values cannot be compared directly to the earlier stylized renderer.

| Controller | Pixel error | Joint RMS (°) | Body position RMS (mm) |
|---|---:|---:|---:|
| Direct playback | 6.17 | 1.34 | 3.27 |
| Hip offset −2° | 5.67 | 1.13 | 2.65 |
| Full float correction | 8.85 | 0.27 | 4.46 |
| ESP32-S3 C runner | 6.30 | 0.85 | 3.04 |

The first 480 video frames selected the −2° baseline. Its result also led on the last 120 frames. The exported controller improved joint tracking but lost on body and pixel error against that baseline. Keep the two separate in evaluation. `Vergleich-esp32.mp4` shows the C replay and `Vergleich-sim-2.mp4` shows the baseline. Raw metrics are in run.json, test.json, esp32.json and pixels.json.
