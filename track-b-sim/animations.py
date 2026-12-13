"""Reference kinematic animations: walk forward, crab walk sideways, small dance.

Every clip is a loop of 22-channel joint frames at 50 Hz made with the firmware
step generator, local_target, leg_ik and map_angles. Each frame is then
checked by an independent forward-kinematics model. No actuator commands.
Writes track-a-cad/out/animations.json and Animations.html (gitignored).
"""

import ctypes as ct
import json
import math
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
from scipy.spatial import ConvexHull

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / "track-a-cad"))
from sweep import Triple, firmware, legs  # noqa: E402

out = root / "track-a-cad/out"
cfg = json.loads((root / "config/crabby.json").read_text())
L, A, W = (SimpleNamespace(**cfg[k]) for k in ("leg", "arm", "sweep"))
RATE = 50  # Hz, the planned motion frame rate
R = L.sole_radius
FEMUR_END = L.coxa + L.femur
SERVO_DEG_S = 60 / cfg["afrc"]["sec_60_5v"]  # unloaded rating at 5 V
STALL_KGF_CM = cfg["afrc"]["torque_5v_kgcm"]
LOAD_FACTOR = cfg["hardware"]["load_factor"]
try:
    MASS_G = json.loads((out / "loads.json").read_text())["total_g"]
except OSError:
    MASS_G = 319.5  # CAD and harness ledger estimate, docs/assembly-fit.md
COM_Z = 45.0  # assumed centre of mass height above the floor, mm
CAD_STEP = 3  # animations_cad.py checks every third frame
TOUCH = 0.05  # mm of lift that still counts as planted
CAPSULE_R = 5.0  # link envelope for the clearance screen, mm
SWEEP_ARM_YAW = math.radians(W.arm_yaw_deg)  # arm range the CAD sweep has checked
SWEEP_ARM_PITCH = math.radians(W.arm_pitch_deg)

# ---------------------------------------------------------------- firmware ---
api = firmware()
api.leg_ik.argtypes = [Triple, Triple, ct.POINTER(Triple)]
api.leg_ik.restype = ct.c_bool
api.local_target.argtypes = [Triple, Triple, ct.c_double, ct.c_double, Triple, ct.c_double]
api.local_target.restype = Triple
api.map_angles.argtypes = [ct.POINTER(Triple * 6), ct.POINTER(ct.c_double * 4), ct.POINTER(ct.c_double * 22)]
api.map_angles.restype = None
CENTRE_LINKS = Triple(L.coxa, L.femur, L.tibia - R)  # to the sole cylinder centre


def rig():
    rows = []
    for i, key in enumerate(legs):
        sign = 1 if key[0] == "L" else -1
        row = i % 3 - 1
        az = math.radians((0 if sign == 1 else 180) + sign * row * L.fan_deg)
        hip = np.array([sign * (L.front_x if row else L.mid), row * L.front_y, L.tibia])
        neutral = hip + np.array([math.cos(az), math.sin(az), 0]) * FEMUR_END
        rows.append(SimpleNamespace(key=key, az=az, hip=hip, neutral=np.array([*neutral[:2], 0])))
    return rows


RIG = rig()
TRIPOD_GROUP = [0, 1, 0, 1, 0, 1]  # LF LM LR RF RM RR, matches the firmware ranks


def body_rot(yaw=0.0, pitch=0.0, roll=0.0):
    """World from body: Rz(yaw) Ry(roll) Rx(pitch). Firmware rx is pitch, ry is roll."""
    cz, sz, cy, sy, cx, sx = math.cos(yaw), math.sin(yaw), math.cos(roll), math.sin(roll), math.cos(pitch), math.sin(pitch)
    rz = np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]])
    ry = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]])
    rx = np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]])
    return rz @ ry @ rx


class Unreachable(ValueError):
    pass


def solve_leg(i, contact, pos, yaw, pitch, roll):
    """Sole centre above a world contact point, through firmware local_target and leg_ik."""
    leg = RIG[i]
    rel = np.asarray(contact, float) + [0, 0, R] - pos
    c, s = math.cos(yaw), math.sin(yaw)
    unyawed = Triple(c * rel[0] + s * rel[1], -s * rel[0] + c * rel[1], rel[2])
    local = api.local_target(unyawed, Triple(0, 0, 0), pitch, roll, Triple(*leg.hip), leg.az)
    q = Triple()
    if not api.leg_ik(CENTRE_LINKS, local, ct.byref(q)):
        raise Unreachable(f"{leg.key} unreachable at local {local.x:.1f} {local.y:.1f} {local.z:.1f}")
    return q


