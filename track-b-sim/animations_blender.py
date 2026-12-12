"""Render one shot of the C.R.A.B.B.Y. demo in Blender with the real CAD shells.

    blender -b -P track-b-sim/animations_blender.py -- --shot dance [--samples 24]
            [--scale 1.0] [--limit N] [--still out.png --frame K]

Reads track-a-cad/out/Crabby.glb and blender_motion.json (made by animations.py), groups the
parts into the same rigid links as track-a-cad/sweep.py and keys each link to its solved matrix.
Static shots (face, explode, hero) leave the links in the neutral CAD pose. Eyes, feelers and
hearts are render-only extras. Frames go to out/frames/<shot>/f_NNNN.png at 25 fps.
"""

import json
import math
import sys
from pathlib import Path

import bpy as b
from mathutils import Euler, Matrix, Vector

args = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
opt = lambda k, d=None: args[args.index(k) + 1] if k in args else d
SHOT = opt("--shot", "dance")
VERT = "--vertical" in args  # 1080x1920 for Reels
TAG = SHOT + ("_v" if VERT else "")
SAMPLES = int(opt("--samples", 24))
SCALE = float(opt("--scale", 1.0))  # resolution scale, 1.0 = 1920x1080
LIMIT = int(opt("--limit", 0))
STILL = opt("--still")
STILL_FRAME = int(opt("--frame", 1))
OUT = Path(__file__).resolve().parents[1] / "track-a-cad/out"
FPS, SRC_RATE = 25, 50
LEGS = ("LF", "LM", "LR", "RF", "RM", "RR")


