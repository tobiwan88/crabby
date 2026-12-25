"""Place SolidCraft parts and vendor envelopes. Millimetres, floor Z=0, nose -Y."""

from pathlib import Path
import math, json, csv, sys
from types import SimpleNamespace
import cadquery as cq
from functools import cache, partial
from keys import saddle_dims, stack, text_segments, arrow_segments, transform, bars

root = Path(__file__).resolve().parent
out = root / "out"
cfg = json.loads((root.parent / "config/crabby.json").read_text())
b, l, s, ks, asv, p, d, a, pv = (
    SimpleNamespace(**cfg[k])
    for k in (
        "body",
        "leg",
        "afrc",
        "knee_servo",
        "arm_servo",
        "pack",
        "board",
        "arm",
        "pivot",
    )
)
hw = SimpleNamespace(**cfg["hardware"])
pr = SimpleNamespace(**cfg["print"])
hn = SimpleNamespace(**{k: SimpleNamespace(**v) for k, v in cfg["horn"].items() if k != "_"})
st = stack(cfg)
wr = SimpleNamespace(**cfg["arm"]["wrist"])
local_shapes = {}
model = cq.Assembly(name="CRABBY")
parts = {}
palette = SimpleNamespace(**cfg["palette"])
shell, rim, black = palette.cream, palette.mint, palette.ocean
bright, steel, gold, dark = palette.glow, "e1eced", palette.honey, palette.peach


@cache
def sc(n):
    return cq.importers.importStep(str(out / (n + ".step"))).val()


@cache
def box(x, y, z, fillet=0, axis="Z"):
    w = cq.Workplane().box(x, y, z)
    if fillet:
        w = w.edges("|" + axis).fillet(fillet)
    return w.val()


def cylinder(radius, h, axis=(0, 0, 1)):
    return cq.Solid.makeCylinder(radius, h, tuple(-v * h / 2 for v in axis), axis)


def place(n, sh, pos, color, angle=0):
    obj = sh.rotate((0, 0, 0), (0, 0, 1), angle).translate(pos)
    assert obj.isValid(), n
    parts[n] = obj
    local_shapes[n] = sh
    model.add(
        obj,
        name=n,
        color=cq.Color(*[int(color[i : i + 2], 16) / 255 for i in (0, 2, 4)]),
    )


def cuboid(x0, x1, y0, y1, z0, z1):
    return cq.Solid.makeBox(x1 - x0, y1 - y0, z1 - z0, cq.Vector(x0, y0, z0))


def prism(plane, origin, points, length):
    return cq.Workplane(plane, origin=origin).polyline(points).close().extrude(length).val()


def yplane(sh):
    return sh.rotate((0, 0, 0), (1, 0, 0), 90)


base = b.floor + b.height - b.lid
bed = b.floor - hw.rail_t  # flat underside of the one-piece chassis
canopy_add, canopy_cut = [], []  # fixings fused into / drilled out of the canopy


def canopy_mold(inset=0):
    """Closed canopy envelope, `inset` mm inside the outer surface. Same crown as recipes.py."""
    crown = b.crown - inset * (2 - math.sqrt(2))
    top_z = b.lid - inset
    solid = (
        cq.Workplane("XY")
        .box(b.cap_x - 2 * inset, b.cap_y - 2 * inset, top_z, centered=(True, True, False))
        .edges("|Z")
        .fillet(b.cap_r - inset)
        .edges(">Z")
        .chamfer(crown)
        .val()
    )
    lower = [
        e
        for e in solid.Edges()
        if abs(e.BoundingBox().zmin - top_z + crown) < 1e-4 and e.BoundingBox().zlen < 1e-4
    ]
    return solid.fillet(b.crown_blend - inset, lower).translate((0, 0, base))


# Canopy fixings are clipped to this envelope, so they end 0.3 mm inside the shell wall.
canopy_inner = canopy_mold(b.cap_wall - 0.3)
place("Belly", sc("Belly"), (0, 0, b.floor), shell)
place("PCB", sc("Mainboard"), (0, d.dy, d.z), "16684e")
top = d.z + d.height


def board(n, shape, x, y, h, c):
    place(n, shape, (x - d.x / 2, y - d.y / 2 + d.dy, top + h / 2), c)


board("WROOM", box(*cfg["envelopes"]["U1"]), d.esp_x, d.esp_y, 3.2, black)
board("Shield", box(16, 18, 0.5, 1), d.esp_x, d.esp_y - 3, 6.9, steel)
board("USB", box(*cfg["envelopes"]["J3"], 0.8, "Y"), d.usb_x, d.usb_y, 3.3, steel)
board("XT30", box(*cfg["envelopes"]["J4"], 1), d.xt_x, d.xt_y, 12, gold)
board("IMU", box(*cfg["envelopes"]["U3"]), d.x / 2, d.y / 2, 0.9, black)
for i, (x, y, sx, sy, h) in enumerate(d.caps):
    board("Polymer" + str(i), box(sx, sy, h), x, y, h, steel)
for side, sign in [("L", 1), ("R", -1)]:
    x = d.x / 2 + sign * (d.x / 2 - d.header)
    strip = box(3 * d.pitch, 11 * d.pitch, d.strip_h)
    pins = []
    for j in range(-1, 2):
        for k in range(-5, 6):
            pins.append(
                box(d.pin, d.pin, d.pin_h - d.strip_h).translate(
                    (j * d.pitch, k * d.pitch, 0)
                )
            )
    board(side + "Header", strip, x, d.y / 2, d.strip_h, black)
    board(
        side + "Pins",
        cq.Compound.makeCompound(pins),
        x,
        d.y / 2,
        d.pin_h + d.strip_h,
        gold,
    )
    # JR housing reservations with individual sockets over the three pins.
    plug = box(*hw.plug)
    for col in (-1, 0, 1):
        plug = plug.cut(
            box(d.pin * 1.5, d.pin * 1.5, hw.plug[2] * 2).translate(
                (col * d.pitch, 0, 0)
            )
        )
    for row in range(11):
        place(
            f"{side}JR{row + 1:02d}",
            plug,
            (
                sign * (d.x / 2 - d.header),
                d.dy + (row - 5) * d.pitch,
                top + d.strip_h + hw.plug[2] / 2,
            ),
            black,
        )
place(
    "XT30Mate",
    box(*hw.xt_mate, 0.5),
    (
        d.xt_x - d.x / 2,
        d.xt_y - d.y / 2 + d.dy,
        top + cfg["envelopes"]["J4"][2] + hw.xt_mate[2] / 2,
    ),
    gold,
)
ecad = root.parent / "track-c-hw-fw/ecad-1s"
envelopes = cfg["envelopes"]
with (ecad / "bom.csv").open() as report:
    large_caps = {
        n
        for row in csv.DictReader(report)
        if "C_0805" in row["Footprint"]
        for n in row["Ref"].split()
    }
with (ecad / "placement.csv").open() as report:
    for ref, x, y, rot, side in list(csv.reader(report))[1:]:
        assert side == "Top"
        locked = {
            "U1": (d.esp_x, d.esp_y),
            "J3": (d.usb_x, d.usb_y),
            "J4": (d.xt_x - 2.5, d.xt_y),
            "J7": (d.j7_x, d.j7_y),
            "J1": (d.x - d.header, d.y / 2),
            "J2": (d.header, d.y / 2),
            **{n: tuple(v[:2]) for n, v in zip(("C22", "C25", "C31"), d.caps)},
        }
        if ref in locked:
            assert (float(x), float(y)) == locked[ref], ref
        if ref == "J6":
            board(
                ref,
                box(4 * d.pitch, d.pitch, d.pin_h),
                float(x) + 1.5 * d.pitch,
                float(y),
                d.pin_h,
                black,
            )
        if ref in ("C22", "C25", "C31", "U1", "U3", "J1", "J2", "J3", "J4", "J6"):
            continue
        key = (
            "C0805"
            if ref in large_caps
            else ref
            if ref in envelopes
            else ref.rstrip("0123456789")
        )
        if key not in envelopes:
            continue
        dims = envelopes[key]
        body = box(*dims).rotate((0, 0, 0), (0, 0, 1), float(rot))
        board(
            ref,
            body,
            float(x),
            float(y),
            dims[2],
            "b89b78" if key.startswith("C") else black,
        )
