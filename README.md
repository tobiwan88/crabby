# C.R.A.B.B.Y.

**Cute Responsive Articulated Buddy Bot for You** · A0 digital prototype · 11 December 2026

[Assembly](track-a-cad/out/Crabby.step) · [3D viewer model](track-a-cad/out/Crabby.glb) · [Exploded view](track-a-cad/out/Exploded.png) · [KiCad](track-c-hw-fw/ecad-1s/crabby.kicad_pro) · [Design decisions](docs/DECISIONS.md)

![Cream, peach and mint C.R.A.B.B.Y.](track-a-cad/out/Crabby.png)

**P1S static prototype.** [Assembly and test guide](track-a-cad/BUILD.md) · [PETG HF kit](track-a-cad/out/P1S/Crabby-P1S-PETG.zip) · [PLA Basic kit](track-a-cad/out/P1S/Crabby-P1S-PLA.zip). The unpowered load rig substitutes rigid blocks and a ballast deck for the actuators and electronics. Run `bash scripts/check.sh --plates` to rebuild both kits on the configured Mac.

**Powered assembly on hold.** The assembly uses 22 AFRC D1708MG envelopes with sampled gait and arm checks. The 65 × 55 mm board is routed. The [A1 board](track-c-hw-fw/ecad-1s/README.md) takes protected 1S only. The CAD uses the [protected 103450](docs/stock-packs.md) envelope (3.7 V, 2000 mAh). Charging, thermal limits and IMU spacing await qualification. Use the [A1 bench build](track-c-hw-fw/ecad-1s/BUILD.md) with an isolated simulator. Keep the powered robot and live battery on hold.

| Area | Review first |
|---|---|
| Structure | [CAD notes](track-a-cad/README.md), [dimensions](config/crabby.json), [system BOM](docs/system-bom.csv), [servo evidence](docs/servos.md) |
| Supply | [Stock and power analysis](docs/sourcing.md), [supplier register](docs/parts.csv), [PCB BOM](track-c-hw-fw/ecad-1s/bom.csv) |
| Electronics | [Review and release blockers](track-c-hw-fw/ecad-1s/README.md), [pinout](track-c-hw-fw/ecad-1s/pinout.csv), [nets](track-c-hw-fw/ecad-1s/netlist.csv), [placement](track-c-hw-fw/ecad-1s/placement.csv) |
| Software | [Firmware plan](track-c-hw-fw/README.md), [motion tests](track-c-hw-fw/motion/test_motion.c), [OLED renderer](track-c-hw-fw/motion/face.c), [static estimates](track-b-sim/budget.py) |

[Cover-off routing view](track-a-cad/out/Harness.png) · [Hardware fit and load assessment](docs/assembly-fit.md) · [Mass and joint loads](track-a-cad/out/loads.json) · [Cable paths](track-a-cad/out/harness.json)

## Rebuild

Follows [B.U.N.N.Y.](https://github.com/tobiwan88/cute_bipedal_robot/tree/fd44a8b383137eea9ec491280f12fbd075464561) with [shared skills](https://github.com/tobiwan88/skills/tree/c1a2fc2203fd3a2ccd1f38373a68c3548ff9c6aa). Use SolidCraft CLI, KiCad 10 and libraries, a C11 compiler, Make, uv and optionally Blender 5.3. Generated CAD and renders stay local. The assembly script places SolidCraft STEP parts with CadQuery and checks static intersections. Edit source and config, then rebuild.

```sh
git submodule update --init
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python -r requirements.txt
bash scripts/check.sh --render
python3 .agents/skills/kicad-review/scripts/review.py --doctor
python3 track-c-hw-fw/ecad-1s/verify.py
```

The design checks exercise host C, pin/BOM consistency, CAD generation, mesh integrity and [sampled motion](track-a-cad/out/sweep.json). Run the separate electrical review for ERC, DRC and parity. Keep the [U3 clearance rule](track-c-hw-fw/ecad-1s/crabby.kicad_dru) with the project. Keep reports local. No hardware drivers or actuator commands run in these tests.

For a standalone review ZIP without Git metadata, populate the skills folder first with `git clone https://github.com/tobiwan88/skills .agents/skills` then `git -C .agents/skills checkout c1a2fc2203fd3a2ccd1f38373a68c3548ff9c6aa`. Skip submodule initialization in that case.