def leg_fk(i, q, pos, rot):
    """World points hip axis, pitch axis, knee, sole centre. Plus the pad axis."""
    leg = RIG[i]
    u = np.array([math.cos(leg.az + q.x), math.sin(leg.az + q.x), 0])
    z = np.array([0, 0, 1.0])
    pitch_pt = leg.hip + u * L.coxa
    knee = pitch_pt + L.femur * (u * math.cos(q.y) + z * math.sin(q.y))
    centre = knee + (L.tibia - R) * (u * math.cos(q.y - q.z) + z * math.sin(q.y - q.z))
    body = np.array([leg.hip, pitch_pt, knee, centre])
    axis = np.array([-u[1], u[0], 0])
    return pos + body @ rot.T, rot @ axis


def pad_low(centre, axis):
    """Lowest point of the finite sole cylinder, mm above the floor."""
    return centre[2] - R * math.sqrt(max(0.0, 1 - axis[2] ** 2)) - L.pad_width / 2 * abs(axis[2])


def arm_fk(side, yaw, pitch):
    """Body-frame points: yaw axis, pitch pivot, wrist, then the 8 mitten corners. Mirrors
    assembly.py: forearm beside the pitch servo, raised arm.raise_deg, mitten claw_width wide x depth
    deep x claw tall ahead of the wrist and rolled inward arm.tilt_deg. Angles are right-hand rotations about
    +Z (yaw) and +X (pitch) as in track-a-cad/sweep.py, so positive pitch lowers the claw."""
    sx = 1 if side == "L" else -1
    y0 = np.array([sx * A.x, A.y, A.z])
    ax = sx * (A.x + cfg["arm_servo"]["overall"] / 2 + L.axial_clearance + L.web / 2)
    pivot = np.array([ax, A.y - A.reach, A.z])
    lift = math.radians(A.raise_deg)
    wrist = pivot + A.forearm * np.array([0, -math.cos(lift), math.sin(lift)])
    t = -sx * math.radians(A.tilt_deg)
    roll = np.array([[math.cos(t), 0, math.sin(t)], [0, 1, 0], [-math.sin(t), 0, math.cos(t)]])
    hw, hh = A.claw_width / 2, A.claw / 2
    corners = [wrist + roll @ [x, y, z] for x in (-hw, hw) for y in (-A.depth, 0) for z in (-hh, hh)]
    cp, sp = math.cos(pitch), math.sin(pitch)
    rx = np.array([[1, 0, 0], [0, cp, -sp], [0, sp, cp]])
    cy, sy = math.cos(yaw), math.sin(yaw)
    rz = np.array([[cy, -sy, 0], [sy, cy, 0], [0, 0, 1]])
    pts = [y0, pivot] + [pivot + rx @ (p - pivot) for p in [wrist, *corners]]
    return [y0 + rz @ (p - y0) for p in pts]


# ---------------------------------------------------------------- gait ---
def smooth_loop(x, n):
    """Periodic Hann smoothing of samples along axis 0, n samples wide."""
    if n < 3:
        return x
    k = np.hanning(n + 2)[1:-1]
    k /= k.sum()
    pad = n // 2
    xp = np.concatenate([x[-pad:], x, x[:pad]])
    return np.stack([np.convolve(xp[:, j], k, "valid") for j in range(x.shape[1])], 1)[: len(x)]


def gait_offsets(gait, direction, stride, lift, frames, smooth):
    """World-frame foot offsets (frames, 6, 3) from firmware step_offset, one stride vector per leg."""
    off = np.zeros((frames, 6, 3))
    for f in range(frames):
        for i, leg in enumerate(RIG):
            d = Triple()
            ok = api.step_offset(gait, i, f / frames, stride * math.cos(direction - leg.az), stride * math.sin(direction - leg.az), lift, ct.byref(d))
            if not ok:
                raise ValueError("step_offset rejected the request")
            c, s = math.cos(leg.az), math.sin(leg.az)
            off[f, i] = [c * d.x - s * d.y, s * d.x + c * d.y, d.z]
    # Round only the planar velocity corners. The lift curve already has zero slope at both ends,
    # and smoothing it would overlap the airborne phases of the two tripod groups.
    flat = np.stack([smooth_loop(off[:, i, :2], smooth) for i in range(6)], 1)
    return np.concatenate([flat, off[:, :, 2:]], axis=2)


