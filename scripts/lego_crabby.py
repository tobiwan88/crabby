"""Powered A4 / FACE C. blender -b --python-exit-code 1 -P scripts/lego_crabby.py -- [frame ...]"""

import csv
import json
from collections import Counter
import re
import sys
from pathlib import Path

import bpy
from mathutils import Matrix, Vector

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "track-a-cad/out"
sys.path.insert(0, str(ROOT / ".agents/skills/assembly-instructions/scripts"))
import lego_render as lego  # noqa: E402
sys.path.insert(0, str(ROOT / "scripts"))
from screws import positions as screw_positions  # noqa: E402
from keys import stack, text_segments  # noqa: E402

selected = set(sys.argv[sys.argv.index("--") + 1 :]) if "--" in sys.argv else set()
cfg = json.loads((ROOT / "config/crabby.json").read_text())
frames = json.loads(Path(__file__).with_name("lego_frames.json").read_text())
expected = {name: screws for step in frames.values() for name, _, screws in step}
expected.update(hero={}, gauges={}, thumbs={})
if unknown := selected - expected.keys():
    raise ValueError(f"Unknown frames: {unknown}")
with (ROOT / "config/parts.csv").open() as source:
    register = list(csv.DictReader(source))
dimensions = {
    row["erp"]: tuple(map(float, row["model"].split()[0][1:].split("x")))
    for row in register
    if row["name"].startswith("Screw ")
}
at = screw_positions(cfg)
fx = stack(cfg).forearm_x
drawn = Counter()
rendered = set()
scene = lego.setup_scene(1000, 760, eevee_samples=8)
scene.render.image_settings.compression = 15
bpy.ops.import_scene.gltf(filepath=str(OUT / "Crabby.glb"))
bpy.context.view_layer.update()
meshes = {}
for obj in list(scene.objects):
    if obj.type == "MESH":
        mesh = obj.data.copy()
        mesh.transform(Matrix.Scale(0.001, 4) @ obj.matrix_world)
        mesh.materials.clear()
        lego.smooth(mesh)
        meshes[obj.name] = mesh
for obj in list(scene.objects):
    bpy.data.objects.remove(obj, do_unlink=True)

gold = "#FFB703"
mint = "#72CABB"
ink = "#393344"
peach = "#FF866F"
cream = "#F3EBDD"
blue = "#00A6FB"
green = "#00A859"
grey = "#CFD1D6"
Y = (0, 1, 0)
Z = (0, 0, 1)


def part(pattern, color=None, shift=(0, 0, 0)):
    names = [n for n in meshes if re.fullmatch(pattern, n)]
    assert names, pattern
    for n in names:
        shade = color or (ink if "Servo" in n else mint if "_" in n else grey)
        obj = lego.add_mesh_obj(scene, meshes[n], n, shade, lego.mm(shift))
        if n.startswith("Route") or "Servo" in n:
            obj["quiet"] = True


def arrow(a, b, r=0.75):
    lego.add_arrow(scene, a, b, radius_mm=r)


def screw(where, axis=Y, erp="CR-3001", gap=10):
    # Drive style is illustrative until samples are sourced.
    drawn[erp] += 1
    size = dimensions[erp]
    lego.drive(
        scene,
        where,
        axis,
        d_mm=size[0],
        length_mm=size[1],
        gap_mm=gap,
        arrow_r_mm=0.48,
        drive_type="cross",
    )


def snap(name, az, el, focus=None, width=None):
    if drawn != expected[name]:
        raise ValueError(f"{name} shows {drawn} but manual declares {expected[name]}")
    drawn.clear()
    rendered.add(name)
    if not selected or name in selected:
        lego.frame_and_render(
            scene,
            OUT / "manual/img" / (name + ".png"),
            az,
            el,
            1.08,
            focus=lego.mm(focus) if focus else None,
            width=width / 1000 if width else None,
        )
    lego.clear_scene_objects(scene)


