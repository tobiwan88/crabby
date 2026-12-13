"""From the repository root, run with PYTHONPATH=track-b-sim."""

from pathlib import Path
import json
import numpy as np
import torch
import mujoco as mj
import onnx
import onnxruntime as rt
from night_env import Episode, H, DRIVE, compile_c, GAIT
from night_model import Actor

folder = Path(__file__).resolve().parents[1] / "track-a-cad/out/night-20261212"
actor = Actor()
actor.load_state_dict(torch.load(folder / "stage-9.pt", weights_only=True))
base = np.load(DRIVE / "actor.npy")
lib = compile_c()
path = str(folder / "actor.onnx")
onnx.checker.check_model(path)
opt = rt.SessionOptions()
opt.intra_op_num_threads = 1
session = rt.InferenceSession(path, opt, providers=["CPUExecutionProvider"])
old_step = mj.mj_step


def detailed_step(m, d, nstep=1):
    for _ in range(nstep):
        old_step(m, d)
        if bar in d.contact.geom:
            contacts[0] += 1


@torch.no_grad()
def replay(skill, seed, side, prior=False, detail=False):
    global contacts, bar
    e = Episode(folder, lib, skill, 8, seed, side)
    samples = []
    tilts = []
    twists = []
    errors = []
    contacts = [0]
    bar = e.m.geom("bar").id
    if detail:
        mj.mj_step = detailed_step
    try:
        for i in range(H):
            x = e.obs()
            if prior:
                act = np.r_[np.tanh(base @ x[:9]), np.zeros(6)]
            else:
                act = session.run(None, {"x": x[None]})[0][0]
                errors.append(
                    float(abs(act - actor(torch.from_numpy(x)).numpy()).max())
                )
            _, tilt = e.step(act)
            tilts.append(tilt)
            twists.append(e.twist)
            samples.append(e.d.qpos.copy())
    finally:
        mj.mj_step = old_step
    err = np.asarray(twists) - e.features[:, :3] * [
        GAIT["speed_mm_s"],
        GAIT["speed_mm_s"],
        GAIT["yaw_rad_s"],
    ]
    row = dict(
        skill=skill,
        seed=seed,
        side=side,
        fell=e.fell,
        tilt=float(np.degrees(np.sqrt(np.mean(tilts)))),
        speed_bias=float(np.linalg.norm(err[:, :2].mean(0))),
        yaw_bias=float(abs(err[:, 2].mean())),
        max_delta=max(errors, default=None),
        peak_nm=e.max_torque,
    )
    if skill == "terrain":
        row.update(
            contacts_50hz=e.bar_contacts,
            contacts_1khz=contacts[0],
            lift_mm=float(e.lift_max),
            beyond=bool(e.d.geom("LM" if side > 0 else "RM").xpos[0] * side > 0.125),
        )
    if skill == "recover":
        row.update(
            push=e.hit,
            trigger=e.trigger,
            correct=bool(e.support == side),
            reach_mm=float(e.reach_max),
            settled_deg=float(np.degrees(np.sqrt(np.mean(tilts[-25:])))),
        )
    if skill == "orbit":
        row.update(bearing_deg=float(np.degrees(e.bearing)), radius_error_mm=e.radial)
    return row


tests = json.loads((folder / "holdout.json").read_text())["rows"]
report = {}
for case, rows in [("onnx", tests), ("previous", tests[14:])]:
    report[case] = [
        replay(
            r["skill"],
            r["seed"],
            r["side"],
            case == "previous",
            r["skill"] == "terrain",
        )
        for r in rows
    ]
    print(case, len(report[case]), flush=True)
report["extra"] = [
    replay(k, 13000000 + 100 * j + i, 1 if i % 2 else -1, detail=k == "terrain")
    for j, k in enumerate(["orbit", "recover", "terrain"])
    for i in range(20)
]
(folder / "morning.json").write_text(json.dumps(report, indent=2))
