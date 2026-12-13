"""Curriculum over the deployed C gait planner. Robot X points left, Y aft."""
import json
from xml.etree import ElementTree as ET

import mujoco as mj
import numpy as np
from scipy.ndimage import gaussian_filter

from drive import OUT as DRIVE, CFG as GAIT, MIX, compile_c, plan, Drive
from drive_eval import repertoire
from walk import Trial, N, an

CFG = json.loads((an.root/"config/night.json").read_text())
STAGES = CFG["stages"]
SKILLS = [s["add"] for s in STAGES if s["add"]]
OLD = repertoire()
H = CFG["horizon"]
OBS, ACT = 20, 8


def setup(folder):
    folder.mkdir(exist_ok=True, parents=True)
    root = ET.parse(DRIVE/"drive.xml")
    hf = root.find("asset/hfield")
    hf.set("size", ".4 .4 .006 .01")
    # Localized bar lies just beyond one middle foot, parallel to Y.
    ET.SubElement(root.find("worldbody"), "geom", name="bar", type="box",
                  size=".003 .017 .004", pos=".112 0 -.012", rgba=".96 .54 .18 1")
    root.write(folder/"night.xml")
    m = mj.MjModel.from_xml_path(str(folder/"night.xml"))
    d = mj.MjData(m)
    d.qpos[9:25:3] = np.pi/2
    d.ctrl[:] = d.qpos[7:]
    mj.mj_step(m,d,nstep=round(3/m.opt.timestep))
    assert abs(d.qpos[2]) < .01 and d.xmat[1,8]>.99
    np.testing.assert_allclose(d.sensordata,[0,0,9.81,0,0,0],atol=.2)
    return compile_c()


def scenarios(stage):
    return SKILLS[:min(stage+1,len(SKILLS))]


def profile(skill, side, radius):
    req = np.zeros((H,4))
    if skill in OLD:
        return OLD[skill][:H].copy()
    if skill == "sneak":
        req[10:-18,1] = -9
    elif skill == "orbit":
        # Desired object centre lies on the body's forward axis at the initial pose.
        req[:-18,0] = 19*side
        req[:-18,2] = -side*19/radius
    elif skill == "terrain":
        req[:60,0] = 36*side
        req[60:-18,0] = 14*side
    return req


def smooth(x):
    x = max(0.,min(1.,x))
    return x*x*(3-2*x)