def middle(names, color=None, shift=(0, 0, 0)):
    part("LM_(" + names + ")", color, shift)


def label(text, x, y, z, height=11.0):
    """Flat lettering in the floor plane, read from above and from the front."""
    segs, _ = text_segments(text, height, height / 6)
    for (x0, y0), (x1, y1) in segs:
        a, b = Vector((x + x0, y + y0, z)), Vector((x + x1, y + y1, z))
        length = (b - a).length
        lego.add_cylinder(scene, tuple((a + b) / 2), tuple((b - a) / length), height / 12, length + height / 6, ink)


def stations(z, spread=1.0):
    for side, sign in (("L", 1), ("R", -1)):
        for number, row in ((1, -1), (2, 0), (3, 1)):
            label(side + str(number), sign * (94 if row else 92) * spread, row * 58 * spread, z)
    # Front marker: the nose is -y.
    label("VORNE", 0, -92 * spread, z, 9)
    arrow((0, -92 * spread + 26, z), (0, -92 * spread + 9, z), 1.6)


def horn_screw(seat, axis, gap=8):
    # Supplied with the servo, so not counted in the parts box.
    lego.drive(scene, seat, axis, d_mm=2, length_mm=4, gap_mm=gap, arrow_r_mm=0.48, drive_type="cross")


def block(name, size, where, color):
    bpy.ops.mesh.primitive_cube_add(size=1, location=lego.mm(where))
    obj = bpy.context.object
    obj.name = name
    obj.scale = tuple(v / 1000 for v in size)
    obj.color = lego.hex_rgba(color)


# Every coupling: the driven part, its pocket and the real CAD horn pulled out of it.
middle("Drive", mint)
middle("HornHip|HornKnee", gold, (0, -11, 0))
for x in [67, 94]:
    arrow((x, 2, 25), (x, 10, 25))
snap("c_leg", -68, 20)

middle("Bridge", mint)
middle("HornYaw", gold, (0, 0, -11))
arrow((48, -8, 33), (48, -8, 45))
snap("c_yaw", -75, -48)

part("LShoulder", mint)
part("LHornYaw", gold, (0, 0, -12))
arrow((13.5, -47, 34), (13.5, -47, 46))
snap("c_shoulder", -35, -48)

part("LArm", mint)
part("LHornPitch", gold, (-11, 0, 0))
arrow((fx - 9, -53, 29), (fx - 2, -53, 29))
snap("c_arm", 152, 22)

# One servo of each type, centred with the tester before anything is mounted.
for i, name in enumerate(("LM_ServoYaw", "LM_ServoKnee", "LServoPitch")):
    c = sum((v.co for v in meshes[name].vertices), Vector()) / len(meshes[name].vertices)
    obj = lego.add_mesh_obj(scene, meshes[name], name, ink, lego.mm(Vector((i * 34, 0, 0)) - c * 1000))
    obj["quiet"] = True
snap("center", -65, 25)

middle("ServoHip", ink)
middle("HornHip", gold, (0, 12, 0))
arrow((67, 30, 33), (67, 20, 33))
snap("horn_hip", 130, 22)

part("LServoPitch", ink)
part("LHornPitch", gold, (12, 0, 0))
arrow((fx + 16, -53, 37), (fx + 8, -53, 37))
snap("horn_pitch", 40, 22)

middle("Foot")
middle("PinKnee", gold, (0, 19, 0))
arrow((94, 2, 33), (94, -9, 33))
snap("pin", 143, 24)

middle("Foot|PinKnee")
middle("ServoKnee", gold, (0, 23, 0))
arrow((94, 12, 33), (94, -7, 33))
snap("knee", 145, 23)

middle("Foot|PinKnee|ServoKnee")
screw(at["knee_ear"][0][0])
snap("ear", 125, 17)

middle("Foot|PinKnee|ServoKnee")
middle("Blade1", gold)
screw(at["blade"][0][0])
snap("blade", 139, 15)

