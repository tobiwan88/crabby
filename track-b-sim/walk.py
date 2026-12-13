"""IMU feedback for the four 50 Hz tripod references, in robot coordinates."""
import json
from xml.etree import ElementTree as ET

import mujoco as mj
import numpy as np

from joy_sim import OUT as CAD, an, target, xyz

OUT = an.out / "walk"
CFG = json.loads((an.root / "config/walk.json").read_text())
DIR = dict(forward=(0, -1), backward=(0, 1), left=(1, 0), right=(-1, 0))
N = int(an.RATE * CFG["cycle_s"])
SPEED = 2*CFG["stride_mm"]/CFG["cycle_s"]/1000
# Positive hip elevation lowers that side of the chassis. Respond along body X and Y.
MIX = np.array([r.neutral[:2] for r in an.RIG])/100


def setup():
    OUT.mkdir(exist_ok=True, parents=True)
    root = ET.parse(CAD / "physics.xml")
    b = an.cfg["board"]
    pos = [0, b["dy"], b["z"]+b["height"]+an.cfg["envelopes"]["U3"][2]/2]
    ET.SubElement(root.find(".//body[@name='shell']"), "site", name="U3", pos=xyz(pos), size=".001")
    sensors = ET.SubElement(root.getroot(), "sensor")
    for kind in ("accelerometer", "gyro"):
        ET.SubElement(sensors, kind, site="U3")
    root.write(OUT / "walk.xml")
    m = mj.MjModel.from_xml_path(str(OUT / "walk.xml"))
    d = mj.MjData(m)
    d.qpos[9:25:3] = np.pi/2
    d.ctrl[:] = d.qpos[7:]
    mj.mj_step(m, d, nstep=round(3/m.opt.timestep))
    assert abs(d.qpos[2]) < .01 and d.xmat[1, 8] > .99
    np.testing.assert_allclose(d.sensordata, [0, 0, 9.81, 0, 0, 0], atol=.2)
    refs = {}
    for name, vec in DIR.items():
        deg = np.degrees(np.arctan2(vec[1], vec[0]))
        clip = an.locomotion(name, 0, deg, CFG["stride_mm"], CFG["lift_mm"], CFG["cycle_s"])
        # Keep claws tucked on all gaits, including reverse.
        clip["arms"] = [np.radians([-6, -8, 6, -8])]*N
        refs[name] = target(an.solve_clip(clip))
    np.savez(OUT / "refs.npz", **refs)
    return refs


def observe(up, sensors, direction, phase):
    a, g = sensors[:3], sensors[3:]
    # Body-frame vertical estimate. Integrate gyro and weakly correct with normalized acceleration.
    x, y = up
    up = up + np.array([y*g[2]-g[1], g[0]-x*g[2]])/an.RATE
    norm = np.linalg.norm(a)
    if 7 < norm < 13:
        up += .035*(a[:2]/norm-up)
    up = np.clip(up, -.4, .4)
    return up, np.array([*direction, np.sin(phase), np.cos(phase), *np.clip(40*up, -3, 3),
                         *np.clip(2*g[:2], -3, 3)], dtype=np.float32)


class Trial:
    def __init__(self, refs, name, seed, cycles=1, randomize=True, xml=None, prepare=None):
        self.m = m = mj.MjModel.from_xml_path(str(xml or OUT / "walk.xml"))
        if prepare is not None:
            prepare(m)
        self.ref = refs[name]
        self.vec = np.array(DIR[name])
        rng = np.random.default_rng(seed)
        self.delay = 0
        self.push = np.zeros(2)
        self.noise = np.zeros((cycles*N, 6))
        if randomize:
            dr = CFG["dr"]
            m.geom_friction[:, 0] = rng.uniform(*dr["friction"])
            scale = rng.uniform(*dr["kp_scale"])
            m.actuator_gainprm[:, 0] *= scale
            m.actuator_biasprm[:, 1] *= scale
            self.delay = rng.choice(dr["delay_frames"])
            self.push = rng.uniform(*dr["push_Nm"], 2)
            self.noise = rng.normal(size=self.noise.shape)*([CFG["accel_noise"]]*3+[CFG["gyro_noise"]]*3)
        self.d = d = mj.MjData(m)
        d.qpos[:] = self.ref[0]
        d.ctrl[:] = self.ref[0, 7:]
        self.substeps = round(1/(an.RATE*m.opt.timestep))
        assert np.isclose(self.substeps*m.opt.timestep*an.RATE, 1)
        mj.mj_step(m, d, nstep=10*self.substeps)
        self.start = d.qpos[:2].copy()
        self.pending = d.ctrl.copy()
        self.up = np.zeros(2)
        self.sensor = d.sensordata.copy()
        self.f = 0
        self.fell = False

    def obs(self):
        self.up, obs = observe(self.up, self.sensor+self.noise[self.f], self.vec, 2*np.pi*(self.f%N)/N)
        return obs

    def step(self, action, command=None):
        d, f = self.d, self.f
        if command is None:
            command = self.ref[f%N, 7:].copy()
            command[1:18:3] += CFG["hip_scale_rad"]*(MIX @ np.clip(action, -1, 1))
        d.ctrl[:] = self.pending if self.delay else command
        self.pending = command
        d.xfrc_applied[1, 3:5] = self.push if 26 <= f%N < 31 else 0
        self.sensor.fill(0)
        # Integrate sensor readings over the frame to reduce touchdown aliasing.
        assert self.substeps % 4 == 0
        for _ in range(4):
            mj.mj_step(self.m, d, nstep=self.substeps//4)
            self.sensor += .25*d.sensordata
        self.f += 1
        tilt2 = np.sum(d.xmat[1, 6:8]**2)
        self.fell |= bool(d.xmat[1, 8] < .7 or d.qpos[2] < -.018)
        cost = CFG["cost"]
        vel = d.qvel[:2]/SPEED - self.vec
        reward = -(cost["tilt"]*tilt2 + cost["rate"]*np.sum(d.qvel[3:5]**2)
                   + cost["velocity"]*(vel @ vel) + cost["action"]*(action @ action))
        return reward, tilt2