def lin(h):
    h = h.lstrip("#")
    c = [int(h[i : i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(((v + 0.055) / 1.055) ** 2.4 if v > 0.04045 else v / 12.92 for v in c)


MARIGOLD, CORAL, SKY, CANVAS = lin("#FFB703"), lin("#FF5D8F"), lin("#00A6FB"), lin("#F7F6F2")
ease = lambda x: (lambda y: y * y * (3 - 2 * y))(min(max(x, 0.0), 1.0))


# ---------------------------------------------------------------- shot table ---
# frames at 25 fps. cam(u, t, ctx) returns az, el, dist, tz. face(t) returns (state, blinking).
# clip None keeps the CAD neutral pose.
def blinks(t, every=3.2):
    return (t % every) < 0.12


def dance_cam(c):
    beat = c["beat"]
    az = -0.5 + 0.32 * math.sin(2 * math.pi * (beat - 1) / 16)
    zoom = ease((beat - 14.2) / 1.8) if beat >= 14.2 else 0.0
    bump = 1 - 0.03 * math.exp(-((beat - 1) % 1.0) * 7)  # 3% push on every downbeat
    return dict(az=az, el=0.30 - 0.04 * zoom, dist=(520 - 110 * zoom) * bump, tz=40)


SHOTS = {
    "face": dict(clip=None, frames=60, stage="canvas", lens=85, macro=True,
                 cam=lambda u, t, c: dict(az=-0.05 - 0.12 * u, el=0.03, dist=270 - 20 * u, tz=60),
                 face=lambda t: ("happy" if t > 1.5 else "open", 0.85 < t < 0.97)),
    "explode": dict(clip=None, frames=120, stage="canvas", explode=True, floor_z=-135,
                    cam=lambda u, t, c: dict(az=-1.45 + 1.05 * ease(u / 0.85), el=0.34 - 0.06 * ease(u / 0.85), dist=1000 - 480 * ease(u / 0.85), tz=34 + 6 * ease(u / 0.85)),
                    face=lambda t: ("open", False)),
    "hero": dict(clip=None, frames=120, stage="canvas", bob=True,
                 cam=lambda u, t, c: dict(az=-0.95 + 1.3 * u, el=0.26 + 0.05 * math.sin(u * 3), dist=640 - 150 * ease(u), tz=44),
                 face=lambda t: ("happy" if 1.2 < t < 3.6 else "open", blinks(t, 2.2))),
    "wave": dict(clip="walk_forward_wave", frames=120, stage="canvas", follow=True,
                 cam=lambda u, t, c: dict(az=-0.55 + 0.12 * u, el=0.17, dist=470, tz=38),
                 face=lambda t: ("open", blinks(t))),
    "tripod": dict(clip="walk_forward_tripod", frames=120, stage="canvas", follow=True,
                   cam=lambda u, t, c: dict(az=-0.38 - 0.25 * u, el=0.3, dist=440 - 40 * u, tz=38),
                   face=lambda t: ("open", blinks(t, 2.6))),
    "crab": dict(clip="crab_left_tripod", frames=120, stage="canvas", follow=True, motion_blur=True,
                 cam=lambda u, t, c: dict(az=-0.55 - 1.25 * (1 - ease(t / 0.8)), el=0.24, dist=640, tz=46),
                 face=lambda t: ("happy", False)),
    "dance": dict(clip="dance", frames=240, stage="energy", follow=True, cam=lambda u, t, c: dance_cam(c), face=None, vmul=0.72),
    "heart": dict(clip=None, frames=30, stage="canvas", lens=85, macro=True, hearts=[0.05],
                  cam=lambda u, t, c: dict(az=-0.12 + 0.08 * u, el=0.04, dist=255 - 12 * u, tz=60), face=lambda t: ("heart", False)),
    "winkclose": dict(clip=None, frames=30, stage="canvas", lens=70, sparkles=[0.15],
                      cam=lambda u, t, c: dict(az=-0.22 + 0.06 * u, el=0.1, dist=310 - 16 * u, tz=60), face=lambda t: ("wink", False)),
    "rl": dict(clip="walk_forward_tripod", frames=120, stage="canvas", follow=True,
               cam=lambda u, t, c: dict(az=-0.5, el=0.26, dist=660, tz=34), face=lambda t: ("open", blinks(t, 2.4))),
    "wink": dict(clip=None, frames=60, stage="canvas", lens=70,
                 cam=lambda u, t, c: dict(az=-0.32 + 0.1 * u, el=0.14, dist=780 - 20 * u, tz=34),
                 face=lambda t: ("heart" if t < 1.0 else "wink", False), hearts=[0.1], sparkles=[1.0]),
}
shot = SHOTS[SHOT]
CLIP = shot["clip"]
motion = json.loads((OUT / "blender_motion.json").read_text())
clip = motion["clips"][CLIP] if CLIP else None
cues = dict(clip["cues"]) if clip and clip.get("cues") else None
beat_s = cues["beat_s"] if cues else None
groups = clip["groups"] if clip else list(motion["clips"]["dance"]["groups"])
src = clip["frames"] if clip else None
N = len(src) if src else 1
shift = Vector(clip["loop_shift"]) if clip else Vector((0, 0, 0))
nframes = shot["frames"]
if not cues and (shot.get("hearts") or shot.get("sparkles")):
    cues = dict(face=[], hearts=shot.get("hearts", []), sparkles=shot.get("sparkles", []), blinks=[], beat_s=None)

# ---------------------------------------------------------------- scene ---
b.ops.wm.read_factory_settings(use_empty=True)
b.ops.import_scene.gltf(filepath=str(OUT / "Crabby.glb"))
scene = b.context.scene
scene.render.fps = FPS
meshes = [o for o in scene.objects if o.type == "MESH"]
for o in meshes:
    if o.name.startswith("Route_"):
        o.hide_render = o.hide_viewport = True
meshes = [o for o in meshes if not o.name.startswith("Route_")]


def link_of(n):
    if n[:2] in LEGS and n[2:3] == "_":
        k, part = n[:2], n[3:]
        if part in ("ServoYaw", "Pedestal", "Rail", "Riser"):
            return "body"
        if part in ("Bridge", "ServoHip", "HornYaw", "Hanger"):
            return k + "yaw"
        if part.startswith(("Blade", "Cuff", "Foot", "ServoKnee")):
            return k + "shin"
        return k + "thigh"
    if n[0] in "LR":
        if n[1:] in ("ServoPitch", "Shoulder", "HornYaw", "Hanger"):
            return n[0] + "yaw"
        if n[1:] in ("Arm", "Claw", "HornPitch"):
            return n[0] + "claw"
    return "body"


def empty(name, loc=(0, 0, 0), parent=None):
    e = b.data.objects.new(name, None)
    scene.collection.objects.link(e)
    e.location = loc
    if parent:
        e.parent = parent
    return e


link = {g: empty("link_" + g) for g in groups}
b.context.view_layer.update()
for o in meshes:
    world = o.matrix_world.copy()  # the importer keeps its Y-up to Z-up conversion on the root
    o.parent = link[link_of(o.name)]
    o.matrix_parent_inverse = Matrix.Identity(4)
    o.matrix_world = world
body = link["body"]

for m in b.data.materials:
    bs = m.node_tree.nodes.get("Principled BSDF") if m.use_nodes else None
    if bs:
        bs.inputs["Roughness"].default_value = 0.5
        if "Specular IOR Level" in bs.inputs:
            bs.inputs["Specular IOR Level"].default_value = 0.3
        bs.inputs["Metallic"].default_value = 0.0
for o in meshes:
    if o.name.startswith(("Eye", "Smile")):
        for m in o.data.materials:
            bs = m.node_tree.nodes["Principled BSDF"]
            bs.inputs["Emission Color"].default_value = (0.06, 0.82, 1, 1)
            bs.inputs["Emission Strength"].default_value = 3.0


def glow(name, rgb, strength):
    m = b.data.materials.new(name)
    m.use_nodes = True
    bs = m.node_tree.nodes["Principled BSDF"]
    bs.inputs["Base Color"].default_value = (*rgb, 1)
    bs.inputs["Emission Color"].default_value = (*rgb, 1)
    bs.inputs["Emission Strength"].default_value = strength
    bs.inputs["Roughness"].default_value = 0.4
    return m


def pivot_for(obj, at=None, parent=None):
    pts = [obj.matrix_world @ Vector(p) for p in obj.bound_box]
    c = Vector([(min(p[i] for p in pts) + max(p[i] for p in pts)) / 2 for i in range(3)]) if at is None else Vector(at)
    p = empty("pivot_" + obj.name, c, parent or body)
    b.context.view_layer.update()
    obj.parent = p
    obj.matrix_parent_inverse = p.matrix_world.inverted()
    return p


# ---------------------------------------------------------------- face and extras ---
FACE_Y = -42.85
pivots = {k: pivot_for(b.data.objects[k]) for k in ("Eye1", "Eye-1", "Blush1", "Blush-1")}
eye_c = {k: pivots[k].location.copy() for k in ("Eye1", "Eye-1")}
feeler = {k: pivot_for(b.data.objects[k], at=(s * 15, 0, 86)) for k, s in (("Feeler1", 1), ("Feeler-1", -1))}


def flat_mesh(name, polys, mat, parent, loc, thick=0.35):
    verts, faces = [], []
    for poly in polys:
        n, k = len(verts), len(poly)
        verts += [(x, 0, z) for x, z in poly] + [(x, thick, z) for x, z in poly]
        faces.append(tuple(range(n, n + k)))
        faces.append(tuple(range(n + 2 * k - 1, n + k - 1, -1)))
        faces += [(n + i, n + (i + 1) % k, n + k + (i + 1) % k, n + k + i) for i in range(k)]
    me = b.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.update()
    for p in me.polygons:
        p.use_smooth = False
    o = b.data.objects.new(name, me)
    scene.collection.objects.link(o)
    o.data.materials.append(mat)
    o.parent = parent
    o.location = loc
    return o


def bar(cx, cz, length, width, ang):
    c, s = math.cos(ang), math.sin(ang)
    return [(cx + c * x - s * z, cz + s * x + c * z) for x, z in ((-length / 2, -width / 2), (length / 2, -width / 2), (length / 2, width / 2), (-length / 2, width / 2))]


def heart(scale):
    return [(scale * 16 * math.sin(t) ** 3 / 17, scale * (13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t)) / 17) for t in (2 * math.pi * i / 32 for i in range(32))]


cyan = b.data.objects["Eye1"].data.materials[0]
pink = glow("heart", (1.0, 0.18, 0.4), 5.0)
white = glow("spark", (1.0, 0.95, 0.7), 8.0)
caret, heart_eye = {}, {}
for k in ("Eye1", "Eye-1"):
    caret[k] = flat_mesh("caret_" + k, [bar(-1.5, 0.5, 3.4, 1.0, 0.75), bar(1.5, 0.5, 3.4, 1.0, -0.75)], cyan, pivots[k], (0, FACE_Y - eye_c[k].y, 0))
    heart_eye[k] = flat_mesh("heart_" + k, [heart(3.1)], pink, pivots[k], (0, FACE_Y - eye_c[k].y, 0))
    caret[k].hide_render = heart_eye[k].hide_render = True

fx = []
if cues:
    star = [bar(0, 0, 6, 1.1, 0), bar(0, 0, 6, 1.1, math.pi / 2), bar(0, 0, 4, 0.9, math.pi / 4), bar(0, 0, 4, 0.9, -math.pi / 4)]
    for kind, beats, n in (("fh", cues["hearts"], 3), ("sp", cues["sparkles"], 7)):
        for beat in beats:
            for i in range(n):
                o = flat_mesh(f"{kind}{beat}_{i}", [heart(4.5)] if kind == "fh" else star, pink if kind == "fh" else white, body, (0, FACE_Y, 62), 0.8)
                o.hide_render = True
                fx.append((kind, beat, i, n, o))

# ---------------------------------------------------------------- timing ---
frame_of = [STILL_FRAME] if STILL else list(range(1, nframes + 1))
if LIMIT:
    frame_of = frame_of[:LIMIT]
scene.frame_start, scene.frame_end = 1, max(frame_of)
t_of = lambda rf: (rf - 1) / FPS
src_index = lambda rf: int(round(t_of(rf) * SRC_RATE))  # absolute source frame including loops
beat_of = lambda rf: t_of(rf) / beat_s % 16 + 1 if beat_s else 0.0
bi = groups.index("body")


def src_matrix(gi, rf):
    loop, fi = divmod(src_index(rf), N)
    v = src[fi][16 * gi : 16 * gi + 16]
    m = Matrix([v[0:4], v[4:8], v[8:12], v[12:16]])
    m.translation += shift * loop
    return m


def key(obj, frame, **kw):
    for path, val in kw.items():
        setattr(obj, path, val)
        obj.keyframe_insert(path, frame=frame)


if src:
    prev_q = {}
    for rf in frame_of:
        for gi, g in enumerate(groups):
            loc, q, _ = src_matrix(gi, rf).decompose()
            if g in prev_q:
                q.make_compatible(prev_q[g])
            prev_q[g] = q
            link[g].rotation_mode = "QUATERNION"
            key(link[g], rf, location=loc, rotation_quaternion=q)


# ---------------------------------------------------------------- face states ---
def face_state(rf):
    if shot["face"]:
        return shot["face"](t_of(rf))
    bt = beat_of(rf)
    st = "open"
    for a, z, s in cues["face"]:
        if a <= bt < z:
            st = s
    blink = st == "open" and any(0 <= (bt - bb) * beat_s * FPS < 3 for bb in cues["blinks"])
    return st, blink


for rf in frame_of:
    st, blink = face_state(rf)
    for k in ("Eye1", "Eye-1"):
        wink = st == "wink" and k == "Eye1"
        plate_on = st == "open" or (st == "wink" and not wink)
        caret_on = st in ("happy", "squint") or wink
        heart_on = st == "heart"
        key(pivots[k], rf, scale=(1, 1, 0.08 if blink else 1.0))
        for o, on in ((b.data.objects[k], plate_on), (caret[k], caret_on), (heart_eye[k], heart_on)):
            o.hide_render = not on
            o.keyframe_insert("hide_render", frame=rf)
        if heart_on:
            s_ = 1.0 + 0.22 * math.exp(-((t_of(rf) / 0.6) % 1.0) * 6)
            key(heart_eye[k], rf, scale=(s_, s_, s_))
        if caret_on:
            key(caret[k], rf, scale=(1, 1, 0.55 if st == "squint" else 1.0))
    for k in ("Blush1", "Blush-1"):
        s_ = 1.0
        if cues:
            for hb in cues["hearts"] + cues["sparkles"]:
                dt = (beat_of(rf) - hb) if beat_s else (t_of(rf) - hb) / 0.6
                if 0 <= dt < 0.8:
                    s_ = 1.0 + 0.3 * math.exp(-dt * 5) * math.cos(dt * 7)
        key(pivots[k], rf, scale=(s_, 1, s_))

# feeler damped spring driven by body acceleration (render-only secondary motion)
dt_ = 1 / SRC_RATE
w0, zeta, GAIN = 2 * math.pi * 3.6, 0.22, 14.0
tilt = {1: {}, -1: {}}
if src:
    last_src = src_index(frame_of[-1])
    pos = []
    for f in range(last_src + 1):
        loop, fi = divmod(f, N)
        v = src[fi][16 * bi : 16 * bi + 16]
        m = Matrix([v[0:4], v[4:8], v[8:12], v[12:16]])
        m.translation += shift * loop
        pos.append(m)
    for s in (1, -1):
        st_ = [0.0, 0.0, 0.0, 0.0]
        for f in range(last_src + 1):
            if 0 < f < last_src:
                p0, p1, p2 = (pos[j] @ Vector((s * 15, 0, 86)) for j in (f - 1, f, f + 1))
                a_b = pos[f].to_3x3().inverted() @ ((p2 - 2 * p1 + p0) / dt_**2)
            else:
                a_b = Vector((0, 0, 0))
            for k in (0, 1):
                acc = -w0**2 * st_[k] - 2 * zeta * w0 * st_[2 + k] - GAIN * a_b[k] / 13.0
                st_[2 + k] += acc * dt_
                st_[k] += st_[2 + k] * dt_
            tilt[s][f] = (st_[0], st_[1])
lim = lambda v: max(-0.6, min(0.6, v))
for rf in frame_of:
    for k, s in (("Feeler1", 1), ("Feeler-1", -1)):
        tx, ty = tilt[s].get(src_index(rf), (0.0, 0.0))
        sway = math.radians(2.5) * math.sin(2 * math.pi * t_of(rf) * 1.1 + (0 if s > 0 else 1.7))
        key(feeler[k], rf, rotation_euler=Euler((-lim(ty), lim(tx) + sway, 0)))

# hearts rise and pop, sparkles burst
for kind, beat, i, n, o in fx:
    dur = 1.6 if kind == "fh" else 0.9
    for rf in frame_of:
        u = ((beat_of(rf) - beat) % 16) / dur if beat_s else (t_of(rf) - beat) / dur
        vis = 0 <= u < 1
        o.hide_render = not vis
        o.keyframe_insert("hide_render", frame=rf)
        if not vis:
            continue
        if kind == "fh":
            sc = 1.25 * math.sin(math.pi * min(1, u * 1.6)) if u < 0.6 else 1.25 * (1 - (u - 0.6) / 0.4) ** 0.8
            key(o, rf, location=((i - 1) * 16 + 4 * math.sin(u * 6 + i), FACE_Y - 6 - 8 * u, 62 + 34 * u + 8 * i), scale=(sc, sc, sc), rotation_euler=(0, 0, 0.3 * math.sin(u * 5 + i)))
        else:
            ang, r = 2 * math.pi * i / n + 0.4, 12 + 34 * (1 - (1 - u) ** 2)
            sc = 1.3 * math.sin(math.pi * u) ** 0.7
            key(o, rf, location=(r * math.cos(ang) * 1.1, FACE_Y - 6, 66 + r * math.sin(ang) * 0.9), scale=(sc, sc, sc), rotation_euler=(0, u * 3 + i, 0))

# ---------------------------------------------------------------- idle bob and explosion ---
if shot.get("bob"):
    for rf in frame_of:
        key(body, rf, location=(0, 0, 1.2 * math.sin(2 * math.pi * t_of(rf) / 1.6)))


def bbox_centre(o):
    pts = [o.matrix_world @ Vector(p) for p in o.bound_box]
    return Vector([(min(p[i] for p in pts) + max(p[i] for p in pts)) / 2 for i in range(3)])


def radial(c):
    r = Vector((c.x, c.y, 0))
    return r.normalized() if r.length > 1 else Vector((0, -1, 0))


def explode_offset(o):
    """(offset in mm when fully exploded, delay 0..0.4 of the assembly time), as in track-a-cad/render.py."""
    n = o.name
    if n == "Canopy" or n.startswith(("Blush", "Feeler")):
        return Vector((0, 0, 118)), 0.38
    if n.startswith(("Eye", "Smile", "Panel", "OLED", "Glass", "Bezel")):
        return Vector((0, -58, 104)), 0.36
    if n.startswith(("Cell", "Pack")) or n == "Foam":
        return Vector((0, 0, -62)), 0.04
    if n == "Belly":
        return Vector((0, 0, -105)), 0.0
    if n == "Frame":
        return Vector((0, 0, -20)), 0.1
    g = link_of(n)
    c = bbox_centre(o)
    if g != "body":
        tier = {"yaw": (24, 0.2), "thigh": (52, 0.14), "shin": (84, 0.08), "claw": (60, 0.22)}[g[2:] if g[:2] in LEGS else g[1:]]
        return radial(c) * tier[0] + Vector((0, 0, 6 if g.endswith("claw") else 0)), tier[1]
    if n[:2] in LEGS or (n[0] in "LR" and n[1:].startswith(("Servo", "Rail", "Pedestal", "Riser", "Hanger", "Shoulder"))):
        return radial(c) * 10 + Vector((0, 0, 4)), 0.24
    return Vector((0, 0, 46)), 0.3


if shot.get("explode"):
    ASSEMBLE_S = 4.0  # parts are home by 4.0 s, the last 0.8 s is held for the snap
    for o in meshes:
        d, delay = explode_offset(o)
        tgt = o.parent if o.parent.name.startswith("pivot_") else o
        base = tgt.location.copy()
        for rf in sorted(set(frame_of[::2] + [frame_of[-1]])):
            e = 1 - ease((t_of(rf) / ASSEMBLE_S - delay) / 0.6)  # 1 exploded, 0 assembled
            key(tgt, rf, location=base + d * e)

# ---------------------------------------------------------------- stage ---
# no floor is rendered: the compositor lays a pop-art backdrop and soft contact shadows under the robot
FLOOR_Z = shot.get("floor_z", 0.0)

scene.world = b.data.worlds.new("Studio")
scene.world.use_nodes = True
wt = scene.world.node_tree
bg = wt.nodes["Background"]
if shot["stage"] == "energy":  # marigold, coral, sky gradient wrapped around the dance
    tcw, sep, rng, ramp = (wt.nodes.new(t) for t in ("ShaderNodeTexCoord", "ShaderNodeSeparateXYZ", "ShaderNodeMapRange", "ShaderNodeValToRGB"))
    rng.inputs["From Min"].default_value, rng.inputs["From Max"].default_value = 0.0, 1.0
    ramp.color_ramp.elements[0].color, ramp.color_ramp.elements[1].color = (*MARIGOLD, 1), (*SKY, 1)
    ramp.color_ramp.elements.new(0.5).color = (*CORAL, 1)
    for a, c in ((tcw.outputs["Window"], sep.inputs["Vector"]), (sep.outputs["Y"], rng.inputs["Value"]), (rng.outputs["Result"], ramp.inputs["Fac"]), (ramp.outputs["Color"], bg.inputs["Color"])):
        wt.links.new(a, c)
    bg.inputs["Strength"].default_value = 1.1
else:
    bg.inputs["Color"].default_value = (*CANVAS, 1)
    bg.inputs["Strength"].default_value = 1.0


def light(kind, loc, energy, size, target=(0, 0, 40), color=(1, 0.97, 0.92)):
    b.ops.object.light_add(type=kind, location=loc)
    o = b.context.object
    o.data.energy, o.data.color = energy, color
    if kind == "AREA":
        o.data.size = size
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    return o


rig = empty("lightrig")
for o in (light("AREA", (-160, -240, 330), 1.7e5, 240), light("AREA", (260, -120, 160), 0.8e5, 200, color=MARIGOLD), light("AREA", (-230, 160, 220), 1.0e5, 220, color=SKY)):
    o.parent = rig

# ---------------------------------------------------------------- camera ---
target = empty("camtarget")
b.ops.object.camera_add()
cam = scene.camera = b.context.object
cam.data.lens = shot.get("lens", 50)
cam.data.sensor_fit = "HORIZONTAL"  # same horizontal field in 16:9 and 9:16
scene.render.resolution_x, scene.render.resolution_y = (1080, 1920) if VERT else (1920, 1080)
scene.render.resolution_percentage = 100
cam.data.clip_start, cam.data.clip_end = 5, 8000
cam.data.dof.use_dof = True
cam.data.dof.focus_object = target
cam.data.dof.aperture_fstop = 2.8 if shot.get("macro") else 5.0
cam.data.shift_x = shot.get("shift_x", 0.0)
cons = cam.constraints.new("TRACK_TO")
cons.target, cons.track_axis, cons.up_axis = target, "TRACK_NEGATIVE_Z", "UP_Y"

smooth = None
for rf in frame_of:
    t, u = t_of(rf), (rf - 1) / max(1, nframes - 1)
    p = Vector((0, 0, 0))
    if shot.get("follow") and src:
        bp = src_matrix(bi, rf).translation
        p = Vector((bp.x, bp.y, 0.0))
    smooth = p if smooth is None else smooth.lerp(p, 0.18)
    cs = shot["cam"](u, t, dict(beat=beat_of(rf), t=t))
    if VERT:
        cs["dist"] *= shot.get("vmul", 1.0)
    tgt = Vector((0, -42, cs["tz"])) if shot.get("macro") else smooth + Vector((0, 0, cs["tz"]))
    ce, se = math.cos(cs["el"]), math.sin(cs["el"])
    key(target, rf, location=tgt)
    key(cam, rf, location=tgt + Vector((cs["dist"] * ce * math.sin(cs["az"]), -cs["dist"] * ce * math.cos(cs["az"]), cs["dist"] * se)))
    key(rig, rf, location=(smooth.x, smooth.y, 0))

# ---------------------------------------------------------------- contact shadow anchors ---
from bpy_extras.object_utils import world_to_camera_view

feet = [o for o in meshes if o.name.endswith("_Foot")]
anchors = {}
rx_, ry_ = scene.render.resolution_x, scene.render.resolution_y
for rf in frame_of:
    scene.frame_set(rf)
    pts = {}

    def px(p):
        v = world_to_camera_view(scene, cam, Vector(p))
        return [v.x, 1 - v.y]

    bc = body.matrix_world.translation
    rec = dict(body=[px((bc.x + dx, bc.y + dy, FLOOR_Z)) for dx, dy in ((0, 0), (85, 0), (-85, 0), (0, 70), (0, -70))],
               feet=[px((c.x, c.y, FLOOR_Z)) + px((c.x + 16, c.y, FLOOR_Z)) for c in (bbox_centre(o) for o in feet)])
    anchors[rf] = rec
if shot.get("explode"):
    anchors = {}
(OUT / "frames").mkdir(exist_ok=True)
(OUT / "frames" / f"{TAG}_shadow.json").write_text(json.dumps(anchors))

# ---------------------------------------------------------------- render ---
scene.render.engine = "BLENDER_EEVEE"
for attr, val in (("taa_render_samples", SAMPLES), ("use_shadows", True), ("use_raytracing", False), ("use_gtao", True), ("shadow_ray_count", 2)):
    if hasattr(scene.eevee, attr):
        setattr(scene.eevee, attr, val)
if shot.get("motion_blur"):
    for attr, val in (("use_motion_blur", True), ("motion_blur_shutter", 0.5)):
        for holder in (scene.render, scene.eevee):
            if hasattr(holder, attr):
                setattr(holder, attr, val)
scene.render.resolution_percentage = int(100 * SCALE)
scene.view_settings.view_transform = "Standard"
scene.view_settings.exposure = 0.0
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGBA"
scene.render.film_transparent = True  # the compositor lays the pop-art backgrounds under the robot
if STILL:
    scene.frame_set(STILL_FRAME)
    scene.render.filepath = STILL
    b.ops.render.render(write_still=True)
else:
    folder = OUT / "frames" / TAG
    folder.mkdir(parents=True, exist_ok=True)
    scene.render.filepath = str(folder / "f_")
    b.ops.render.render(animation=True)
print("rendered", SHOT, len(frame_of), "frames")