class Episode(Drive):
    def __init__(self, folder, lib, skill, stage, seed, side=None):
        self.skill = skill
        self.level = level = STAGES[stage]
        rng = np.random.default_rng(seed+941)
        self.side = side if side else rng.choice([-1,1])
        self.radius = rng.uniform(135,220)
        self.hit = int(rng.integers(30,61))
        self.force = level["force_n"]*rng.uniform(.8,1.0)*self.side
        self.trigger = None
        self.support = 0
        self.last = np.zeros(ACT)
        self.leg = 1 if self.side>0 else 4
        self.ridge = level["ridge_mm"] if skill=="terrain" else 0
        self.requests = profile(skill,self.side,self.radius)
        self.offset = 25 if self.ridge and self.side<0 else 0
        self.commands,self.features = plan(lib,self.requests,self.offset)
        def prepare(m):
            z = gaussian_filter(rng.normal(size=(33,33)),.85)
            m.hfield_data[:] = ((z-z.min())/np.ptp(z)*level["rough_mm"]/6).ravel()
            mass = rng.uniform(0,level["payload_g"])/1000
            m.body_inertia[1] *= 1+mass/m.body_mass[1]
            m.body_mass[1] += mass
            mj.mj_setConst(m,mj.MjData(m))
            if self.ridge:
                # The fixed bar is placed in the generated XML before compilation.
                assert np.isclose(m.geom("bar").pos[0],self.side*.112)
        pose = np.r_[0,0,.006,1,0,0,0,np.zeros(22)]
        pose[9:25:3] = np.pi/2
        pose[-4:] = np.radians([-6,-8,6,-8])
        xml = folder/"night.xml"
        if self.ridge:
            xml = folder/f"bar_{stage}_{self.side}.xml"
        Trial.__init__(self,{"forward":pose[None]},"forward",seed,cycles=(H+N-1)//N,xml=xml,prepare=prepare)
        self.start_z = self.d.qpos[2]
        self.object_xy = self.start + [0,-self.radius/1000]
        if skill=="recover":
            self.push[:] = 0
        self.max_torque = 0.
        self.bar_contacts = 0
        self.lift_max = self.reach_max = 0.
        self.start_foot = self.d.geom(an.legs[self.leg]).xpos.copy()

    def obs(self):
        base = super().obs()
        f = self.f
        code = np.zeros(7)
        if self.skill in SKILLS:
            code[SKILLS.index(self.skill)] = 1
        ramp = smooth(f/30)*smooth((H-1-f)/30)
        code[:4] *= ramp
        code[3] *= self.side
        pulse = reach = 0.
        if self.skill == "recover":
            # Use only the simulated IMU to initiate and choose the support side.
            acc = self.sensor[0]+self.noise[f,0]
            if self.trigger is None and abs(acc)>.50:
                self.trigger = f
                self.support = 1 if acc>0 else -1
                self.leg = 1 if acc>0 else 4
            if self.trigger is not None:
                t = f-self.trigger
                pulse = smooth(t/6)*smooth((17-t)/7)+smooth((t-40)/7)*smooth((57-t)/7)
                reach = smooth(t/12)*smooth((52-t)/10)
        elif self.skill=="terrain":
            # Request extra clearance on the middle leg during its own swing.
            phase = (f+self.offset)%GAIT["cycle_ticks"]/GAIT["cycle_ticks"]
            u = (2*phase-an.TRIPOD_GROUP[self.leg])%2
            pulse = 16*u*u*(1-u)**2 if u<1 else 0
        side = self.support if self.skill=="recover" else self.side
        self.cue = np.r_[base,code,ramp,side,pulse,reach].astype(np.float32)
        return self.cue

    def step(self, action):
        f, d = self.f, self.d
        a = np.clip(action,-1,1)
        cmd = self.commands[f].copy()
        cmd[1:18:3] += GAIT["hip_scale_rad"]*(MIX @ a[:2])
        # Body height and lateral lean affect both hip and knee to keep shins upright.
        posture = .21*a[2]+.16*MIX[:,0]*a[3]
        cmd[1:18:3] += posture
        cmd[2:18:3] += posture
        cmd[19::2] += .45*a[4]
        cmd[18::2] += .12*a[5]*np.array([1,-1])
        if self.skill in ("terrain","recover"):
            j = 3*self.leg
            cmd[j+1] += .23*a[6]
            cmd[j+2] += .23*a[6]-.32*a[7]
        d.xfrc_applied[1,0] = self.force if self.skill=="recover" and self.hit<=f<self.hit+5 else 0
        _,tilt = Trial.step(self,a,cmd)
        self.max_torque = max(self.max_torque,float(np.max(abs(d.actuator_force))))
        rotation = d.xmat[1].reshape(3,3)
        twist = np.r_[rotation[:2,:2].T @ d.qvel[:2]*1000,d.qvel[5]]
        self.twist = twist
        err = twist/[GAIT["speed_mm_s"],GAIT["speed_mm_s"],GAIT["yaw_rad_s"]]-self.features[f,:3]
        c = CFG["weights"]
        ramp = self.cue[16]
        lean = -.035*ramp*self.side if self.skill=="peek" else 0
        height = {"sneak":-3.5,"sleep":-4.8,"threat":3.5}.get(self.skill,0)*ramp
        dh = (d.qpos[2]-self.start_z)*1000-height
        loss = (c["velocity"]*(err[:2]@err[:2])+c["yaw"]*err[2]**2+c["fall"]*self.fell
                +c["tilt"]*((rotation[2,0]-lean)**2+rotation[2,1]**2)
                +c["rate"]*(d.qvel[3:5]@d.qvel[3:5])+c["smooth"]*np.sum((a-self.last)**2))
        if self.skill in ("sleep","sneak","threat"):
            loss += c["posture"]*(dh/3)**2
        if self.skill=="orbit":
            rel = (self.object_xy-d.qpos[:2])@rotation[:2,:2]*1000
            self.bearing = float(np.arctan2(rel[0],-rel[1]))
            self.radial = float(np.linalg.norm(rel)-self.radius)
            loss += c["orbit"]*((self.bearing/.15)**2+(self.radial/20)**2)
        if self.skill in ("recover","terrain"):
            foot = d.geom(an.legs[self.leg]).xpos
            dz = (foot[2]-self.start_foot[2])*1000
            dx = (foot[0]-self.start_foot[0])*1000*self.side
            self.lift_max = max(self.lift_max,dz)
            self.reach_max = max(self.reach_max,dx)
            touch = int(self.m.geom("bar").id in d.contact.geom)
            self.bar_contacts += touch
            target = 11 if self.ridge else 4
            loss += c["step"]*(touch+max(0,target*self.cue[18]-dz)**2/25)
            if self.skill=="recover":
                loss += c["step"]*((dx-6*self.cue[19])/8)**2
        self.last = a
        return -loss,tilt


def make_bars(folder):
    for i,stage in enumerate(STAGES):
        if not stage["ridge_mm"]:
            continue
        for sign in (-1,1):
            tree = ET.parse(folder/"night.xml")
            z = (stage["ridge_mm"]+stage["rough_mm"]/2-4)/1000
            tree.find(".//geom[@name='bar']").set("pos",f"{sign*.112} 0 {z}")
            tree.write(folder/f"bar_{i}_{sign}.xml")
