"""Powered A4 nominal fit and assembly checks. Physical qualification stays separate."""

import csv
import json
import math
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

import trimesh

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / ".agents/skills/solidcraft-cad/scripts"))
import dfa_checks as dfa  # noqa: E402
import verdict as v  # noqa: E402
from screws import positions as screw_positions  # noqa: E402

cfg = json.loads((root / "config/crabby.json").read_text())
p, b, f = cfg["print"], cfg["body"], cfg["face"]
with (root / "config/parts.csv").open() as stream:
    screws = {
        r["erp"]: r for r in csv.DictReader(stream) if r["name"].startswith("Screw ")
    }
specs = []
for screw in screws.values():
    thread, length = re.match(r"(M[\d.]+)x(\d+)", screw["model"]).groups()
    specs.append(dict(thread=thread, length_mm=int(length), drive=screw.get("drive")))
# Missing drive data cannot establish that a single tool fits.
driver, *rows = dfa.check_fastener_discipline(specs)
if all(s["drive"] for s in specs):
    rows.append(driver)
else:
    rows.append(
        v.verdict(
            "Driver selection",
            v.WARN,
            detail="Confirm screw samples before selecting a bit",
        )
    )
rows.extend(
    dfa.check_hole_pattern_poka_yoke("FACE C", f["posts"], f["hole"], axis)
    for axis in "xyz"
)


def margin(name, mm):
    rows.append(v.judge(name, mm > 0, round(mm, 3), "> 0 mm", "nominal geometry"))


# Fits, measured on the CAD solids by assembly.py (fits.py).
fits = json.loads((root / "track-a-cad/out/fits.json").read_text())
for fit in fits:
    low, high = fit["limits"]
    ok = fit["found"] == fit["expected"] and fit["clearance_mm"] is not None and low <= fit["clearance_mm"] <= high
    rows.append(
        v.judge(
            f"{fit['male']} in {fit['female']}",
            ok,
            [fit["found"], fit["clearance_mm"]],
            f"{fit['expected']} pairs, {low} to {high} mm diametral",
            "CAD faces",
        )
    )


def coupling_row(name, mm, measured):
    """A driven joint needs a non-round coupling with real overlap. Estimated horns stay a WARN."""
    status = v.FAIL if mm < 1.0 else v.PASS if measured else v.WARN
    return v.verdict(name, status, mm, ">= 1.0 mm horn engagement", "CAD horn twisted in its pocket",
                     "" if measured else "horn dimensions are estimates, measure a sample")


couplings = json.loads((root / "track-a-cad/out/couplings.json").read_text())
rows.append(v.judge("Driven joints with a horn coupling", len(couplings) == 22, len(couplings), "22", "CAD"))
rows.extend(coupling_row(f"{c['horn']} drives {c['driven']}", c["engagement_mm"], c["measured"]) for c in couplings)
# A round hub in the same pockets must be rejected.
round_ = [coupling_row("round hub", c["hub_only_mm"], c["measured"])["status"] for c in couplings]
rows.append(v.judge("Horn coupling negative control", all(x == v.FAIL for x in round_), round_.count(v.FAIL),
                    len(couplings), "hub without arm"))
margin("Guard reversed interference", p["guard_key_peg_d"] - p["peg_hole"])
margin(
    "Swapped blush interference",
    abs(p["blush_peg_pitch"][1] - p["blush_peg_pitch"][0])
    - p["blush_peg_hole"]
    + p["blush_peg_d"],
)
steps = json.loads((root / "config/build.json").read_text())["steps"]
by_title = {s["title"].split(":")[0]: s["parts"] for s in steps}
for label, title, depth, stack in [
    ("Bezel", "Cover", p["bezel_pilot_depth"], b["cap_wall"]),
    ("FACE C", "Electronics and face", f["pilot_depth"], f["board"][1]),
]:
    (screw,) = [screws[k] for k in by_title[title] if k in screws and screws[k]["model"].startswith("M1.6x")]
    length = int(screw["model"].split("x")[1])
    margin(label + " thread engagement", length - stack)
    margin(label + " bottom clearance", depth + stack - length)