# Poka-yoke: the seat has one clipped corner at the pack's lead end (-x, +y, beside the "+" mark
# on the frame) so the pack goes in one way round, leads toward the XT30.
# The pad lies under the pouch, on the ribbed seat.
seat_z = p.z - p.pad
seat_h = seat_z - b.floor - b.wall
clip = pr.pack_clip
seat = box(p.x, p.y, seat_h, 1).cut(
    cq.Workplane("XY", origin=(0, 0, -seat_h))
    .polyline(
        [(-p.x / 2 - 1, p.y / 2 - clip - 1), (-p.x / 2 + clip + 1, p.y / 2 + 1), (-p.x / 2 - 1, p.y / 2 + 1)]
    )
    .close()
    .extrude(2 * seat_h)
    .val()
)
place("PackSeat", seat, (0, p.dy, seat_z - seat_h / 2), rim)
place("Pack_" + p.model, box(p.x, p.y, p.height, 1), (0, p.dy, p.z + p.height / 2), steel)
place("Foam", box(p.x, p.y, p.pad), (0, p.dy, seat_z + p.pad / 2), dark)
# Printed stand-in for the dry fit: pack outline, "+" at the lead end, no cell.
dummy = box(p.x, p.y, p.height, 1)
plus, _ = text_segments("+", 2 * pr.label_h, pr.label_stroke + 0.4)
dummy = dummy.cut(
    bars(transform(plus, -p.x / 2 + 7, p.y / 2 - 7), pr.label_stroke + 0.4, p.height / 2 - pr.label_depth, p.height)
)
cq.exporters.export(dummy, str(out / "PackDummy.step"))
# Packaging allowances only. Guard Z is its underside, tails include solder.
# The protected pack envelope includes its factory PCM.
gx, gy, gz = p.guard
post_r = hw.post_d / 2
assert gx > p.x and gy > p.y, "Guard must cover pack"
assert pr.guard_y - post_r > p.y / 2, "Guard posts intrude into pack"
assert pr.guard_y + post_r <= gy / 2 and pr.guard_x + post_r <= gx / 2, "Unsupported guard posts"
reserve = p.guard_z - p.z - p.height
tail_gap = d.z - p.tail_max - p.guard_z - gz
assert min(reserve, tail_gap) > 0, "Guard or pack stack has no clearance"
guard = box(gx, gy, gz).translate((0, p.dy, p.guard_z + gz / 2))
guard_pegs = []
for sx in (-1, 1):
    for sy in (-1, 1):
        height = p.guard_z - b.floor - b.tray
        gl = cylinder(hw.post_d / 2, height).translate(
            (sx * pr.guard_x, p.dy + sy * pr.guard_y, b.floor + b.tray + height / 2)
        )
        keyed = [sx, sy] == pr.guard_key  # one fat peg: the guard fits one way round only
        peg = cylinder((pr.guard_key_peg_d if keyed else pr.peg_d) / 2, b.frame_t).translate(
            (sx * pr.guard_x, p.dy + sy * pr.guard_y, b.floor + b.tray - b.frame_t / 2)
        )
        guard = guard.fuse(gl).fuse(peg)
        guard_pegs.append((sx * pr.guard_x, p.dy + sy * pr.guard_y, keyed))
place("PackGuard", guard, (0, 0, 0), shell)

# Mainboard and canopy fixing. Four hollow columns grow out of the chassis. A thread-forming
# screw goes up each column, through the board and into a blind boss of the canopy.
cl = SimpleNamespace(**pr.column)
deck_d, deck_len, deck_head_d, _ = pr.hardware["deck"]
bolts = [
    (sx * (d.x / 2 - d.inset), d.dy + sy * (d.y / 2 - d.inset)) for sx in (-1, 1) for sy in (-1, 1)
]
head_z = d.z - cl.seat  # top face of the 90 degree countersunk head
cone_z = head_z - (cl.bore - deck_head_d) / 2
bite = deck_len - cl.seat - d.height
assert 2.5 * deck_d <= bite <= cl.boss_pilot_depth - 0.4, "Deck screw length does not fit"
assert (cl.od - cl.bore) / 2 >= 1.2 - 1e-6 and cl.boss_pilot_depth <= cl.boss_h - 1


def column_bore(x, y):
    """Driver bore, 45 degree screw seat (prints without a ceiling) and clearance hole."""
    at = lambda z: cq.Vector(x, y, z)
    return [
        cq.Solid.makeCylinder(cl.bore / 2, cone_z - bed + 1, at(bed - 1)),
        cq.Solid.makeCone(cl.bore / 2, pr.post_bore / 2, (cl.bore - pr.post_bore) / 2, at(cone_z)),
        cq.Solid.makeCylinder(pr.post_bore / 2, d.z - cone_z + 1, at(cone_z)),
    ]


for bx_, by_ in bolts:
    wall_y = math.copysign(b.cap_y / 2, by_)
    span = abs(wall_y - by_)
    taper = (cl.boss_d - cl.rib) / 2
    tip = top + cl.boss_h + taper
    w0, w1, t1 = pr.post_width / 2, cl.rib / 2, pr.tab_thickness
    # Upside down on the bed every face below the boss, web and flange leans 45 degrees.
    tab = (
        cq.Solid.makeCylinder(cl.boss_d / 2, cl.boss_h, cq.Vector(bx_, by_, top))
        .fuse(
            cq.Solid.makeCone(cl.boss_d / 2, cl.rib / 2, taper, cq.Vector(bx_, by_, top + cl.boss_h)),
            prism(
                "YZ",
                (bx_ - cl.rib / 2, 0, 0),
                [(by_, top), (by_, tip), (wall_y, tip + span), (wall_y, top)],
                cl.rib,
            ),
            prism(
                "XZ",
                (bx_, max(by_, wall_y), top),
                [(-w0, 0), (-w0, t1), (-w1, t1 + w0 - w1), (w1, t1 + w0 - w1), (w0, t1), (w0, 0)],
                span,
            ),
        )
        .intersect(canopy_inner)
    )
    canopy_add.append(tab)
    canopy_cut.append(
        cq.Solid.makeCylinder(pr.m2_pilot / 2, cl.boss_pilot_depth + 1, cq.Vector(bx_, by_, top - 1))
    )
assert pr.guard_key_peg_d > pr.peg_hole + 0.3 and pr.guard_key_peg_d < hw.post_d - 0.8
assert pr.core["peg_land_d"] >= pr.guard_key_peg_hole + 2 * 1.2, "Thin wall around a guard peg"
place("Frame", sc("Frame"), (0, 0, b.floor + b.wall), rim)
canopy_mold_early = canopy_mold()
fz = base + b.eye_z
# The optional D fit study writes separate outputs and leaves the C build intact.
face_d = "--face-d" in sys.argv
panel_lift = 1.15 if face_d else 0
if face_d:
    # Thickness is provisional. The supplier drawing specifies only the front view.
    b.panel = [24.74, b.panel[1], 16.9]
    b.active_dz = panel_lift + 16.9 / 2 - 1.5 - 10.86 / 2
    b.screen = [21.74, b.screen[1], 10.86]
    b.window_z = 12.0
active_z = fz + b.active_dz
px, py, pz = b.panel
clear = b.panel_clearance
back = -b.cap_y / 2
place("Panel", box(*b.panel), (0, back - clear - py / 2, fz + panel_lift), palette.ink)
bezel = box(*b.bezel, b.bezel[2] / 4, "Y")
p_top = pz / 2 + clear + panel_lift
p_bot = -b.bezel[2] / 2 - clear
pocket = box(px + 2 * clear, py + 3 * clear, p_top - p_bot)
bezel = bezel.cut(
    pocket.translate((0, (b.bezel[1] - py - clear) / 2, (p_top + p_bot) / 2))
)
# The dark mask and lit pixels are visual proxies for the front surface.
aperture = box(b.window_x, 2 * (b.bezel[1] + b.glass[1]), b.window_z, b.wall, "Y")
bezel = bezel.cut(aperture.translate((0, 0, b.active_dz)))
# Keep the panel pocket referenced to the canopy, independent of the front skin.
face_diameter, face_length, face_head, face_head_h = pr.hardware["ear"]
assert face_diameter < pr.bezel_clear < face_head <= cl.driver_d
assert 0 < face_length - b.cap_wall <= pr.bezel_pilot_depth - pr.bezel_bottom_gap
assert pr.bezel_pilot_depth + pr.bezel_skin <= b.bezel[1]
assert pr.bezel_screw_x - pr.shin_pilot / 2 >= px / 2 + clear + pr.bezel_skin
bezel_pilots = [
    cylinder(pr.shin_pilot / 2, pr.bezel_pilot_depth * 2, (0, 1, 0)).translate(
        (sx_ * pr.bezel_screw_x, b.bezel[1] / 2, pr.bezel_screw_dz)
    )
    for sx_ in (-1, 1)
]
place("Bezel", bezel.cut(*bezel_pilots), (0, back - b.bezel[1] / 2, fz), palette.peach)
assert parts["Panel"].intersect(parts["Bezel"]).Volume() < 1e-3
bezel_axes = [(sx * pr.bezel_screw_x, fz + pr.bezel_screw_dz) for sx in (-1, 1)]
for x, z in bezel_axes:
    canopy_cut.append(
        cylinder(pr.bezel_clear / 2, 4 * b.cap_wall, (0, 1, 0)).translate(
            (x, back, z)
        )
    )