middle("Bridge")
middle("ServoHip|HornHip", gold, (0, 18, 0))
arrow((60, 28, 45), (60, 12, 45))
snap("hipin", 133, 25)

middle("Bridge")
middle("ServoHip|HornHip", gold)
screw(at["hip_ear"][0][0])
snap("hip", 133, 18)

middle("Foot|PinKnee|ServoKnee|Blade1")
middle("HornKnee", gold, (0, 17, 0))
arrow((94, 38, 33), (94, 27, 33))
snap("horn_knee", 118, 17)

bracket = "Bridge|ServoHip|HornHip"
shin = "Foot|PinKnee|ServoKnee|Blade1"
middle(bracket)
middle("PinHip", gold, (0, -20, 0))
arrow((67, -26, 33), (67, -13, 33))
snap("cap", -43, 23)

middle(bracket + "|PinHip|" + shin)
middle("Cheek", gold, (0, -35, 0))
for x in [67, 94]:
    arrow((x, -45, 33), (x, -17, 33), 1.2)
snap("cheek", -40, 25)

leg = bracket + "|PinHip|" + shin + "|Cheek|HornKnee"
middle(leg)
middle("Drive", gold, (0, 24, 0))
for x in [67, 94]:
    arrow((x, 36, 33), (x, 16, 33))
snap("drive", 135, 19)

middle(leg + "|Drive")
screw(at["tie"][0][0], Y, "CR-3011", 12)
snap("tie", 116, 22)

yaw = "[LR]([FMR]_)?ServoYaw"
yaw_horns = "[LR][FMR]_HornYaw"
legs = "[LR][FMR]_(" + leg + "|Drive)"
part("Chassis")
middle("ServoYaw", gold, (0, 0, 29))
lego.ribbon_wire(
    scene,
    [(33, 0, 55), (24, 0, 52), (26, 0, 27), (35, 0, 25), (28, 0, 26), (22, 0, 26)],
    spread_axis=1,
)
arrow((48, 0, 51), (48, 0, 25))
snap("tunnel", -125, 24, (40, 0, 46), 92)

part("Chassis")
part(yaw, ink)
for seat, axis in at["yaw_ears"] + at["arm_ears"]:
    screw(seat, axis, gap=16)
stations(52)
snap("saddles", -83, 59, (8, 0, 52), 278)

arm_horns = "[LR]HornYaw"
part("Chassis")
part(yaw, ink)
part(yaw_horns + "|" + arm_horns, gold, (0, 0, 13))
for n in sorted(meshes):
    if re.fullmatch(yaw_horns, n):
        c = sum((v.co for v in meshes[n].vertices), Vector()) / len(meshes[n].vertices) * 1000
        arrow((c.x, c.y, 68), (c.x, c.y, 60), 1.0)
stations(58)
snap("yawhorn_on", -83, 59, (8, 0, 52), 278)

part("Chassis")
part(yaw, ink)
part(yaw_horns, gold)
part(arm_horns, gold)
part(legs, mint, (0, 0, 32))
for side in [-1, 1]:
    for row in [-1, 0, 1]:
        x = side * (49 if row else 48)
        arrow((x, row * 36, 76), (x, row * 36, 49), 1.6)
stations(70, 1.24)
snap("legs", -80, 48)

part("Chassis")
part(yaw, ink)
part(legs, mint)
for seat, axis in at["yaw_horn"]:
    screw(seat, axis, "CR-3003", 14)
snap("yawhorn", -80, 55)

part("[LR]Shoulder", mint)
part("[LR]ServoPitch", gold)
part("[LR]HornPitch", "#FF5D8F")
for seat, axis in at["pitch_ear"]:
    screw(seat, axis)
snap("pitch", -90, 32)

