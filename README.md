![TRMK · C.R.A.B.B.Y. · Cute Responsive Articulated Buddy Bot for You · ESP32-S3 / A3](docs/media/crabby.svg)

![Crabby sidestepping on six legs, with peach claws, mint joints and a smiling face. The demo reads “Sideways. Obviously.”](docs/media/sideways.jpg)

<p align="center">
  <a href="#try-the-motion-viewer">Motion viewer</a> ·
  <a href="track-a-cad/BUILD.md">Print guide</a> ·
  <a href="track-c-hw-fw/ecad-1s/README.md">Electronics</a> ·
  <a href="#a3-board-files">Board files</a> ·
  <a href="docs/DECISIONS.md">Design decisions</a>
</p>

**Crabby is a six-legged desktop robot with two mitten claws and a face you can program.** Each leg has three joints. Each claw has two. That makes 22 axes for walking forward, shuffling sideways and dancing to a 100 BPM beat.

The trickiest part of walking sideways turned out to be the hands. At a 24 mm stride, the front legs bumped into the mittens. Tucking the claws inward by up to 8° cleared the path. You can [follow the collision check](docs/animations.md#findings-worth-acting-on) or try the gait yourself.

> [!IMPORTANT]
> **Digital prototype · A3 bench revision.** The images are frames from the CAD demo. You can run the simulation and print the unpowered fixture. Use a current-limited simulator for board tests. Keep the live battery and powered robot disconnected pending [power and thermal qualification](docs/power.md).

## Try the motion viewer

With [uv](https://docs.astral.sh/uv/) and a C11 compiler installed, run these commands from the repository root.

```sh
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python -r requirements.txt
.venv/bin/python track-b-sim/animations.py
```

Open `track-a-cad/out/Animations.html` in a browser. Select **Top**, turn on **Footprints**, then switch between wave and tripod. Watch which three feet lift together. The viewer runs locally without a robot, Blender or a serial connection.

<p align="center">
  <img src="docs/media/wave.jpg" width="49%" alt="Wave gait with a live plot of the six simulated knee angles">
  <img src="docs/media/dance.jpg" width="49%" alt="Crabby taps a foot and raises its claws during the dance">
</p>

### Five moves, one motion solver

The viewer calls the same [C kinematics](track-c-hw-fw/motion/motion.c) used by the host tests. Python checks the resulting foot positions and saves 22 joint angles per frame at 50 Hz in `animations.json`.

| Motion | Cycle | Simulated speed | Minimum feet down |
|---|---:|---:|---:|
| Forward · wave | 5 s | 5.8 mm/s | 5 |
| Forward · tripod | 2 s | 24 mm/s | 3 |
| Sideways · wave | 5 s | 5.8 mm/s | 5 |
| Sideways · tripod | 2 s | 24 mm/s | 3 |
| Dance · 16 beats | 9.6 s | In place | 5 |

**Why start with wave?** At the estimated 320.3 g A3 assembly mass (with slide-in OLED and VL53L8CX ToF add-on), the forward wave gait reaches about 52% (`0.420 kgf·cm` / `0.80`) of rated hip stall torque in the static model, including a 1.5× load allowance, while tripod reaches 78% (`0.622 kgf·cm` / `0.80`). A [single-leg load test](docs/servos.md) comes before powered walking.

[Motion study](docs/animations.md) · [Interactive viewer source](track-b-sim/animations_viewer.html) · [Face renderer](track-c-hw-fw/motion/face.c) · [Demo renderer](track-b-sim/animations_demo.py)

## Under the shell

![Exploded CAD demo showing the removable shell, display, electronics and articulated leg assemblies](docs/media/assembly.jpg)

*The demo shows the earlier assembly. The current [fit study](docs/assembly-fit.md) includes the larger protected 103450 battery and revised harness.*

| Part | Design | Where to start |
|---|---|---|
| Structure | Printed shell, curved soles and a removable ballast deck for static tests | [CAD](track-a-cad/README.md) · [Dimensions](config/crabby.json) · [System BOM](docs/system-bom.csv) |
| Motion | 18 leg axes and 4 claw axes, driven by 16 PCA9685 outputs and 6 ESP32 PWM channels | [Channel map](track-c-hw-fw/README.md) · [Host tests](track-c-hw-fw/motion/test_motion.c) |
| Electronics | ESP32-S3, centered six-axis IMU, VL53L8CX ToF port (`J7`) and 20 rear probe pads on a 65 × 55 mm six-layer board | [KiCad project](track-c-hw-fw/ecad-1s/crabby.kicad_pro) · [Pinout](track-c-hw-fw/ecad-1s/pinout.csv) · [Probes](track-c-hw-fw/ecad-1s/testpoints.csv) |
| Power | Protected 1S (`F1` 8 A fuse, `BQ24074RGTR`, `TLV62569DBVR`), 3.7 V nominal, 2000 mAh candidate, 5 V servo rail | [Pack limits](docs/stock-packs.md) · [Peak-current model](track-b-sim/power_1s.py) |

## A3 board files

**[FACE D solder-tail prototype](track-c-hw-fw/ecad-face-d/README.md)** uses the 30-way 0.70 mm OLED. Use its [separate DFM files](manufacturing/JLCPCB-FACE-D-HOLD) and D fit model. The earlier ZIF package below is for C only.

**[Production HOLD for A3 and FACE](manufacturing/README.md)**. FACE C uses a factory-fitted [OLED ZIF socket](track-c-hw-fw/ecad-face/JLCPCB.md). Confirm flex tolerances, both supplies and assembly exceptions before release.

For a **JLCPCB Standard PCBA quote**, upload the Gerber ZIP first. Add the two CSV files at the assembly step.

| File | Contents |
|---|---|
| [Gerber.zip](manufacturing/JLCPCB-A3/Gerber.zip) | Six copper layers, masks, legends, top paste, outline and drills |
| [BOM.csv](manufacturing/JLCPCB-A3/BOM.csv) | 39 SMT component types with supplier codes |
| [CPL.csv](manufacturing/JLCPCB-A3/CPL.csv) | 105 top-side placements in millimetres |

Review the [fabrication checklist](track-c-hw-fw/ecad-1s/JLCPCB.md) and [bench wiring](track-c-hw-fw/ecad-1s/BUILD.md) before ordering. A3 adds an 8 A input fuse (`F1`) alongside the pack’s factory protection. The supplied PH2 lead has yet to be qualified for the modeled current, and J4 stays unpopulated for bench testing.

<details>
<summary><strong>Rebuild the CAD, print kits and board checks</strong></summary>

Start with the Python environment above. The full workflow uses the pinned [shared skills](https://github.com/tobiwan88/skills/tree/c1a2fc2203fd3a2ccd1f38373a68c3548ff9c6aa), SolidCraft CLI, Make, KiCad 10 with its libraries and Blender for renders. The print workflow targets a Bambu Lab P1S on the configured Mac.

```sh
git submodule update --init
bash scripts/check.sh --render
bash scripts/check.sh --plates
python3 .agents/skills/kicad-review/scripts/review.py --doctor
python3 track-c-hw-fw/ecad-1s/verify.py
```

The first build runs the host tests and CAD checks. The second generates PETG HF and PLA Basic kits for the [static fixture](track-a-cad/BUILD.md). Find the assembly, renders and plate files under `track-a-cad/out/`. The final command runs the separate electrical checks. Keep the [custom KiCad rules](track-c-hw-fw/ecad-1s/crabby.kicad_dru) beside the board.

</details>

---

<p align="center">
  <a href="https://github.com/tobiwan88/personandingguide/blob/main/trmk-brand-kit/brand-guide.md">TRMK design guide</a> ·
  <a href="https://github.com/tobiwan88/cute_bipedal_robot/tree/fd44a8b383137eea9ec491280f12fbd075464561">Meet B.U.N.N.Y.</a>
</p>
