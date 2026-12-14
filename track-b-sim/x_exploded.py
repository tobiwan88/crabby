"""Render an X (1920x1080) exploded view of C.R.A.B.B.Y. in the TRMK Alpine Signal Pop palette.

    .venv/bin/python track-b-sim/x_exploded.py [--samples 64] [--skip-render]

Step 1 (Blender Cycles on Metal/CPU): imports track-a-cad/out/Crabby.glb, recolors all
376 parts to the TRMK Alpine Signal Pop palette (tobiwan88/personandingguide), explodes
the subassemblies cleanly, renders a transparent RGBA frame + soft shadow catcher, and
exports 2D camera-projected anchor coordinates for callout leader lines.

Step 2 (PIL + brand.py): composites the render onto a 1920x1080 Sunlit Canvas backdrop
with ambient marigold/sky/coral glows, dot grid, Elevation Ribbon accent, Sora/Inter/
Fira Code typography, TRMK wordmark, and callout annotations -> track-a-cad/out/Crabby-Exploded-X.png.
"""

import json
import math
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "track-a-cad/out"
RENDER_PNG = OUT / "Crabby-Exploded-X-raw.png"
ANCHORS_JSON = OUT / "Crabby-Exploded-X-anchors.json"
FINAL_PNG = OUT / "Crabby-Exploded-X.png"

# TRMK Alpine Signal Pop palette (https://github.com/tobiwan88/personandingguide)
PALETTE = {
    "canvas": "#F7F6F2",
    "surface": "#FFFFFF",
    "ink": "#22182C",
    "muted": "#554A61",
    "marigold": "#FFB703",
    "emerald": "#00A859",
    "cobalt": "#0077E6",
    "coral": "#FF5D8F",
    "sky": "#00A6FB",
}

W, H = 1920, 1080