part("Chassis", cream)
part(yaw, ink)
part("[LR]HornYaw", gold)
part("[LR]Shoulder", mint, (0, 0, 22))
part("[LR]ServoPitch", ink, (0, 0, 22))
part("[LR]HornPitch", gold, (0, 0, 22))
for sign in [-1, 1]:
    arrow((13.5 * sign, -38, 78), (13.5 * sign, -38, 55), 1.2)
snap("shoulders", -55, 30, (0, -40, 52), 100)

part("Chassis", cream)
part(yaw, ink)
part("[LR]Shoulder", mint)
part("[LR]ServoPitch|[LR]HornPitch", ink)
for seat, axis in at["shoulder_horn"]:
    screw(seat, axis, "CR-3003", 14)
snap("shoulderhorn", -60, 42, (0, -40, 50), 90)

# Left side, seen face on; the right one is its mirror.
part("LShoulder", mint)
part("LServoPitch", ink)
part("LHornPitch", "#FF5D8F")
part("LArm", gold, (16, 0, 0))
seat, axis = at["forearm"][1]  # the left arm
horn_screw((seat[0] + 16, seat[1], seat[2]), axis, 10)
arrow((fx + 13, -53, 30), (fx + 3, -53, 30))
snap("forearm", -52, 20)

part("[LR]Shoulder", mint)
part("[LR]ServoPitch", ink)
part("[LR]Arm", gold)
part("[LR]Claw", peach, (0, -18, 0))
for seat, axis in at["wrist"]:
    screw((seat[0], seat[1] - 18, seat[2]), axis, gap=14)
for sign in [-1, 1]:
    arrow((fx * sign, -86, 56), (fx * sign, -72, 52))
snap("mitten", -55, 45)

part("Chassis")
part("Foam", blue, (0, 0, 28))
# Printed dummy, same outline as the pack.
part("Pack_103450", mint, (0, 0, 44))
for x in [-15, 15]:
    arrow((x, 5, 50), (x, 5, 24), 1.4)
snap("foam", -57, 28)

part("Chassis")
part("Foam", blue)
part("Pack_103450", mint)
part("PackGuard", gold, (0, 0, 28))
for x in [-10, 10]:
    arrow((x, -15, 47), (x, -15, 22), 1)
snap("guard", -60, 31)


def board(dz=0):
    part("PCB", green, (0, 0, dz))
    part(r"[CDFJLQRU]\d+|SW\d|WROOM|IMU|[LR]Header|Polymer\d", ink, (0, 0, dz))
    part("USB|Shield|[LR]Pins", grey, (0, 0, dz))


def inside():
    # Section the shell to expose the inside of its front wall.
    import bmesh

    cut = meshes["Canopy"].copy()
    bm = bmesh.new()
    bm.from_mesh(cut)
    bmesh.ops.bisect_plane(
        bm,
        geom=list(bm.verts) + list(bm.edges) + list(bm.faces),
        plane_co=(0, -0.024, 0),
        plane_no=Y,
        clear_outer=True,
    )
    bm.to_mesh(cut)
    bm.free()
    lego.add_mesh_obj(scene, cut, "Section", cream)


def face(color, shift=(0, 0, 0)):
    part("Faceboard", color, shift)
    part("FaceJ1|FaceJ2|ToFSensor", ink, shift)


# The tail is drawn unfolded and flat. It folds into a U when the bezel goes on.
part("Faceboard", green, (0, 0, 14))
part("FaceJ1|ToFSensor", ink, (0, 0, 14))
part("FaceJ2", gold, (0, 0, 14))
block("Tail", (15.5, 0.6, 30), (0, -34.6, 47), "#BF772C")
part("Panel", grey, (0, 4.3, -35))
part("Bezel", peach, (0, 4.3, -35))
arrow((-12, -36, 55), (-12, -36, 70))
arrow((12, -36, 55), (12, -36, 70))
snap("flex", -80, 8)

inside()
part("OLEDFlex", "#BF772C")
face(green)
for x, z in cfg["face"]["screws"]:
    screw((x, -31.9, z))