def locomotion(name, gait, direction_deg, stride, lift, cycle_s, smooth_s=0.12):
    frames = round(cycle_s * RATE)
    direction = math.radians(direction_deg)
    groups = 2 if gait == 0 else 6
    speed = stride / (cycle_s * (groups - 1) / groups)  # mm/s, keeps stance feet planted
    off = gait_offsets(gait, direction, stride, lift, frames, max(3, round(smooth_s * RATE) | 1))
    heading = np.array([math.cos(direction), math.sin(direction), 0])
    sideways = abs(math.cos(direction)) > 0.5
    body, contacts, arms = [], [], []
    for f in range(frames):
        t = f / RATE
        body.append(dict(pos=heading * speed * t, yaw=0.0, pitch=0.0, roll=0.0))
        contacts.append([RIG[i].neutral + off[f, i] + heading * speed * t for i in range(6)])
        wave = 2 * math.pi * f / frames
        # Arm motion within the CAD-swept range. Sidestepping swings the front legs toward the
        # claws (a CAD mesh check found contact with outward yaw), so those loops yaw inward only.
        cos = math.cos(wave)
        yaw = -SWEEP_ARM_YAW * (0.5 + 0.5 * cos) if sideways else SWEEP_ARM_YAW * cos
        pitch = SWEEP_ARM_PITCH * math.sin(wave)
        arms.append([yaw, pitch, -yaw, pitch * (1 if gait else -1)])
    return dict(name=name, frames=frames, body=body, contacts=contacts, arms=arms, speed=speed, locomotion=True, loop_shift=heading * speed * frames / RATE)


# ---------------------------------------------------------------- dance ---
BEAT_S, BEATS = 0.6, 16  # 100 BPM
CLAW_DELAY = 0.08  # right claw trails the left by two frames at 25 fps, so they never move in unison

# Beat sheet, beats numbered from 1. Keys are (beat, value) and the spline between them gives
# the overshoot and settle. Extra keys at fractional beats are anticipations and clacks.
# Units: height mm, pitch deg nose up, roll deg right side down, slide mm to the robot's right,
# yaw deg anticlockwise from above, claw yaw deg outward, claw pitch deg up.
SHEET = {
    "h": {1: -4, 2: 3, 3: -3, 4: 4, 7: -2, 8: -2, 9: 2, 13: 2, 14: 2, 15: -5, 16: 5},
    "pitch": {2: 2, 9: 3, 10: 1, 15: -4, 16: 3, 9.5: -1, 11.5: -1, 12.5: -1},
    "roll": {4: 3, 5: 4, 6: -4, 7: 4, 8: -4, 11: 2, 12: -2, 16: 4},
    "slide": {4.7: -2, 5: 8, 5.7: 2, 6: -8, 6.7: -2, 7: 8, 7.7: 2, 8: -8},
    "yaw": {5: -3, 6: 3, 11: 8, 12: -8, 13: 6, 14: -6},
    "l_out": {2: 6, 4: 8, 5: -8, 6: 8, 7: -8, 8: 8, 9: -10, 10: 6, 11: -10, 12: -10, 12.3: 2, 12.5: -10, 12.8: 4, 13: 4, 14: 4, 16: 10},
    "l_up": {1: -10, 2: 22, 3: -8, 4: 24, 5: 10, 6: 10, 7: 14, 8: 14, 9: 18, 10: 12, 11: 20, 12: 20, 13: 6, 14: 6, 15: -20, 16: 26},
    "r_out": {3: 6, 4: 8, 5: -8, 6: 8, 7: -8, 8: 8, 9: -10, 10: 6, 11: -10, 12: -10, 12.3: 2, 12.5: -10, 12.8: 4, 13: 4, 14: 4, 16: 10},
    "r_up": {1: -10, 2: -8, 3: 22, 4: 24, 5: 10, 6: 10, 7: 14, 8: 14, 9: 18, 10: 12, 11: 20, 12: 20, 13: 6, 14: 6, 15: -20, 16: 26},
}
TAPS = [(4, 3), (6, 3), (8, 0), (10, 2), (12, 5), (13, 1), (14, 4)]  # (beat, leg index): RF RF LF LR RR LM RM
FACE = [(1, 2, "open"), (2, 9, "happy"), (9, 13, "heart"), (13, 15, "happy"), (15, 16, "squint"), (16, 17, "wink")]
SPARKLES, HEARTS, BLINKS = [8.0, 13.0, 16.0], [9.0, 11.0, 12.0], [1.2]  # beats, 1-based


def sheet_track(name, delay=0.0, sheet=SHEET, beats=BEATS):
    """Monotone cubic through the keys, periodic over the loop: smooth, but never overshoots a key."""
    from scipy.interpolate import PchipInterpolator

    keys = dict(sheet[name])
    for n in range(1, beats + 1):
        keys.setdefault(n, 0.0)
    keys[16.4] = keys[16]  # hold the final pose for about half a beat
    xs = sorted(keys)
    x = np.array([k - 1 for k in xs])
    y = np.array([keys[k] for k in xs])
    x3 = np.concatenate([x - beats, x, x + beats])
    spline = PchipInterpolator(x3, np.tile(y, 3))
    return lambda beat: float(spline((beat - delay) % beats))


