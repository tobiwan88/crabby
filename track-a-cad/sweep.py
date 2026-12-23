"""Sample the assembled CAD using firmware gait and IK. Distances in mm."""

import ctypes as ct
import itertools
import json
import math
import subprocess
import tempfile
from pathlib import Path

import fcl
import numpy as np
from scipy.spatial.transform import Rotation

IDENTITY = np.eye(4)
legs = ("LF", "LM", "LR", "RF", "RM", "RR")


class Triple(ct.Structure):
    _fields_ = [(k, ct.c_double) for k in "xyz"]


def firmware():
    src = Path(__file__).resolve().parents[1] / "track-c-hw-fw/motion/motion.c"
    with tempfile.TemporaryDirectory() as tmp:
        lib = Path(tmp) / "motion.so"
        cmd = ["cc", "-std=c11", "-shared", "-fPIC", str(src), "-lm", "-o", str(lib)]
        build = subprocess.run(cmd, capture_output=True)
        if build.returncode:
            sdks = sorted(
                Path("/Library/Developer/CommandLineTools/SDKs").glob(
                    "MacOSX2[0-6]*.sdk"
                )
            )
            if not sdks or b"tapi error" not in build.stderr:
                raise RuntimeError(build.stderr.decode())
            subprocess.run([*cmd, "-isysroot", str(sdks[-1])], check=True)
        api = ct.CDLL(str(lib))
    api.step_offset.argtypes = [ct.c_int] * 2 + [ct.c_double] * 4 + [ct.POINTER(Triple)]
    api.sole_ik.argtypes = [Triple, Triple, ct.c_double, ct.POINTER(Triple)]
    api.step_offset.restype = api.sole_ik.restype = ct.c_bool
    return api


def turn(point, axis, rad):
    m = np.eye(4)
    m[:3, :3] = Rotation.from_rotvec(np.array(axis) * rad).as_matrix()
    m[:3, 3] = point - m[:3, :3] @ point
    return m


def group(n):
    if n[:2] in legs and n[2:3] == "_":
        k, part = n[:2], n[3:]
        if part in ("ServoYaw", "Pedestal", "Rail", "Riser"):
            return "body"
        if part in ("Bridge", "ServoHip", "PinHip", "HornYaw", "Hanger"):
            return k + "yaw"
        if part.startswith(("Blade", "Cuff", "Foot", "ServoKnee", "PinKnee")):
            return k + "shin"
        return k + "thigh"
    if n[0] in "LR":
        if n[1:] in ("ServoPitch", "Shoulder", "HornYaw", "Hanger"):
            return n[0] + "yaw"
        if n[1:] in ("Arm", "Claw", "HornPitch"):
            return n[0] + "claw"
    return "body"


def poses(api, l, a, sweep):
    links = Triple(l.coxa, l.femur, l.tibia)
    if sweep["frames"] < 1:
        raise ValueError("Empty sweep")
    for gait, direction in itertools.product(range(2), (0, math.pi / 2)):
        for frame in range(sweep["frames"]):
            phase = frame / sweep["frames"]
            pose = {"body": IDENTITY}
            for i, k in enumerate(legs):
                sign = 1 if k[0] == "L" else -1
                row = i % 3 - 1
                az = math.radians((0 if sign == 1 else 180) + sign * row * l.fan_deg)
                radial = np.array([math.cos(az), math.sin(az), 0])
                axis = [-radial[1], radial[0], 0]
                origin = np.array(
                    [sign * (l.front_x if row else l.mid), row * l.front_y, l.tibia]
                )
                hip = origin + radial * l.coxa
                knee = hip + radial * l.femur
                d, q = Triple(), Triple()
                if not api.step_offset(
                    gait,
                    i,
                    phase,
                    sweep["stride"] * math.cos(direction - az),
                    sweep["stride"] * math.sin(direction - az),
                    sweep["lift"],
                    ct.byref(d),
                ):
                    raise ValueError("Invalid gait")
                target = Triple(l.coxa + l.femur + d.x, d.y, -l.tibia + d.z)
                if not api.sole_ik(links, target, l.sole_radius, ct.byref(q)):
                    raise ValueError((k, phase, "unreachable"))
                pose[k + "yaw"] = turn(origin, [0, 0, 1], q.x)
                pose[k + "thigh"] = pose[k + "yaw"] @ turn(hip, axis, -q.y)
                pose[k + "shin"] = pose[k + "thigh"] @ turn(
                    knee, axis, q.z - math.pi / 2
                )
                foot = pose[k + "shin"] @ [*knee[:2], l.sole_radius, 1]
                foot[2] -= l.sole_radius
                if abs(l.sole_radius * math.cos(q.y - q.z)) >= l.pad_width / 2:
                    raise ValueError("Contact leaves the sole arc")
                expected = knee[:2] + np.array(
                    [math.cos(direction), math.sin(direction)]
                ) * (d.x * math.cos(direction - az) + d.y * math.sin(direction - az))
                if np.linalg.norm(foot[:3] - [*expected, d.z]) > 1e-6:
                    raise ValueError("CAD and IK disagree")
            for side, sign in (("L", 1), ("R", -1)):
                wave = 2 * math.pi * phase
                yaw = sign * math.radians(sweep["arm_yaw_deg"]) * math.cos(wave)
                pitch = (
                    math.radians(sweep["arm_pitch_deg"])
                    * math.sin(wave)
                    * (1 if gait else sign)
                )
                pose[side + "yaw"] = turn([sign * a.x, a.y, a.z], [0, 0, 1], yaw)
                pose[side + "claw"] = pose[side + "yaw"] @ turn(
                    [sign * a.x, a.y - a.reach, a.z], [1, 0, 0], pitch
                )
            yield (
                (
                    "tripod" if not gait else "wave",
                    round(math.degrees(direction)),
                    frame,
                ),
                pose,
            )

    # All four arm axes at independent extrema, feet in neutral.
    for index, limits in enumerate(itertools.product((-1, 1), repeat=4)):
        pose = {name: IDENTITY for name in pose}
        for j, (side, sign) in enumerate((("L", 1), ("R", -1))):
            yaw = limits[2 * j] * math.radians(sweep["arm_yaw_deg"])
            pitch = limits[2 * j + 1] * math.radians(sweep["arm_pitch_deg"])
            pose[side + "yaw"] = turn([sign * a.x, a.y, a.z], [0, 0, 1], yaw)
            pose[side + "claw"] = pose[side + "yaw"] @ turn(
                [sign * a.x, a.y - a.reach, a.z], [1, 0, 0], pitch
            )
        yield ("arm_limits", 0, index), pose


