"""blender -b -t 4 -P track-a-cad/render.py"""

import bpy as b
import sys
from pathlib import Path
from mathutils import Vector

fixed = "--fixed" in sys.argv
out = Path(__file__).parent / "out"
if fixed:
    out = out / "P1S"
b.ops.wm.read_factory_settings(use_empty=True)
b.ops.import_scene.gltf(filepath=str(out / ("Fixed.glb" if fixed else "Crabby.glb")))
scene = b.context.scene
objects = [o for o in scene.objects if o.type == "MESH"]
b.context.view_layer.update()


def bounds():
    pts = [o.matrix_world @ Vector(p) for o in objects for p in o.bound_box]
    return [Vector(f(v[i] for v in pts) for i in range(3)) for f in (min, max)]


lo, hi = bounds()
print(
    "bounds", lo, hi, [(o.name, o.parent.name if o.parent else "") for o in objects[:6]]
)
unit = (hi.x - lo.x) / 195
for o in objects:
    for m in o.data.materials:
        if not m or not m.use_nodes:
            continue
        bs = m.node_tree.nodes.get("Principled BSDF")
        if not bs:
            continue
        c = bs.inputs["Base Color"].default_value
        if o.name.startswith(("Eye", "Smile")):
            bs.inputs["Emission Color"].default_value = (0.06, 0.82, 1, 1)
            bs.inputs["Emission Strength"].default_value = 2
        bs.inputs["Roughness"].default_value = 0.46
        bs.inputs["Metallic"].default_value = 0.0
        if o.name in ("Glass", "OLED"):
            bs.inputs["Roughness"].default_value = 0.28
b.ops.mesh.primitive_plane_add(size=2000 * unit, location=(0, 0, lo.z))
floor = b.context.object
mat = b.data.materials.new("Studio")
mat.diffuse_color = (0.49, 0.69, 0.74, 1)
floor.data.materials.append(mat)
scene.world = b.data.worlds.new("Softbox")
scene.world.color = (0.5, 0.58, 0.7)


def aim(o, pos, target):
    o.location = Vector(pos) * unit
    o.rotation_euler = (
        (Vector(target) * unit - o.location).to_track_quat("-Z", "Y").to_euler()
    )


for pos, power, size in [
    ((-90, -120, 190), 330000, 150),
    ((160, -60, 110), 220000, 120),
    ((10, 150, 180), 390000, 120),
]:
    b.ops.object.light_add(type="AREA")
    o = b.context.object
    o.data.energy = power * unit**2
    o.data.shape = "DISK"
    o.data.size = size * unit
    aim(o, pos, (0, 0, 20))
b.ops.object.camera_add()
cam = scene.camera = b.context.object
cam.data.type = "ORTHO"
cam.data.clip_start = 0.1 * unit
cam.data.clip_end = 2000 * unit
scene.render.engine = "CYCLES"
scene.cycles.samples = 20
scene.cycles.use_denoising = True
scene.render.resolution_percentage = 100


def shot(title, w, h, scale, pos, target):
    scene.render.resolution_x = w
    scene.render.resolution_y = h
    cam.data.ortho_scale = scale * unit
    aim(cam, pos, target)
    scene.render.filepath = str(out / (title + ".png"))
    b.ops.render.render(write_still=True)


if fixed:
    for o in objects:
        if o.name.startswith(("Canopy", "Blush", "Feeler", "Bezel", "ShellTab", "ToF")):
            o.hide_render = True
    shot("Ballast_deck", 1260, 1020, 258, (75, -240, 225), (0, 0, 29))
    sys.exit(0)
shot("Crabby", 1280, 920, 246, (48, -265, 110), (0, -5, 44))
cover = [
    o
    for o in objects
    if o.name.startswith(
        ("Canopy", "Blush", "Feeler", "Eye", "Smile", "Panel", "OLED", "Glass", "Bezel", "ToF")
    )
]
for o in cover:
    o.hide_render = True
shot("Harness", 1430, 1150, 270, (80, -160, 310), (0, 0, 34))
for o in cover:
    o.hide_render = False
floor.location.z = -85 * unit
from mathutils import Matrix

for o in objects:
    n = o.name
    delta = (0, 0, 0)
    if n.startswith("Route_"):
        o.hide_render = True
        continue
    if n == "Canopy" or n.startswith(("Blush", "Feeler")):
        delta = (0, 0, 81)
    elif n.startswith(("Eye", "Smile", "Panel", "OLED", "Glass", "Bezel", "ToF")):
        delta = (0, -45, 72)
    elif n.startswith(("Cell", "Pack")) or n == "Foam":
        delta = (0, 0, -55)
    elif n == "Chassis":
        continue  # one piece with the yaw saddles, stays with the servos
    elif n.startswith(("L", "R")) and (
        "_" in n
        or n[1:].startswith(
            ("Servo", "Shoulder", "Claw", "Arm", "Horn", "Rail", "Pedestal", "Hanger")
        )
    ):
        continue
    else:
        delta = (0, 0, 38)
    o.matrix_world = Matrix.Translation(Vector(delta) * unit) @ o.matrix_world
shot("Exploded", 1050, 1280, 290, (144, -270, 240), (0, 0, 38))
