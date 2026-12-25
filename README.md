![TRMK · C.R.A.B.B.Y. · Cute Responsive Articulated Buddy Bot for You · ESP32-S3 / A4](docs/media/crabby.svg)

![Crabby sidestepping on six legs, with peach claws, mint joints and a smiling face. The demo reads “Sideways. Obviously.”](docs/media/sideways.jpg)

<p align="center">
  <a href="#try-the-motion-viewer">Motion viewer</a> ·
  <a href="track-a-cad/BUILD.md">Print guide</a> ·
  <a href="track-c-hw-fw/ecad-1s/README.md">Electronics</a> ·
  <a href="#board-files">Board files</a> ·
  <a href="docs/ASSEMBLY.md">Assembly</a>
</p>

**Crabby is a six-legged desktop robot with two mitten claws and a face you can program.** Each leg has three joints and each claw two, 22 axes in total.

> [!IMPORTANT]
> **Digital prototype.** The images are frames from the CAD demo. Use a current-limited simulator for board tests and keep live batteries disconnected. Boards are released as [bench samples only](manufacturing/README.md).

## Try the motion viewer

With [uv](https://docs.astral.sh/uv/) and a C11 compiler, from the repository root:

```sh
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python -r requirements.txt
.venv/bin/python track-b-sim/animations.py   # then open track-a-cad/out/Animations.html
```

<p align="center">
  <img src="docs/media/wave.jpg" width="49%" alt="Wave gait with a live plot of the six simulated knee angles">
  <img src="docs/media/dance.jpg" width="49%" alt="Crabby taps a foot and raises its claws during the dance">
</p>

## Under the shell

![Exploded CAD demo showing the shell, display, electronics and legs](docs/media/assembly.jpg)

| Part | Source |
|---|---|
| Structure | [CAD](track-a-cad/README.md), [dimensions](config/crabby.json), [part register](config/parts.csv) |
| Motion | [C library](track-c-hw-fw/motion/motion.c), [host tests](track-c-hw-fw/motion/test_motion.c) |
| Mainboard | [Rev A4](track-c-hw-fw/ecad-1s/README.md), [pinout](track-c-hw-fw/ecad-1s/pinout.csv) |
| Face board | [FACE C](track-c-hw-fw/ecad-face/README.md), [FACE D](track-c-hw-fw/ecad-face-d/README.md) |
| Power | 1S only, [peak-current model](track-b-sim/power_1s.py) |

## Board files

Quotation packages are build output and are not in git. See [how to build them](manufacturing/README.md).

## Build and check

```sh
git submodule update --init
bash scripts/check.sh --render      # host tests, CAD checks, renders
bash scripts/check.sh --plates      # static fixture and fit checks
bash scripts/manual.sh --pdf        # after CAD build, German A4 / FACE C guide in track-a-cad/out/manual
bash scripts/render_pcb.sh          # board images into .artifacts/renders
python3 scripts/check_repo.py       # no build output in git, no broken links
python3 track-c-hw-fw/ecad-1s/verify.py
```

---

<p align="center">
  <a href="https://github.com/tobiwan88/personandingguide/blob/main/trmk-brand-kit/brand-guide.md">TRMK design guide</a> ·
  <a href="https://github.com/tobiwan88/cute_bipedal_robot/tree/fd44a8b383137eea9ec491280f12fbd075464561">Meet B.U.N.N.Y.</a>
</p>