def joy_dance():
    """40 beats. Keep the short film's score intact and extend its curtain call."""
    sheet = {name: keys.copy() for name, keys in SHEET.items()}
    taps = TAPS.copy()
    # Four beats per phrase, left and right claws answer one another.
    phrases = [
        # height, pitch, roll, slide, yaw, left lift, right lift, foot
        [(1, 1, 2, 4, -3, 26, 0, 0), (-2, 0, 0, 0, 0, 6, 6, None),
         (1, 1, -2, -4, 3, 0, 26, 3), (3, 2, 0, 0, 0, 24, 24, None)],
        [(0, 0, 3, 6, 0, 18, 4, 1), (-2, 0, -3, -6, 0, 4, 18, 4),
         (0, 0, 3, 6, 0, 22, 6, 1), (-2, 0, -3, -6, 0, 6, 22, 4)],
        [(1, 2, 0, 0, 5, 24, 12, 2), (-3, -2, 0, 0, 0, 4, 4, 1),
         (1, 2, 0, 0, -5, 12, 24, 0), (3, 1, 0, 0, 0, 26, 26, None)],
        [(1, 2, 0, 0, -5, 12, 24, 5), (-3, -2, 0, 0, 0, 4, 4, 4),
         (1, 2, 0, 0, 5, 24, 12, 3), (3, 1, 0, 0, 0, 26, 26, None)],
        [(0, 0, 2, 3, -5, 18, 18, 0), (-2, 1, -2, -3, 5, 6, 6, 3),
         (0, 0, 2, 3, -5, 18, 18, 0), (2, 1, -2, -3, 5, 24, 24, 3)],
        [(0, 0, 0, 0, 0, 16, 16, 1), (-4, -3, 0, 0, 0, -12, -12, 4),
         (4, 3, 0, 0, 0, 28, 28, None), (2, 2, 0, 0, 0, 24, 24, None)],
    ]
    for beat, row in enumerate((r for phrase in phrases for r in phrase), 17):
        for name, value in zip(("h", "pitch", "roll", "slide", "yaw", "l_up", "r_up"), row[:-1]):
            sheet[name][beat] = value
        for side in ("l_out", "r_out"):
            sheet[side][beat] = -10 if beat in (33, 35, 38) else 2
        if row[-1] is not None:
            taps.append((beat, row[-1]))
    clip = dance(beats=40, sheet=sheet, taps=taps)
    clip["name"] = "joy"
    clip["cues"].update(face=FACE + [(17, 25, "happy"), (25, 33, "open"), (33, 38, "heart"),
                                    (38, 39, "squint"), (39, 41, "wink")],
                        sparkles=SPARKLES + [20, 28, 32, 39], hearts=HEARTS + [33, 35, 37])
    return clip


def dance(beat_s=BEAT_S, beats=BEATS, sheet=SHEET, taps=TAPS):
    """By default sixteen beats, soles planted. A spline through the beat sheet drives body and claws, and
    single legs tap one at a time so five feet are always down."""
    frames = round(beats * beat_s * RATE)
    D = math.radians
    t = {k: sheet_track(k, 0, sheet, beats) for k in ("h", "pitch", "roll", "slide", "yaw", "l_out", "l_up")}
    t.update({k: sheet_track(k, CLAW_DELAY, sheet, beats) for k in ("r_out", "r_up")})
    body, contacts, arms = [], [], []
    for f in range(frames):
        b = f / RATE / beat_s
        body.append(dict(pos=np.array([-t["slide"](b), 0.0, t["h"](b)]), yaw=D(t["yaw"](b)), pitch=-D(t["pitch"](b)), roll=-D(t["roll"](b))))
        feet = [r.neutral.copy() for r in RIG]
        for beat, leg_i in taps:  # lifts at the beat, peaks on the "and", lands on the next beat
            u = b - (beat - 1)
            if 0 <= u < 1:
                bump = math.sin(math.pi * u) ** 2
                az = RIG[leg_i].az
                feet[leg_i] = feet[leg_i] + [math.cos(az) * 6 * bump, math.sin(az) * 6 * bump, 9 * bump]
        contacts.append(feet)
        # Outward yaw is capped at 3 degrees: the CAD mesh check found the claws hit the front-leg cheeks beyond that.
        lo, lu, ro, ru = (min(max(t[k](b), -lo_), hi_) for k, lo_, hi_ in (("l_out", 12, 3), ("l_up", 30, 30), ("r_out", 12, 3), ("r_up", 30, 30)))
        arms.append([D(lo), -D(lu), -D(ro), -D(ru)])
    clip = dict(name="dance", frames=frames, body=body, contacts=contacts, arms=arms, speed=0.0, locomotion=False, loop_shift=np.zeros(3))
    clip["cues"] = dict(beat_s=beat_s, face=FACE, sparkles=SPARKLES, hearts=HEARTS, blinks=BLINKS)
    return clip


