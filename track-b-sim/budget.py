"""Mass ledger and quasi-static vertical reaction screen. No actuator commands."""

import ctypes as ct
import json
import math
import sys
from pathlib import Path
from types import SimpleNamespace
import numpy as np

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / "track-a-cad"))
from sweep import firmware, legs, Triple

out = root / "track-a-cad/out"
c = json.loads((root / "config/crabby.json").read_text())
l, h, s, b, w = [
    SimpleNamespace(**c[k]) for k in ("leg", "hardware", "afrc", "pack", "sweep")
]


def printed_mass(volumes):
    """Grams per printed part: sliced where plates.py has seen this geometry, else volume x 1.10."""
    path = out / "P1S/slices.json"
    sliced, grams = {}, {}
    for plate in json.loads(path.read_text()) if path.exists() else []:
        for name, value in plate["net_g"].items():
            sliced[name] = value, plate["volume_mm3"][name] / 1000
    for name, volume in volumes.items():
        value, seen = sliced.get(name, (0, 0))
        fresh = abs(seen / volume - 1) < 0.01  # the mesh is faceted
        grams[name] = (value, "sliced") if fresh else (volume * 1.10, "volume")
    return grams


printed = printed_mass(json.loads((out / "polymer_cm3.json").read_text()))
by_source = {
    source: [g for g, s_ in printed.values() if s_ == source] for source in ("sliced", "volume")
}
mass = {
    f"printed parts, sliced PETG and PLA ({len(by_source['sliced'])} parts)": sum(by_source["sliced"]),
    f"printed parts, volume at 1.10 g/cm3 ({len(by_source['volume'])} parts)": sum(by_source["volume"]),
    "12 hip and yaw drives (D1708MG)": 12 * s.mass_g,
    "6 knee drives (BMS-101DMG)": 6 * c["knee_servo"]["mass_g"],
    "4 arm drives (EMAX ES9251 II)": 4 * c["arm_servo"]["mass_g"],
    "22 leads and JR plugs (estimated)": 22 * h.lead_mass_est_g,
    "22 horns and screws (estimated)": 22 * h.horn_mass_est_g,
    "board with headers (estimated)": 21,
    b.model: b.mass_g,
    "protection, padding and temperature harness (estimated)": 6,
    "display WEO012864D slide-in (no carrier)": 3,
    "Faceboard PCB, VL53L8CX, parts and 6-pin cable (estimated)": c["face"]["mass_g"],
    "2 antenna LEDs, resistors and 30 AWG wire (estimated)": 0.8,
    "screws, lens and other fixings (estimated)": 8,
}
total = sum(mass.values())
api = firmware()
links = Triple(l.coxa, l.femur, l.tibia)
results = {}
for gait, style in enumerate(("tripod", "wave")):
    share = hip = knee = rate = 0.0
    for direction in (0, math.pi / 2):
        history = []
        for i in range(w.frames):
            stance = []
            joints = []
            for j, key in enumerate(legs):
                sign = 1 if key[0] == "L" else -1
                row = j % 3 - 1
                theta = math.radians((0 if sign == 1 else 180) + sign * row * l.fan_deg)
                d, q = Triple(), Triple()
                # Half-frame sampling avoids the instantaneous foot exchanges.
                if not api.step_offset(
                    gait,
                    j,
                    (i + 0.5) / w.frames,
                    w.stride * math.cos(direction - theta),
                    w.stride * math.sin(direction - theta),
                    w.lift,
                    ct.byref(d),
                ):
                    raise ValueError("Gait failed")
                x, y = l.coxa + l.femur + d.x, d.y
                if not api.sole_ik(
                    links, Triple(x, y, d.z - l.tibia), l.sole_radius, ct.byref(q)
                ):
                    raise ValueError("Unreachable")
                joints.append([q.x, q.y, q.z])
                if d.z > 0:
                    continue
                rx = (
                    sign * (l.front_x if row else l.mid)
                    + x * math.cos(theta)
                    - y * math.sin(theta)
                )
                ry = row * l.front_y + x * math.sin(theta) + y * math.cos(theta)
                lever = math.hypot(x, y) - l.coxa
                stance.append((rx, ry, lever, abs(lever - l.femur * math.cos(q.y))))
            history.append(joints)
            feet = np.array(stance)
            # Balance vertical force and moments at centered COM. Minimum-norm
            # distribution for five contacts is one possible reaction pattern.
            A = np.vstack([np.ones(len(feet)), feet[:, :2].T])
            forces = np.linalg.lstsq(A, [1, 0, 0], rcond=None)[0]
            if min(forces) < -1e-8 or not np.allclose(A @ forces, [1, 0, 0]):
                raise ValueError("Assumed support infeasible")
            share = max(share, float(max(forces)))
            hip = max(hip, float(max(forces * feet[:, 2])) / 10000)
            knee = max(knee, float(max(forces * feet[:, 3])) / 10000)
        rate = max(
            rate,
            float(np.degrees(abs(np.diff(history + [history[0]], axis=0))).max())
            * w.frames
            / h.cycle_s,
        )
    results[style] = dict(
        max_load_fraction=share,
        peak_joint_deg_s=rate,
        hip_220_5_kgf_cm=hip * 220.5,
        hip_kgf_cm=hip * total,
        knee_kgf_cm=knee * total,
        hip_factored_kgf_cm=hip * total * h.load_factor,
        factored_mass_limit_g=s.torque_5v_kgcm / (hip * h.load_factor),
    )
report = dict(
    mass_g=mass,
    printed_g={n: g for n, (g, _) in printed.items()},
    total_g=total,
    listed_torque_5v_kgf_cm=s.torque_5v_kgcm,
    listed_deg_s=60 / s.sec_60_5v,
    cycle_s=h.cycle_s,
    load_factor=h.load_factor,
    gaits=results,
)
(out / "loads.json").write_text(json.dumps(report, indent=2) + "\n")
print(json.dumps({k: v for k, v in report.items() if k != "printed_g"}, indent=2))