# Two screws of one thread and length must differ by head, or they get mixed up.
looks = Counter(
    (*re.match(r"(M[\d.]+)x(\d+)", s["model"]).groups(), "countersunk" if "90 deg" in s["model"] else "pan")
    for s in screws.values()
)
rows.append(v.judge("No look-alike screws", max(looks.values()) == 1, max(looks.values()), "1", "thread, length, head"))
rows.append(
    v.verdict(
        "Horn screw thread",
        v.WARN,
        detail="CR-3003 M2x6 must match the sampled servo horn and spline; bag it with the servos",
    )
)

# The GLB preserves CAD millimetres and converts Z-up to Y-up. Each surface has its own node.
# Retain the assembly transform, then turn back to CAD Z-up.
scene = trimesh.load_scene(root / "track-a-cad/out/Crabby.glb")
upright = trimesh.transformations.rotation_matrix(math.pi / 2, [1, 0, 0])
groups = defaultdict(list)
for node in scene.graph.nodes_geometry:
    matrix, key = scene.graph[node]
    groups[node.rsplit("_", 1)[0]].append(scene.geometry[key].copy().apply_transform(upright @ matrix))
# Harness routes are drawn wires, not rigid parts.
items = {n: trimesh.util.concatenate(pieces) for n, pieces in groups.items() if not n.startswith("Route")}


def mesh(*patterns):
    names = [n for n in items if any(re.fullmatch(x, n) for x in patterns)]
    for x in patterns:
        if not any(re.fullmatch(x, n) for n in names):
            raise ValueError(f"Missing assembly item {x}")
    return trimesh.util.concatenate([items[n] for n in names])


managers = {}


def collide(a, obstacle):
    """Exact triangle test (FCL). Replaces the sampling fallback of the skill's helper."""
    if id(obstacle) not in managers:
        manager = trimesh.collision.CollisionManager()
        manager.add_object("fixed", obstacle)
        managers[id(obstacle)] = manager, obstacle
    return managers[id(obstacle)][0].in_collision_single(a, trimesh.transformations.identity_matrix())


dfa._meshes_collide = collide


def sweep(name, moving, fixed, axis, distance):
    part, obstacle = mesh(*moving), mesh(*fixed)
    rows.append(dfa.check_assembly_sweep(name, part, [obstacle], axis, distance, 0.25))


def must_block(name, part, obstacle, axis, distance):
    """A known blocker has to FAIL the same sweep, else the sweep proves nothing."""
    status = dfa.check_assembly_sweep(name, part, [obstacle], axis, distance, 0.25)["status"]
    rows.append(v.judge(name + " negative control", status == v.FAIL, status, "FAIL", "known blocker"))


def turned(part, degrees, axis, centre):
    part = part.copy()
    part.apply_transform(trimesh.transformations.rotation_matrix(math.radians(degrees), axis, centre))
    return part


BOARD = r"(C|D|F|J|L|Q|R|SW|U)\d+|Polymer\d|WROOM|Shield|IMU|USB|XT30|PCB|[LR]Header|[LR]Pins"
LEG = r"LM_(Bridge|ServoHip|PinHip|Cheek|HornHip|HornKnee)"
SHIN = r"LM_(Foot|PinKnee|ServoKnee|Blade1)"
LEGS = r"[LR][FMR]_(Bridge|ServoHip|PinHip|Cheek|Drive|Horn.*|Foot|PinKnee|ServoKnee|Blade1)"
YAW = r"[LR]([FMR]_)?ServoYaw"
ARMS = r"[LR](Shoulder|HornYaw|ServoPitch|HornPitch|Arm|Claw)"
FACE = r"Faceboard|FaceJ1|FaceJ2|ToFSensor"
FRONT = r"Canopy|Bezel|Panel|Glass|OLED|OLEDFlex|Blush-?1|Feeler-?1|AntennaLED-?1"