# ---------------------------------------------------------------- solve + checks ---
def solve_clip(clip):
    """IK every frame, with a second pass that lowers each sole centre until its lowest edge touches."""
    angles, pts, arm_pts, low, lowest, pad_arc = [], [], [], [], [], 0.0
    for f in range(clip["frames"]):
        b = clip["body"][f]
        rot = body_rot(b["yaw"], b["pitch"], b["roll"])
        qs, world = [], []
        for i in range(6):
            want = np.array(clip["contacts"][f][i], float)
            contact = want.copy()
            for _ in range(4):
                q = solve_leg(i, contact, b["pos"], b["yaw"], b["pitch"], b["roll"])
                p, axis = leg_fk(i, q, b["pos"], rot)
                err = pad_low(p[3], axis) - want[2]
                if abs(err) < 1e-9:
                    break
                contact = contact - [0, 0, err]
            low.append(abs(pad_low(p[3], axis) - want[2]))
            if abs(contact[2] - want[2]) > 2:
                raise Unreachable("pad edge correction above 2 mm")
            qs.append(q)
            world.append(p)
            # contact arc on the pad: perpendicular offset of the floor point from the shin axis
            shin = (p[3] - p[2]) / np.linalg.norm(p[3] - p[2])
            pad_arc = max(pad_arc, R * math.sqrt(max(0.0, 1 - shin[2] ** 2)))
        angles.append(qs)
        pts.append(world)
        yaw_l, pitch_l, yaw_r, pitch_r = clip["arms"][f]
        arm_pts.append([[b["pos"] + rot @ p for p in arm_fk("L", yaw_l, pitch_l)], [b["pos"] + rot @ p for p in arm_fk("R", yaw_r, pitch_r)]])
    clip.update(q=angles, world=pts, arm_world=arm_pts, pad_arc=pad_arc, pad_err=max(low))
    return clip


def channels(clip):
    frames = []
    for f in range(clip["frames"]):
        qs = (Triple * 6)(*clip["q"][f])
        arms = (ct.c_double * 4)(*clip["arms"][f])
        out_ch = (ct.c_double * 22)()
        api.map_angles(ct.byref(qs), ct.byref(arms), ct.byref(out_ch))
        frames.append(list(out_ch))
    return np.array(frames)


def seg_dist(p1, q1, p2, q2):
    """Closest distance between two segments (Ericson, Real-Time Collision Detection 5.1.9)."""
    d1, d2, r = q1 - p1, q2 - p2, p1 - p2
    a, e, f = d1 @ d1, d2 @ d2, d2 @ r
    if a < 1e-12 and e < 1e-12:
        return float(np.linalg.norm(r))
    if a < 1e-12:
        s, t = 0.0, np.clip(f / e, 0, 1)
    else:
        c = d1 @ r
        if e < 1e-12:
            s, t = np.clip(-c / a, 0, 1), 0.0
        else:
            b = d1 @ d2
            den = a * e - b * b
            s = np.clip((b * f - c * e) / den, 0, 1) if den > 1e-12 else 0.0
            t = (b * s + f) / e
            if t < 0:
                t, s = 0.0, np.clip(-c / a, 0, 1)
            elif t > 1:
                t, s = 1.0, np.clip((b - c) / a, 0, 1)
    return float(np.linalg.norm(p1 + d1 * s - (p2 + d2 * t)))


def clearance(clip):
    """Smallest gap between link capsules of different legs and arms: a screen, not a CAD check.
    Legs use a 5 mm radius. Forearms use 5 mm and each mitten is a 10 mm sphere at its centre."""
    worst, where = math.inf, ""
    for f in range(0, clip["frames"], 2):
        links = []
        for i in range(6):
            p = clip["world"][f][i]
            links += [(RIG[i].key, p[0], p[1], CAPSULE_R), (RIG[i].key, p[1], p[2], CAPSULE_R), (RIG[i].key, p[2], p[3], CAPSULE_R)]
        for side, p in zip("LR", clip["arm_world"][f]):
            mid = np.mean(p[3:], axis=0)
            links += [(side + "arm", p[1], p[2], CAPSULE_R), (side + "claw", mid, mid, 10.0)]
        for a in range(len(links)):
            for b in range(a + 1, len(links)):
                if links[a][0][0] == links[b][0][0] and links[a][0][1:] == links[b][0][1:] == "arm":
                    continue
                if links[a][0] == links[b][0] or {links[a][0][1:], links[b][0][1:]} == {"arm", "claw"} and links[a][0][0] == links[b][0][0]:
                    continue
                gap = seg_dist(links[a][1], links[a][2], links[b][1], links[b][2]) - links[a][3] - links[b][3]
                if gap < worst:
                    worst, where = gap, f"{links[a][0]}/{links[b][0]}"
    return worst, where