place(
    "Glass",
    box(*b.glass, 8, "Y").cut(aperture),
    (0, back - b.bezel[1] - b.glass[1] / 2, active_z),
    palette.ink,
)
fy = back - b.bezel[1] - b.glass[1] - b.screen[1] / 2
place("OLED", box(*b.screen, 2, "Y"), (0, fy, active_z), palette.ink)
for sign in (-1, 1):
    eye = box(2 * b.eye_r, 0.25, 2.52 * b.eye_r, b.eye_r - 0.05, "Y")
    for xx, zz, rr in [(-0.76, 1.29, 0.89), (0.94, -0.65, 0.45)]:
        eye = eye.cut(cylinder(rr, 1, (0, 1, 0)).translate((xx, 0, zz)))
    place(
        "Eye" + str(sign), eye, (sign * b.eye_pitch / 2, fy - 0.375, active_z + 0.5), bright
    )
    # The pad is cut back to the curved shell corner, then two friction pegs go through the wall.
    depth = b.blush[1] + 2.0
    cheek = box(b.blush[0], depth, b.blush[2], b.blush[2] / 2 - 0.1, "Y")
    cheek = cheek.fillet(b.blush[1] * 0.45, cheek.Edges())
    cheek = cheek.translate(
        (
            sign * b.blush_x,
            -b.cap_y / 2 - b.blush[1] + depth / 2,
            fz - 2.8,
        )
    ).cut(canopy_mold_early)
    # Unequal peg pitch (poka-yoke): each blush only fits its own side's holes.
    pitch_ = pr.blush_peg_pitch[0 if sign < 0 else 1]
    assert pitch_ / 2 + pr.blush_peg_hole / 2 < b.blush[0] / 2 - 0.4
    for px_ in (-pitch_ / 2, pitch_ / 2):
        cheek = cheek.fuse(
            cylinder(pr.blush_peg_d / 2, pr.peg_len, (0, 1, 0)).translate(
                (sign * b.blush_x + px_, -b.cap_y / 2 - 0.5 + pr.peg_len / 2, fz - 2.8)
            )
        )
        canopy_cut.append(
            cylinder(pr.blush_peg_hole / 2, 4 * b.cap_wall, (0, 1, 0)).translate(
                (sign * b.blush_x + px_, -b.cap_y / 2, fz - 2.8)
            )
        )
    assert len(cheek.Solids()) == 1, "Blush must stay one piece"
    place("Blush" + str(sign), cheek, (0, 0, 0), palette.peach)
    top_z = b.feel_h + b.tip_r - b.tip_flat  # flat top on the bed, wide enough to start at 45 degrees
    peg_len = b.wall + 0.8
    feeler = (
        sc("Feeler")
        .cut(box(30, 30, 10).translate((0, 0, top_z + 5)))
        .fuse(cylinder(pr.feel_peg_d / 2, peg_len).translate((0, 0, -peg_len / 2 + 0.01)))
        # Two 30 AWG LED wires run down this bore and out of the base.
        .cut(cylinder(pr.feel_bore / 2, top_z + peg_len).translate((0, 0, (top_z - peg_len) / 2)))
        # The LED drops into the pocket from the flat top and its lens stays flush.
        .cut(cylinder(pr.led_d / 2, pr.led_depth).translate((0, 0, top_z - pr.led_depth / 2)))
    )
    assert len(feeler.Solids()) == 1, "Feeler must stay one piece"
    place(
        "AntennaLED" + str(sign),
        box(pr.led_size[0], pr.led_size[1], pr.led_size[2]),
        (sign * b.feel_x, 0, base + b.lid + top_z - pr.led_depth + pr.led_size[2] / 2),
        "ffb347",
    )
    # Collar inside the thin lid, so the peg keeps its grip length.
    canopy_add.append(
        cq.Solid.makeCylinder(
            pr.feel_peg_hole / 2 + 1.5, peg_len - 0.3, cq.Vector(sign * b.feel_x, 0, base + b.lid - peg_len)
        )
    )
    canopy_cut.append(
        cylinder(pr.feel_peg_hole / 2, 4 * b.wall).translate(
            (sign * b.feel_x, 0, base + b.lid)
        )
    )
    place("Feeler" + str(sign), feeler, (sign * b.feel_x, 0, base + b.lid), dark)
for j in range(-5, 6):
    place(
        "Smile" + str(j),
        box(0.37, 0.25, 0.7),
        (j * 0.37, fy - 0.375, active_z - 2 + j * j * 0.047),
        bright,
    )
# Faceboard: one 36 x 24 x 1.6 PCB carries the OLED passives, the VL53L8CX and the 6-pin J1.
# It stands upright behind the flat front wall on four posts, two with M1.6 screws, sensor looking out of the ToF window.
fb = SimpleNamespace(**cfg["face"])
fbx, fby, fbz = fb.board
fcz = fb.bottom_z + fbz / 2
nx0, nx1, nz0, nz1 = fb.notch  # keying notch in the +x edge, poka-yoke with the canopy rib
face_pcb = box(fbx, fby, fbz).cut(
    box(nx1 - nx0 + 1, fby * 3, nz1 - nz0).translate(
        ((nx0 + nx1) / 2 + 0.5, 0, nz0 + (nz1 - nz0) / 2 - fcz)
    )
)
face_pcb = face_pcb.cut(*[
    cylinder(fb.hole / 2, 2 * fby, (0, 1, 0)).translate((x, 0, z - fcz))
    for x, z in fb.posts
])
place("Faceboard", face_pcb, (0, fb.face_y + fby / 2, fcz), "16684e")
rx0, rx1, rz0, rz1 = fb.rib
front = -b.cap_y / 2
# The tip slopes 45 degrees through the notch, then the gusset follows up to the wall.
canopy_add.append(
    prism(
        "YZ",
        (rx0, 0, 0),
        [(front, rz0), (fb.rib_back, rz0), (front, rz0 + fb.rib_back - front)],
        rx1 - rx0,
    ).intersect(canopy_inner)
)
place(
    "ToFSensor",
    box(*fb.ic),
    (0, fb.face_y - fb.ic[1] / 2, fb.ic_z),
    palette.ink,
)
place(
    "FaceJ1",
    box(*fb.j1),
    (fb.j1_x, fb.face_y + fby + fb.j1[1] / 2, fb.j1_z),
    "b89b78",
)
if face_d:
    # Front-view solder fingers face the PCB after a single transverse U fold.
    # Bound the entire tapered tail by its widest section.
    from face_d import folded_tail
    flex = folded_tail(back - clear - py / 2, fz + panel_lift - pz / 2,
                       fb.face_y, fb.bottom_z, b.flex_thickness)
    canopy_cut.append(box(23.2, 5, 5).translate((0, back, base + 1.5)))
else:
    # Closed slide and the external run of the flex. The straight legs and
    # semicircle conserve tail length. Verify insertion and bend limits on a sample.
    mouth_z = fb.bottom_z + fb.j2_mouth
    place("FaceJ2", box(*fb.j2),
          (0, fb.face_y - fb.j2[1] / 2, mouth_z + fb.j2[2] / 2), "ece4ca")
    start_y = back - clear - py / 2
    end_y = fb.face_y - fb.j2_contact_height
    start_z = fz - pz / 2
    radius = (end_y - start_y) / 2
    tangent_z = (start_z + mouth_z + fb.j2_insertion + math.pi * radius - b.flex_length) / 2
    assert start_z - tangent_z >= b.flex_straight and tangent_z < base
    mid_y = (end_y + start_y) / 2
    t = b.flex_thickness / 2
    flex = (cq.Workplane("YZ").moveTo(start_y - t, start_z)
            .lineTo(start_y - t, tangent_z)
            .threePointArc((mid_y, tangent_z - radius - t), (end_y + t, tangent_z))
            .lineTo(end_y + t, mouth_z).lineTo(end_y - t, mouth_z)
            .lineTo(end_y - t, tangent_z)
            .threePointArc((mid_y, tangent_z - radius + t), (start_y + t, tangent_z))
            .lineTo(start_y + t, start_z).close().extrude(b.flex_width / 2, both=True).val())
place("OLEDFlex", flex, (0, 0, 0), "bf772c")
# The hole pattern is deliberately not mirror-symmetric (poka-yoke): the board only fits one way round.
# Two posts take screws, the other two are plain rests.
assert all(q in fb.posts for q in fb.screws)
assert face_diameter < fb.hole < face_head
assert 0 < face_length - fby <= fb.pilot_depth - pr.bezel_bottom_gap
# Bore from the mid-plane through the whole rear crown, including its chamfer.
port_radius = cl.driver_d / 2 + pr.rear_port_clearance
for x, z in bezel_axes + fb.screws:
    canopy_cut.append(cq.Solid.makeCylinder(port_radius, b.cap_y, (x, 0, z), (0, 1, 0)))
mid_z = fb.bottom_z + fbz / 2
for mirror_x, mirror_z in ((True, False), (False, True), (True, True)):
    turned = [(-x if mirror_x else x, 2 * mid_z - z if mirror_z else z) for x, z in fb.posts]
    misses = [min(math.dist(pilot, hole) for hole in turned) for pilot in fb.screws]
    assert max(misses) > (fb.hole + pr.pilot_side) / 2, "Faceboard screws on the wrong way round"
for px_, pz_ in fb.posts:
    reach = fb.face_y - front
    post = cylinder(fb.post_d / 2, reach, (0, 1, 0)).translate((px_, (front + fb.face_y) / 2, pz_))
    # 45 degree gusset toward the lid, the lower side when printing.
    disc = cq.Wire.makeCircle(
        fb.post_d / 2, cq.Vector(px_, fb.face_y, pz_), cq.Vector(0, 1, 0)
    )
    post = post.fuse(cq.Solid.extrudeLinear(disc, [], cq.Vector(0, -reach, reach)))
    if [px_, pz_] in fb.screws:
        post = post.cut(
            cylinder(pr.pilot_side / 2, 2 * fb.pilot_depth, (0, 1, 0)).translate(
                (px_, fb.face_y, pz_)
            )
        )
    canopy_add.append(post.intersect(canopy_inner))