def check(parts, cfg, l, a, out):
    names = list(parts)
    groups = [group(n) for n in names]
    meshes, centers, radii, feet = [], [], [], {}
    for i, (name, solid) in enumerate(parts.items()):
        vertices, faces = (
            solid.tessellate(0.002, 0.025)
            if name.endswith("_Foot")
            else solid.tessellate(0.02, 0.12)
        )
        v = np.array([p.toTuple() for p in vertices])
        if name.endswith("_Foot"):
            feet[i] = v
        mesh = fcl.BVHModel()
        mesh.beginModel(len(faces), len(v))
        mesh.addSubModel(v, np.asarray(faces, dtype=np.int32))
        mesh.endModel()
        meshes.append(fcl.CollisionObject(mesh))
        centers.append((v.max(0) + v.min(0)) / 2)
        radii.append(np.ptp(v, axis=0) / 2)
    from harness import clearance

    conflicts = clearance(out, names, meshes, np.asarray(centers), np.asarray(radii))
    left, right = np.array(
        [
            (i, j)
            for i, j in itertools.combinations(range(len(names)), 2)
            if groups[i] != groups[j]
        ]
    ).T
    hits, nearest = {}, {}
    floor = math.inf
    worst_pad_error = 0
    leads = {
        r["from"]: r
        for r in json.loads((out / "harness.json").read_text())
        if "Servo" in r["from"]
    }
    travel = {name: 0.0 for name in leads}
    count = 0
    for desc, pose in poses(firmware(), l, a, cfg["sweep"]):
        count += 1
        for name, lead in leads.items():
            first = np.array([*lead["points_mm"][0], 1])
            travel[name] = max(
                travel[name], float(np.linalg.norm(pose[group(name)] @ first - first))
            )
        matrices = np.stack([pose[g] for g in groups])
        rot = matrices[:, :3, :3]
        center = np.einsum("ijk,ik->ij", rot, centers) + matrices[:, :3, 3]
        radius = np.einsum("ijk,ik->ij", abs(rot), radii)
        for i, v in feet.items():
            lowest = float((v @ rot[i, 2] + matrices[i, 2, 3]).min())
            floor = min(floor, lowest)
            # Compare the actual sole to the IK floor target through the full step.
            k = names[i][:2]
            row = legs.index(k) % 3 - 1
            sign = 1 if k[0] == "L" else -1
            az = math.radians((0 if sign == 1 else 180) + sign * row * l.fan_deg)
            neutral = [
                sign * (l.front_x if row else l.mid)
                + (l.coxa + l.femur) * math.cos(az),
                row * l.front_y + (l.coxa + l.femur) * math.sin(az),
                l.sole_radius,
                1,
            ]
            worst_pad_error = max(
                worst_pad_error,
                abs(lowest + l.sole_radius - float(matrices[i, 2] @ neutral)),
            )
        gaps = abs(center[left] - center[right]) - radius[left] - radius[right]
        near = np.flatnonzero(gaps.max(1) < 1)
        for i in np.unique(np.r_[left[near], right[near]]):
            meshes[i].setTransform(fcl.Transform(rot[i], matrices[i, :3, 3]))
        for ix in near:
            i, j = left[ix], right[ix]
            dist = fcl.distance(
                meshes[i], meshes[j], fcl.DistanceRequest(), fcl.DistanceResult()
            )
            pair = names[i] + " / " + names[j]
            if dist <= 1e-6:
                hits.setdefault(pair, desc)
            if dist < 1 and (pair not in nearest or dist < nearest[pair][0]):
                nearest[pair] = (round(dist, 5), desc)
    lead_budget = {
        name: round(lead["remaining_after_reserve_mm"] - travel[name], 2)
        for name, lead in leads.items()
    }
    result = dict(
        servo_lead_remaining_mm_after_motion_and_reserve=lead_budget,
        settings=cfg["sweep"],
        poses=count,
        first_hits=hits,
        max_pad_error_mm=round(worst_pad_error, 5),
        min_pad_z_mm=round(floor, 4),
        pairs_under_1mm=nearest,
    )
    (out / "sweep.json").write_text(json.dumps(result, indent=2) + "\n")
    print(
        count,
        "poses, minimum pad Z",
        round(floor, 4),
        "mm,",
        len(hits),
        "colliding pairs",
    )
    if worst_pad_error > 0.02:
        raise RuntimeError(f"Sole height error {worst_pad_error} mm")
    if hits or conflicts or len(leads) != 22 or min(lead_budget.values()) < 0:
        raise RuntimeError((hits, conflicts, lead_budget))
