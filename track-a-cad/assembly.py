"""Place SolidCraft parts and vendor envelopes. Millimetres, floor Z=0, nose -Y."""

from pathlib import Path
import math, json, csv
from types import SimpleNamespace
import cadquery as cq
from functools import cache

root = Path(__file__).resolve().parent
out = root / "out"
cfg = json.loads((root.parent / "config/crabby.json").read_text())
b, l, s, p, d, a, r = (
    SimpleNamespace(**cfg[k])
    for k in ("body", "leg", "afrc", "pack", "board", "arm", "bearing")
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
place("Canopy", sc("Canopy"), (0, 0, base), shell)
place("Belly", sc("Belly"), (0, 0, b.floor), shell)
place("Frame", sc("Frame"), (0, 0, b.floor + b.wall), rim)
place("PCB", sc("Mainboard"), (0, d.dy, d.z), "16684e")
top = d.z + d.height


def board(n, shape, x, y, h, c):
    place(n, shape, (x - d.x / 2, y - d.y / 2 + d.dy, top + h / 2), c)


board("WROOM", box(*cfg["envelopes"]["U1"]), d.esp_x, d.esp_y, 3.2, black)
board("Shield", box(16, 18, 0.5, 1), d.esp_x, d.esp_y - 3, 6.9, steel)
board("USB", box(*cfg["envelopes"]["J3"], 0.8, "Y"), d.usb_x, d.usb_y, 3.3, steel)
board("XT30", box(*cfg["envelopes"]["J4"], 1), d.xt_x, d.xt_y, 12, gold)
board("IMU", box(*cfg["envelopes"]["U3"]), d.x / 2, d.y / 2, 0.9, black)
for i, (x, y, diam, h) in enumerate(d.caps):
    board("Polymer" + str(i), cylinder(diam / 2, h), x, y, h, steel)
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
            "J1": (d.x - d.header, d.y / 2),
            "J2": (d.header, d.y / 2),
            **{n: tuple(v[:2]) for n, v in zip(("C22", "C25"), d.caps)},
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
        if ref in ("C22", "C25", "U1", "U3", "J1", "J2", "J3", "J4", "J6"):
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
place(
    "PackSeat",
    box(p.x, p.y, p.z - b.floor - b.wall, 1),
    (0, p.dy, (b.floor + b.wall + p.z) / 2),
    rim,
)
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
place("PackGuard", box(gx, gy, gz), (0, p.dy, p.guard_z + gz / 2), shell)
print(f"Pack to guard {reserve:g} mm, guard to maximum tail {tail_gap:g} mm")
for sx in (-1, 1):
    for sy in (-1, 1):
        height = p.guard_z - b.floor - b.tray
        place(
            f"GuardLeg{sx}_{sy}",
            cylinder(hw.post_d / 2, height),
            (sx * pr.guard_x, p.dy + sy * pr.guard_y, b.floor + b.tray + height / 2),
            rim,
        )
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
        place(
            f"ShellTab{sx}_{sy}",
            tab,
            (sx * (d.x / 2 - d.inset), mount_y + delta, top + pr.tab_thickness / 2),
            shell,
        )
fz = base + b.eye_z
# Winstar WEO012864D glass envelope, with centered display assumed.
px, py, pz = b.panel
clear = b.panel_clearance
back = -b.cap_y / 2
place("Panel", box(*b.panel), (0, back - clear - py / 2, fz), palette.ink)
bezel = box(*b.bezel, b.bezel[2] / 4, "Y")
pocket = box(px + 2 * clear, py + 3 * clear, pz + 2 * clear)
bezel = bezel.cut(pocket.translate((0, (b.bezel[1] - py - clear) / 2, 0)))
# The dark mask and lit pixels are visual proxies for the front surface.
aperture = box(b.window_x, 2 * (b.bezel[1] + b.glass[1]), b.window_z, b.wall, "Y")
place("Bezel", bezel.cut(aperture), (0, back - b.bezel[1] / 2, fz), palette.peach)
place(
    "Glass",
    box(*b.glass, 8, "Y").cut(aperture),
    (0, back - b.bezel[1] - b.glass[1] / 2, fz),
    palette.ink,
)
fy = back - b.bezel[1] - b.glass[1] - b.screen[1] / 2
place("OLED", box(*b.screen, 2, "Y"), (0, fy, fz), palette.ink)
for sign in (-1, 1):
    eye = box(2 * b.eye_r, 0.25, 2.52 * b.eye_r, b.eye_r - 0.05, "Y")
    for xx, zz, rr in [(-0.76, 1.29, 0.89), (0.94, -0.65, 0.45)]:
        eye = eye.cut(cylinder(rr, 1, (0, 1, 0)).translate((xx, 0, zz)))
    place(
        "Eye" + str(sign), eye, (sign * b.eye_pitch / 2, fy - 0.375, fz + 0.5), bright
    )
    cheek = box(*b.blush, b.blush[2] / 2 - 0.1, "Y")
    place(
        "Blush" + str(sign),
        cheek.fillet(b.blush[1] * 0.45, cheek.Edges()),
        (sign * b.blush_x, -b.cap_y / 2 - b.blush[1] / 2, fz - 2.8),
        palette.peach,
    )
    place("Feeler" + str(sign), sc("Feeler"), (sign * b.feel_x, 0, base + b.lid), dark)
for j in range(-5, 6):
    place(
        "Smile" + str(j),
        box(0.37, 0.25, 0.7),
        (j * 0.37, fy - 0.375, fz - 2 + j * j * 0.047),
        bright,
    )
f = SimpleNamespace(**cfg["afrc"])
unit = box(f.length, f.width, f.height).translate((0, 0, f.height / 2))
tabs = box(f.ear_span, f.width, f.ear_t_est, f.width / 2 - 0.1).translate(
    (0, 0, f.seat_z + f.ear_t_est / 2)
)
for sign in [-1, 1]:
    tabs = tabs.cut(
        cylinder(f.ear_hole / 2, f.ear_t_est + 1).translate(
            (sign * f.ear_pitch / 2, 0, f.seat_z + f.ear_t_est / 2)
        )
    )
reach = f.overall - f.height
shaft = cylinder(f.spline / 2, reach).translate(
    (f.length / 2 - f.offset_est, 0, f.height + reach / 2)
)
boss = cylinder(f.boss_d_est / 2, f.boss_h_est).translate(
    (f.length / 2 - f.offset_est, 0, f.height + f.boss_h_est / 2)
)
vendor = unit.fuse(tabs, shaft, boss)
# Local origin on output axis, centered along the full axial envelope.
off = s.length / 2 - s.offset_est
yaw = vendor.translate((-off, 0, -s.height / 2))
pitch = (
    vendor.translate((-off, 0, -s.overall / 2))
    .rotate((0, 0, 0), (1, 0, 0), -90)
    .rotate((0, 0, 0), (0, 1, 0), -90)
)
bridge_z = l.yaw_z - s.height / 2 + s.overall + l.axial_clearance

# Fit envelopes only. The circular bore reserves spline clearance.
horn_z = s.height + s.boss_h_est + s.horn_slip
horn_len = s.overall + l.axial_clearance - horn_z
horn = cylinder(s.horn_d_est / 2, horn_len).cut(
    cylinder(s.spline / 2 + s.horn_slip, horn_len * 2)
)
horn_center = horn_z + horn_len / 2
# The drive-side knee blade rotates independently. Limit the flange to
# half of the axial allowance and carry the narrow adapter through the pilot.
relief = l.axial_clearance / 2
knee_len = horn_len - relief
knee_horn = cylinder(s.horn_d_est / 2, knee_len).cut(
    cylinder(s.spline / 2 + s.horn_slip, knee_len).translate((0, 0, -s.horn_slip))
)
cap = b.floor - hw.rail_t / 2
floor_z = l.yaw_z - s.height / 2
support_h = floor_z - b.floor
# Yaw saddles share the ear datum and sit against a full-width bottom.
# The negative end has a transverse lead tunnel below the pilot.
lead_z = s.seat_z - pr.pilot_depth - hw.wire_radius


def saddle(height):
    floor = box(s.ear_span, s.width, height, 1).translate((0, 0, -height / 2))
    for sign in (-1, 1):
        cx = sign * s.ear_pitch / 2
        pillar = box(pr.ear_land, s.width, s.seat_z).translate((cx, 0, s.seat_z / 2))
        pillar = pillar.cut(
            cylinder(pr.pilot / 2, pr.pilot_depth).translate(
                (cx, 0, s.seat_z - pr.pilot_depth / 2)
            )
        )
        if sign < 0:
            tunnel = box(s.width, pr.tab_depth, pr.tab_depth).translate((cx, 0, lead_z))
            pillar = pillar.cut(tunnel)
        floor = floor.fuse(pillar)
    return floor.clean()


yaw_tray = saddle(support_h - b.tray)
riser = box(hw.rail_w, hw.rail_w, b.tray, 1)


# Tab contact plane y = seat_z - overall/2, with screw normal to the tab.
def cleat(name):
    sh = sc(name)
    return yplane(sh).translate(
        (0, s.seat_z - s.overall / 2, sh.BoundingBox().ylen / 2)
    )


upper = cleat("UpperCleat")
lower = cleat("LowerCleat")
upper_base = l.tibia + s.offset_est + pr.ear_gap
tie = sc("ThighTie")

bearing = cylinder(r.od / 2, r.width, (0, 1, 0)).cut(
    cylinder(r.id / 2, r.width + 1, (0, 1, 0))
)
# The IK target is directly beneath the cylindrical sole center.
pad_span = s.overall + 2 * l.axial_clearance
pad_blank = box(l.pad_width, pad_span, 2 * l.toe, l.toe / 2).translate((0, 0, l.toe))
pad = pad_blank.intersect(
    cylinder(l.sole_radius, pad_span + l.web, (0, 1, 0)).translate(
        (0, 0, l.sole_radius)
    )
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
        local("ServoYaw", yaw, 0, 0, l.yaw_z, black)
        local("Bridge", sc("CoxaPlate"), l.coxa / 2, 0, bridge_z, dark)
        local("HornYaw", horn, 0, 0, floor_z + horn_center, gold)
        local("Hanger", upper, l.coxa, 0, upper_base, rim)
        local("Pedestal", yaw_tray, -off, 0, floor_z, shell)
        if q:
            local("Riser", riser, 0, 0, b.floor + b.tray / 2, shell)
        local("Tie", tie, l.coxa + l.femur / 2, 0, z - pr.tie_height / 2, rim)
        local("CuffCleat", lower, l.coxa + l.femur, 0, 2 * l.toe, rim)
        lap = pr.rail_lap if q else 0
        local(
            "Rail",
            box(s.ear_span + lap, hw.rail_w, hw.rail_t, 1),
            -off - lap / 2,
            0,
            cap,
            shell,
        )
        for label, offset in [("Hip", l.coxa), ("Knee", l.coxa + l.femur)]:
            local(
                "Horn" + label,
                (knee_horn if label == "Knee" else horn).rotate(
                    (0, 0, 0), (1, 0, 0), -90
                ),
                offset,
                -s.overall / 2 + horn_center - (relief / 2 if label == "Knee" else 0),
                z,
                gold,
            )
        knee = l.coxa + l.femur
        for n, x in [("Hip", l.coxa), ("Knee", knee)]:
            local("Servo" + n, pitch, x, 0, z, dark)
            local("MR52" + n, bearing, x, -l.gap / 2 - r.width / 2, z, steel)
            # Reserve coaxial adapter space, leaving both motor faces clear.
            for direction, label_pin in [(-1, "Pin"), (1, "Hub")]:
                start = s.overall / 2 + l.axial_clearance
                if direction == 1 and n == "Knee":
                    start -= relief
                end = l.gap / 2 + l.cheek
                local(
                    label_pin + n,
                    cylinder(r.id / 2, end - start, (0, 1, 0)),
                    x,
                    direction * (start + end) / 2,
                    z,
                    gold,
                )
        local(
            "Cheek", yplane(sc("FemurPlate")), l.coxa + l.femur / 2, -l.gap / 2, z, rim
        )
        local(
            "Drive",
            yplane(sc("FemurPlate")),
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
        blade = yplane(sc("Tibia")).rotate((0, 0, 0), (0, 1, 0), 90)
        for t in (-1, 1):
            local(
                "Blade" + str(t),
                blade,
                knee,
                t * (s.overall / 2 + l.axial_clearance + l.web / 2) + l.web / 2,
                z,
                rim,
            )
        # The lower cleat bolts the knee ear directly to the sole. The side
        # blades seat on the flat sides of the pad and leave the bolt accessible.
        local("Foot", pad, knee, 0, 0, black)
    x = sign * a.x
    place(side + "ServoYaw", yaw, (x, a.y, l.yaw_z), black, -90)
    place(side + "ServoPitch", pitch, (x, a.y - a.reach, a.z), dark, -sign * 90)
    place(
        side + "Shoulder",
        box(l.width, a.reach + l.width, l.cheek, 4).cut(
            *[
                cylinder(l.bore / 2, l.cheek * 2).translate((0, t * a.reach / 2, 0))
                for t in (-1, 1)
            ]
        ),
        (x, a.y - a.reach / 2, bridge_z + l.cheek / 2),
        shell,
    )
    ax = x + sign * (s.overall / 2 + l.axial_clearance + l.web / 2)
    place(side + "HornYaw", horn, (x, a.y, floor_z + horn_center), gold)
    place(
        side + "HornPitch",
        horn.rotate((0, 0, 0), (0, 1, 0), sign * 90),
        (x + sign * (horn_center - s.overall / 2), a.y - a.reach, a.z),
        gold,
    )
    place(side + "Riser", riser, (x, a.y, b.floor + b.tray / 2), shell)
    place(
        side + "Hanger",
        upper,
        (x, a.y - a.reach, a.z + s.offset_est + pr.ear_gap),
        rim,
        -sign * 90,
    )
    place(side + "Pedestal", yaw_tray, (x, a.y + off, floor_z), shell, -90)
    place(
        side + "Rail",
        box(hw.rail_w, s.ear_span, hw.rail_t, 1),
        (x, a.y + off, cap),
        shell,
    )
    # Clip the raised link flush with the flat back of the mitten.
    angle = math.radians(a.raise_deg)
    wrist_y = -a.forearm * math.cos(angle)
    wrist_z = a.forearm * math.sin(angle)
    link = box(l.web, a.forearm + l.width, l.width, l.width / 2 - 0.1, "X")
    link = link.translate((0, -a.forearm / 2, 0)).rotate(
        (0, 0, 0), (1, 0, 0), -a.raise_deg
    )
    link = link.cut(
        box(l.width, a.forearm, a.forearm * 2).translate(
            (0, wrist_y - a.forearm / 2, wrist_z)
        )
    )
    link = link.cut(cylinder(l.bore / 2, l.web * 2, (1, 0, 0)))
    place(side + "Arm", link, (ax, a.y - a.reach, a.z), rim)
    claw = yplane(sc("Mitten")).rotate((0, 0, 0), (0, 1, 0), -sign * a.tilt_deg)
    place(side + "Claw", claw, (ax, a.y - a.reach + wrist_y, a.z + wrist_z), dark)
assert sum("Servo" in n for n in parts) == 22
assert sum("Horn" in n for n in parts) == 22
assert sum("JR" in n for n in parts) == 22
# Separate simulated mass from envelopes for vendor items and the wire overlay.
printed = {
    n: obj.Volume() / 1000
    for n, obj in parts.items()
    if n in ("Belly", "Frame", "Canopy", "PackSeat", "PackGuard", "Bezel")
    or n.startswith(("Blush", "Feeler", "GuardLeg", "ShellTab"))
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
# Vendor envelope in a gauge. Estimated boss dimensions bound the shoulder
# below the shaft. No spline tooth geometry is inferred.
gauge = sc("AFRCGauge").translate((0, 0, f.seat_z - f.plate))
assert vendor.isValid() and vendor.intersect(gauge).Volume() < 0.001
fixture = cq.Assembly(name="D1708MG_Fit")
fixture.add(vendor, name="Vendor_envelope", color=cq.Color(0.15, 0.16, 0.18))
fixture.add(gauge, name="Gauge", color=cq.Color(0.88, 0.55, 0.21))
fixture.export(str(out / "D1708MG_Fit.step"))
assert len((out / "intersections.csv").read_text().splitlines()) == 1, (
    "Inspect intersections.csv"
)

if __name__ == "__main__":
    from sweep import check

    check(parts, cfg, l, a, out)
