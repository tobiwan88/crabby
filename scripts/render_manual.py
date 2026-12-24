"""Render all 3D CAD step illustrations and part thumbnails for Crabby's Assembly Manual.

Usage:
    .venv/bin/python track-a-cad/assembly.py    # writes track-a-cad/out/Crabby.glb
    bash scripts/render_pcb.sh                  # board images
    blender -b -P scripts/render_manual.py -- [--samples 24] [--only step_03_cheek]

Outputs PNGs into docs/assembly-manual/img/ (git ignores them) using the TRMK Alpine Signal Pop
functional color-coding rules:
  - Neutral light/mid gray: already installed context parts
  - Marigold (#FFB703): current / newly installed part
  - Emerald (#00A859): bearings (MR52ZZ) & PCBs (Mainboard A4, Faceboard C)
  - Cobalt (#0077E6): bold 3D insertion / assembly arrows
  - Sky (#00A6FB): bus & servo cables, glowing OLED face
  - Coral (#FF5D8F): elastomer, blush, feelers, claws, highlight details
  - Ink (#22182C): dark servo housings & fasteners
"""

import math
import shutil
import sys
from pathlib import Path

import bpy
from mathutils import Matrix, Vector

ROOT = Path(__file__).resolve().parents[1]
CAD_OUT = ROOT / "track-a-cad/out"
IMG_OUT = ROOT / "docs/assembly-manual/img"
IMG_OUT.mkdir(parents=True, exist_ok=True)

# Parse CLI args after '--'
argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
SAMPLES = 24
ONLY = None
i = 0
while i < len(argv):
    if argv[i] == "--samples" and i + 1 < len(argv):
        SAMPLES = int(argv[i + 1])
        i += 2
    elif argv[i] == "--only" and i + 1 < len(argv):
        ONLY = set(argv[i + 1].split(","))
        i += 2
    else:
        i += 1


def lin(hex_col: str):
    h = hex_col.lstrip("#")
    c = [int(h[k : k + 2], 16) / 255.0 for k in (0, 2, 4)]
    return tuple(((v + 0.055) / 1.055) ** 2.4 if v > 0.04045 else v / 12.92 for v in c)