def make_servo(sv, horn):
    unit = box(sv.length, sv.width, sv.height).translate((0, 0, sv.height / 2))
    tabs = box(sv.ear_span, sv.width, sv.ear_t_est, sv.width / 2 - 0.1).translate(
        (0, 0, sv.seat_z + sv.ear_t_est / 2)
    )
    for sign in [-1, 1]:
        tabs = tabs.cut(
            cylinder(sv.ear_hole / 2, sv.ear_t_est + 1).translate(
                (sign * sv.ear_pitch / 2, 0, sv.seat_z + sv.ear_t_est / 2)
            )
        )
    off = sv.length / 2 - sv.offset_est
    boss_top = sv.height + sv.boss_h_est
    shaft = cylinder(sv.spline / 2, horn.spline_len).translate((off, 0, boss_top + horn.spline_len / 2))
    boss = cylinder(sv.boss_d_est / 2, sv.boss_h_est).translate(
        (off, 0, sv.height + sv.boss_h_est / 2)
    )
    vendor = unit.fuse(tabs, shaft, boss)
    # Local origin on output axis, centered along the full axial envelope.
    yaw = vendor.translate((-off, 0, -sv.height / 2))
    pitch = (
        vendor.translate((-off, 0, -sv.overall / 2))
        .rotate((0, 0, 0), (1, 0, 0), -90)
        .rotate((0, 0, 0), (0, 1, 0), -90)
    )
    return SimpleNamespace(cfg=sv, off=off, vendor=vendor, yaw=yaw, pitch=pitch, boss_top=boss_top)


def turned(sh, axis, angle):
    return sh.rotate((0, 0, 0), axis, angle)


def horn_shape(h, sv):
    """Supplied horn: hub over the spline, one arm at its outer end. Axis +z, arm toward +x,
    z=0 is the face toward the servo, `slip` above the boss."""
    assert h.hub_h - h.spline_len >= 1.0, "No material above the spline for the centre screw"
    assert h.hub_d / 2 - sv.spline / 2 - h.slip >= 0.8, "Thin horn hub"
    assert h.reach - h.hub_d / 2 >= 2, "Horn arm too short to carry torque"
    horn = cylinder(h.hub_d / 2, h.hub_h).translate((0, 0, h.hub_h / 2))
    horn = horn.fuse(cuboid(0, h.reach, -h.width / 2, h.width / 2, h.hub_h - h.arm_t, h.hub_h))
    bore = cylinder(sv.spline / 2 + h.slip, h.spline_len).translate((0, 0, h.spline_len / 2))
    screw = cylinder(1.1, 2 * h.hub_h).translate((0, 0, h.hub_h))
    horn = horn.cut(bore, screw).clean()
    assert len(horn.Solids()) == 1, "Horn arm must join the hub"
    return horn


def horn_pocket(h):
    """Pocket in the driven face (z=0, material toward +z) for the hub end and the arm."""
    w = h.width / 2 + h.slip
    disc = cylinder(h.hub_d / 2 + h.slip, h.pocket_depth + 0.01).translate((0, 0, (h.pocket_depth - 0.01) / 2))
    return disc.fuse(cuboid(0, h.reach + h.slip, -w, w, -0.01, h.pocket_depth)).clean()


def engagement(h, boss_to_face):
    """Axial overlap of horn arm and pocket. boss_to_face: servo boss to the driven face."""
    depth = h.slip + h.hub_h - boss_to_face
    assert 1.0 <= depth <= h.pocket_depth - 0.049, ("Horn engagement out of range", depth)
    return depth