sweep("Shin blade onto peg", ["LM_Blade1"], ["LM_(Foot|PinKnee|ServoKnee)"], (0, 1, 0), 5)
sweep("Knee servo drop-in", ["LM_ServoKnee"], ["LM_(Foot|PinKnee)"], (0, 1, 0), 23)
sweep("Hip servo onto cleat", ["LM_ServoHip"], ["LM_Bridge"], (0, 1, 0), 15)
sweep("Knee horn through blade", ["LM_HornKnee"], [SHIN], (0, 1, 0), 12)
sweep("Hip horn onto servo", ["LM_HornHip"], ["LM_(Bridge|ServoHip)"], (0, 1, 0), 12)
sweep("Drive plate onto leg", ["LM_Drive"], [LEG, SHIN], (0, 1, 0), 12)
# Known blockers: the removable blade turned over, and the knee horn arm turned away from its pocket.
blade = mesh("LM_Blade1")
must_block("Flipped shin blade", turned(blade, 180, [0, 1, 0], blade.bounds.mean(axis=0)),
           mesh("LM_(Foot|PinKnee|ServoKnee)"), (0, 1, 0), 5)
must_block("Knee horn arm turned", mesh("LM_Drive"),
           turned(mesh("LM_HornKnee"), 90, [0, 1, 0], [94, 0, cfg["leg"]["tibia"]]), (0, 1, 0), 12)
for side in "LR":
    for row in "FMR":
        sweep(f"{side}{row} yaw servo drop-in", [f"{side}{row}_ServoYaw"], ["Chassis"], (0, 0, 1), 25)
    sweep(f"{side} arm servo drop-in", [f"{side}ServoYaw"], ["Chassis"], (0, 0, 1), 25)
    sweep(f"{side} shoulder onto horn", [f"{side}Shoulder", f"{side}ServoPitch"], ["Chassis", YAW, "[LR]HornYaw"], (0, 0, 1), 12)
    out = (1 if side == "L" else -1, 0, 0)
    sweep(
        f"{side} forearm onto horn",
        [f"{side}Arm"],
        ["Chassis", f"{side}(Shoulder|ServoPitch|HornPitch)"],
        out,
        8,
    )
    sweep(f"{side} mitten onto tongue", [f"{side}Claw"], [f"{side}(Arm|Shoulder|ServoPitch)"], (0, -1, 0), 9)
sweep("Legs onto yaw horns", [LEGS.replace("Horn.*", "Horn(Hip|Knee)")], ["Chassis", YAW, r"[LR][FMR]_HornYaw"], (0, 0, 1), 15)
sweep("Pack dummy guard", ["PackGuard"], ["Chassis"], (0, 0, 1), 25)
sweep("Bezel into canopy front", ["Bezel", "Panel"], ["Canopy"], (0, -1, 0), 10)
sweep("Blush into canopy", ["Blush1", "Blush-1"], ["Canopy"], (0, -1, 0), 5)
sweep("Feelers into canopy", ["Feeler1", "Feeler-1"], ["Canopy"], (0, 0, 1), 8)
sweep("Faceboard onto posts", [FACE], ["Canopy"], (0, 1, 0), 8)
sweep("Mainboard onto columns", [BOARD], ["Chassis", "PackGuard", YAW, LEGS, ARMS], (0, 0, 1), 20)
sweep(
    "Canopy lowering",
    [FRONT, FACE],
    ["Chassis", "PackGuard", BOARD, r"[LR]JR\d\d", YAW, LEGS, ARMS],
    (0, 0, 1),
    45,
)

