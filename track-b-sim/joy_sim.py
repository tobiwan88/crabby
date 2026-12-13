"""Generate the joy target and run free-base position tracking at 50 Hz."""
import json
import subprocess
from xml.etree.ElementTree import Element, SubElement

import mujoco as mj
import numpy as np
from scipy.spatial.transform import Rotation

import animations as an

OUT = an.out / "joy_cad"
CFG = json.loads((an.root / "config/joy_sim.json").read_text())


def xyz(mm):
    return " ".join(map(str, np.asarray(mm) / 1000))


def model():
    return mj.MjModel.from_xml_path(str(OUT / "physics.xml"))


def generate():
    import joy_cad
    root = Element("mujoco", model="Crabby")
    SubElement(root, "compiler", angle="radian")
    SubElement(root, "option", timestep=str(CFG["timestep_s"]), integrator="implicitfast")
    world = SubElement(root, "worldbody")
    actuators = SubElement(root, "actuator")
    friction = f'{CFG["friction"]} 0.001 0.0001'
    SubElement(world, "geom", type="plane", size="1 1 .01", friction=friction)
    base = SubElement(world, "body", name="shell")
    SubElement(base, "freejoint")
    # Temporary inertials for computing the neutral CAD frames.
    SubElement(base, "inertial", pos="0 0 0", mass="1", diaginertia="1 1 1")

    def link(parent, name, origin, axis, **kwargs):
        b = SubElement(parent, "body", name=name, pos=xyz(origin), **kwargs)
        SubElement(b, "joint", name=name, axis=axis, damping=str(CFG["damping"]),
                   armature=str(CFG["armature"]))
        SubElement(b, "inertial", pos="0 0 0", mass="1", diaginertia="1 1 1")
        limit = an.STALL_KGF_CM * 0.0980665
        SubElement(actuators, "position", joint=name, kp=str(CFG["kp"]), forcerange=f"{-limit} {limit}")
        return b

    for r in an.RIG:
        coxa, thigh, shin = ([length, 0, 0] for length in (an.L.coxa, an.L.femur, an.L.tibia - an.R))
        yaw = link(base, r.key+"yaw", r.hip, "0 0 1", euler=f"0 0 {r.az}")
        hip = link(yaw, r.key+"hip", coxa, "0 -1 0")
        knee = link(hip, r.key+"knee", thigh, "0 1 0")
        SubElement(knee, "geom", name=r.key, type="cylinder", pos=xyz(shin), mass="0",
                   rgba="0 0 0 0", size=xyz([an.R, an.L.pad_width / 2]), zaxis="0 1 0", friction=friction,
                   solref=".005 1", contype="2", conaffinity="1")
    for side in "LR":
        start, pivot, _ = an.arm_fk(side, 0, 0)[:3]
        yaw = link(base, side+"yaw", start, "0 0 1")
        link(yaw, side+"claw", pivot-start, "1 0 0")
    SubElement(root, "visual").append(Element("global", offwidth="720", offheight="480"))
    SubElement(world, "camera", name="front", pos="-.150 -.385 .195",
               xyaxes=".931 -.364 0 .136 .348 .928", fovy="27")
    SubElement(world, "light", pos="-.2 -.3 .5", dir=".2 .3 -.5")
    return joy_cad.build(root, OUT)


def target(clip):
    rows = []
    for b, legs, arms in zip(clip["body"], clip["q"], clip["arms"]):
        rot = an.body_rot(b["yaw"], b["pitch"], b["roll"])
        quat = np.roll(Rotation.from_matrix(rot).as_quat(), 1)
        rows.append([*(b["pos"]/1000), *quat, *(v for q in legs for v in (q.x, q.y, q.z)), *arms])
    return np.array(rows)


def rollout(m, ref, offset):
    d = mj.MjData(m)
    d.qpos[:] = ref[0]
    steps = round(1 / (m.opt.timestep * an.RATE))
    assert np.isclose(steps * m.opt.timestep * an.RATE, 1)
    states, swing = [], []
    peak = 0
    for row in ref:
        d.ctrl[:] = row[7:]
        d.ctrl[1:18:3] += np.radians(offset)
        mj.mj_forward(m, d)
        states.append(d.qpos.copy())
        touching = set(d.contact.geom.flatten())
        swing.append([m.geom(k).id not in touching for k in an.legs])
        for _ in range(steps):
            mj.mj_step(m, d)
            peak = max(peak, np.abs(d.actuator_force).max())
    states = np.array(states)
    assert np.isfinite(states).all()
    return states, np.array(swing), float(peak)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    clip = an.analyse(an.solve_clip(an.joy_dance()))
    ref = target(clip)
    m = generate()
    np.testing.assert_allclose(m.body_mass.sum()*1000, an.MASS_G)
    d = mj.MjData(m)
    d.qpos[9:25:3] = np.pi/2
    mj.mj_forward(m, d)
    neutral_rot = d.xmat[1:].reshape(-1, 3, 3).copy()
    neutral_pos = d.xpos[1:].copy()*1000
    for i, row in enumerate(ref):
        d.qpos[:] = row
        mj.mj_forward(m, d)
        # CAD group order is base, six yaw/thigh/shin chains, then both arms.
        cad = np.stack(list(an.link_matrices(clip, i).values()))
        rotation = d.xmat[1:].reshape(-1, 3, 3) @ neutral_rot.transpose(0, 2, 1)
        translation = d.xpos[1:]*1000 - np.einsum("ijk,ik->ij", rotation, neutral_pos)
        np.testing.assert_allclose(rotation, cad[:, :3, :3], atol=1e-8)
        np.testing.assert_allclose(translation, cad[:, :3, 3], atol=1e-6)
        np.testing.assert_allclose([d.geom(k).xpos*1000 for k in an.legs],
                                   np.array(clip["world"][i])[:, 3], atol=1e-6)
    stand, _, _ = rollout(m, np.repeat(ref[:1], 150, axis=0), 0)
    assert stand[:, 2].min() > -.015
    report = dict(config=CFG, geometry=an.cfg, mass_g=an.MASS_G, mujoco=mj.__version__,
                  revision=subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=an.root, text=True).strip(),
                  stand_sag_mm=float((stand[0, 2]-stand[-1, 2])*1000), reference=clip["report"], runs={})
    swing = np.array(clip["swing"]).T
    np.savez_compressed(OUT / "target.npz", time_s=np.arange(len(ref))/an.RATE, qpos=ref,
                        channels=clip["channels"], swing=swing, feet_mm=np.array(clip["world"])[:, :, 3],
                        wrists_mm=np.array(clip["arm_world"])[:, :, 2], cues=json.dumps(clip["cues"]))
    for offset in CFG["hip_offsets_deg"]:
        states, actual, peak = rollout(m, ref, offset)
        err = states-ref
        metrics = dict(body_rms_mm=float(np.sqrt(np.mean(np.sum(err[:, :3]**2, axis=1)))*1000),
                       joint_rms_deg=float(np.degrees(np.sqrt(np.mean(err[:, 7:]**2)))),
                       drift_mm=float(np.linalg.norm(err[-1, :2])*1000),
                       contact_match=float(np.mean(actual == swing)), peak_Nm=peak)
        print(offset, metrics, flush=True)
        report["runs"][str(offset)] = metrics
        np.savez_compressed(OUT / f"sim{offset}.npz", qpos=states, swing=actual)
    (OUT / "run.json").write_text(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