s_afrc = make_servo(s, hn.hip)
s_knee = make_servo(ks, hn.knee)
s_arm = make_servo(asv, hn.arm)
assert hn.hip.spline_len == hn.yaw.spline_len
assert abs(s_afrc.boss_top + hn.hip.spline_len - s.overall) < 1e-6  # overall includes the spline
assert abs(s_knee.boss_top - ks.overall) < 1e-6 and abs(s_arm.boss_top - asv.overall) < 1e-6  # ends at the boss
horn_hip = horn_shape(hn.hip, s)
horn_yaw = horn_shape(hn.yaw, s)
horn_knee = horn_shape(hn.knee, ks)
horn_arm = horn_shape(hn.arm, asv)
bridge_z = st.bridge_z
cap = b.floor - hw.rail_t / 2
floor_z = st.floor_z
support_h = floor_z - b.floor
arm_floor_z = st.arm_floor_z
arm_yaw_z = arm_floor_z + asv.height / 2
arm_support_h = arm_floor_z - b.floor
engagement(hn.yaw, bridge_z - floor_z - s_afrc.boss_top)
engagement(hn.arm, bridge_z - arm_floor_z - s_arm.boss_top)
engagement(hn.hip, l.gap / 2 - (s_afrc.boss_top - s.overall / 2))
engagement(hn.knee, l.gap / 2 - (s_knee.boss_top - ks.overall / 2))
assert abs(l.blade_bore - hn.knee.hub_d - 0.6) < 1e-6, "Blade bore must pass the knee horn hub"
assert (l.width - l.blade_bore) / 2 >= 1.2 - 1e-6, "Thin blade around the knee horn hub"
couplings = []  # (horn item, driven item, point on the axis, axis direction, horn config key)
# Printed fit coupon with the four horn pockets: H hip, Y yaw, K knee, A arm.
coupon = cuboid(0, 32, 0, 26, 0, l.cheek)
for i, (mark, h) in enumerate((("H", hn.hip), ("Y", hn.yaw), ("K", hn.knee), ("A", hn.arm))):
    cx, cy = 4.5 + 16 * (i % 2), 7.5 + 13 * (i // 2)
    pocket = horn_pocket(h).mirror("XY").translate((cx, cy, l.cheek))
    hole = cylinder(1.1, 3 * l.cheek).translate((cx, cy, 0))
    segs, _ = text_segments(mark, pr.label_h, pr.label_stroke)
    segs = transform(segs, cx + 8, cy - 4.5)
    coupon = coupon.cut(pocket, hole, bars(segs, pr.label_stroke, l.cheek - pr.label_depth, l.cheek + 1))
assert len(coupon.Solids()) == 1
cq.exporters.export(coupon, str(out / "HornCoupon.step"))


# Yaw saddles share the ear datum and sit against a full-width bottom.
# The negative end has a transverse lead tunnel below the pilot.
def saddle(sv, height):
    """Keyed servo saddle (poka-yoke, docs/POKA-YOKE.md).

    * Lead end (-x): a plug-sized tunnel with a 50 degree gabled roof (prints without support,
      apex 0.6 mm under the pilot tips). The JR plug passes flat through it.
    * Other end (+x): solid pillar 0.25 mm from the case, so a servo turned 180 degrees traps
      its own lead against the pillar and cannot seat.
    * Ear fences at ear_span/2 + ear_gap: they locate the ears over the pilots, and in the arm
      saddle they stop the longer-eared BMS-101DMG knee servo from dropping in.
    * Outboard pilot walls >= print.ear_wall. The inboard wall is fixed by ear pitch and body length.
    The label shelf beside the pocket is added with the chassis coring below.
    """
    g = saddle_dims(sv, pr, hw.plug, hw.wire_radius)
    assert g.apex <= sv.seat_z - pr.pilot_depth - 0.6 + 1e-6, "Tunnel breaks into a pilot"
    assert g.tw >= hw.plug[0] + 2 * pr.plug_clear - 1e-6, "Plug cannot pass the lead tunnel"
    assert g.roof - g.bottom >= hw.plug[1] + 2 * pr.plug_clear - 1e-6, "Plug cannot pass the lead tunnel"
    assert g.side_wall >= pr.tunnel_wall - 1e-6, "Tunnel side wall too thin"
    assert g.bottom > -height + 0.8, "Lead tunnel would cut through the saddle floor"
    assert g.wire_ok, "Lead does not sit inside the tunnel"
    assert g.outer_wall >= pr.ear_wall - 1e-6 and g.body_gap > 0
    assert g.body_gap < hw.wire_radius, "Reversed servo lead must not fit at the plain end"
    floor = box(g.outer + g.lead_outer, g.width, height).translate(
        ((g.outer - g.lead_outer) / 2, 0, -height / 2)
    )
    for sign in (-1, 1):
        cx = sign * sv.ear_pitch / 2
        land = (g.outer if sign > 0 else g.lead_outer) - g.inner
        pillar = box(land, g.width, sv.seat_z).translate(
            (sign * (g.inner + land / 2), 0, sv.seat_z / 2)
        )
        if sign > 0:  # ear fence on the plain end only
            fence_w = g.outer - g.fence_in
            pillar = pillar.fuse(
                box(fence_w, g.width, pr.ear_fence_h).translate(
                    (g.fence_in + fence_w / 2, 0, sv.seat_z + pr.ear_fence_h / 2)
                )
            )
        pillar = pillar.cut(
            cylinder(pr.pilot / 2, pr.pilot_depth).translate(
                (cx, 0, sv.seat_z - pr.pilot_depth / 2)
            )
        )
        floor = floor.fuse(pillar)
    x0, x1 = -(g.lead_outer + 1), -(g.inner - 1)
    tunnel = (
        cq.Workplane("YZ", origin=(x0, 0, 0))
        .polyline(
            [
                (-g.tw / 2, g.bottom),
                (g.tw / 2, g.bottom),
                (g.tw / 2, g.roof),
                (0, g.apex),
                (-g.tw / 2, g.roof),
            ]
        )
        .close()
        .extrude(x1 - x0)
        .val()
    )
    floor = floor.cut(tunnel)
    return floor.clean()


stations = []  # (servo config, x, y, angle, shelf side, pocket floor z, station ID, type letter)


@cache
def tray(arm):
    return saddle(asv, arm_support_h - b.tray) if arm else saddle(s, support_h - b.tray)


# Wrong-servo keys. The knee servo's ears are longer than the arm saddle's fence and its body
# (18.6) cannot shift in the 18.75 pocket, so it cannot drop into an arm pocket. Knee and arm servos are smaller than a D1708MG in every axis, so the
# yaw pocket cannot reject them by shape: their ear holes miss its pilots by more than the
# screw clearance (checked here) and the type letter + go/no-go comb catch them.
_ga = saddle_dims(asv, pr, hw.plug)
assert pr.cleat_gap <= (min(s.ear_hole, ks.ear_hole, asv.ear_hole) - pr.hardware["ear"][0]) / 2 + 1e-6, "Servo cannot be pushed against its cleat"
assert ks.ear_span / 2 - (2 * _ga.inner - ks.length) > _ga.fence_in + 0.1  # 0.155 mm worst case
for wrong in (ks, asv):
    assert abs(wrong.ear_pitch - s.ear_pitch) / 2 > (wrong.ear_hole - pr.hardware["ear"][0]) / 2
riser = box(hw.rail_w, hw.rail_w, b.tray, 1)


# Tab contact plane y = seat_z - overall/2, with screw normal to the tab.
def cleat(name, sv):
    sh = sc(name)
    return yplane(sh).translate(
        (0, sv.seat_z - sv.overall / 2, sh.BoundingBox().ylen / 2)
    )


upper = cleat("UpperCleat", s)
lower = cleat("LowerCleat", ks)
arm_hanger = cleat("ArmHanger", asv)
upper_base = l.tibia + s.offset_est + pr.cleat_gap

# Printed pivots opposite the horns. Hip: cup on the closed servo end. Knee: flanged pin.
cheek_y = l.gap / 2 + pv.cap_room
hip_cap = (
    yplane(sc("HipCap"))
    .rotate((0, 0, 0), (0, 1, 0), -90)
    .translate((0, pv.cap_depth - s.overall / 2, 0))
)
knee_pin = yplane(sc("KneePin")).translate(
    (0, pv.flange_t - pv.seat_depth - ks.overall / 2 - l.axial_clearance, 0)
)
# The IK target is directly beneath the cylindrical sole center.
pad_span = ks.overall + 2 * l.axial_clearance
pad_blank = box(l.pad_width, pad_span, 2 * l.toe, l.toe / 2).translate((0, 0, l.toe))
pad = pad_blank.intersect(
    cylinder(l.sole_radius, pad_span + l.web, (0, 1, 0)).translate(
        (0, 0, l.sole_radius)
    )
)
# The fixed-blade side prints on the bed. Carry the full sole down to it, so its corners do not overhang.
pad = pad.fuse(
    box(l.pad_width, l.web + l.toe / 2, 2 * l.toe)
    .translate((0, (l.toe / 2 - l.web - pad_span) / 2, l.toe))
    .intersect(cylinder(l.sole_radius, 3 * pad_span, (0, 1, 0)).translate((0, 0, l.sole_radius)))
)
# Removable-blade side of the sole: one M1.6 thread-forming pilot and one locating peg.
pad_tapped = pad.cut(
    cylinder(pr.shin_pilot / 2, pr.shin_pilot_depth, (0, 1, 0)).translate(
        (l.blade_screw_x, pad_span / 2 - pr.shin_pilot_depth / 2, l.blade_screw_z)
    )
).fuse(
    cylinder(pr.shin_peg_d / 2, 2 * pr.shin_peg_h, (0, 1, 0)).translate(
        (-l.blade_screw_x, pad_span / 2, l.blade_screw_z)
    )
)
assert pr.shin_peg_h < l.web and pr.shin_peg_d > pr.shin_clear + 0.3
for side, sign in [("L", 1), ("R", -1)]:
    for label, q in [("F", -1), ("M", 0), ("R", 1)]:
        key = side + label
        theta = (0 if sign == 1 else 180) + sign * q * l.fan_deg
        cs, sn = math.cos(math.radians(theta)), math.sin(math.radians(theta))
        X = sign * (l.front_x if q else l.mid)
        Y = q * l.front_y

        def local(name, shape, x, y, z, c):
            place(
                key + "_" + name,
                shape,
                (X + x * cs - y * sn, Y + x * sn + y * cs, z),
                c,
                theta,
            )

        z = l.tibia
        local("ServoYaw", s_afrc.yaw, 0, 0, l.yaw_z, black)
        bracket = (
            sc("CoxaPlate")
            .translate((l.coxa / 2, 0, bridge_z))
            .fuse(upper.translate((l.coxa, 0, upper_base)))
            .fuse(
                cylinder(l.bore / 2, l.cheek).translate(
                    (l.coxa, 0, bridge_z + l.cheek / 2)
                )
            )
            .clean()
        )
        # Thicker beyond the horn screw seat: the bare 2.5 mm bar let the foot sag (rough FE).
        # It grows upwards, where only the canopy (inside the yaw axis) comes near.
        beam = bracket.intersect(
            box(l.coxa + l.width, l.width, l.cheek).translate(
                (l.bridge_boss_r + (l.coxa + l.width) / 2, 0, bridge_z + l.cheek / 2)
            )
        )
        bracket = bracket.fuse(beam.translate((0, 0, l.bridge_t - l.cheek))).cut(
            # lies sideways in the print, so it is drawn larger
            cylinder((l.bore + 0.2) / 2, l.cheek * 3).translate((0, 0, bridge_z))
        ).clean()
        # It prints on its -y edge: 45 degree flats keep the round ends from overhanging the bed.
        r = l.width / 2
        for cx, sx, h in ((0, -1, l.cheek), (l.coxa, 1, l.bridge_t)):
            foot = (
                cq.Workplane("XY", origin=(0, 0, bridge_z))
                .polyline(
                    [
                        (cx, -r),
                        (cx + sx * r * (math.sqrt(2) - 1), -r),
                        (cx + sx * r / math.sqrt(2), -r / math.sqrt(2)),
                        (cx, -r / math.sqrt(2)),
                    ]
                )
                .close()
                .extrude(h)
                .val()
            )
            if sx < 0:  # keep the horn screw hole open
                foot = foot.cut(cylinder((l.bore + 0.2) / 2, l.cheek * 3).translate((0, 0, bridge_z)))
            bracket = bracket.fuse(foot)
        # The cleat's free back face is carried down to the same edge.
        cb = upper.translate((l.coxa, 0, upper_base)).BoundingBox()
        bracket = bracket.fuse(
            box(cb.xlen, cb.ymin + r, cb.zlen).translate(
                ((cb.xmin + cb.xmax) / 2, (cb.ymin - r) / 2, (cb.zmin + cb.zmax) / 2)
            )
        ).clean()
        before = bracket.Volume()
        bracket = bracket.cut(horn_pocket(hn.yaw).translate((0, 0, bridge_z))).clean()
        assert bracket.Volume() < before and len(bracket.Solids()) == 1, "Bridge horn pocket"
        assert len(bracket.Solids()) == 1, "Bridge and UpperCleat must touch"
        local("Bridge", bracket, 0, 0, 0, dark)
        local("HornYaw", horn_yaw, 0, 0, floor_z + s_afrc.boss_top + hn.yaw.slip, gold)
        couplings.append((key + "_HornYaw", key + "_Bridge", (X, Y, bridge_z), (0, 0, 1), "yaw"))
        station_id = side + str("FMR".index(label) + 1)  # L1..L3 / R1..R3, front to rear
        # Shelf faces away from the deck posts: front and rear stations mirror each other.
        shelf_side = sign * (-q if q else 1)
        local("Pedestal", tray(False), -s_afrc.off, 0, floor_z, shell)
        stations.append(
            (s, X - s_afrc.off * cs, Y - s_afrc.off * sn, theta, shelf_side, floor_z, station_id, "H")
        )
        if q:
            local("Riser", riser, 0, 0, b.floor + b.tray / 2, shell)
        lap = pr.rail_lap if q else 0
        local(
            "Rail",
            box(s.ear_span + lap, hw.rail_w, hw.rail_t, 1),
            -s_afrc.off - lap / 2,
            0,
            cap,
            shell,
        )
        knee = l.coxa + l.femur
        # Both leg horns drive the drive plate. The knee horn hub passes through the blade bore.
        for label, offset, sv, h, horn in [
            ("Hip", l.coxa, s_afrc, hn.hip, horn_hip),
            ("Knee", knee, s_knee, hn.knee, turned(horn_knee, (0, 0, 1), 180)),
        ]:
            is_knee = label == "Knee"
            local(
                "Horn" + label,
                turned(horn, (1, 0, 0), -90),
                offset,
                sv.boss_top - sv.cfg.overall / 2 + h.slip,
                z,
                gold,
            )
            couplings.append(
                (key + "_Horn" + label, key + "_Drive",
                 (X + offset * cs, Y + offset * sn, z), (-sn, cs, 0), label.lower())
            )
            local("Servo" + label, sv.pitch, offset, 0, z, black)
            local("Pin" + label, knee_pin if is_knee else hip_cap, offset, 0, z, rim)
        local(
            "Cheek", yplane(sc("FemurCheek")), l.coxa + l.femur / 2, -cheek_y, z, rim
        )
        drive = yplane(sc("FemurDrive"))
        # Horn pockets at both ends, cut from the gap side. Arms point at each other.
        dbb = drive.BoundingBox()
        for sx, h, spin in ((-1, hn.hip, 0), (1, hn.knee, 180)):
            assert dbb.ylen - h.pocket_depth >= 1.2 - 1e-6, "Drive plate too thin behind the horn pocket"
            assert l.femur / 2 - h.reach - h.slip - (pr.tie_width / 2 + pr.tenon_gap) >= 1.2, "Horn pocket runs into the tenon pocket"
            pocket = turned(turned(horn_pocket(h), (0, 0, 1), spin), (1, 0, 0), -90)
            before = drive.Volume()
            drive = drive.cut(pocket.translate((sx * l.femur / 2, dbb.ymin, 0))).clean()
            assert before - drive.Volume() > 0.5 * h.width * h.pocket_depth, "Horn pocket missed the plate"
        assert len(drive.Solids()) == 1, "Drive plate must stay one piece"
        local(
            "Drive",
            drive,
            l.coxa + l.femur / 2,
            l.gap / 2 + l.cheek,
            z,
            shell,
        )
        for t in (-1, 1):
            face = (cheek_y if t < 0 else l.gap / 2) + l.cheek
            for ix, at in enumerate([l.coxa, knee]):
                local(
                    "Button" + str(t) + "_" + str(ix),
                    cylinder(l.width * 0.39, 1, (0, 1, 0)),
                    at,
                    t * (face + 0.5),
                    z,
                    shell,
                )
                local(
                    "Dot" + str(t) + "_" + str(ix),
                    cylinder(l.width * 0.19, 0.35, (0, 1, 0)),
                    at,
                    t * (face + 1.175),
                    z,
                    dark,
                )
        blade_y = ks.overall / 2 + l.axial_clearance + l.web / 2
        removable = yplane(sc("Tibia")).rotate((0, 0, 0), (0, 1, 0), 90)
        local("Blade1", removable, knee, blade_y + l.web / 2, z, rim)
        # One print: sole, knee-ear cleat and the fixed side blade. The cleat takes the
        # servo ear screw and the blade seats flush on the pad side, so nothing is glued.
        fixed = yplane(sc("TibiaFixed")).rotate((0, 0, 0), (0, 1, 0), 90)
        cleat_pos = lower.translate((knee, 0, 2 * l.toe))
        cb = cleat_pos.BoundingBox()
        # Fill from the fixed blade to the cleat so the print has no overhang under it.
        web = box(cb.xlen, cb.ymin - (-pad_span / 2), cb.zmax - cb.zmin - 0.3).translate(
            (
                (cb.xmin + cb.xmax) / 2,
                (cb.ymin - pad_span / 2) / 2,
                (cb.zmin + cb.zmax - 0.3) / 2,
            )
        )
        shin = (
            pad_tapped.translate((knee, 0, 0))
            .fuse(cleat_pos)
            .fuse(web)
            .fuse(fixed.translate((knee, -blade_y + l.web / 2, z)))
            .clean()
        )
        assert len(shin.Solids()) == 1, "sole, cleat and fixed blade must touch"
        local("Foot", shin, 0, 0, 0, rim)
    x = sign * a.x
    place(side + "ServoYaw", s_arm.yaw, (x, a.y, arm_yaw_z), black, -90)
    place(side + "ServoPitch", s_arm.pitch, (x, a.y - a.reach, a.z), black, -sign * 90)
    shoulder = box(l.width, a.reach + l.width, l.cheek, 4).cut(
        *[
            cylinder(l.bore / 2, l.cheek * 2).translate((0, t * a.reach / 2, 0))
            for t in (-1, 1)
        ]
    ).translate((x, a.y - a.reach / 2, bridge_z + l.cheek / 2))
    hanger = arm_hanger.rotate((0, 0, 0), (0, 0, 1), -sign * 90).translate(
        (x, a.y - a.reach, a.z + asv.offset_est + pr.cleat_gap)
    )
    bracket = (
        shoulder.fuse(hanger)
        .fuse(
            cylinder(l.bore / 2, l.cheek).translate(
                (x, a.y - a.reach, bridge_z + l.cheek / 2)
            )
        )
        .clean()
    )
    assert len(bracket.Solids()) == 1, "Shoulder and ArmHanger must touch"
    # Handed part: L / R debossed on the hidden underside, mid-way between the bores.
    segs, _ = text_segments(side, pr.label_h, pr.label_stroke)
    # Between the horn pocket and the hanger.
    mark_y = a.y - (hn.arm.reach + hn.arm.slip + a.reach - asv.width / 2) / 2
    segs = transform(segs, x, mark_y, 90 if sign > 0 else -90)
    before = bracket.Volume()
    bracket = bracket.cut(bars(segs, pr.label_stroke, bridge_z - 1, bridge_z + pr.label_depth))
    expect = bars(segs, pr.label_stroke, 0, pr.label_depth).Volume()
    assert abs(before - bracket.Volume() - expect) < 0.01 * expect, "Shoulder mark must sit in the plate"
    before = bracket.Volume()
    bracket = bracket.cut(turned(horn_pocket(hn.arm), (0, 0, 1), -90).translate((x, a.y, bridge_z))).clean()
    assert bracket.Volume() < before and len(bracket.Solids()) == 1, "Shoulder horn pocket"
    place(side + "Shoulder", bracket, (0, 0, 0), shell)
    ax = sign * st.forearm_x
    place(side + "HornYaw", turned(horn_arm, (0, 0, 1), -90),
          (x, a.y, arm_floor_z + s_arm.boss_top + hn.arm.slip), gold)
    couplings.append((side + "HornYaw", side + "Shoulder", (x, a.y, bridge_z), (0, 0, 1), "arm"))
    # The pitch horn arm points along the raised forearm.
    angle = math.radians(a.raise_deg)
    spin = math.degrees(math.atan2(-math.cos(angle), -sign * math.sin(angle)))
    lever = lambda sh: turned(turned(sh, (0, 0, 1), spin), (0, 1, 0), sign * 90)
    place(
        side + "HornPitch",
        lever(horn_arm),
        (x + sign * (s_arm.boss_top - asv.overall / 2 + hn.arm.slip), a.y - a.reach, a.z),
        gold,
    )
    couplings.append((side + "HornPitch", side + "Arm", (x, a.y - a.reach, a.z), (sign, 0, 0), "arm"))
    place(side + "Riser", riser, (x, a.y, b.floor + b.tray / 2), shell)
    place(
        side + "Pedestal",
        tray(True),
        (x, a.y + s_arm.off, arm_floor_z),
        shell,
        -90,
    )
    stations.append((asv, x, a.y + s_arm.off, -90, sign, arm_floor_z, "A" + side, "A"))
    place(
        side + "Rail",
        box(hw.rail_w, asv.ear_span, hw.rail_t, 1),
        (x, a.y + s_arm.off, cap),
        shell,
    )
    # Tapered rounded forearm link, clipped flush with the flat back of the pincer.
    wrist_y = -a.forearm * math.cos(angle)
    wrist_z = a.forearm * math.sin(angle)
    r0, r1 = a.arm_width / 2, a.wrist_width / 2
    sin_t = (r0 - r1) / a.forearm
    cos_t = math.sqrt(1 - sin_t * sin_t)
    link = (
        cq.Workplane("YZ")
        .moveTo(r0 * sin_t, r0 * cos_t)
        .lineTo(-a.forearm + r1 * sin_t, r1 * cos_t)
        .threePointArc((-a.forearm - r1, 0), (-a.forearm + r1 * sin_t, -r1 * cos_t))
        .lineTo(r0 * sin_t, -r0 * cos_t)
        .threePointArc((r0, 0), (r0 * sin_t, r0 * cos_t))
        .close()
        .extrude(a.web / 2, both=True)
        .val()
    )
    link = link.rotate((0, 0, 0), (1, 0, 0), -a.raise_deg)
    link = link.cut(
        box(l.width, a.forearm, a.forearm * 2).translate(
            (0, wrist_y - a.forearm / 2, wrist_z)
        )
    )
    link = link.cut(cylinder(l.bore / 2, a.web * 2, (1, 0, 0)))
    before = link.Volume()
    link = link.cut(lever(horn_pocket(hn.arm)).translate((-sign * a.web / 2, 0, 0))).clean()
    assert link.Volume() < before and len(link.Solids()) == 1, "Forearm horn pocket"
    assert a.web - hn.arm.pocket_depth >= 1.2 - 1e-6, "Forearm too thin behind the horn pocket"
    screw_y = -wr.screw_back
    tongue = cuboid(-a.web / 2, a.web / 2, wrist_y - wr.tongue_len, wrist_y + 0.5,
                    wrist_z - wr.tongue_h / 2, wrist_z + wr.tongue_h / 2)
    # Thread-forming pilot: the screw cuts its thread in the tongue and in the far wall.
    tongue = tongue.cut(
        cylinder(pr.shin_pilot / 2, a.web * 3, (1, 0, 0)).translate((0, wrist_y + screw_y, wrist_z))
    )
    link = link.fuse(tongue).clean()
    assert len(link.Solids()) == 1, "Wrist tongue must join the forearm"
    place(side + "Arm", link, (ax, a.y - a.reach, a.z), rim)
    claw = yplane(sc("Mitten"))
    if sign < 0:
        claw = claw.mirror("YZ")
    claw = claw.rotate((0, 0, 0), (0, 1, 0), -sign * a.tilt_deg)
    # Slot for the forearm tongue, then the screw from the outer side: counterbore, clearance
    # hole through the near wall, pilot in the far wall.
    half = a.web / 2 + wr.gap
    seat = half + wr.wall
    tip = seat - pr.hardware["ear"][1]  # screw tip, measured from the tongue middle
    in_wall = max(0, -half - tip)
    engaged = a.web / 2 - max(-a.web / 2, tip) + in_wall
    assert engaged >= 2.5, ("Wrist screw engagement too short", engaged)
    assert in_wall <= wr.pilot_depth - 0.3, "Wrist screw bottoms out"
    assert wr.tongue_len - wr.screw_back - pr.shin_pilot / 2 >= 1.2, "Thin tongue tip"
    at = lambda x: cq.Vector(sign * x, screw_y, 0)
    claw = claw.cut(
        cuboid(-half, half, -wr.tongue_len - 0.3, 0.1, -wr.tongue_h / 2 - wr.gap, wr.tongue_h / 2 + wr.gap),
        cq.Solid.makeCylinder(wr.cbore_d / 2, a.claw_width, at(seat), cq.Vector(sign, 0, 0)),
        cq.Solid.makeCylinder(pr.shin_clear / 2, wr.wall + 0.1, at(half - 0.05), cq.Vector(sign, 0, 0)),
        cq.Solid.makeCylinder(pr.shin_pilot / 2, wr.pilot_depth, at(-half + 0.01), cq.Vector(-sign, 0, 0)),
    ).clean()
    assert len(claw.Solids()) == 1, "Mitten must stay one piece"
    place(side + "Claw", claw, (ax, a.y - a.reach + wrist_y, a.z + wrist_z), dark)
# One-piece chassis: belly, pack seat, rails, risers and yaw saddles. The belly underside is
# brought down to the rail underside so the print has a flat bed face and nothing to glue.
chassis_names = [
    n
    for n in parts
    if n in ("Belly", "PackSeat", "Frame")
    or n.split("_")[-1] in ("Rail", "Riser", "Pedestal")
    or n[1:] in ("Rail", "Riser", "Pedestal")
]
# The plate also fills the rounded lower rim of the belly, which would neck the cored rim to 0.1 mm.
under = (
    cq.Workplane("XY")
    .box(b.x, b.y, hw.rail_t + b.lip, centered=(True, True, False))
    .edges("|Z")
    .fillet(b.corner)
    .val()
    .translate((0, 0, b.floor - hw.rail_t))
)
chassis = under
for n in chassis_names:
    chassis = chassis.fuse(parts[n])
    if n.endswith("Pedestal"):
        # Carry each saddle floor straight down to the bed so it prints without supports.
        face = cq.Workplane(obj=parts[n]).faces("<Z").val()
        drop = face.Center().z - (b.floor - hw.rail_t)
        if drop > 0.05:
            chassis = chassis.fuse(
                cq.Solid.extrudeLinear(face, cq.Vector(0, 0, -drop))
            )

# Coring. Every pocket is open upward over a closed skin, so the bed face stays flat and
# nothing bridges. Sizes are in print.core, z from the bed.
co = SimpleNamespace(**pr.core)
frame_top = b.floor + b.wall + b.frame_t


def outline(inset, z0, z1):
    return (
        cq.Workplane("XY", origin=(0, 0, z0))
        .rect(b.x - 2 * inset, b.y - 2 * inset)
        .extrude(z1 - z0)
        .edges("|Z")
        .fillet(b.corner - inset)
        .val()
    )


def on_station(x, y, angle, sh):
    return sh.rotate((0, 0, 0), (0, 0, 1), angle).translate((x, y, 0))


belly_prism = outline(0, bed, bed + 60)
shelf_w = pr.label_h + 2.0
footprints, pockets, labels = [], [], []
for sv, sx, sy, angle, side, floor_at, station, kind in stations:
    g = saddle_dims(sv, pr, hw.plug, hw.wire_radius)
    at_station = partial(on_station, sx, sy, angle)
    y0, y1 = sorted((side * (g.width / 2 - 0.5), side * (g.width / 2 + shelf_w)))
    # The shelf is flush with the frame over the belly and a thin plate outside it.
    shelf = at_station(cuboid(-g.lead_outer, g.outer, y0, y1, bed, bed + co.shelf))
    raised = at_station(cuboid(-g.lead_outer, g.outer, y0, y1, bed, frame_top))
    chassis = chassis.fuse(shelf, raised.intersect(belly_prism))
    footprints.append(
        at_station(
            cuboid(-g.lead_outer, g.outer, min(-g.width / 2, y0), max(g.width / 2, y1), bed, bed + 30)
        )
    )
    # Pocket under the servo. An arm saddle's lead tunnel dips below the pocket rim.
    lead_wall = co.wall if g.bottom > 0 else 1 + co.skin
    pockets.append(
        at_station(
            cuboid(
                -g.inner + lead_wall,
                g.inner - co.wall,
                -g.width / 2 + co.wall,
                g.width / 2 - co.wall,
                bed + co.saddle_skin,
                floor_at + 0.01,
            )
        )
    )
    # Label: station ID and a lead arrow debossed, servo type letter raised. Reads from outside
    # the pocket, the arrow points along the lead (local -x).
    yc = side * (g.width + shelf_w) / 2
    flip = 0 if side > 0 else 180
    h, st = pr.label_h, pr.label_stroke
    text, tw_ = text_segments(station, h, st)
    mark, mw = text_segments(kind, h, st)
    arrow_len, gap = 1.4 * h, 1.0
    total = arrow_len + gap + tw_ + 1.6 + mw
    assert total + 2 * st <= 2 * g.inner, "Label longer than the pocket"
    x = -total / 2
    arrow = transform(arrow_segments(arrow_len, 0.45 * h), x + arrow_len / 2, yc, 180)
    x += arrow_len + gap
    text = transform(transform(text, 0, 0, flip), x + tw_ / 2, yc)
    x += tw_ + 1.6
    mark = transform(transform(mark, 0, 0, flip), x + mw / 2, yc)
    labels.append((at_station, arrow + text, mark))
chassis = chassis.cut(*pockets)


def slab(x0, x1, y0, y1):
    return cuboid(x0, x1, y0, y1, bed, bed + 30)


def ribs(xs, ys):
    w = co.wall / 2
    return [slab(x - w, x + w, -60, 60) for x in xs] + [slab(-60, 60, y - w, y + w) for y in ys]


# Pack seat: open cells under the pad, with a solid block at the clipped corner.
hx, hy = p.x / 2, p.y / 2
cells = cuboid(
    -hx + co.wall, hx - co.wall, p.dy - hy + co.wall, p.dy + hy - co.wall, bed + co.skin, seat_z + 1
).cut(
    *ribs(co.seat_ribs_x, [p.dy]),
    slab(-hx - 1, -hx + co.seat_corner, p.dy + hy - co.seat_corner, p.dy + hy + 1),
)
# Belly plate around the seat.
ring = outline(co.wall, bed + co.skin, bed + 8).cut(
    slab(-hx - b.wall, hx + b.wall, p.dy - hy - b.wall, p.dy + hy + b.wall),
    *footprints,
    *[cq.Solid.makeCylinder(co.bolt_land_d / 2, 30, cq.Vector(x, y, bed)) for x, y in bolts],
    *[cq.Solid.makeCylinder(co.peg_land_d / 2, 30, cq.Vector(x, y, bed)) for x, y, _ in guard_pegs],
    *[
        slab(x - co.mark_pad[0] / 2, x + co.mark_pad[0] / 2, y - co.mark_pad[1] / 2, y + co.mark_pad[1] / 2)
        for x, y in pr.pack_marks
    ],
    *ribs(co.plate_ribs_x, co.plate_ribs_y),
)
chassis = chassis.cut(cells, ring)
# The lands also close the gap to the pack seat, which would leave 0.25 to 0.65 mm beside the holes.
for x, y, keyed in guard_pegs:
    chassis = chassis.fuse(cq.Solid.makeCylinder(co.peg_land_d / 2, frame_top - bed, cq.Vector(x, y, bed)))
chassis = chassis.cut(
    *[
        cq.Solid.makeCylinder(
            (pr.guard_key_peg_hole if keyed else pr.peg_hole) / 2, 10, cq.Vector(x, y, frame_top - b.frame_t)
        )
        for x, y, keyed in guard_pegs
    ]
).clean()
rims = [
    e
    for e in chassis.Edges()
    if abs(e.BoundingBox().zmin - seat_z) < 1e-4
    and e.BoundingBox().zlen < 1e-4
    and abs(e.Center().x) < hx - co.wall + 0.01
    and abs(e.Center().y - p.dy) < hy - co.wall + 0.01
]
chassis = chassis.fillet(co.rib_round, rims)  # no sharp rib under the pouch pad
for at_station, text, mark in labels:
    def on_shelf(segs, z0, z1):
        low = at_station(bars(segs, pr.label_stroke, bed + co.shelf + z0, bed + co.shelf + z1))
        high = at_station(bars(segs, pr.label_stroke, frame_top + z0, frame_top + z1))
        return [sh for sh in (low.cut(belly_prism), high.intersect(belly_prism)) if sh.Volume() > 1e-6]

    before = chassis.Volume()
    chassis = chassis.cut(*on_shelf(text, -pr.label_depth, 1.0))
    expect = bars(text, pr.label_stroke, -pr.label_depth, 0).Volume()
    assert abs(before - chassis.Volume() - expect) < 0.01 * expect, "Station label not fully in the shelf"
    chassis = chassis.fuse(*on_shelf(mark, -0.01, pr.label_depth))
for x, y in bolts:
    chassis = chassis.fuse(cq.Solid.makeCylinder(cl.od / 2, d.z - bed, cq.Vector(x, y, bed)))
    chassis = chassis.cut(*column_bore(x, y))
chassis = chassis.clean()
if len(chassis.Solids()) != 1:
    for sol in chassis.Solids():
        bb = sol.BoundingBox()
        print("chassis fragment", round(sol.Volume()), [round(v, 1) for v in (bb.xmin, bb.xmax, bb.ymin, bb.ymax, bb.zmin, bb.zmax)])
    raise AssertionError("Chassis pieces must touch")
# Pack polarity marks, debossed into the frame top beside the pouch: "+" at the clipped seat corner.
for (mx, my), sym in zip(pr.pack_marks, "+-"):
    segs, _ = text_segments(sym, 1.5 * pr.label_h, pr.label_stroke + 0.2)
    segs = transform(segs, mx, my)
    above = bars(segs, pr.label_stroke + 0.2, frame_top + 0.01, frame_top + 30)
    assert chassis.intersect(above).Volume() < 1e-6, "Pack mark is covered"
    before = chassis.Volume()
    chassis = chassis.cut(bars(segs, pr.label_stroke + 0.2, frame_top - pr.label_depth, frame_top + 1))
    expect = bars(segs, pr.label_stroke + 0.2, 0, pr.label_depth).Volume()
    assert abs(before - chassis.Volume() - expect) < 0.01 * expect, "Pack mark not on the frame"
chassis = chassis.clean()
for n in chassis_names:
    model.remove(n)
    del parts[n], local_shapes[n]
place("Chassis", chassis, (0, 0, 0), shell)
canopy_final = sc("Canopy").translate((0, 0, base))
for tab_ in canopy_add:
    canopy_final = canopy_final.fuse(tab_)
canopy_final = canopy_final.cut(*canopy_cut).clean()
assert len(canopy_final.Solids()) == 1, "Shell tabs must touch the canopy wall"
place("Canopy", canopy_final, (0, 0, 0), shell)
# Straight driver access from under the robot to the four deck screws and, before the board goes
# in, from behind to the bezel screws.
for x, y in bolts:
    driver = cq.Solid.makeCylinder(cl.driver_d / 2, cone_z, cq.Vector(x, y, 0))
    for n, obj in parts.items():
        assert driver.intersect(obj).Volume() < 1e-3, ("Deck screw blocked by", n)
bezel_heads = []
for x, z in bezel_axes:
    seat = (x, back + b.cap_wall, z)
    driver = cq.Solid.makeCylinder(cl.driver_d / 2, b.cap_y, seat, (0, 1, 0))
    assert driver.intersect(parts["Canopy"]).Volume() < 1e-3, "Bezel driver blocked"
    bezel_heads.append(cq.Solid.makeCylinder(face_head / 2, face_head_h, seat, (0, 1, 0)))
# The populated face goes in next, while the canopy is still off the deck.
cover_parts = {n: obj for n, obj in parts.items() if n.startswith(
    ("Canopy", "Bezel", "Face", "ToFSensor", "OLEDFlex", "Panel", "Feeler", "Blush", "AntennaLED")
)}
for x, z in fb.screws:
    seat = (x, fb.face_y + fby, z)
    driver = cq.Solid.makeCylinder(cl.driver_d / 2, b.cap_y, seat, (0, 1, 0))
    shank = cq.Solid.makeCylinder(face_diameter / 2, fby, seat, (0, -1, 0))
    pilot = cq.Solid.makeCylinder(pr.pilot_side / 2, face_length - fby, (x, fb.face_y, z), (0, -1, 0))
    path = driver.fuse(shank, pilot)
    for name, obj in cover_parts.items():
        assert path.intersect(obj).Volume() < 1e-3, ("Faceboard screw blocked", x, z, name)
    for head in bezel_heads:
        assert path.intersect(head).Volume() < 1e-3, "Bezel screw blocks Faceboard screw"
for head in bezel_heads:
    for name, obj in cover_parts.items():
        assert head.intersect(obj).Volume() < 1e-3, ("Bezel screw blocked", name)
# Poka-yoke: a shin blade turned over meets the peg with its smaller screw hole.
blade = parts["LM_Blade1"]
mid = blade.BoundingBox()
turned = blade.rotate((l.mid + l.coxa + l.femur, mid.center.y, 0), (l.mid + l.coxa + l.femur, mid.center.y, 1), 180)
assert turned.intersect(parts["LM_Foot"]).Volume() > 0.5, "Flipped shin blade would seat"
assert sum("Servo" in n for n in parts) == 22
assert sum("Horn" in n for n in parts) == 22
assert sum("JR" in n for n in parts) == 22
# Separate simulated mass from envelopes for vendor items and the wire overlay.
printed = {
    n: obj.Volume() / 1000
    for n, obj in parts.items()
    if n in ("Chassis", "Canopy", "PackGuard", "Bezel")
    or n.startswith(("Blush", "Feeler"))
    or n.split("_")[-1].startswith(
        (
            "Riser",
            "Tie",
            "Cheek",
            "Bridge",
            "Drive",
            "Blade",
            "Cuff",
            "Foot",
            "Rail",
            "Pedestal",
            "Hanger",
            "PinHip",
            "PinKnee",
        )
    )
    or n[1:].startswith(
        ("Arm", "Claw", "Shoulder", "Rail", "Pedestal", "Hanger", "Riser")
    )
}
if face_d:
    out = out / "face-d"
    out.mkdir(exist_ok=True)
    bounds_d = {key: obj.BoundingBox() for key, obj in parts.items()}
    for name in ("Panel", "OLEDFlex", "Bezel", "Canopy"):
        shape = parts[name]
        assert shape.isValid(), name
        for other, obj in parts.items():
            if name == other:
                continue
            if any(getattr(bounds_d[name], i+"max") <= getattr(bounds_d[other], i+"min")
                   or getattr(bounds_d[other], i+"max") <= getattr(bounds_d[name], i+"min")
                   for i in "xyz"):
                continue
            volume = shape.intersect(obj).Volume()
            assert volume < .001, (name, other, volume)
    for name in ("Bezel", "Canopy"):
        cq.exporters.export(parts[name], str(out / (name + ".step")))
    model.export(str(out / "Crabby-FACE-D.step"))
    print("FACE D nominal solid fit passed")
    sys.exit(0)

from fits import measure, drive_train

(out / "fits.json").write_text(json.dumps(measure(parts, local_shapes, cfg), indent=2) + "\n")
(out / "couplings.json").write_text(json.dumps(drive_train(parts, couplings, cfg), indent=2) + "\n")
(out / "polymer_cm3.json").write_text(json.dumps(printed, indent=2) + "\n")
# Every modelled item, for scripts/parts.py (ERP numbers, BOM, assembly list).
(out / "instances.json").write_text(json.dumps(sorted(parts)) + "\n")
from plate_parts import export_parts
from proof import proof_fixture

fixture_parts = proof_fixture(cfg, parts, printed, out, sc)
export_parts(local_shapes, printed, out, cfg, fixture_parts)
from harness import route

route(parts, model, cfg, out)
model.export(str(out / "Crabby.step"))
model.export(str(out / "Crabby.glb"), tolerance=0.05, angularTolerance=0.15)
with (out / "intersections.csv").open("w") as report:
    writer = csv.writer(report)
    writer.writerow(["A", "B", "common_mm3"])
    bounds = {n: v.BoundingBox() for n, v in parts.items()}
    for n, obj in parts.items():
        for other, second in parts.items():
            if other <= n:
                continue
            u, v = bounds[n], bounds[other]
            if any(
                getattr(u, i + "min") >= getattr(v, i + "max") - 0.001
                or getattr(v, i + "min") >= getattr(u, i + "max") - 0.001
                for i in "xyz"
            ):
                continue
            volume = obj.intersect(second).Volume()
            if volume > 0.01:
                writer.writerow([n, other, round(volume, 2)])
bb = model.toCompound().BoundingBox()
print(len(parts), "items, bbox mm:", bb.xlen, bb.ylen, bb.zlen)
# Vendor envelopes in fit gauges. Estimated boss dimensions bound the shoulder
# below the shaft. No spline tooth geometry is inferred.
for gauge_name, sv, fit_name in [
    ("AFRCGauge", s_afrc, "D1708MG_Fit"),
    ("KneeGauge", s_knee, "BMS101DMG_Fit"),
    ("ArmGauge", s_arm, "ES9251_Fit"),
]:
    gauge = sc(gauge_name).translate((0, 0, sv.cfg.seat_z - sv.cfg.plate))
    assert sv.vendor.isValid() and sv.vendor.intersect(gauge).Volume() < 0.001, gauge_name
    fixture = cq.Assembly(name=fit_name)
    fixture.add(sv.vendor, name="Vendor_envelope", color=cq.Color(0.15, 0.16, 0.18))
    fixture.add(gauge, name="Gauge", color=cq.Color(0.88, 0.55, 0.21))
    fixture.export(str(out / (fit_name + ".step")))
assert len((out / "intersections.csv").read_text().splitlines()) == 1, (
    "Inspect intersections.csv"
)

if __name__ == "__main__":
    from sweep import check

    check(parts, cfg, l, a, out)