def analyse(clip):
    n = clip["frames"]
    ch = channels(clip)
    deg = np.degrees(ch)
    wrap = np.diff(np.vstack([ch, ch[:1]]), axis=0)
    rate = np.degrees(np.abs(wrap)) * RATE
    speed_by = {"yaw": rate[:, [0, 2, 4, 6, 8, 10]].max(), "hip": rate[:, [1, 3, 5, 7, 9, 11]].max(), "knee": rate[:, 16:22].max(), "arm": rate[:, 12:16].max()}
    support = []
    margin = math.inf
    share = hip_kgf = 0.0
    slip = 0.0
    for f in range(n):
        b = clip["body"][f]
        rot = body_rot(b["yaw"], b["pitch"], b["roll"])
        com = (b["pos"] + rot @ [0, 0, COM_Z])[:2]
        down = [i for i in range(6) if clip["contacts"][f][i][2] < TOUCH]
        support.append(len(down))
        pts = np.array([clip["contacts"][f][i][:2] for i in down])
        if len(down) < 3:
            raise ValueError("fewer than three feet down")
        hull = ConvexHull(pts)
        margin = min(margin, float(-(hull.equations @ [*com, 1]).max()))
        A_ = np.vstack([np.ones(len(down)), (pts - com).T])
        forces = np.linalg.lstsq(A_, [1, 0, 0], rcond=None)[0]
        if forces.min() < -1e-6:
            raise ValueError("support infeasible")
        levers = [np.linalg.norm((clip["world"][f][i][3] - clip["world"][f][i][1])[:2]) for i in down]
        share = max(share, float(forces.max()))
        hip_kgf = max(hip_kgf, float((forces * levers).max()) * MASS_G / 10000)
    for i in range(6):  # stance drift: world contact movement while planted
        z = np.array([clip["contacts"][f][i][2] for f in range(n)])
        pos = np.array([clip["contacts"][f][i][:2] for f in range(n)])
        for f in range(n):
            g = (f + 1) % n
            if z[f] < TOUCH and z[g] < TOUCH:
                step = np.linalg.norm(pos[g] - pos[f] + clip["loop_shift"][:2] * (g == 0))
                slip = max(slip, step)
    gap, pair = clearance(clip)
    swing = [[int(clip["contacts"][f][i][2] > TOUCH) for f in range(n)] for i in range(6)]
    rng = {
        "yaw": [round(float(deg[:, 0:12:2].min()), 1), round(float(deg[:, 0:12:2].max()), 1)],
        "hip": [round(float(deg[:, 1:12:2].min()), 1), round(float(deg[:, 1:12:2].max()), 1)],
        "knee": [round(float(deg[:, 16:22].min()), 1), round(float(deg[:, 16:22].max()), 1)],
        "arm_yaw": [round(float(deg[:, [12, 14]].min()), 1), round(float(deg[:, [12, 14]].max()), 1)],
        "arm_pitch": [round(float(deg[:, [13, 15]].min()), 1), round(float(deg[:, [13, 15]].max()), 1)],
    }
    peak = max(speed_by.values())
    arm_ok = rng["arm_yaw"][1] <= math.degrees(SWEEP_ARM_YAW) + 1e-6 and rng["arm_yaw"][0] >= -math.degrees(SWEEP_ARM_YAW) - 1e-6 and max(abs(v) for v in rng["arm_pitch"]) <= math.degrees(SWEEP_ARM_PITCH) + 1e-6
    clip["report"] = dict(
        frames=n,
        seconds=n / RATE,
        speed_mm_s=round(clip["speed"], 1),
        joint_range_deg=rng,
        peak_joint_deg_s={k: round(float(v), 1) for k, v in speed_by.items()},
        peak_vs_unloaded_rating=round(peak / SERVO_DEG_S, 2),
        min_feet_down=min(support),
        static_margin_mm=round(margin, 1),
        max_foot_share=round(share, 3),
        hip_kgf_cm=round(hip_kgf, 3),
        hip_vs_stall=round(hip_kgf / STALL_KGF_CM, 2),
        hip_factored_vs_stall=round(hip_kgf * LOAD_FACTOR / STALL_KGF_CM, 2),
        stance_drift_mm_per_frame=round(slip, 4),
        pad_contact_offset_mm=round(clip["pad_arc"], 2),
        pad_limit_mm=L.pad_width / 2,
        pad_height_error_mm=round(clip["pad_err"], 4),
        capsule_gap_mm=round(gap, 1),
        capsule_pair=pair,
        arms_inside_cad_sweep=bool(arm_ok),
    )
    clip["channels"] = ch
    clip["swing"] = swing
    return clip