def make_mat(name, hex_col, roughness=0.42, metallic=0.0, coat=0.08, emit_strength=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bs = m.node_tree.nodes.get("Principled BSDF")
    c = lin(hex_col)
    bs.inputs["Base Color"].default_value = (*c, 1.0)
    bs.inputs["Roughness"].default_value = roughness
    bs.inputs["Metallic"].default_value = metallic
    if "Specular IOR Level" in bs.inputs:
        bs.inputs["Specular IOR Level"].default_value = 0.36
    if "Coat Weight" in bs.inputs:
        bs.inputs["Coat Weight"].default_value = coat
    if emit_strength > 0:
        bs.inputs["Emission Color"].default_value = (*c, 1.0)
        bs.inputs["Emission Strength"].default_value = emit_strength
    return m


def setup_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(CAD_OUT / "Crabby.glb"))
    scene = bpy.context.scene

    # World: warm off-white #F7F6F2 studio matching --trmk-bg
    scene.world = bpy.data.worlds.new("TRMK_Manual_Studio")
    scene.world.use_nodes = True
    nt = scene.world.node_tree
    nt.nodes.clear()
    bg_cam = nt.nodes.new("ShaderNodeBackground")
    bg_cam.inputs["Color"].default_value = (*lin("#F7F6F2"), 1.0)
    bg_cam.inputs["Strength"].default_value = 1.0

    bg_lit = nt.nodes.new("ShaderNodeBackground")
    bg_lit.inputs["Color"].default_value = (*lin("#F7F6F2"), 1.0)
    bg_lit.inputs["Strength"].default_value = 0.65

    lp = nt.nodes.new("ShaderNodeLightPath")
    mix = nt.nodes.new("ShaderNodeMixShader")
    out = nt.nodes.new("ShaderNodeOutputWorld")
    nt.links.new(lp.outputs["Is Camera Ray"], mix.inputs["Fac"])
    nt.links.new(bg_lit.outputs["Background"], mix.inputs[1])
    nt.links.new(bg_cam.outputs["Background"], mix.inputs[2])
    nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])

    # Soft studio lighting
    def add_area(name, loc, target, energy, size, color=(1.0, 1.0, 1.0)):
        bpy.ops.object.light_add(type="AREA", location=loc)
        o = bpy.context.object
        o.name = name
        o.data.energy = energy
        o.data.size = size
        o.data.color = color
        o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        return o

    add_area("Key", (-220, -320, 360), (0, 0, 20), 4.0e5, 280, (1.0, 0.99, 0.97))
    add_area("Fill", (300, -180, 220), (0, 0, 20), 2.1e5, 340, (0.95, 0.98, 1.0))
    add_area("RimTop", (30, 300, 320), (0, 0, 30), 2.2e5, 260, (1.0, 0.97, 0.92))
    add_area("UnderBounce", (0, -160, -180), (0, 0, -20), 0.7e5, 320, (0.98, 0.97, 0.95))

    # Camera + target
    target = bpy.data.objects.new("CamTarget", None)
    scene.collection.objects.link(target)
    bpy.ops.object.camera_add()
    cam = scene.camera = bpy.context.object
    cam.data.lens = 62
    cam.data.sensor_fit = "HORIZONTAL"
    cam.data.clip_start = 1
    cam.data.clip_end = 5000
    cons = cam.constraints.new("TRACK_TO")
    cons.target = target
    cons.track_axis = "TRACK_NEGATIVE_Z"
    cons.up_axis = "UP_Y"

    # Cycles + Metal GPU
    scene.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.get_devices()
    if any(d.type == "METAL" for d in prefs.devices):
        prefs.compute_device_type = "METAL"
        for d in prefs.devices:
            d.use = d.type == "METAL"
        scene.cycles.device = "GPU"
    scene.cycles.samples = SAMPLES
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 6
    scene.cycles.diffuse_bounces = 3
    scene.cycles.glossy_bounces = 3
    scene.render.film_transparent = False
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.exposure = 0.05

    # Materials
    mats = {
        # Functional coding
        "neutral_light": make_mat("NeutralLight", "#DFDCD5", roughness=0.46, coat=0.05),
        "neutral_mid": make_mat("NeutralMid", "#B9B5AD", roughness=0.48, coat=0.04),
        "neutral_dark": make_mat("NeutralDark", "#554A61", roughness=0.45, coat=0.06),
        "marigold": make_mat("Marigold", "#FFB703", roughness=0.35, coat=0.14),
        "emerald": make_mat("Emerald", "#00A859", roughness=0.34, coat=0.16),
        "cobalt": make_mat("Cobalt", "#0077E6", roughness=0.30, coat=0.15, emit_strength=0.18),
        "sky": make_mat("Sky", "#00A6FB", roughness=0.34, coat=0.12),
        "coral": make_mat("Coral", "#FF5D8F", roughness=0.38, coat=0.12),
        "ink": make_mat("Ink", "#2B2236", roughness=0.42, coat=0.08),
        "brass": make_mat("Brass", "#E0A43B", roughness=0.25, metallic=0.88, coat=0.05),
        "metal": make_mat("Metal", "#D2CFD8", roughness=0.26, metallic=0.82, coat=0.0),
        "glass": make_mat("Glass", "#22182C", roughness=0.10, coat=0.50),
        "glow": make_mat("Glow", "#00A6FB", roughness=0.20, emit_strength=3.2),
        # Hero natural Crabby palette (Cream, Mint, Peach)
        "cream": make_mat("Cream", "#F4EFE4", roughness=0.40, coat=0.10),
        "mint": make_mat("Mint", "#74C7B8", roughness=0.38, coat=0.10),
        "peach": make_mat("Peach", "#FF8C73", roughness=0.38, coat=0.12),
    }

    # Store original world transforms
    meshes = [o for o in scene.objects if o.type == "MESH"]
    bpy.context.view_layer.update()
    base_mats = {o.name: o.matrix_world.copy() for o in meshes}

    return scene, cam, target, mats, meshes, base_mats


def create_arrow(name, start, end, radius=1.35, head_radius=3.4, head_len=6.5, mat=None):
    """Create a bold 3D Cobalt assembly arrow from start to end."""
    p0 = Vector(start)
    p1 = Vector(end)
    vec = p1 - p0
    length = vec.length
    if length < 1e-3:
        return []
    direction = vec.normalized()
    shaft_len = max(1.0, length - head_len)
    rot = direction.to_track_quat("Z", "Y").to_euler()

    created = []
    # Shaft
    bpy.ops.mesh.primitive_cylinder_add(
        vertices=24, radius=radius, depth=shaft_len,
        location=p0 + direction * (shaft_len / 2.0), rotation=rot
    )
    shaft = bpy.context.object
    shaft.name = f"{name}_shaft"
    if mat:
        shaft.data.materials.append(mat)
    created.append(shaft)

    # Head cone
    bpy.ops.mesh.primitive_cone_add(
        vertices=24, radius1=head_radius, radius2=0.0, depth=head_len,
        location=p0 + direction * (shaft_len + head_len / 2.0), rotation=rot
    )
    head = bpy.context.object
    head.name = f"{name}_head"
    if mat:
        head.data.materials.append(mat)
    created.append(head)
    return created


