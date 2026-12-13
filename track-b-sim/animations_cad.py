"""Run the animation poses through the CAD mesh collision check in track-a-cad/sweep.py.

Slow: it rebuilds the assembly, then checks every STEP-th frame of every clip. The default
sweep report is restored afterwards. Writes track-a-cad/out/animations_sweep.json.
Run with .venv/bin/python. No actuator commands.
"""

import json
import math
import sys
from pathlib import Path

import numpy as np

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / "track-a-cad"))
sys.path.insert(0, str(root / "track-b-sim"))

import animations  # noqa: E402

STEP = animations.CAD_STEP
import sweep  # noqa: E402

clips = [animations.analyse(animations.solve_clip(animations.joy_dance()))] if "--joy" in sys.argv else animations.build()
IDENTITY = np.eye(4)


def poses(api, l, a, settings):
    for clip in clips:
        for f in range(0, clip["frames"], STEP):
            pose = {"body": IDENTITY}
            for i, k in enumerate(sweep.legs):
                sign = 1 if k[0] == "L" else -1
                row = i % 3 - 1
                az = math.radians((0 if sign == 1 else 180) + sign * row * l.fan_deg)
                radial = np.array([math.cos(az), math.sin(az), 0])
                axis = [-radial[1], radial[0], 0]
                origin = np.array([sign * (l.front_x if row else l.mid), row * l.front_y, l.tibia])
                hip = origin + radial * l.coxa
                knee = hip + radial * l.femur
                q = clip["q"][f][i]
                pose[k + "yaw"] = sweep.turn(origin, [0, 0, 1], q.x)
                pose[k + "thigh"] = pose[k + "yaw"] @ sweep.turn(hip, axis, -q.y)
                pose[k + "shin"] = pose[k + "thigh"] @ sweep.turn(knee, axis, q.z - math.pi / 2)
            yaw_l, pitch_l, yaw_r, pitch_r = clip["arms"][f]
            for side, sign, yaw, pitch in (("L", 1, yaw_l, pitch_l), ("R", -1, yaw_r, pitch_r)):
                pose[side + "yaw"] = sweep.turn([sign * a.x, a.y, a.z], [0, 0, 1], yaw)
                pose[side + "claw"] = pose[side + "yaw"] @ sweep.turn([sign * a.x, a.y - a.reach, a.z], [1, 0, 0], pitch)
            yield (clip["name"], 0, f), pose


sweep.poses = poses
report = root / "track-a-cad/out/sweep.json"
saved = report.read_text() if report.exists() else None
error = None
try:
    import assembly  # noqa: E402,F401  builds the parts, may take minutes

    sweep.check(assembly.parts, assembly.cfg, assembly.l, assembly.a, assembly.out)
except Exception as e:  # keep the report even when a check raised
    error = repr(e)[:2000]
finally:
    result = json.loads(report.read_text()) if report.exists() else {}
    result["error"] = error
    (report.with_name("joy_sweep.json" if "--joy" in sys.argv else "animations_sweep.json")).write_text(json.dumps(result, indent=2) + "\n")
    if saved is not None:
        report.write_text(saved)
print("error:", error)
print("hits:", result.get("first_hits"))