CLIPS = [
    # name, gait (0 tripod 1 wave), travel direction in world degrees (-Y is front), stride, lift, cycle seconds
    ("walk_forward_wave", 1, -90, 24, 10, 5.0),
    ("walk_forward_tripod", 0, -90, 24, 10, 2.0),
    ("crab_left_wave", 1, 0, 24, 10, 5.0),
    ("crab_left_tripod", 0, 0, 24, 10, 2.0),
]


def build():
    clips = [solve_clip(locomotion(*c)) for c in CLIPS] + [solve_clip(dance())]
    return [analyse(c) for c in clips]


INFO = {
    "walk_forward_wave": ("Walk forward · wave", "Walk forward, one foot at a time",
        "Bring-up gait. Swing order LF, RM, LR, RF, LM, RR with five feet always down, so a single stalled leg cannot topple the body. 24 mm stride, 10 mm lift.",
        ["Slowest and gentlest on the hips. Use this first on the instrumented fixture.", "Claws bob 8° yaw and 15° pitch, the range the CAD sweep already covers."]),
    "walk_forward_tripod": ("Walk forward · tripod", "Walk forward, alternating tripods",
        "LF, LR, RM swing while LM, RF, RR carry the body, then swap. Same 24 mm stride and 10 mm lift in a 2 s loop, four times the speed of wave.",
        ["Only three feet down. The hip load is higher, so release it after the wave loop is measured.", "Touchdown scuffs: the firmware swing ends with zero speed relative to the body, so the foot still moves with the body for a few frames."]),
    "crab_left_wave": ("Crab walk · wave", "Sideways to the robot's left, one foot at a time",
        "The signature gait. The body slides along +X. Middle legs push radially in and out, front and rear legs blend radial and tangential motion because of the 59° fan.",
        ["Right is the same loop with direction 180°: edit CLIPS.", "Sole contact offset is the tightest limit here: stride above about 28 mm leaves the R10 pad arc."]),
    "crab_left_tripod": ("Crab walk · tripod", "Sideways to the robot's left, alternating tripods",
        "Same sidestep as the wave loop in a 2 s cycle.",
        ["Highest hip load of the five loops. Measure on one leg before enabling."]),
    "dance": ("Small crab dance", "Sixteen beats at 100 BPM, four figures",
        "Soles stay planted. A spline through a beat sheet moves the body over them while the claws play, with anticipation, overshoot and a held final pose.",
        ["Beats 1-4 Hello bob: crouch and rise, claws raise one at a time, front-right foot taps.", "Beats 5-8 Sideways shimmy: body slides ±8 mm and rolls ±4° with the claws swinging against it.", "Beats 9-12 Clack and wiggle: claws snap in, body yaws ±8°, rear feet tap. The mittens sit 60 mm apart, so the clack is a nudge.", "Beats 13-16 Ripple and button: middle feet drum, wind-up crouch, then rise into the final pose with claws up and a held wink.", "Claws reach 30° pitch and snap 12° inward but turn out at most 3°. The CAD check covers them."]),
}


def pack(clip, every=1):
    rows = []
    for f in range(0, clip["frames"], every):
        b = clip["body"][f]
        rows.append(
            dict(
                pos=[round(float(v), 2) for v in b["pos"]],
                rot=[round(float(v), 4) for v in body_rot(b["yaw"], b["pitch"], b["roll"]).ravel()],
                legs=[[round(float(v), 2) for v in p.ravel()] for p in clip["world"][f]],
                arms=[[round(float(v), 2) for v in np.ravel(p)] for p in clip["arm_world"][f]],
                swing=[clip["swing"][i][f] for i in range(6)],
                q=[round(float(v), 4) for v in clip["channels"][f]],
            )
        )
    return rows


def turn(point, axis, rad):
    """Rigid rotation of rad about an axis through point, as a 4x4 (same as sweep.turn)."""
    k = np.asarray(axis, float)
    k = k / np.linalg.norm(k)
    kx = np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]])
    rot = np.eye(3) + math.sin(rad) * kx + (1 - math.cos(rad)) * kx @ kx
    m = np.eye(4)
    m[:3, :3] = rot
    m[:3, 3] = np.asarray(point, float) - rot @ point
    return m