snap("face", 118, -23, (0, -28, 68), 69)

part("Chassis")
board(30)
for x in [-29.5, 29.5]:
    for y in [-27, 22]:
        arrow((x, y, 82), (x, y, 55), 1.25)
snap("board", -65, 29)

board()
face(green)
part("Route_FaceJ1", "#FF5D8F")
snap("bus", 62, 40, (-10, -18, 60), 80)

part("Canopy", cream)
part("Blush-?1", gold, (0, -18, 0))
part("Feeler-?1", gold, (0, 0, 20))
for s in [-1, 1]:
    arrow((23.5 * s, -53, 61), (23.5 * s, -39, 61))
    arrow((18 * s, 0, 102), (18 * s, 0, 86))
snap("trim", -72, 24)

part("Bezel", peach)
part("Panel", gold, (0, 23, 0))
part("OLEDFlex", "#BF772C", (0, 23, 0))
for x in [-9, 9]:
    arrow((x, -18, 68), (x, -36, 68))
snap("panel", 134, 20)

part("Canopy", cream)
part("Bezel", peach, (0, -17, 0))
part("Panel", ink, (0, -17, 0))
part("OLEDFlex", "#BF772C", (0, -17, 0))
part("Glass", "#FF5D8F", (0, -25, 0))
arrow((16, -53, 68), (16, -39, 68))
snap("align", -32, 18, (0, -48, 68), 82)

inside()
part("Bezel", gold)
part("Panel", ink)
part("OLEDFlex", "#BF772C")
for seat, axis in at["bezel"]:
    screw(seat)
snap("bezel", 118, -24, (0, -32, 68), 70)

part("Canopy", cream)
part("Blush-?1|Feeler-?1", peach)
for seat, axis in at["bezel"]:
    # Straight shank through the rear port onto the screw head.
    lego.add_cylinder(scene, (seat[0], 25, seat[2]), Y, 2.1, 118, gold)
    lego.add_cylinder(scene, (seat[0], 92, seat[2]), Y, 4.5, 18, ink)
    arrow((seat[0] + (7 if seat[0] > 0 else -7), 70, seat[2]), (seat[0] + (7 if seat[0] > 0 else -7), 48, seat[2]), 1.2)
snap("rear", 60, 24)

for side, name in [("L", "wires_l"), ("R", "wires_r")]:
    part("Chassis", cream)
    part(yaw + "|[LR]ServoPitch|[LR][FMR]_Servo(Hip|Knee)", ink)
    board()
    part("[LR][FMR]_(Foot|Bridge|Drive|Cheek)", cream)
    part(side + "JR..", gold)
    part("Route_" + side + ".*", blue)
    snap(name, 90, 72)

part("Chassis", cream)
part(yaw, ink)
board()
part("Route_[LR].*", blue)
part(legs, mint)
part("[LR](Shoulder|Arm)", mint)
part("[LR]ServoPitch", ink)
part("[LR]JR..", ink)
part("Canopy", gold, (0, 0, 51))
part("Blush-?1|Feeler-?1|Bezel", peach, (0, 0, 51))
part("Glass", ink, (0, 0, 51))
for x in [-39, 39]:
    arrow((x, -17, 102), (x, -17, 57), 1.8)
snap("cover", -57, 23)

part("Chassis", cream)
part("Canopy", grey)
board()
for x in [-29.5, 29.5]:
    for y in [-27, 22]:
        # 90-degree countersunk head up to 3.8 mm across.
        drawn["CR-3009"] += 1
        axis = (0, 0, -1)
        lego.add_cylinder(scene, (x, y, -4.55), axis, 1, 9.1, grey)
        bpy.ops.mesh.primitive_cone_add(
            vertices=40,
            radius1=0.0019,
            radius2=0.001,
            depth=0.0009,
            location=lego.mm((x, y, -9.55)),
        )
        bpy.context.object.color = lego.hex_rgba(gold)
        for arm in [(1, 0, 0), (0, 1, 0)]:
            lego.add_cylinder(scene, (x, y, -10), arm, 0.22, 2, ink)
        arrow((x, y, 1), (x, y, 18), 0.78)