def create_insert_cylinder(name, loc, axis=(0, 1, 0), radius=1.6, depth=4.0, mat=None):
    """Small brass heat-set insert representation."""
    rot = Vector(axis).normalized().to_track_quat("Z", "Y").to_euler()
    bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=radius, depth=depth, location=loc, rotation=rot)
    o = bpy.context.object
    o.name = name
    if mat:
        o.data.materials.append(mat)
    return [o]


def bbox_of(objs):
    pts = []
    for o in objs:
        if o.hide_render:
            continue
        for corner in o.bound_box:
            pts.append(o.matrix_world @ Vector(corner))
    if not pts:
        return Vector((0, 0, 0)), Vector((10, 10, 10))
    mn = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    mx = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return (mn + mx) * 0.5, mx - mn


def frame_camera(cam, target, objs, az_deg=-32, el_deg=24, margin=1.35):
    bpy.context.view_layer.update()
    center, size = bbox_of(objs)
    target.location = center
    radius = max(size.length * 0.5, 5.0)
    # Compute distance from lens & sensor width (36mm default)
    fov = 2.0 * math.atan(18.0 / cam.data.lens)
    dist = (radius / math.sin(fov * 0.5)) * margin
    az = math.radians(az_deg)
    el = math.radians(el_deg)
    cam.location = center + Vector((
        dist * math.cos(el) * math.sin(az),
        -dist * math.cos(el) * math.cos(az),
        dist * math.sin(el),
    ))
    bpy.context.view_layer.update()


def set_mat(o, mat):
    o.data.materials.clear()
    o.data.materials.append(mat)


def reset_all(meshes, base_mats, temp_objs):
    for o in temp_objs:
        if o and o.name in bpy.data.objects:
            bpy.data.objects.remove(o, do_unlink=True)
    temp_objs.clear()
    for o in meshes:
        o.matrix_world = base_mats[o.name].copy()
        o.hide_render = True
        o.hide_viewport = True


def render_to(scene, filename, res=(1000, 700)):
    if ONLY is not None and Path(filename).stem not in ONLY:
        return
    scene.render.resolution_x = res[0]
    scene.render.resolution_y = res[1]
    out_path = IMG_OUT / filename
    scene.render.filepath = str(out_path)
    bpy.ops.render.render(write_still=True)
    print(f"[rendered] {out_path.name}")


def copy_board_images():
    for board in ("main", "face"):
        for side in ("top", "bottom"):
            source = ROOT / f".artifacts/renders/{board}-{side}.png"
            if source.exists():
                shutil.copy(source, IMG_OUT / f"{board}-pcba-{side}.png")
            else:
                print(f"[missing] {source.name}, run scripts/render_pcb.sh")


