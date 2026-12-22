"""Place SolidCraft parts and vendor envelopes. Millimetres, floor Z=0, nose -Y."""

from pathlib import Path
import math, json, csv, sys
from types import SimpleNamespace
import cadquery as cq
from functools import cache
from keys import saddle_dims, text_segments, arrow_segments, transform, bars

root = Path(__file__).resolve().parent
out = root / "out"
cfg = json.loads((root.parent / "config/crabby.json").read_text())
b, l, s, ks, asv, p, d, a, r = (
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
        "bearing",
    )
)
hw = SimpleNamespace(**cfg["hardware"])
pr = SimpleNamespace(**cfg["print"])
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


def yplane(sh):
    return sh.rotate((0, 0, 0), (1, 0, 0), 90)


base = b.floor + b.height - b.lid
canopy_add, canopy_cut = [], []  # fixings fused into / drilled out of the canopy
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
for sign in (-1, 1):
    for row in (-1, 1):
        height = d.z - b.floor - b.tray
        stand = cylinder(hw.post_d / 2, height).cut(
            cylinder(d.hole / 2, height + b.wall)
        )
        place(
            f"BoardPost{sign}_{row}",
            stand,
            (
                sign * (d.x / 2 - d.inset),
                d.dy + row * (d.y / 2 - d.inset),
                d.z - height / 2,
            ),
            steel,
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
seat_h = p.z - b.floor - b.wall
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
place("PackSeat", seat, (0, p.dy, (b.floor + b.wall + p.z) / 2), rim)
place("Pack_" + p.model, box(p.x, p.y, p.height, 1), (0, p.dy, p.z + p.height / 2), steel)
place("Foam", box(p.x, p.y, p.pad), (0, p.dy, p.z + p.height + p.pad / 2), dark)
# Packaging allowances only. Guard Z is its underside, tails include solder.
# The protected pack envelope includes its factory PCM.
gx, gy, gz = p.guard
post_r = hw.post_d / 2
assert gx > p.x and gy > p.y, "Guard must cover pack"
assert pr.guard_y - post_r > p.y / 2, "Guard posts intrude into pack"
assert pr.guard_y + post_r <= gy / 2 and pr.guard_x + post_r <= gx / 2, "Unsupported guard posts"
reserve = p.guard_z - p.z - p.height - p.pad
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
        mount_y = d.dy + sy * (d.y / 2 - d.inset)
        reach = b.cap_y / 2 - abs(mount_y)
        width = pr.post_width
        tab = box(width, reach + width / 2, pr.tab_thickness, 1)
        delta = sy * (reach - width / 2) / 2
        # Butt the tab against the circular inner corner of the shell.
        corner = (
            sx * (b.cap_x / 2 - b.cap_r - d.x / 2 + d.inset),
            sy * (b.cap_y / 2 - b.cap_r) - mount_y - delta,
            0,
        )
        tab = tab.intersect(
            cylinder(b.cap_r - b.wall, pr.tab_thickness * 2).translate(corner)
        )
        tab = tab.cut(
            cylinder(pr.post_bore / 2, pr.tab_thickness * 2).translate((0, -delta, 0))
        )
        canopy_add.append(
            tab.translate(
                (sx * (d.x / 2 - d.inset), mount_y + delta, top + pr.tab_thickness / 2)
            )
        )
place("PackGuard", guard, (0, 0, 0), shell)
assert pr.guard_key_peg_d > pr.peg_hole + 0.3 and pr.guard_key_peg_d < hw.post_d - 0.8
frame_cut = sc("Frame").cut(
    *[
        cylinder((pr.guard_key_peg_hole if k_ else pr.peg_hole) / 2, b.frame_t * 3).translate(
            (gx_, gy_, b.frame_t / 2)
        )
        for gx_, gy_, k_ in guard_pegs
    ]
)
place("Frame", frame_cut, (0, 0, b.floor + b.wall), rim)
canopy_mold_early = (
    cq.Workplane("XY")
    .box(b.cap_x, b.cap_y, b.lid, centered=(True, True, False))
    .edges("|Z")
    .fillet(b.cap_r)
    .edges(">Z")
    .fillet(b.crown)
    .val()
    .translate((0, 0, base))
)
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
bezel_pilots = [
    cylinder(pr.shin_pilot / 2, pr.bezel_pilot_depth * 2, (0, 1, 0)).translate(
        (sx_ * pr.bezel_screw_x, b.bezel[1] / 2, 0)
    )
    for sx_ in (-1, 1)
]
place("Bezel", bezel.cut(*bezel_pilots), (0, back - b.bezel[1] / 2, fz), palette.peach)
for sx_ in (-1, 1):
    canopy_cut.append(
        cylinder(pr.bezel_clear / 2, 4 * b.wall, (0, 1, 0)).translate(
            (sx_ * pr.bezel_screw_x, back, fz)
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
            cylinder(pr.blush_peg_hole / 2, 4 * b.wall, (0, 1, 0)).translate(
                (sign * b.blush_x + px_, -b.cap_y / 2, fz - 2.8)
            )
        )
    assert len(cheek.Solids()) == 1, "Blush must stay one piece"
    place("Blush" + str(sign), cheek, (0, 0, 0), palette.peach)
    top_z = b.feel_h + b.tip_r - 1.0  # flat top, printed face down on the bed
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
# It stands upright behind the flat front wall on four M1.6 posts, sensor looking out of the ToF window.
fb = SimpleNamespace(**cfg["face"])
fbx, fby, fbz = fb.board
fcz = fb.bottom_z + fbz / 2
nx0, nx1, nz0, nz1 = fb.notch  # keying notch in the +x edge, poka-yoke with the canopy rib
face_pcb = box(fbx, fby, fbz).cut(
    box(nx1 - nx0 + 1, fby * 3, nz1 - nz0).translate(
        ((nx0 + nx1) / 2 + 0.5, 0, nz0 + (nz1 - nz0) / 2 - fcz)
    )
)
place("Faceboard", face_pcb, (0, fb.face_y + fby / 2, fcz), "16684e")
rx0, rx1, rz0, rz1 = fb.rib
rib_y0 = -b.cap_y / 2 + b.wall - fb.post_embed
canopy_add.append(
    box(rx1 - rx0, fb.rib_back - rib_y0, rz1 - rz0).translate(
        ((rx0 + rx1) / 2, (rib_y0 + fb.rib_back) / 2, (rz0 + rz1) / 2)
    )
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
for px_, pz_ in fb.posts:
    if True:
        y0 = -b.cap_y / 2 + b.wall - fb.post_embed
        post = cylinder(fb.post_d / 2, fb.face_y - y0, (0, 1, 0)).translate(
            (px_, (y0 + fb.face_y) / 2, pz_)
        )
        post = post.cut(
            cylinder(pr.shin_pilot / 2, 2 * fb.pilot_depth, (0, 1, 0)).translate(
                (px_, fb.face_y, pz_)
            )
        )
        canopy_add.append(post)
def make_servo(sv):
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
    reach = sv.overall - sv.height
    off = sv.length / 2 - sv.offset_est
    shaft = cylinder(sv.spline / 2, reach).translate((off, 0, sv.height + reach / 2))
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
    # Fit envelopes only. The circular bore reserves spline clearance.
    horn_z = sv.height + sv.boss_h_est + sv.horn_slip
    horn_len = sv.overall + l.axial_clearance - horn_z
    horn = cylinder(sv.horn_d_est / 2, horn_len).cut(
        cylinder(sv.spline / 2 + sv.horn_slip, horn_len * 2)
    )
    horn_center = horn_z + horn_len / 2
    # The drive-side knee blade rotates independently. Limit the flange to
    # half of the axial allowance and carry the narrow adapter through the pilot.
    relief = l.axial_clearance / 2
    knee_len = horn_len - relief
    knee_horn = cylinder(sv.horn_d_est / 2, knee_len).cut(
        cylinder(sv.spline / 2 + sv.horn_slip, knee_len).translate(
            (0, 0, -sv.horn_slip)
        )
    )
    return SimpleNamespace(
        cfg=sv,
        off=off,
        vendor=vendor,
        yaw=yaw,
        pitch=pitch,
        horn=horn,
        horn_center=horn_center,
        knee_horn=knee_horn,
        relief=relief,
    )


s_afrc = make_servo(s)
s_knee = make_servo(ks)
s_arm = make_servo(asv)
bridge_z = l.yaw_z - s.height / 2 + s.overall + l.axial_clearance
cap = b.floor - hw.rail_t / 2
floor_z = l.yaw_z - s.height / 2
support_h = floor_z - b.floor
arm_floor_z = bridge_z - asv.overall - l.axial_clearance
arm_yaw_z = arm_floor_z + asv.height / 2
arm_support_h = arm_floor_z - b.floor


# Yaw saddles share the ear datum and sit against a full-width bottom.
# The negative end has a transverse lead tunnel below the pilot.
def saddle(sv, height, side=1, station=None, kind=None):
    """Keyed servo saddle (poka-yoke, docs/POKA-YOKE.md).

    * Lead end (-x): a plug-sized tunnel with a 50 degree gabled roof (prints without support,
      apex 0.6 mm under the pilot tips). The JR plug passes flat through it.
    * Other end (+x): solid pillar 0.25 mm from the case, so a servo turned 180 degrees traps
      its own lead against the pillar and cannot seat.
    * Ear fences at ear_span/2 + ear_gap: they locate the ears over the pilots, and in the arm
      saddle they stop the longer-eared BMS-101DMG knee servo from dropping in.
    * Outboard pilot walls >= print.ear_wall. The inboard wall is fixed by ear pitch and body length.
    * Label shelf beside the pocket (side +1: local +y): station ID and a lead arrow debossed,
      servo type letter (H / A) raised, all print.label_depth on the upward floor face.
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
    shelf = pr.label_h + 2.0 if station else 0
    floor = box(g.outer + g.lead_outer, g.width + shelf, height).translate(
        ((g.outer - g.lead_outer) / 2, side * shelf / 2, -height / 2)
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
    if station:
        # Reads from outside the pocket; the arrow points along the lead (local -x).
        yc = side * (g.width + shelf) / 2
        flip = 0 if side > 0 else 180
        h, st, dep = pr.label_h, pr.label_stroke, pr.label_depth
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
        before = floor.Volume()
        floor = floor.cut(bars(arrow + text, st, -dep, 1.0))
        cut = before - floor.Volume()
        expect = bars(arrow + text, st, -dep, 0).Volume()
        assert abs(cut - expect) < 0.01 * expect, "Station label not fully in the shelf"
        floor = floor.fuse(bars(mark, st, -0.01, dep))
    return floor.clean()




@cache
def station_tray(arm, side_sign, station):
    """Per-station saddle with its label shelf; mirror-symmetric layout (shelf at local +y on L)."""
    if arm:
        return saddle(asv, arm_support_h - b.tray, side_sign, station, "A")
    return saddle(s, support_h - b.tray, side_sign, station, "H")


# Wrong-servo keys. The knee servo's ears are longer than the arm saddle's fence and its body
# (18.6) cannot shift in the 18.75 pocket, so it cannot drop into an arm pocket. Knee and arm servos are smaller than a D1708MG in every axis, so the
# yaw pocket cannot reject them by shape: their ear holes miss its pilots by more than the
# screw clearance (checked here) and the type letter + go/no-go comb catch them.
_ga = saddle_dims(asv, pr, hw.plug)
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
upper_base = l.tibia + s.offset_est + pr.ear_gap

bearing = cylinder(r.od / 2, r.width, (0, 1, 0)).cut(
    cylinder(r.id / 2, r.width + 1, (0, 1, 0))
)
# The IK target is directly beneath the cylindrical sole center.
pad_span = ks.overall + 2 * l.axial_clearance
pad_blank = box(l.pad_width, pad_span, 2 * l.toe, l.toe / 2).translate((0, 0, l.toe))
pad = pad_blank.intersect(
    cylinder(l.sole_radius, pad_span + l.web, (0, 1, 0)).translate(
        (0, 0, l.sole_radius)
    )
)
# Two M1.6 thread-forming pilots on the removable-blade side of the sole.
pad_tapped = pad.cut(
    *[
        cylinder(pr.shin_pilot / 2, pr.shin_pilot_depth, (0, 1, 0)).translate(
            (sx, pad_span / 2 - pr.shin_pilot_depth / 2, l.blade_screw_z)
        )
        for sx in (-l.blade_screw_x, l.blade_screw_x)
    ]
)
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
        assert len(bracket.Solids()) == 1, "Bridge and UpperCleat must touch"
        local("Bridge", bracket, 0, 0, 0, dark)
        local("HornYaw", s_afrc.horn, 0, 0, floor_z + s_afrc.horn_center, gold)
        station_id = side + str("FMR".index(label) + 1)  # L1..L3 / R1..R3, front to rear
        # Shelf faces away from the deck posts: front and rear stations mirror each other.
        shelf_side = sign * (-q if q else 1)
        local("Pedestal", station_tray(False, shelf_side, station_id), -s_afrc.off, 0, floor_z, shell)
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
        for label, offset, sv in [("Hip", l.coxa, s_afrc), ("Knee", knee, s_knee)]:
            is_knee = label == "Knee"
            local(
                "Horn" + label,
                (sv.knee_horn if is_knee else sv.horn).rotate(
                    (0, 0, 0), (1, 0, 0), -90
                ),
                offset,
                -sv.cfg.overall / 2
                + sv.horn_center
                - (sv.relief / 2 if is_knee else 0),
                z,
                gold,
            )
            local("Servo" + label, sv.pitch, offset, 0, z, black)
            local("MR52" + label, bearing, offset, -l.gap / 2 - r.width / 2, z, steel)
            # Reserve coaxial adapter space, leaving both motor faces clear.
            for direction, label_pin in [(-1, "Pin"), (1, "Hub")]:
                start = sv.cfg.overall / 2 + l.axial_clearance
                if direction == 1 and is_knee:
                    start -= sv.relief
                end = l.gap / 2 + l.cheek
                local(
                    label_pin + label,
                    cylinder(r.id / 2, end - start, (0, 1, 0)),
                    offset,
                    direction * (start + end) / 2,
                    z,
                    gold,
                )
        local(
            "Cheek", yplane(sc("FemurCheek")), l.coxa + l.femur / 2, -l.gap / 2, z, rim
        )
        local(
            "Drive",
            yplane(sc("FemurDrive")),
            l.coxa + l.femur / 2,
            l.gap / 2 + l.cheek,
            z,
            shell,
        )
        for t in (-1, 1):
            for ix, at in enumerate([l.coxa, knee]):
                local(
                    "Button" + str(t) + "_" + str(ix),
                    cylinder(l.width * 0.39, 1, (0, 1, 0)),
                    at,
                    t * (l.gap / 2 + l.cheek + 0.5),
                    z,
                    shell,
                )
                local(
                    "Dot" + str(t) + "_" + str(ix),
                    cylinder(l.width * 0.19, 0.35, (0, 1, 0)),
                    at,
                    t * (l.gap / 2 + l.cheek + 1.175),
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
        (x, a.y - a.reach, a.z + asv.offset_est + pr.ear_gap)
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
    segs = transform(segs, x, a.y - a.reach / 2, 90 if sign > 0 else -90)
    before = bracket.Volume()
    bracket = bracket.cut(bars(segs, pr.label_stroke, bridge_z - 1, bridge_z + pr.label_depth))
    expect = bars(segs, pr.label_stroke, 0, pr.label_depth).Volume()
    assert abs(before - bracket.Volume() - expect) < 0.01 * expect, "Shoulder mark must sit in the plate"
    place(side + "Shoulder", bracket, (0, 0, 0), shell)
    ax = x + sign * (asv.overall / 2 + l.axial_clearance + l.web / 2)
    place(side + "HornYaw", s_arm.horn, (x, a.y, arm_floor_z + s_arm.horn_center), gold)
    place(
        side + "HornPitch",
        s_arm.horn.rotate((0, 0, 0), (0, 1, 0), sign * 90),
        (x + sign * (s_arm.horn_center - asv.overall / 2), a.y - a.reach, a.z),
        gold,
    )
    place(side + "Riser", riser, (x, a.y, b.floor + b.tray / 2), shell)
    place(
        side + "Pedestal",
        station_tray(True, sign, "A" + side),
        (x, a.y + s_arm.off, arm_floor_z),
        shell,
        -90,
    )
    place(
        side + "Rail",
        box(hw.rail_w, asv.ear_span, hw.rail_t, 1),
        (x, a.y + s_arm.off, cap),
        shell,
    )
    # Tapered rounded forearm link, clipped flush with the flat back of the pincer.
    angle = math.radians(a.raise_deg)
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
        .extrude(l.web / 2, both=True)
        .val()
    )
    link = link.rotate((0, 0, 0), (1, 0, 0), -a.raise_deg)
    link = link.cut(
        box(l.width, a.forearm, a.forearm * 2).translate(
            (0, wrist_y - a.forearm / 2, wrist_z)
        )
    )
    link = link.cut(cylinder(l.bore / 2, l.web * 2, (1, 0, 0)))
    place(side + "Arm", link, (ax, a.y - a.reach, a.z), rim)
    claw = yplane(sc("Mitten"))
    if sign < 0:
        claw = claw.mirror("YZ")
    claw = claw.rotate((0, 0, 0), (0, 1, 0), -sign * a.tilt_deg)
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
under = (
    cq.Workplane("XY")
    .box(b.x, b.y, hw.rail_t, centered=(True, True, False))
    .edges("|Z")
    .fillet(b.corner)
    .val()
    .translate((0, 0, b.floor - hw.rail_t))
)
under = under.cut(
    *[
        cylinder(pr.hardware['through'][2] / 2 + 0.3, 4 * hw.rail_t).translate(
            (sx_ * (d.x / 2 - d.inset), d.dy + sy_ * (d.y / 2 - d.inset), b.floor)
        )
        for sx_ in (-1, 1)
        for sy_ in (-1, 1)
    ]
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
chassis = chassis.clean()
if len(chassis.Solids()) != 1:
    for sol in chassis.Solids():
        bb = sol.BoundingBox()
        print("chassis fragment", round(sol.Volume()), [round(v, 1) for v in (bb.xmin, bb.xmax, bb.ymin, bb.ymax, bb.zmin, bb.zmax)])
    raise AssertionError("Chassis pieces must touch")
# Pack polarity marks, debossed into the frame top beside the pouch: "+" at the clipped seat corner.
frame_top = b.floor + b.wall + b.frame_t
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

(out / "polymer_cm3.json").write_text(json.dumps(printed, indent=2) + "\n")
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