def run_blender(samples: int, frames_dir=None, n_frames=0, res=(1280, 720)):
    import bpy as b
    from bpy_extras.object_utils import world_to_camera_view
    from mathutils import Matrix, Vector

    def lin(h: str):
        h = h.lstrip("#")
        c = [int(h[i : i + 2], 16) / 255.0 for i in (0, 2, 4)]
        return tuple(((v + 0.055) / 1.055) ** 2.4 if v > 0.04045 else v / 12.92 for v in c)

    b.ops.wm.read_factory_settings(use_empty=True)
    b.ops.import_scene.gltf(filepath=str(OUT / "Crabby.glb"))
    scene = b.context.scene

    # Remove route overlays; keep all 376 rigid CAD parts
    for o in list(scene.objects):
        if o.type == "MESH" and o.name.startswith("Route_"):
            b.data.objects.remove(o, do_unlink=True)
    meshes = [o for o in scene.objects if o.type == "MESH"]
    b.context.view_layer.update()

    # Create clean PBR materials from personandingguide Alpine Signal Pop palette
    def make_mat(name, hex_col, roughness=0.42, metallic=0.0, coat=0.08, emit_strength=0.0):
        m = b.data.materials.new(name)
        m.use_nodes = True
        bs = m.node_tree.nodes.get("Principled BSDF")
        c = lin(hex_col)
        bs.inputs["Base Color"].default_value = (*c, 1.0)
        bs.inputs["Roughness"].default_value = roughness
        bs.inputs["Metallic"].default_value = metallic
        if "Specular IOR Level" in bs.inputs:
            bs.inputs["Specular IOR Level"].default_value = 0.38
        if "Coat Weight" in bs.inputs:
            bs.inputs["Coat Weight"].default_value = coat
        if emit_strength > 0:
            bs.inputs["Emission Color"].default_value = (*c, 1.0)
            bs.inputs["Emission Strength"].default_value = emit_strength
        return m

    mats = {
        "shell": make_mat("TRMK_Canvas", "#F4F1EA", roughness=0.40, coat=0.12),
        "bracket": make_mat("TRMK_Bracket", "#EAE6DC", roughness=0.44, coat=0.05),
        "ink": make_mat("TRMK_Ink", PALETTE["ink"], roughness=0.42, coat=0.10),
        "muted": make_mat("TRMK_Muted", PALETTE["muted"], roughness=0.46),
        "marigold": make_mat("TRMK_Marigold", PALETTE["marigold"], roughness=0.36, coat=0.14),
        "emerald": make_mat("TRMK_Emerald", "#009850", roughness=0.36, coat=0.18),
        "cobalt": make_mat("TRMK_Cobalt", PALETTE["cobalt"], roughness=0.36, coat=0.15),
        "coral": make_mat("TRMK_Coral", PALETTE["coral"], roughness=0.38, coat=0.12),
        "sky": make_mat("TRMK_Sky", PALETTE["sky"], roughness=0.38, coat=0.12),
        "metal": make_mat("TRMK_Metal", "#DCD8E2", roughness=0.26, metallic=0.82, coat=0.0),
        "glass": make_mat("TRMK_Glass", PALETTE["ink"], roughness=0.12, coat=0.45),
        "glow": make_mat("TRMK_Glow", PALETTE["sky"], roughness=0.2, emit_strength=4.2),
    }

    def assign_mat(name: str):
        if name.startswith(("Eye", "Smile")):
            return mats["glow"]
        if name in ("Glass", "OLED", "Panel"):
            return mats["glass"]
        if name in ("Canopy", "Belly", "Chassis") or name.startswith(("ShellTab", "PackGuard")):
            return mats["shell"]
        if name in ("LShoulder", "RShoulder") or name.endswith(("Pedestal", "Rail", "Riser", "Drive")):
            return mats["bracket"]
        if name == "PCB":
            return mats["emerald"]
        if name in ("Pack_103450", "PackSeat") or name.endswith(("CuffCleat", "Hanger")):
            return mats["cobalt"]
        if name in ("Frame", "LArm", "RArm") or name.endswith(("Cheek", "Tie")) or "_Blade" in name or "_Button" in name or "_Dot" in name:
            return mats["sky"]
        if name in ("LClaw", "RClaw", "Bezel", "Foam") or name.startswith(("Blush", "Feeler")) or name.endswith(("ServoHip", "ServoKnee", "ServoPitch")):
            return mats["coral"]
        if "Horn" in name or "Hub" in name or "Pin" in name or name in ("XT30", "XT30Mate", "LPins", "RPins") or name.endswith("Bridge"):
            return mats["marigold"]
        if name in ("Shield", "USB", "Polymer0", "Polymer1") or name.startswith("BoardPost"):
            return mats["metal"]
        if name.startswith(("C", "R")) and name[1:].isdigit():
            return mats["muted"]
        return mats["ink"]

    for o in meshes:
        o.data.materials.clear()
        o.data.materials.append(assign_mat(o.name))

    def bbox_centre(o):
        pts = [o.matrix_world @ Vector(p) for p in o.bound_box]
        return Vector([(min(p[i] for p in pts) + max(p[i] for p in pts)) / 2 for i in range(3)])

    def radial(c):
        r = Vector((c.x, c.y, 0.0))
        return r.normalized() if r.length > 1.0 else Vector((0.0, -1.0, 0.0))

    LEGS = ("LF", "LM", "LR", "RF", "RM", "RR")

    def explode_delta(o):
        n = o.name
        if n == "Canopy" or n.startswith(("Blush", "Feeler")):
            return Vector((0, 0, 96))
        if n.startswith(("Eye", "Smile", "Panel", "OLED", "Glass", "Bezel")):
            return Vector((0, -60, 68))
        if n.startswith("BoardPost"):
            return Vector((0, 0, 14))
        if n in ("PackGuard", "Foam") or n.startswith("GuardLeg"):
            return Vector((0, 0, -36))
        if n in ("Pack_103450", "PackSeat"):
            return Vector((0, 0, -60))
        if n == "Belly":
            return Vector((0, 0, -94))
        if n == "Frame":
            return Vector((0, 0, -10))

        c = bbox_centre(o)
        r = radial(c)
        if n[:2] in LEGS and n[2:3] == "_":
            part = n[3:]
            if part in ("ServoYaw", "Pedestal", "Rail", "Riser"):
                return r * 10
            if part in ("Bridge", "ServoHip", "HornYaw", "Hanger", "Drive"):
                return r * 26
            if part.startswith(("Blade", "Cuff", "Foot", "ServoKnee", "HornKnee", "HubKnee", "PinKnee")):
                return r * 72 + Vector((0, 0, -8 if part == "Foot" else 0))
            return r * 48
        if n[0] in "LR" and n[1:].startswith(("Servo", "Shoulder", "Horn", "Riser", "Hanger", "Pedestal", "Rail", "Arm", "Claw")):
            part = n[1:]
            sx = -1.0 if n[0] == "L" else 1.0
            if part in ("ServoYaw", "Pedestal", "Rail", "Riser"):
                return r * 10
            if part in ("ServoPitch", "Shoulder", "HornYaw", "Hanger"):
                return Vector((sx * 10, -26, 8))
            return Vector((sx * 20, -50, 16))
        # Mainboard + mounted electronics + ShellTabs
        return Vector((0, 0, 38))

    # Apply exploded translation (kept per object so the video can scale it from 0 to 1)
    base_pose = []
    for o in meshes:
        d = explode_delta(o)
        base_pose.append((o, o.matrix_world.copy(), d))
        o.matrix_world = Matrix.Translation(d) @ o.matrix_world
    b.context.view_layer.update()

    # Soft shadow catcher floor beneath Belly
    b.ops.mesh.primitive_plane_add(size=1200, location=(0, 0, -78))
    catcher = b.context.object
    catcher.name = "ShadowCatcher"
    catcher.is_shadow_catcher = True

    # World lighting: clean neutral bright studio so TRMK colors stay true
    scene.world = b.data.worlds.new("TRMK_Studio")
    scene.world.use_nodes = True
    bg = scene.world.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = (*lin("#F7F6F2"), 1.0)
    bg.inputs["Strength"].default_value = 0.65

    def add_area(name, loc, target, energy, size, color=(1.0, 1.0, 1.0)):
        b.ops.object.light_add(type="AREA", location=loc)
        o = b.context.object
        o.name = name
        o.data.energy = energy
        o.data.size = size
        o.data.color = color
        o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        return o

    # 3-point softbox rig + subtle rim light for crisp part separation
    add_area("Key", (-240, -340, 380), (0, 0, 20), 4.2e5, 280, (1.0, 0.99, 0.97))
    add_area("Fill", (320, -200, 220), (0, 0, 20), 1.9e5, 320, (0.94, 0.98, 1.0))
    add_area("RimTop", (40, 320, 340), (0, 0, 35), 2.4e5, 260, (1.0, 0.96, 0.90))
    add_area("UnderBounce", (0, -180, -190), (0, 0, -30), 0.7e5, 320, (0.98, 0.97, 0.95))

    # Camera framed cleanly slightly right of center (leaving left space for title & left callouts)
    target = b.data.objects.new("CamTarget", None)
    scene.collection.objects.link(target)
    target.location = (-52, -6, 34)

    b.ops.object.camera_add()
    cam = scene.camera = b.context.object
    cam.data.lens = 58
    cam.data.sensor_fit = "HORIZONTAL"
    cam.data.clip_start = 5
    cam.data.clip_end = 5000
    cam.data.dof.use_dof = True
    cam.data.dof.focus_object = target
    cam.data.dof.aperture_fstop = 22.0

    az = math.radians(-26)
    el = math.radians(22)
    dist = 1060.0
    cam.location = target.location + Vector((
        dist * math.cos(el) * math.sin(az),
        -dist * math.cos(el) * math.cos(az),
        dist * math.sin(el),
    ))
    cons = cam.constraints.new("TRACK_TO")
    cons.target = target
    cons.track_axis = "TRACK_NEGATIVE_Z"
    cons.up_axis = "UP_Y"

    # Cycles setup (Metal GPU if available)
    scene.render.engine = "CYCLES"
    prefs = b.context.preferences.addons["cycles"].preferences
    prefs.get_devices()
    metal_ok = any(d.type == "METAL" for d in prefs.devices)
    if metal_ok:
        prefs.compute_device_type = "METAL"
        for d in prefs.devices:
            d.use = d.type == "METAL"
        scene.cycles.device = "GPU"
    scene.cycles.samples = samples
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 8
    scene.cycles.diffuse_bounces = 4
    scene.cycles.glossy_bounces = 4

    scene.render.resolution_x = W
    scene.render.resolution_y = H
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = True
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.view_settings.exposure = 0.15

    b.context.view_layer.update()

    # Export exact 2D anchor points for callout leader lines
    def proj(obj_name, offset=(0, 0, 0)):
        o = b.data.objects.get(obj_name)
        if not o:
            return None
        p = bbox_centre(o) + Vector(offset)
        v = world_to_camera_view(scene, cam, p)
        return [round(v.x * W, 1), round((1.0 - v.y) * H, 1)]

    anchors = {
        "canopy": proj("Canopy", (-24, 0, 8)),
        "feeler": proj("Feeler-1", (0, 0, 2)),
        "oled": proj("Bezel", (18, 0, 0)),
        "pcb": proj("PCB", (-28, -10, 4)),
        "wroom": proj("WROOM", (6, 6, 4)),
        "pack": proj("Pack_103450", (20, -10, 0)),
        "belly": proj("Belly", (-28, -16, 0)),
        "leg_left": proj("LF_ServoKnee", (-8, 0, 6)),
        "leg_right": proj("RF_ServoKnee", (8, -4, 6)),
        "claw_right": proj("RClaw", (6, -6, 0)),
        "frame": proj("Frame", (34, 8, 0)),
    }
    ANCHORS_JSON.write_text(json.dumps(anchors, indent=2))

    if frames_dir:
        scene.render.resolution_x, scene.render.resolution_y = res
        scene.render.film_transparent = True
        frames_dir.mkdir(parents=True, exist_ok=True)
        target.location = (0, -6, 26)
        r0 = 1020.0

        def smooth(u):
            u = min(1.0, max(0.0, u))
            return u * u * (3 - 2 * u)

        for i in range(n_frames):
            u = i / (n_frames - 1)
            # 0 .. 0.30 explode, 0.30 .. 0.68 hold and orbit, 0.68 .. 1 reassemble
            if u < 0.30:
                t = smooth(u / 0.30)
            elif u < 0.68:
                t = 1.0
            else:
                t = 1.0 - smooth((u - 0.68) / 0.32)
            for o, m0, d in base_pose:
                o.matrix_world = Matrix.Translation(d * t) @ m0
            az2 = math.radians(-44 + 34 * smooth(u))
            el2 = math.radians(20 + 6 * math.sin(math.pi * u))
            cam.location = target.location + Vector((
                r0 * math.cos(el2) * math.sin(az2),
                -r0 * math.cos(el2) * math.cos(az2),
                r0 * math.sin(el2),
            ))
            b.context.view_layer.update()
            scene.render.filepath = str(frames_dir / f"f_{i:04d}.png")
            b.ops.render.render(write_still=True)
            print("frame", i, "t", round(t, 3), flush=True)
        return

    scene.render.filepath = str(RENDER_PNG)
    b.ops.render.render(write_still=True)
    print("Blender render saved to", RENDER_PNG)