# Tool access, with only the parts fitted by that step. Driver shank per print.column.driver_d.
# Servo ear screws sit beside the servo case and need the slimmer print.ear_driver_d.
dfa.DRIVER_ACCESS_MM.update(EAR=p["ear_driver_d"], M2=p["column"]["driver_d"], **{"M1.6": p["column"]["driver_d"]})
at = screw_positions(cfg)
chassis_done = ["Chassis", YAW, LEGS]
arms_done = ["Chassis", YAW, LEGS, r"[LR](Shoulder|HornYaw|ServoPitch|HornPitch|Arm|Claw)"]
# Screws whose driver runs past something: an oversized driver there must be reported as blocked.
oversize = {"knee_ear": 12, "hip_ear": 12, "yaw_ears": 12, "arm_ears": 12, "deck": 12}
closed = ["Chassis", "Canopy", BOARD]
for key, thread, length, fitted in [
    ("knee_ear", "EAR", 40, ["LM_(Foot|PinKnee|ServoKnee)"]),
    ("blade", "M1.6", 40, [SHIN]),
    ("hip_ear", "EAR", 40, ["LM_(Bridge|ServoHip|HornHip)"]),
    ("tie", "M2", 40, [LEG, "LM_Drive", SHIN]),
    ("yaw_ears", "EAR", 40, ["Chassis", YAW]),
    ("arm_ears", "EAR", 40, ["Chassis", YAW]),
    ("yaw_horn", "M2", 40, chassis_done),
    ("shoulder_horn", "M2", 40, ["Chassis", YAW, LEGS, r"[LR](Shoulder|HornYaw|ServoPitch|HornPitch)"]),
    ("pitch_ear", "EAR", 40, [r"[LR](Shoulder|ServoPitch|HornPitch)"]),
    ("forearm", "M2", 40, [r"[LR](Shoulder|HornYaw|ServoPitch|HornPitch|Arm)"]),
    ("wrist", "M1.6", 40, arms_done),
    ("bezel", "M1.6", 90, ["Canopy", "Bezel", "Panel"]),
    ("face", "M1.6", 90, ["Canopy", "Bezel", "Panel", "Faceboard|FaceJ1|FaceJ2|ToFSensor"]),
    ("deck", "M2", 60, closed),
]:
    obstacle = mesh(*fitted)

    def blocked_at():
        bad = []
        for seat, axis in at[key]:
            # The shank starts above the screw head. A countersunk head ends flush, its cone needs 0.4.
            lift = 0.4 if key == "deck" else p["hardware"]["bridge" if thread == "M2" else "ear"][3]
            seat = [s + lift * a for s, a in zip(seat, axis)]
            if dfa.check_tool_access(key, seat, axis, [obstacle], thread, length)["status"] != v.PASS:
                bad.append([round(c, 2) for c in seat])
        return bad

    bad = blocked_at()
    rows.append(
        v.judge(f"{key} driver access", not bad and bool(at[key]), f"{len(at[key]) - len(bad)}/{len(at[key])}", "all clear", "driver cylinder, FCL", known=None)
    )
    if bad:
        rows[-1]["detail"] = f"blocked at {bad}"
    if key in oversize:
        normal = dfa.DRIVER_ACCESS_MM[thread]
        dfa.DRIVER_ACCESS_MM[thread] = oversize[key]
        control = len(blocked_at())
        dfa.DRIVER_ACCESS_MM[thread] = normal
        rows.append(
            v.judge(f"{key} driver negative control", control > 0, control, "> 0 blocked", f"{oversize[key]} mm driver")
        )
# Order matters: a yaw or arm horn fitted first covers a saddle screw.
for key, horns in (("yaw_ears", r"[LR][FMR]_HornYaw"), ("arm_ears", "[LR]HornYaw")):
    obstacle = mesh(horns)
    covered = sum(
        dfa.check_tool_access(key, [s + 1.3 * a for s, a in zip(seat, axis)], axis, [obstacle], "EAR", 40)["status"] == v.FAIL
        for seat, axis in at[key]
    )
    rows.append(v.judge(f"{key} need the horn fitted afterwards", covered > 0, covered, "> 0 covered by a horn",
                        "known blocker"))

doc = v.write(root / "track-a-cad/out/dfma.json", rows)
for row in rows:
    print(row["status"], row["check"], row["measured"], row["detail"])
print(doc["counts"])
sys.exit(doc["failed"])