def main():
    copy_board_images()
    scene, cam, target, mats, meshes, base_mats = setup_scene()
    by_name = {o.name: o for o in meshes}
    temp_objs = []

    def show(predicate, mat_fn=None, offset=None):
        shown = []
        for o in meshes:
            if predicate(o.name):
                o.hide_render = False
                o.hide_viewport = False
                if mat_fn:
                    set_mat(o, mat_fn(o.name))
                if offset is not None:
                    o.matrix_world = Matrix.Translation(Vector(offset)) @ o.matrix_world
                shown.append(o)
        return shown

    PCB_PREFIXES = ("PCB", "WROOM", "Shield", "USB", "XT30", "IMU", "Polymer", "LHeader", "RHeader",
                    "LPins", "RPins", "LJR", "RJR", "J5", "J6", "J7", "SW1", "SW2", "D1", "D2", "D4",
                    "F1", "L2", "L3", "U2", "U4", "U5", "U6", "U7", "U8", "U9",
                    "J8", "Q1", "U10", "U11")

    def is_pcb_part(n):
        if n in PCB_PREFIXES or n.startswith(("LJR", "RJR", "Polymer", "XT30", "BoardPost")):
            return True
        if (n.startswith("R") or n.startswith("C")) and n[1:].isdigit():
            return True
        return False

    def is_leg_part(n, prefix=None):
        legs = (prefix,) if prefix else ("LF_", "LM_", "LR_", "RF_", "RM_", "RR_")
        return any(n.startswith(p) for p in legs)

    def hero_mat(n):
        if n.startswith(("Eye", "Smile")):
            return mats["glow"]
        if n in ("Glass", "OLED", "Panel"):
            return mats["glass"]
        if n in ("Canopy", "Chassis", "PackGuard"):
            return mats["cream"]
        if n in ("LClaw", "RClaw", "Bezel") or n.startswith(("Blush", "Feeler", "AntennaLED")):
            return mats["peach"]
        if n in ("PCB", "Faceboard") or "MR52" in n:
            return mats["emerald"]
        if "Horn" in n or "Hub" in n:
            return mats["marigold"]
        if "Servo" in n:
            return mats["ink"]
        if is_leg_part(n) or n in ("LShoulder", "RShoulder", "LArm", "RArm"):
            return mats["mint"]
        if n.startswith("Route_"):
            return mats["sky"]
        if n in ("Shield", "USB", "PinHip", "PinKnee") or "Pin" in n or n.startswith("BoardPost"):
            return mats["metal"]
        return mats["neutral_dark"]

    # ------------------------------------------------------------------
    # 1. HERO RENDER (Crabby assembled, friendly 3/4 view)
    # ------------------------------------------------------------------
    if ONLY is None or "hero_crabby" in ONLY:
        reset_all(meshes, base_mats, temp_objs)
        vis = show(lambda n: not n.startswith("Route_"), hero_mat)
        frame_camera(cam, target, vis, az_deg=-28, el_deg=20, margin=1.18)
        render_to(scene, "hero_crabby.png", (1200, 900))

    # ------------------------------------------------------------------
    # 2. STEP 01: Fit Coupon & Servo Gauges (imported from STL)
    # ------------------------------------------------------------------
    if ONLY is None or "step_01_gauges" in ONLY:
        reset_all(meshes, base_mats, temp_objs)
        stls = [
            ("FitCoupon.stl", (-34, 0, 0), mats["marigold"]),
            ("AFRCGauge.stl", (8, -14, 0), mats["neutral_light"]),
            ("KneeGauge.stl", (8, 16, 0), mats["sky"]),
            ("ArmGauge.stl", (42, 0, 0), mats["coral"]),
        ]
        vis = []
        for fname, loc, mat in stls:
            p = CAD_OUT / fname
            if p.exists():
                bpy.ops.wm.stl_import(filepath=str(p))
                o = bpy.context.object
                c, s = bbox_of([o])
                o.matrix_world = Matrix.Translation(Vector(loc) - Vector((c.x, c.y, c.z - s.z * 0.5))) @ o.matrix_world
                set_mat(o, mat)
                temp_objs.append(o)
                vis.append(o)
        frame_camera(cam, target, vis, az_deg=-24, el_deg=38, margin=1.22)
        render_to(scene, "step_01_gauges.png", (1000, 700))

    # ------------------------------------------------------------------
    # 3. STEP 02: 3 Servo Types & 90° Centering
    # ------------------------------------------------------------------
    if ONLY is None or "step_02_servos" in ONLY:
        reset_all(meshes, base_mats, temp_objs)
        # Pick one of each servo type + its horn, normalize positions side by side
        groups = [
            (["LF_ServoYaw", "LF_HornYaw"], Vector((-30, 0, 0)), mats["marigold"]),
            (["LF_ServoKnee", "LF_HornKnee"], Vector((0, 0, 0)), mats["sky"]),
            (["LServoYaw", "LHornYaw"], Vector((30, 0, 0)), mats["coral"]),
        ]
        vis = []
        for names, dst, horn_mat in groups:
            objs = [by_name[n] for n in names if n in by_name]
            for o in objs:
                o.hide_render = False
                o.hide_viewport = False
            c, _ = bbox_of(objs)
            for idx, o in enumerate(objs):
                extra = Vector((0, 0, 10)) if idx == 1 else Vector((0, 0, 0))
                o.matrix_world = Matrix.Translation(dst - c + extra) @ o.matrix_world
                set_mat(o, horn_mat if idx == 1 else mats["ink"])
                vis.append(o)
            # Arrow pointing down onto horn
            temp_objs += create_arrow(f"arr_{names[0]}", dst + Vector((0, 0, 26)), dst + Vector((0, 0, 13)),
                                      radius=0.9, head_radius=2.3, head_len=4.5, mat=mats["cobalt"])
        vis += temp_objs
        frame_camera(cam, target, vis, az_deg=-25, el_deg=24, margin=1.25)
        render_to(scene, "step_02_servos.png", (1000, 700))

    # ------------------------------------------------------------------
    # 4. STEP 03: Cheek Plate + M2x4 Heat-Set Insert + Drive Tenon
    # ------------------------------------------------------------------
    if ONLY is None or "step_03_cheek" in ONLY:
        reset_all(meshes, base_mats, temp_objs)
        cheek = by_name["LF_Cheek"]
        drive = by_name["LF_Drive"]
        cheek.hide_render = cheek.hide_viewport = False
        drive.hide_render = drive.hide_viewport = False
        set_mat(cheek, mats["marigold"])
        set_mat(drive, mats["neutral_light"])
        cc, _ = bbox_of([cheek])
        dc, _ = bbox_of([drive])
        sep = (dc - cc).normalized()
        drive.matrix_world = Matrix.Translation(sep * 16) @ drive.matrix_world
        # Brass heat-set insert floating between Cheek & Drive
        ins_pos = cc + sep * 7.5
        temp_objs += create_insert_cylinder("Insert_M2", ins_pos, axis=sep, radius=1.7, depth=4.0, mat=mats["brass"])
        temp_objs += create_arrow("arr_ins", ins_pos + sep * 10, ins_pos + sep * 2.5,
                                  radius=0.85, head_radius=2.1, head_len=4.0, mat=mats["cobalt"])
        vis = [cheek, drive] + temp_objs
        frame_camera(cam, target, vis, az_deg=-38, el_deg=28, margin=1.28)
        render_to(scene, "step_03_cheek.png", (1000, 700))

    # ------------------------------------------------------------------
    # 5. STEP 04: Shin (Foot + Knee Servo + Removable Blade1)
    # ------------------------------------------------------------------
    if ONLY is None or "step_04_shin" in ONLY:
        reset_all(meshes, base_mats, temp_objs)
        foot = by_name["LF_Foot"]
        servo = by_name["LF_ServoKnee"]
        blade = by_name["LF_Blade1"]
        for o in (foot, servo, blade):
            o.hide_render = o.hide_viewport = False
        set_mat(foot, mats["neutral_light"])
        set_mat(servo, mats["ink"])
        set_mat(blade, mats["marigold"])
        fc, _ = bbox_of([foot])
        bc, _ = bbox_of([blade])
        sep = (bc - fc)
        sep.z = 0
        sep = sep.normalized() if sep.length > 0.1 else Vector((0, -1, 0))
        blade.matrix_world = Matrix.Translation(sep * 15) @ blade.matrix_world
        bc2, _ = bbox_of([blade])
        temp_objs += create_arrow("arr_blade", bc2 + sep * 8, bc2 - sep * 4,
                                  radius=0.85, head_radius=2.1, head_len=4.0, mat=mats["cobalt"])
        vis = [foot, servo, blade] + temp_objs
        frame_camera(cam, target, vis, az_deg=-42, el_deg=22, margin=1.25)
        render_to(scene, "step_04_shin.png", (1000, 700))

    # ------------------------------------------------------------------
    # 6. STEP 05: Complete Single Leg Exploded (with Emerald Bearings)
    # ------------------------------------------------------------------
    if ONLY is None or "step_05_leg" in ONLY:
        reset_all(meshes, base_mats, temp_objs)
        def leg_mat(n):
            if "MR52" in n:
                return mats["emerald"]
            if n in ("LF_Cheek", "LF_Drive"):
                return mats["marigold"]
            if "Servo" in n:
                return mats["ink"]
            if "Horn" in n or "Hub" in n:
                return mats["coral"]
            if "Pin" in n:
                return mats["metal"]
            return mats["neutral_light"]
        vis = show(lambda n: n.startswith("LF_") and not n.startswith(("LF_Dot", "LF_Button", "LF_ServoYaw", "LF_HornYaw")), leg_mat)
        # Explode Drive & Bearings slightly outward for clarity
        cc, _ = bbox_of([by_name["LF_Cheek"]])
        dc, _ = bbox_of([by_name["LF_Drive"]])
        sep = (dc - cc).normalized()
        by_name["LF_Drive"].matrix_world = Matrix.Translation(sep * 10) @ by_name["LF_Drive"].matrix_world
        for bname in ("LF_MR52Hip", "LF_MR52Knee"):
            if bname in by_name:
                by_name[bname].matrix_world = Matrix.Translation(-sep * 8) @ by_name[bname].matrix_world
                bc, _ = bbox_of([by_name[bname]])
                temp_objs += create_arrow(f"arr_{bname}", bc - sep * 12, bc - sep * 2,
                                          radius=0.8, head_radius=2.0, head_len=3.8, mat=mats["cobalt"])
        vis += temp_objs
        frame_camera(cam, target, vis, az_deg=-48, el_deg=24, margin=1.22)
        render_to(scene, "step_05_leg.png", (1000, 700))

    # ------------------------------------------------------------------
    # 7. STEP 06: Chassis + 8 Yaw Servos + Sky Lead Routes
    # ------------------------------------------------------------------
    if ONLY is None or "step_06_chassis" in ONLY:
        reset_all(meshes, base_mats, temp_objs)
        yaw_servos = ("LF_ServoYaw", "LM_ServoYaw", "LR_ServoYaw",
                      "RF_ServoYaw", "RM_ServoYaw", "RR_ServoYaw",
                      "LServoYaw", "RServoYaw")
        vis = show(lambda n: n == "Chassis", lambda n: mats["neutral_light"])
        vis += show(lambda n: n in yaw_servos, lambda n: mats["marigold"], offset=(0, 0, 14))
        vis += show(lambda n: n.startswith("Route_") and ("Yaw" in n), lambda n: mats["sky"])
        for sn in ("LF_ServoYaw", "RF_ServoYaw", "LServoYaw", "RServoYaw"):
            c, _ = bbox_of([by_name[sn]])
            temp_objs += create_arrow(f"arr_{sn}", c + Vector((0, 0, 22)), c + Vector((0, 0, 8)),
                                      radius=1.1, head_radius=2.8, head_len=5.5, mat=mats["cobalt"])
        vis += temp_objs
        frame_camera(cam, target, vis, az_deg=-28, el_deg=36, margin=1.18)
        render_to(scene, "step_06_chassis.png", (1000, 700))

    # ------------------------------------------------------------------
    # 8. STEP 07: Battery Pack 103450, Foam & Keyed PackGuard
    # ------------------------------------------------------------------
    if ONLY is None or "step_07_pack" in ONLY:
        reset_all(meshes, base_mats, temp_objs)
        yaw_servos = ("LF_ServoYaw", "LM_ServoYaw", "LR_ServoYaw",
                      "RF_ServoYaw", "RM_ServoYaw", "RR_ServoYaw",
                      "LServoYaw", "RServoYaw")
        vis = show(lambda n: n == "Chassis", lambda n: mats["neutral_light"])
        vis += show(lambda n: n in yaw_servos, lambda n: mats["neutral_dark"])
        vis += show(lambda n: n == "Pack_103450", lambda n: mats["sky"], offset=(0, 0, 10))
        vis += show(lambda n: n == "Foam", lambda n: mats["coral"], offset=(0, 0, 22))
        vis += show(lambda n: n == "PackGuard", lambda n: mats["marigold"], offset=(0, 0, 38))
        vis += show(lambda n: n in ("Route_Pack", "Route_PackNTC"), lambda n: mats["sky"])
        pg_c, _ = bbox_of([by_name["PackGuard"]])
        temp_objs += create_arrow("arr_pg", pg_c + Vector((0, 0, 22)), pg_c + Vector((0, 0, 6)),
                                  radius=1.4, head_radius=3.5, head_len=6.5, mat=mats["cobalt"])
        vis += temp_objs
        frame_camera(cam, target, vis, az_deg=-32, el_deg=32, margin=1.20)
        render_to(scene, "step_07_pack.png", (1000, 700))

    # ------------------------------------------------------------------
    # 9. STEP 08: Mainboard A4 (Emerald) + Harness + 6 Legs
    # ------------------------------------------------------------------
    if ONLY is None or "step_08_board" in ONLY:
        reset_all(meshes, base_mats, temp_objs)
        vis = show(lambda n: n == "Chassis" or is_leg_part(n),
                   lambda n: mats["neutral_dark"] if "Servo" in n else mats["neutral_light"])
        vis += show(lambda n: n in ("Pack_103450", "PackGuard", "Foam"), lambda n: mats["neutral_mid"])
        def pcb_mat(n):
            if n == "PCB":
                return mats["emerald"]
            if n in ("Shield", "USB") or n.startswith("BoardPost"):
                return mats["metal"]
            if n in ("XT30", "XT30Mate", "LPins", "RPins"):
                return mats["marigold"]
            return mats["ink"]
        vis += show(is_pcb_part, pcb_mat, offset=(0, 0, 24))
        vis += show(lambda n: n.startswith("Route_") and n != "Route_FaceJ1", lambda n: mats["sky"])
        pc, _ = bbox_of([by_name["PCB"]])
        temp_objs += create_arrow("arr_pcb1", pc + Vector((-20, 0, 24)), pc + Vector((-20, 0, 6)),
                                  radius=1.4, head_radius=3.6, head_len=6.5, mat=mats["cobalt"])
        temp_objs += create_arrow("arr_pcb2", pc + Vector((20, 0, 24)), pc + Vector((20, 0, 6)),
                                  radius=1.4, head_radius=3.6, head_len=6.5, mat=mats["cobalt"])
        vis += temp_objs
        frame_camera(cam, target, vis, az_deg=-28, el_deg=30, margin=1.16)
        render_to(scene, "step_08_board.png", (1000, 700))

    # ------------------------------------------------------------------
    # 10. STEP 09: Bezel, OLED Glass & Faceboard Rev C
    # ------------------------------------------------------------------
    if ONLY is None or "step_09_face" in ONLY:
        reset_all(meshes, base_mats, temp_objs)
        vis = show(lambda n: n == "Canopy", lambda n: mats["neutral_light"])
        vis += show(lambda n: n == "Bezel", lambda n: mats["marigold"], offset=(0, -18, 0))
        vis += show(lambda n: n in ("Glass", "OLED", "Panel"), lambda n: mats["glass"], offset=(0, -12, 0))
        vis += show(lambda n: n.startswith(("Eye", "Smile")), lambda n: mats["glow"], offset=(0, -12, 0))
        vis += show(lambda n: n == "OLEDFlex", lambda n: mats["coral"], offset=(0, -6, 0))
        vis += show(lambda n: n in ("Faceboard", "ToFSensor", "FaceJ1", "FaceJ2"),
                    lambda n: mats["emerald"] if n == "Faceboard" else mats["ink"], offset=(0, 14, 0))
        vis += show(lambda n: n == "Route_FaceJ1", lambda n: mats["sky"], offset=(0, 14, 0))
        bc, _ = bbox_of([by_name["Bezel"]])
        temp_objs += create_arrow("arr_bez", bc + Vector((0, -20, 0)), bc + Vector((0, -4, 0)),
                                  radius=1.2, head_radius=3.0, head_len=5.5, mat=mats["cobalt"])
        vis += temp_objs
        frame_camera(cam, target, vis, az_deg=-36, el_deg=18, margin=1.22)
        render_to(scene, "step_09_face.png", (1000, 700))

    # ------------------------------------------------------------------
    # 11. STEP 10: Arms, Shoulders & Claws (L / R)
    # ------------------------------------------------------------------
    if ONLY is None or "step_10_arms" in ONLY:
        reset_all(meshes, base_mats, temp_objs)
        vis = show(lambda n: n == "Chassis" or is_leg_part(n), lambda n: mats["neutral_light"])
        arm_parts = ("LShoulder", "RShoulder", "LServoPitch", "RServoPitch",
                     "LHornYaw", "RHornYaw", "LHornPitch", "RHornPitch",
                     "LArm", "RArm", "LClaw", "RClaw", "LServoYaw", "RServoYaw")
        def arm_mat(n):
            if n in ("LClaw", "RClaw"):
                return mats["coral"]
            if "Servo" in n:
                return mats["ink"]
            return mats["marigold"]
        vis += show(lambda n: n in arm_parts, arm_mat)
        for cname in ("LClaw", "RClaw"):
            by_name[cname].matrix_world = Matrix.Translation(Vector((0, -14, 0))) @ by_name[cname].matrix_world
            cc, _ = bbox_of([by_name[cname]])
            temp_objs += create_arrow(f"arr_{cname}", cc + Vector((0, -16, 0)), cc + Vector((0, -4, 0)),
                                      radius=1.1, head_radius=2.8, head_len=5.5, mat=mats["cobalt"])
        vis += temp_objs
        frame_camera(cam, target, vis, az_deg=-18, el_deg=22, margin=1.18)
        render_to(scene, "step_10_arms.png", (1000, 700))

    # ------------------------------------------------------------------
    # 12. STEP 11: Canopy, Antenna Feelers & Blush Pads
    # ------------------------------------------------------------------
    if ONLY is None or "step_11_canopy" in ONLY:
        reset_all(meshes, base_mats, temp_objs)
        top_parts = ("Canopy", "Bezel", "Glass", "OLED", "Panel", "OLEDFlex",
                     "Faceboard", "ToFSensor", "FaceJ1", "FaceJ2")
        vis = show(lambda n: not n.startswith(("Route_", "Feeler", "Blush", "AntennaLED", "Eye", "Smile")) and n not in top_parts,
                   lambda n: mats["emerald"] if n == "PCB" else (mats["neutral_dark"] if "Servo" in n else mats["neutral_light"]))
        vis += show(lambda n: n in top_parts or n.startswith(("Eye", "Smile")),
                    lambda n: mats["marigold"] if n == "Canopy" else (mats["glow"] if n.startswith(("Eye", "Smile")) else mats["glass"]),
                    offset=(0, 0, 26))
        vis += show(lambda n: n.startswith(("Feeler", "Blush", "AntennaLED")),
                    lambda n: mats["coral"], offset=(0, 0, 44))
        cc, _ = bbox_of([by_name["Canopy"]])
        temp_objs += create_arrow("arr_can", cc + Vector((0, 0, 36)), cc + Vector((0, 0, 16)),
                                  radius=1.5, head_radius=3.8, head_len=7.0, mat=mats["cobalt"])
        vis += temp_objs
        frame_camera(cam, target, vis, az_deg=-28, el_deg=24, margin=1.18)
        render_to(scene, "step_11_canopy.png", (1000, 700))

    # ------------------------------------------------------------------
    # 13. STEP 12: Final Completed Robot (Bring-up & Play)
    # ------------------------------------------------------------------
    if ONLY is None or "step_12_complete" in ONLY:
        reset_all(meshes, base_mats, temp_objs)
        vis = show(lambda n: not n.startswith("Route_"), hero_mat)
        frame_camera(cam, target, vis, az_deg=26, el_deg=16, margin=1.16)
        render_to(scene, "step_12_complete.png", (1000, 700))

    # ------------------------------------------------------------------
    # 14. PART THUMBNAILS (360x270)
    # ------------------------------------------------------------------
    thumbs = [
        ("part_chassis.png", ["Chassis"], mats["cream"], -30, 34),
        ("part_canopy.png", ["Canopy"], mats["cream"], -28, 22),
        ("part_cheek.png", ["LF_Cheek"], mats["mint"], -38, 26),
        ("part_drive.png", ["LF_Drive"], mats["mint"], -38, 26),
        ("part_foot.png", ["LF_Foot"], mats["mint"], -38, 24),
        ("part_blade1.png", ["LF_Blade1"], mats["mint"], -38, 24),
        ("part_bridge.png", ["LF_Bridge"], mats["mint"], -38, 26),
        ("part_shoulder.png", ["LShoulder"], mats["mint"], -32, 26),
        ("part_claw.png", ["LClaw"], mats["peach"], -24, 24),
        ("part_bezel.png", ["Bezel"], mats["peach"], -28, 22),
        ("part_feeler.png", ["Feeler1"], mats["peach"], -26, 22),
        ("part_packguard.png", ["PackGuard"], mats["cream"], -28, 34),
    ]
    for fname, names, mat, az, el in thumbs:
        if ONLY is not None and Path(fname).stem not in ONLY:
            continue
        reset_all(meshes, base_mats, temp_objs)
        vis = show(lambda n, ns=names: n in ns, lambda n, m=mat: m)
        if vis:
            frame_camera(cam, target, vis, az_deg=az, el_deg=el, margin=1.24)
            render_to(scene, fname, (360, 270))

    # FitCoupon thumbnail from STL
    if ONLY is None or "part_coupon" in ONLY:
        reset_all(meshes, base_mats, temp_objs)
        p = CAD_OUT / "FitCoupon.stl"
        if p.exists():
            bpy.ops.wm.stl_import(filepath=str(p))
            o = bpy.context.object
            set_mat(o, mats["marigold"])
            temp_objs.append(o)
            frame_camera(cam, target, [o], az_deg=-26, el_deg=36, margin=1.24)
            render_to(scene, "part_coupon.png", (360, 270))


if __name__ == "__main__":
    main()
