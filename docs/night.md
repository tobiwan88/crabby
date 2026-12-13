# Crabby overnight curriculum

The 12–13 December 2026 run lives in `track-a-cad/out/night-20261212`. The separate `night-test3` folder is a smoke test with demonstration initialization, one optimizer batch and a replay of the selected initial checkpoint. Its video and scores are **not** overnight results.

## Operation

The local tmux session on socket crabby-overnight uses scripts/night_train.sh, one CPU training thread at reduced priority and a process-bound macOS idle sleep assertion. Keep the computer powered, logged in and awake. A closed laptop lid, shutdown or forced sleep can still interrupt work. No permanent system settings are changed. A file lock excludes a second trainer. The wrapper retries failures up to four total attempts and resumes latest.pt. The existing drive actor is preserved. No hardware commands.

Read status.json and validation.jsonl for progress. The session runs from 20:30 Berlin time through a 07:25 training cutoff and reserves the final five minutes before 07:30 for evaluation and export. Stages are equal wall-time windows, not a guarantee of mastering each skill. A stage missed during suspension can be skipped. Verify actual epochs per stage in validation.jsonl. Training writes the resumable checkpoint every five batches. Each batch is 8 trials × 160 ticks at 50 Hz. Every 32 batches the current actor is compared with the best score on the same stage, including old movements. Fall-free candidates with better average validation scores are retained. After two consecutive failed validations the learning rate halves, down to 1/32 of the configured starting value. After a successful promotion it grows gradually. This adjustment was activated by resuming at epoch 230. The next stage starts with the best available previous actor and resets the learning rate. Stage scores use different conditions and are not directly comparable. A stage's first checkpoint incorporates demonstration fitting. Distinguish those checkpoints from subsequent PPO improvements.

To resume only if the existing process stopped before the cutoff, use the same folder and deadline from the repository root.

```sh
tmux -L crabby-overnight list-sessions
tmux -L crabby-overnight new-session -d -s night-20261212 -c "$PWD" 'exec /bin/bash scripts/night_train.sh night-20261212 2026-12-13T07:30:00+01:00'
```

## Model and tasks

One shared actor starts with the calibrated C gait planner and the previous 9 × 2 residual weights. A 20 × 8 linear path and a 20 × 32 × 8 tanh network are summed before the final tanh. The critic stays on the host. Pose and step examples initialize new skills. PPO fine-tunes the shared actor with a demonstration loss and rehearsal of older commands. The first seven stages add one skill each. Two final stages combine all skills with harder conditions. See [settings](../config/night.json) for the actual ranges. Terrain, measured accelerations and gyro come from MuJoCo, with these limitations.

* Sneak and sleep lower the chassis. Sleep folds the claws and holds the pose. It is not a low-power electrical mode. Threat raises the body and claws. Peek tilts the fixed head and chassis together.
* Orbit uses a supplied radius of 135–220 mm and a fixed virtual target initially ahead. The planner requests a short arc with the matching yaw rate. Bearing and radius errors are available to the reward, not as visual observations. No object detector is implied.
* Recovery listens for lateral acceleration in the recovery task and moves the middle foot toward the impulse. Check trigger timing, correct side, reach and residual tilt. A short in-simulation pulse is not a physical impact qualification.
* Terrain uses a known bar location, the appropriate leading tripod phase and a learned extra lift of a single middle leg. Passing requires the selected foot to travel beyond the bar with no detected bar contact. The last stage uses 6 mm peak-to-valley ground and a bar top 6 mm above the nominal mid-plane. Local clearance varies with the sampled surface. Only sole contacts are modeled.
* Maximum added chassis payload is 15 g. Friction, actuator gain, delay and IMU noise vary per the earlier [walk settings](../config/walk.json). The servo model remains an estimate.

The inference ABI is 20 normalized inputs and 8 normalized actions. Inputs 0–8 match drive velocity, gait phase, estimated vertical and gyro. Inputs 9–15 are the seven skill cues in stage order, the first four smoothly ramped and peek signed. Inputs 16–19 are the ramp, side, lift and reach cues. Actions are two balance corrections, posture height, lean, claw pitch, claw yaw, single-leg lift and lateral reach. See night_env.py for scaling. The independent C inference helper requires the matching generated night_weights.h. This is a new interface and is not connected to servo output.

## Morning verification

Check status.json, train.log, validation.jsonl and stage-N.json. A complete run has a final holdout.json, actor.onnx and night_weights.h. Run the following in the project root to verify quantized C inference on the same seeds and create the CAD replay and archive.

```sh
run=track-a-cad/out/night-20261212
.venv/bin/python track-b-sim/night_verify.py "$run"
.venv/bin/python track-b-sim/night_report.py "$run"
```

The report renders one side per skill from the FP32 holdout. The orbit marker is a visual aid. The test replays use both sides and include all 12 previous scenarios truncated to the 160-frame horizon. Use int8.json for the separate closed-loop host C results. Compare falls, sampled torque, mean velocity bias, height, claw angle, bearing and radius error, recovery and terrain success. Report failed skills even when the average improves. The ONNX export includes only the actor and is numerically checked on synthetic inputs. The earlier smoke test used the same deterministic final test cases, so the results are regression checks, not a statistical guarantee.

If interrupted after the cutoff, keep the original logs and checkpoints. Evaluate the latest available fall-free stage in a separate directory with its XML files, stage-N.pt and run.json. Load Actor from night_model.py, call night_train.evaluate(folder, compile_c(), actor, N-1, True), then night_model.export and save holdout.json. Include the actual stage in status.json. Never represent a partial run as stage nine.

## December 12 replay

With the original local run and drive weights present, run `.venv/bin/python track-b-sim/night_check.py` for the ONNX comparison and 60 extra trials. After rendering the replay, run `.venv/bin/python track-b-sim/night_social.py` for the English 24-second cut. Its captions use this run's measurements. The renderer needs FFmpeg and downloads missing brand assets on first use.