def link_matrices(clip, f):
    """World 4x4 for every rigid CAD link group at frame f: body pose times the sweep.py chains."""
    b = clip["body"][f]
    body = np.eye(4)
    body[:3, :3] = body_rot(b["yaw"], b["pitch"], b["roll"])
    body[:3, 3] = b["pos"]
    mats = {"body": body}
    for i, leg in enumerate(RIG):
        q = clip["q"][f][i]
        radial = np.array([math.cos(leg.az), math.sin(leg.az), 0])
        axis = [-radial[1], radial[0], 0]
        pitch_pt = leg.hip + radial * L.coxa
        knee = pitch_pt + radial * L.femur
        yaw = turn(leg.hip, [0, 0, 1], q.x)
        thigh = yaw @ turn(pitch_pt, axis, -q.y)
        shin = thigh @ turn(knee, axis, q.z - math.pi / 2)
        for name, m in (("yaw", yaw), ("thigh", thigh), ("shin", shin)):
            mats[leg.key + name] = body @ m
    yaw_l, pitch_l, yaw_r, pitch_r = clip["arms"][f]
    for side, sign, yw, pt in (("L", 1, yaw_l, pitch_l), ("R", -1, yaw_r, pitch_r)):
        yaw = turn([sign * A.x, A.y, A.z], [0, 0, 1], yw)
        mats[side + "yaw"] = body @ yaw
        mats[side + "claw"] = body @ yaw @ turn([sign * A.x, A.y - A.reach, A.z], [1, 0, 0], pt)
    return mats


def export_blender(clips):
    """Per-frame link matrices for track-b-sim/animations_blender.py. Row-major, millimetres."""
    data = {"rate": RATE, "clips": {}}
    for c in clips:
        names = list(link_matrices(c, 0))
        frames = [[round(float(v), 5) for name in names for v in link_matrices(c, f)[name].ravel()] for f in range(c["frames"])]
        data["clips"][c["name"]] = dict(groups=names, frames=frames, loop_shift=[float(v) for v in c["loop_shift"]], locomotion=c["locomotion"], cues=c.get("cues"))
    (out / "blender_motion.json").write_text(json.dumps(data, separators=(",", ":")))


def cad_result(clip, sweep_report):
    """Per-clip summary of the last animations_cad.py run, or None if it has not run."""
    if not sweep_report:
        return None
    hits = [k for k, v in sweep_report.get("first_hits", {}).items() if v and v[0] == clip["name"]]
    return dict(clear=not hits and not sweep_report.get("error"), hits=len(hits), poses=-(-clip["frames"] // CAD_STEP), error=sweep_report.get("error"))


def main():
    out.mkdir(parents=True, exist_ok=True)
    clips = build()
    sweep_file = out / "animations_sweep.json"
    sweep_report = json.loads(sweep_file.read_text()) if sweep_file.exists() else None
    data = {
        "rate": RATE,
        "legs": list(legs),
        "dims": dict(belly=[cfg["body"]["x"], cfg["body"]["y"], cfg["body"]["floor"]], canopy=[cfg["body"]["cap_x"], cfg["body"]["cap_y"], 53, 86], sole_radius=R, pad_width=L.pad_width, stall_kgf_cm=STALL_KGF_CM),
        "start": sys.argv[1] if len(sys.argv) > 1 else None,
        "clips": {},
    }
    for c in clips:
        label, title, blurb, notes = INFO[c["name"]]
        data["clips"][c["name"]] = dict(label=label, title=title, blurb=blurb, notes=notes, locomotion=c["locomotion"], shift=[round(float(v), 3) for v in c["loop_shift"]], cad=cad_result(c, sweep_report), report=c["report"], frames=pack(c))
    channel_order = "slots 0-11 yaw,hip per leg LF LM LR RF RM RR; 12-15 L arm yaw,pitch R arm yaw,pitch; 16-21 knees"
    (out / "animations.json").write_text(json.dumps({"rate": RATE, "channel_order": channel_order, "units": "radians", "clips": {c["name"]: dict(report=c["report"], frames=c["channels"].round(5).tolist()) for c in clips}}) + "\n")
    export_blender(clips)
    template = (Path(__file__).parent / "animations_viewer.html").read_text()
    (out / "Animations.html").write_text(template.replace("/*DATA*/null", json.dumps(data, separators=(",", ":"))))
    for c in clips:
        print(c["name"], json.dumps(c["report"]))


if __name__ == "__main__":
    main()