snap("deck", -70, -48)

part("Chassis|Canopy", cream)
part(yaw + "|[LR]ServoPitch|[LR][FMR]_Servo(Hip|Knee)", ink)
part("[LR][FMR]_(Bridge|Foot|Blade1|Pin.*|Cheek|Drive)|[LR](Shoulder|Arm)", mint)
part("Bezel|Feeler-?1|Blush-?1|[LR]Claw", peach)
part("Glass|OLED", ink)
part("Eye-?1|Smile-?.", blue)
part("[LR][FMR]_Horn.*|[LR]Horn.*", gold)
part("Route_[LR].*", blue)
snap("hero", -70, 19)

if not selected or "gauges" in selected:
    for name, x, y, shade in [
        ("FitCoupon", 0, -19, gold),
        ("FitCoupon", 0, -40, grey),
        ("AFRCGauge", -18, 18, mint),
        ("KneeGauge", 18, 18, blue),
        ("ArmGauge", 0, 0, peach),
        ("HornCoupon", -8, 52, gold),
    ]:
        bpy.ops.wm.stl_import(filepath=str(OUT / "P1S/STL/00A_Fit" / (name + ".stl")))
        obj = bpy.context.object
        center = sum((Vector(c) for c in obj.bound_box), Vector()) / 8
        obj.scale = (0.001,) * 3
        obj.location = lego.mm(Vector((x, y, 0)) - center)
        obj.color = lego.hex_rgba(shade)
    snap("gauges", -69, 55)

if not selected or "thumbs" in selected:
    rendered.add("thumbs")
    scene.render.resolution_x, scene.render.resolution_y = 400, 300
    groups = {
        "CR-4001": r"PCB|[CDFJLQRU]\d+|SW\d|WROOM|Shield|IMU|USB|XT30|[LR]Header|[LR]Pins|Polymer\d",
        "CR-4002": "Faceboard|FaceJ1|FaceJ2|ToFSensor",
        "CR-4003": "Panel|OLEDFlex",
        "CR-5001": "Pack_103450",
    }
    for row in register:
        erp = row["erp"]
        out = OUT / "manual/img" / ("thumb_" + erp + ".png")
        stl = sorted((OUT / "P1S/STL").glob("00A_Fit/" + row["model"] + ".stl")) if not row["cad"] else []
        if stl:
            bpy.ops.wm.stl_import(filepath=str(stl[0]))
            bpy.context.object.color = lego.hex_rgba(mint)
        else:
            pattern = groups.get(erp, row["cad"])
            names = sorted(n for n in meshes if pattern and re.fullmatch(pattern, n))
            if not names:
                continue  # no geometry: manual.py draws a labelled icon
            if erp not in groups:
                names = names[:1]
            shade = {"CR-2": "#5A6478", "CR-4": green, "CR-3": blue, "CR-5": gold}.get(erp[:4], mint)
            for n in names:
                part(re.escape(n), shade)
        # Look roughly along the thinnest axis, so plates and blades are not seen edge on.
        bpy.context.view_layer.update()
        corners = [o.matrix_world @ Vector(c) for o in scene.collection.objects if o.type == "MESH" for c in o.bound_box]
        size = [max(c[i] for c in corners) - min(c[i] for c in corners) for i in range(3)]
        az, el = [(-20, 25), (-70, 25), (-60, 55)][size.index(min(size))]
        lego.frame_and_render(scene, out, az, el, 1.12)
        lego.clear_scene_objects(scene)

if missing := set(expected) - rendered - {"gauges", "thumbs"}:
    raise ValueError(f"Frames in lego_frames.json but never drawn: {sorted(missing)}")
