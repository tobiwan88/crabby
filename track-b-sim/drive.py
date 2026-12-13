"""One continuous body-twist command and four gesture modes shared by MuJoCo and S3."""
import ctypes as ct
import json
from pathlib import Path
import subprocess
import tempfile
from xml.etree import ElementTree as ET

import mujoco as mj
import numpy as np
from scipy.ndimage import gaussian_filter

from joy_export import ORDER, SRC, array
from walk import OUT as WALK, N, MIX, Trial, an, observe

OUT = an.out/"drive"
CFG = json.loads((an.root/"config/drive.json").read_text())
NORMAL, STARTLE, DRUM, WAVE = range(4)
F = ct.c_float
PTR = ct.POINTER(F)
INV = np.argsort(ORDER)


class State(ct.Structure):
    _fields_ = [("velocity", F*3), ("up", F*2), ("phase", ct.c_uint),
                ("age", ct.c_uint), ("gesture", ct.c_uint)]


def compile_c(weights=None):
    motion = an.root/"track-c-hw-fw/motion"
    pads = [[*r.neutral[:2], np.cos(r.az), np.sin(r.az)] for r in an.RIG]
    header = (f"enum {{ cycle_ticks={CFG['cycle_ticks']}, ramp_ticks={CFG['ramp_ticks']} }};\n"
              f"static const links_mm links={{{an.L.coxa},{an.L.femur},{an.L.tibia-an.R}}};\n"
              + array("stride", np.array(CFG["stride_scale"])) + array("feet", np.array(pads)) + array("lift", np.array(CFG["lift_mm"]))
              + array("max_speed", np.array(CFG["speed_mm_s"])) + array("max_yaw", np.array(CFG["yaw_rad_s"])))
    (SRC/"drive_geometry.h").write_text(header)
    sources = [motion/"motion.c", SRC/"drive_plan.c"]
    if weights is not None:
        scales = np.maximum(abs(weights).max(axis=1), 1e-8)/127
        quant = np.rint(weights/scales[:,None]).astype(np.int8)
        (SRC/"drive_weights.h").write_text(array("actor",quant,"int8_t")+array("scale",scales)
            +array("hip_mix", MIX*CFG["hip_scale_rad"]))
        sources.append(SRC/"drive.c")
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp)/"drive.so"
        cmd = ["cc","-Wall","-Wextra","-Werror","-std=c11","-O2","-shared","-fPIC","-I",str(motion),
               *map(str,sources),"-o",str(path),"-lm"]
        build = subprocess.run(cmd, capture_output=True)
        if build.returncode:
            sdks = sorted(Path("/Library/Developer/CommandLineTools/SDKs").glob("MacOSX2[0-6]*.sdk"))
            if not sdks or b"tapi error" not in build.stderr:
                raise RuntimeError(build.stderr.decode())
            subprocess.run([*cmd,"-isysroot",str(sdks[-1])],check=True)
        lib = ct.CDLL(str(path))
    for fn in ([lib.drive_plan] if weights is None else [lib.drive_plan, lib.drive_frame]):
        fn.argtypes = [ct.POINTER(State), PTR, ct.c_uint, PTR, PTR]
        fn.restype = ct.c_bool
    return lib


def plan(lib, requests, initial_phase=0):
    state, angles, features = State(), (F*22)(), (F*5)()
    state.phase = initial_phase
    rows, obs = [], []
    for x,y,w,g in requests:
        if not lib.drive_plan(state,(F*3)(x,y,w),int(g),angles,features):
            raise ValueError((x,y,w,g))
        rows.append(np.array(angles)[INV])
        obs.append(list(features))
    return np.array(rows), np.array(obs)


def terrain(model, seed, height):
    z = gaussian_filter(np.random.default_rng(seed).normal(size=(CFG["height_samples"],)*2), .85)
    model.hfield_data[:] = ((z-z.min())/np.ptp(z)*height/CFG["terrain_mm"]).ravel()


def ground(root):
    asset = root.find("asset")
    if asset is None:
        asset = ET.SubElement(root, "asset")
    n, width = str(CFG["height_samples"]), CFG["half_width_m"]
    ET.SubElement(asset,"hfield",name="ground",nrow=n,ncol=n,
                  size=f"{width} {width} {CFG['terrain_mm']/1000} .01")
    floor = root.find("worldbody/geom")
    floor.attrib.pop("size")
    floor.attrib.update(type="hfield",hfield="ground")


def setup():
    from walk import setup as setup_walk
    setup_walk()
    OUT.mkdir(exist_ok=True,parents=True)
    root = ET.parse(WALK/"walk.xml")
    ground(root.getroot())
    root.write(OUT/"drive.xml")
    m = mj.MjModel.from_xml_path(str(OUT/"drive.xml"))
    d = mj.MjData(m)
    d.qpos[9:25:3] = np.pi/2
    d.ctrl[:] = d.qpos[7:]
    mj.mj_step(m,d,nstep=round(3/m.opt.timestep))
    assert abs(d.qpos[2]) < .01 and d.xmat[1,8]>.99
    np.testing.assert_allclose(d.sensordata, [0,0,9.81,0,0,0],atol=.2)
    return compile_c()


class Drive(Trial):
    def __init__(self, lib, requests, seed, height):
        self.commands, self.features = plan(lib, requests)
        self.requests = requests
        pose = np.r_[0,0,.003,1,0,0,0,np.zeros(22)]
        pose[9:25:3] = np.pi/2
        pose[-4:] = np.radians([-6,-8,6,-8])
        super().__init__({"forward":pose[None]}, "forward", seed, cycles=(len(requests)+N-1)//N,
                         xml=OUT/"drive.xml", prepare=lambda m: terrain(m,seed,height))
        self.start_z = self.d.qpos[2]

    def obs(self):
        self.up, z = observe(self.up,self.sensor+self.noise[self.f],(0,0),0)
        return np.concatenate([self.features[self.f], z[4:]]).astype(np.float32)

    def step(self, action, command=None):
        f = self.f
        if command is None:
            command = self.commands[f].copy()
            command[1:18:3] += CFG["hip_scale_rad"]*(MIX @ np.clip(action,-1,1))
        _, tilt = super().step(action, command)
        d = self.d
        self.twist = np.r_[d.xmat[1].reshape(3,3)[:2,:2].T @ d.qvel[:2]*1000,d.qvel[5]]
        err = self.twist/[CFG["speed_mm_s"],CFG["speed_mm_s"],CFG["yaw_rad_s"]]-self.features[f,:3]
        c = CFG["cost"]
        loss = (c["tilt"]*tilt + c["rate"]*(d.qvel[3:5] @ d.qvel[3:5])
                + c["velocity"]*(err[:2] @ err[:2]) + c["yaw"]*err[2]**2 + c["action"]*(action @ action))
        return -loss, tilt


def random_trial(lib, seed):
    rng = np.random.default_rng(seed)
    requests = np.zeros((CFG["horizon"],4))
    for i in range(0,len(requests),75):
        v = rng.uniform(-1,1,3)
        kind = rng.integers(5)
        if kind<3:
            v[np.arange(3)!=kind] = 0
        requests[i:i+75,:3] = v*[CFG["speed_mm_s"],CFG["speed_mm_s"],CFG["yaw_rad_s"]]
    return Drive(lib,requests,seed,rng.choice([0,1.5,CFG["terrain_mm"]]))
