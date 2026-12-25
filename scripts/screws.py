"""Where every screw sits, in CAD millimetres. Shared by dfma.py (tool access) and lego_crabby.py.

Each entry is (head seat, direction from the seat out to the driver).
"""

import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "track-a-cad"))
from keys import stack  # noqa: E402

X, Y, Z = (1, 0, 0), (0, 1, 0), (0, 0, 1)
SIDES = (-1, 1)


def positions(cfg):
    leg, arm, asv, face, board = (cfg[k] for k in ("leg", "arm", "arm_servo", "face", "board"))
    wrist = arm["wrist"]
    angle = math.radians(arm["raise_deg"])
    wrist_y = arm["y"] - arm["reach"] - arm["forearm"] * math.cos(angle)
    wrist_z = arm["z"] + arm["forearm"] * math.sin(angle)
    st = stack(cfg)
    forearm_x = st.forearm_x
    seat_x = forearm_x + arm["web"] / 2 + wrist["gap"] + wrist["wall"]
    arm_ear_z = st.arm_floor_z + asv["seat_z"] + asv["ear_t_est"]
    yaw = [(s * (leg["front_x"] if r else leg["mid"]), r * leg["front_y"], r, s) for s in SIDES for r in (-1, 0, 1)]
    yaw_ears = []
    for x, y, row, side in yaw:
        a = math.radians(row * leg["fan_deg"])
        for t in SIDES:
            u = -5.5 + t * 11.85
            yaw_ears.append(((x + side * u * math.cos(a), y + u * math.sin(a), 38.55), Z))
    return {
        "knee_ear": [((94, 3.425, 16.1), Y)],
        "blade": [((96, 11.625, 4), Y)],
        "hip_ear": [((67, 2.7, 39.35), Y)],
        "tie": [((80.5, 15.7, 33), Y)],
        "yaw_ears": yaw_ears,
        "arm_ears": [((s * 13.5, -32.93 + t * 10.975, arm_ear_z), Z) for s in SIDES for t in SIDES],
        "yaw_horn": [((x, y, 53.35), Z) for x, y, _, _ in yaw],
        "shoulder_horn": [((s * arm["x"], arm["y"], 51.35), Z) for s in SIDES],
        "pitch_ear": [((s * 15.675, -53, 42.905), (s, 0, 0)) for s in SIDES],
        "forearm": [((s * (forearm_x + arm["web"] / 2), arm["y"] - arm["reach"], arm["z"]), (s, 0, 0)) for s in SIDES],
        "wrist": [((s * seat_x, wrist_y - wrist["screw_back"], wrist_z), (s, 0, 0)) for s in SIDES],
        "bezel": [((s * 16, -37.11, 68), Y) for s in SIDES],
        "face": [((x, face["face_y"] + face["board"][1], z), Y) for x, z in face["screws"]],
        "deck": [
            ((s * (board["x"] / 2 - board["inset"]), board["dy"] + t * (board["y"] / 2 - board["inset"]), 51.6), (0, 0, -1))
            for s in SIDES
            for t in SIDES
        ],
    }