def compose_x_graphic():
    import numpy as np
    from PIL import Image, ImageDraw, ImageFilter

    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import brand as B

    B.fetch_brand()
    anchors = json.loads(ANCHORS_JSON.read_text())

    # 1. Warm Sunlit Canvas (#F7F6F2) + Alpine Signal Pop ambient glows
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    base = np.array(B.rgb(PALETTE["canvas"]), np.float32)
    img = np.broadcast_to(base, (H, W, 3)).copy()

    def radial_glow(cx, cy, rx, ry, hex_col, strength):
        col = np.array(B.rgb(hex_col), np.float32)
        d = np.sqrt(((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2)
        w = np.clip(1.0 - d, 0.0, 1.0) ** 1.8 * strength
        return col, w[..., None]

    for cx, cy, rx, ry, hcol, st in (
        (W * 0.14, H * 0.86, 680, 460, PALETTE["marigold"], 0.16),
        (W * 0.88, H * 0.16, 760, 500, PALETTE["sky"], 0.15),
        (W * 0.78, H * 0.80, 620, 420, PALETTE["coral"], 0.09),
    ):
        col, w = radial_glow(cx, cy, rx, ry, hcol, st)
        img = img * (1.0 - w) + col * w

    # Subtle technical dot grid (32 px pitch, masked around edges/robot)
    gx = xx % 32.0
    gy = yy % 32.0
    dist_dot = np.hypot(np.minimum(gx, 32.0 - gx), np.minimum(gy, 32.0 - gy))
    dot_cov = np.clip(1.4 - dist_dot, 0.0, 1.0)
    mask_x = np.clip(0.35 + 0.65 * np.sin(np.pi * xx / W), 0.25, 1.0)
    ink_col = np.array(B.rgb(PALETTE["ink"]), np.float32)
    dot_a = (dot_cov * 0.085 * mask_x)[..., None]
    img = img * (1.0 - dot_a) + ink_col * dot_a

    canvas = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).convert("RGBA")

    # 2. Flowing Elevation Ribbon wave in the background (matching twitter-banner.html)
    ribbon = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    # Build ribbon mask via cubic Bezier points
    def cubic(p0, p1, p2, p3, n=120):
        pts = []
        for i in range(n + 1):
            u = i / n
            x = (1 - u) ** 3 * p0[0] + 3 * (1 - u) ** 2 * u * p1[0] + 3 * (1 - u) * u**2 * p2[0] + u**3 * p3[0]
            y = (1 - u) ** 3 * p0[1] + 3 * (1 - u) ** 2 * u * p1[1] + 3 * (1 - u) * u**2 * p2[1] + u**3 * p3[1]
            pts.append((x, y))
        return pts

    wave_pts = cubic((-80, 930), (340, 740), (620, 990), (1050, 730)) + cubic(
        (1050, 730), (1400, 510), (1650, 240), (2000, 140)
    )[1:]
    grad = B.gradient((W, H), (PALETTE["marigold"], PALETTE["coral"], PALETTE["sky"]), angle_deg=110).convert("RGBA")

    # Soft blurred glow ribbon
    m_glow = Image.new("L", (W, H), 0)
    ImageDraw.Draw(m_glow).line(wave_pts, fill=95, width=68, joint="curve")
    m_glow = m_glow.filter(ImageFilter.GaussianBlur(22))
    g1 = grad.copy()
    g1.putalpha(m_glow)
    canvas.alpha_composite(g1)

    # Crisp thin accent ribbon
    m_thin = Image.new("L", (W, H), 0)
    ImageDraw.Draw(m_thin).line([(x, y + 8) for x, y in wave_pts], fill=105, width=14, joint="curve")
    m_thin = m_thin.filter(ImageFilter.GaussianBlur(1.5))
    g2 = grad.copy()
    g2.putalpha(m_thin)
    canvas.alpha_composite(g2)

    # 3. Composite the 3D Cycles exploded render
    robot = Image.open(RENDER_PNG).convert("RGBA")
    canvas.alpha_composite(robot)

    # Helper drawing utilities
    def draw_aa_layer(fn):
        layer = Image.new("RGBA", (W * 2, H * 2), (0, 0, 0, 0))
        fn(ImageDraw.Draw(layer), 2)
        return layer.resize((W, H), Image.LANCZOS)

    def draw_pill_outline(draw, xy, text, dot_hex=None, bg_rgba=(255, 255, 255, 232), text_hex=PALETTE["ink"], size=16):
        f = B.mono(size, 600)
        tw = B.text_width(text, f, 0.04)
        px, py = 16, 9
        dot_pad = 18 if dot_hex else 0
        w = int(tw + 2 * px + dot_pad)
        h = int(size + 2 * py + 4)
        x, y = int(xy[0]), int(xy[1])
        draw.rounded_rectangle([x, y, x + w, y + h], h // 2, fill=bg_rgba, outline=(*B.rgb(PALETTE["ink"]), 38), width=2)
        tx = x + px
        if dot_hex:
            cy = y + h / 2
            cx = x + px + 4
            draw.ellipse([cx - 5, cy - 5, cx + 5, cy + 5], fill=(*B.rgb(dot_hex), 255))
            tx += dot_pad
        B.draw_text(draw, (tx, y + py + 1), text, f, (*B.rgb(text_hex), 255), tracking=0.04)
        return w, h

    # 4. Callout leader lines pointing to exact projected 3D anchors
    callouts = [
        # (anchor_key, label_xy, title, detail, accent_hex, align)
        ("canopy", (900, 120), "CANOPY + FEELERS", "Sunlit PLA shell · snap-tab lid", PALETTE["coral"], "r"),
        ("oled", (1520, 178), '0.96" OLED FACE', "128×64 display · coral bezel", PALETTE["sky"], "l"),
        ("pcb", (560, 385), "ESP32-S3 MAINBOARD", "6-layer PCB · 22 PWM ch · IMU", PALETTE["emerald"], "r"),
        ("pack", (530, 680), "1S 103450 PACK", "3.7 V · 2000 mAh · protected", PALETTE["cobalt"], "r"),
        ("belly", (610, 882), "BELLY + CHASSIS", "220 mm footprint · 319.5 g est.", PALETTE["ink"], "r"),
        ("leg_right", (1525, 620), "6 LEGS · 18 AXES", "D1708MG servos · curved soles", PALETTE["marigold"], "l"),
        ("claw_right", (1525, 435), "2 MITTEN CLAWS", "4 axes · 8° yaw tuck clearance", PALETTE["coral"], "l"),
    ]

    d = ImageDraw.Draw(canvas)
    for key, lxy, title, detail, accent, align in callouts:
        pt = anchors.get(key)
        if not pt:
            continue
        ax, ay = pt
        lx, ly = lxy
        # Elbow leader line
        elbow_x = lx + (36 if align == "r" else -36)
        ink_line = (*B.rgb(PALETTE["ink"]), 175)
        d.line([(ax, ay), (elbow_x, ly + 24), (lx, ly + 24)], fill=ink_line, width=2)
        # Anchor target ring + dot
        d.ellipse([ax - 7, ay - 7, ax + 7, ay + 7], fill=(*B.rgb(PALETTE["surface"]), 240), outline=(*B.rgb(accent), 255), width=3)
        d.ellipse([ax - 3, ay - 3, ax + 3, ay + 3], fill=(*B.rgb(accent), 255))

        # Callout card
        f_title = B.mono(15, 600)
        f_det = B.inter(14, 500)
        wt = B.text_width(title, f_title, 0.04)
        wd = B.text_width(detail, f_det, 0.0)
        cw = int(max(wt, wd) + 34)
        ch = 54
        bx0 = lx - cw if align == "r" else lx
        by0 = ly - 3
        bx1, by1 = bx0 + cw, by0 + ch
        d.rounded_rectangle([bx0, by0, bx1, by1], 12, fill=(255, 255, 255, 232), outline=(*B.rgb(PALETTE["ink"]), 32), width=2)
        # Color accent bar on card edge
        bar_x0 = bx1 - 6 if align == "r" else bx0
        d.rounded_rectangle([bar_x0, by0 + 8, bar_x0 + 6, by1 - 8], 3, fill=(*B.rgb(accent), 255))
        tx = bx0 + 16 if align == "l" else bx0 + 14
        B.draw_text(d, (tx, by0 + 9), title, f_title, (*B.rgb(PALETTE["ink"]), 255), tracking=0.04)
        B.draw_text(d, (tx, by0 + 29), detail, f_det, (*B.rgb(PALETTE["muted"]), 255))

    # 5. Top-left Brand & Title Block
    x0, y0 = 64, 56
    pw, _ = draw_pill_outline(d, (x0, y0), "OPEN HARDWARE · EXPLODED CAD", dot_hex=PALETTE["emerald"], size=15)
    draw_pill_outline(d, (x0 + pw + 12, y0), "376 PARTS", dot_hex=PALETTE["marigold"], size=15)

    # Title in Sora 800
    f_h1 = B.sora(68, 800)
    B.draw_text(d, (x0 - 2, y0 + 54), "C.R.A.B.B.Y.", f_h1, (*B.rgb(PALETTE["ink"]), 255), tracking=-0.03)

    # Gradient tagline ("Exploded, Bright & Alive." or subtitle)
    f_sub = B.inter(22, 500)
    B.draw_text(d, (x0, y0 + 136), "Cute Responsive Articulated Buddy Bot for You", f_sub, (*B.rgb(PALETTE["muted"]), 255), tracking=-0.01)

    # Dark telemetry spec strip (matching twitter-banner.html's telemetry-bar)
    bar_box = [x0, y0 + 182, x0 + 500, y0 + 230]
    d.rounded_rectangle(bar_box, 12, fill=(*B.rgb(PALETTE["ink"]), 255))
    f_bar = B.mono(15, 600)
    cx = x0 + 18
    for label, col in (
        ("22 AXES", PALETTE["marigold"]),
        ("  ·  ", PALETTE["muted"]),
        ("ESP32-S3", PALETTE["sky"]),
        ("  ·  ", PALETTE["muted"]),
        ("195×177×99 mm", PALETTE["canvas"]),
        ("  ·  ", PALETTE["muted"]),
        ("319.5 g", PALETTE["emerald"]),
    ):
        cx += B.draw_text(d, (cx, y0 + 198), label, f_bar, (*B.rgb(col), 255), tracking=0.02)

    # 6. Top-right TRMK wordmark badge
    wm = B.wordmark(height=42, scale=4)
    wm_w, wm_h = wm.size
    card_w, card_h = wm_w + 40, wm_h + 24
    cx0, cy0 = W - 64 - card_w, 52
    d.rounded_rectangle([cx0, cy0, cx0 + card_w, cy0 + card_h], 16, fill=(255, 255, 255, 232), outline=(*B.rgb(PALETTE["ink"]), 32), width=2)
    canvas.alpha_composite(wm, (cx0 + 20, cy0 + 12))

    # 7. Bottom Elevation Ribbon strip (8 px) + footer mono line
    f_foot = B.mono(15, 500)
    B.draw_text(d, (64, H - 46), "A2 HARDWARE + CAD  //  ALPINE SIGNAL POP", f_foot, (*B.rgb(PALETTE["muted"]), 255), tracking=0.04)
    ribbon_bar = B.gradient((W, 8), (PALETTE["marigold"], PALETTE["coral"], PALETTE["sky"]), angle_deg=90).convert("RGBA")
    canvas.alpha_composite(ribbon_bar, (0, H - 8))

    canvas.convert("RGB").save(FINAL_PNG, quality=95)
    print("Saved X exploded graphic to", FINAL_PNG)


def main():
    args = sys.argv[1:]
    if "--blender" in args:
        samples = int(args[args.index("--samples") + 1]) if "--samples" in args else 64
        if "--frames" in args:
            run_blender(samples, OUT / "demo-frames", int(args[args.index("--frames") + 1]))
        else:
            run_blender(samples)
        return

    samples = int(args[args.index("--samples") + 1]) if "--samples" in args else 64
    if "--skip-render" not in args:
        cmd = ["blender", "-b", "-P", str(Path(__file__).resolve()), "--", "--blender", "--samples", str(samples)]
        subprocess.run(cmd, check=True)
    compose_x_graphic()


if __name__ == "__main__":
    main()
