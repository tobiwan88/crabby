"""Fixed neutral substitutes for all 22 axes. For deadweight testing only."""

from collections import Counter
from types import SimpleNamespace
import json
import cadquery as cq
import math
from itertools import combinations
from functools import cache
from keys import stack


def proof_fixture(cfg, parts, printed, out, sc):
    l, s, ks, asv, a, b, d, p = (
        SimpleNamespace(**cfg[k])
        for k in (
            "leg",
            "afrc",
            "knee_servo",
            "arm_servo",
            "arm",
            "body",
            "board",
            "print",
        )
    )
    st = stack(cfg)
    servo_for = {
        "Yaw": s,
        "Hip": s,
        "Knee": ks,
        "ArmYaw": asv,
        "Arm": asv,
    }

    def box(x, y, z):
        return cq.Workplane().box(x, y, z).val()

    def bore(x, z, dia, height):
        return cq.Solid.makeCylinder(dia / 2, height, (x, 0, z))

    @cache
    def dummy(kind):
        sv = servo_for[kind]
        offset = sv.length / 2 - sv.offset_est
        body = box(sv.length, sv.width, sv.height).translate((0, 0, sv.height / 2))
        tabs = box(sv.ear_span, sv.width, p.stub_tab).translate(
            (0, 0, sv.seat_z + p.stub_tab / 2)
        )
        span = {"Hip": l.gap, "Knee": sv.overall + 2 * l.axial_clearance}.get(kind)
        # Stub reaches the face of the part that the real horn drives.
        high = (sv.overall + span) / 2 if span else {
            "Yaw": st.bridge_z - st.floor_z,
            "ArmYaw": st.bridge_z - st.arm_floor_z,
            "Arm": asv.height + asv.boss_h_est + st.arm_room,
        }[kind]
        low = (sv.overall - span) / 2 if span else 0
        block = body.fuse(
            tabs,
            box(p.stub_width, sv.width, high - low).translate(
                (offset, 0, (high + low) / 2)
            ),
        ).clean()
        for sign in (-1, 1):
            block = block.cut(bore(sign * sv.ear_pitch / 2, 0, sv.ear_hole, high))
        if kind == "Knee":  # spigot centres the fixed blade, whose bore now takes the knee pin
            v = SimpleNamespace(**cfg["pivot"])
            block = block.fuse(bore(offset, low - l.web + v.end_gap, v.journal_d, l.web))
        if span:
            block = block.cut(
                bore(offset, low - l.web - p.relief, p.post_bore, span + l.web + 2 * p.relief)
            )
        else:
            block = block.cut(
                bore(offset, high - p.m2_pilot_depth, p.m2_pilot, 2 * p.m2_pilot_depth)
            )
        return block.clean()

    # The static fixture substitutes its through-bolted cheeks for both live plates.
    bodies = {n: parts[n] for n in printed if not n.endswith(("_Cheek", "_Drive", "_PinHip", "_PinKnee"))}
    extra = {}

    def add(n, shape, placed):
        if not placed.isValid():
            raise ValueError(n)
        extra[n] = shape
        bodies[n] = placed

    def block(n, kind, point, angle):
        sv = servo_for[kind]
        offset = sv.length / 2 - sv.offset_est
        target = dummy(kind)
        if kind in ("Yaw", "ArmYaw"):
            placed = target.translate((-offset, 0, -sv.height / 2))
        else:
            placed = (
                target.translate((-offset, 0, -sv.overall / 2))
                .rotate((0, 0, 0), (1, 0, 0), -90)
                .rotate((0, 0, 0), (0, 1, 0), -90)
            )
        add(n, target, placed.rotate((0, 0, 0), (0, 0, 1), angle).translate(point))

    # Head and nut envelopes are conservative cylinders. In tapped plastic
    # only the pilot core is probed, excluding intended thread engagement.
    bolts = {}
    hardware_counts = Counter()
    f = p.hardware

    def bolt(name, kind, seat, axis, stack, tapped=None):
        hardware_counts[kind] += 1
        diameter, length, head_d, head_h = f[kind]
        root = cq.Vector(*seat)
        v = cq.Vector(*axis)
        if kind == "deck":  # 90 degree countersunk head in the column cone, seat = head top face
            head = cq.Solid.makeCone(head_d / 2, diameter / 2, head_h, root, v)
            shank = cq.Solid.makeCylinder(diameter / 2, stack, root, v)
            bite = length - stack
            assert 0 < bite < p.column["boss_pilot_depth"]
            end = cq.Solid.makeCylinder(p.m2_pilot / 2, bite, root + v * stack, v)
            bolts["Fastener_" + name] = head.fuse(shank, end).clean()
            return
        head = cq.Solid.makeCylinder(head_d / 2, head_h, root, -v)
        shank = cq.Solid.makeCylinder(diameter / 2, stack, root, v)
        if kind == "through":
            assert length - stack >= f["nut_h"]
            end = cq.Solid.makeCylinder(
                diameter / 2, length - stack, root + v * stack, v
            )
            end = end.fuse(
                cq.Solid.makeCylinder(f["nut_d"] / 2, f["nut_h"], root + v * stack, v)
            )
        else:
            pilot, depth = tapped or (
                (p.pilot, p.pilot_depth) if kind == "ear" else (p.m2_pilot, p.m2_pilot_depth)
            )
            assert 0 < length - stack < depth
            end = cq.Solid.makeCylinder(pilot / 2, length - stack, root + v * stack, v)
        bolts["Fastener_" + name] = head.fuse(shank, end).clean()

    bridge_z = st.bridge_z
    ztop = bridge_z + l.cheek
    arm_floor_z = st.arm_floor_z
    arm_yaw_z = arm_floor_z + asv.height / 2

    def station(key, origin, angle, reach, z, pitch_axis):
        is_arm = len(key) == 1
        yaw_s = asv if is_arm else s
        pitch_s = asv if is_arm else s
        yaw_off = yaw_s.length / 2 - yaw_s.offset_est
        pitch_off = pitch_s.length / 2 - pitch_s.offset_est
        yaw_floor = arm_floor_z if is_arm else l.yaw_z - s.height / 2
        u = cq.Vector(math.cos(angle), math.sin(angle), 0)
        origin = cq.Vector(*origin)
        for t in (-1, 1):
            point = origin + u * (t * yaw_s.ear_pitch / 2 - yaw_off)
            bolt(
                key + "base" + str(t),
                "ear",
                (point.x, point.y, yaw_floor + yaw_s.seat_z + p.stub_tab),
                (0, 0, -1),
                p.stub_tab,
            )
        for ix in (0, 1):
            point = origin + u * (ix * reach)
            if ix == 0:  # the reach end is one piece with its cleat, no screw
                bolt(
                    key + "top" + str(ix),
                    "bridge",
                    (point.x, point.y, ztop),
                    (0, 0, -1),
                    l.cheek,
                )
        v = cq.Vector(*pitch_axis)
        pivot = cq.Vector(point.x, point.y, z)
        bolt(
            key + "upper",
            "ear",
            (
                pivot
                + v * (pitch_s.seat_z - pitch_s.overall / 2 + p.stub_tab)
                + cq.Vector(0, 0, pitch_s.ear_pitch / 2 - pitch_off)
            ).toTuple(),
            (-v).toTuple(),
            p.stub_tab,
        )
        if is_arm:
            bolt(
                key + "arm",
                "bridge",
                (pivot + v * (st.forearm_x - a.x + a.web / 2)).toTuple(),
                (-v).toTuple(),
                a.web,
            )
        else:
            for j in (0, 1):
                center = pivot + u * (j * l.femur)
                stack = l.gap + 2 * l.cheek
                bolt(
                    key + "axle" + str(j),
                    "through",
                    (center - v * (stack / 2)).toTuple(),
                    v.toTuple(),
                    stack,
                )
            bolt(
                key + "Blade1",
                "ear",
                (center + u * l.blade_screw_x
                 + v * (ks.overall / 2 + l.axial_clearance + l.web)
                 + cq.Vector(0, 0, l.blade_screw_z - l.tibia)).toTuple(),
                (-v).toTuple(),
                l.web,
                (p.shin_pilot, p.shin_pilot_depth),
            )
            k_off = ks.length / 2 - ks.offset_est
            bolt(
                key + "lower",
                "ear",
                (
                    center
                    + v * (ks.seat_z - ks.overall / 2 + p.stub_tab)
                    - cq.Vector(0, 0, ks.ear_pitch / 2 + k_off)
                ).toTuple(),
                (-v).toTuple(),
                p.stub_tab,
            )

    for side, sign in (("L", 1), ("R", -1)):
        station(side, (sign * a.x, a.y, 0), -math.pi / 2, a.reach, a.z, (sign, 0, 0))
        block(side + "FixedYaw", "ArmYaw", (sign * a.x, a.y, arm_yaw_z), -90)
        block(side + "FixedArm", "Arm", (sign * a.x, a.y - a.reach, a.z), -sign * 90)
        for row, letter in enumerate("FMR"):
            q = row - 1
            key = side + letter
            theta = (0 if sign == 1 else 180) + sign * q * l.fan_deg

            def pos(x, y, z):
                t = math.radians(theta)
                return (
                    sign * (l.front_x if q else l.mid)
                    + x * math.cos(t)
                    - y * math.sin(t),
                    q * l.front_y + x * math.sin(t) + y * math.cos(t),
                    z,
                )

            t = math.radians(theta)
            station(
                key, pos(0, 0, 0), t, l.coxa, l.tibia, (-math.sin(t), math.cos(t), 0)
            )
            block(key + "FixedYaw", "Yaw", pos(0, 0, l.yaw_z), theta)
            block(key + "FixedHip", "Hip", pos(l.coxa, 0, l.tibia), theta)
            block(key + "FixedKnee", "Knee", pos(l.coxa + l.femur, 0, l.tibia), theta)
            for direction in (-1, 1):
                cheek = sc("LockCheek")
                placed = cheek.rotate((0, 0, 0), (1, 0, 0), direction * 90).rotate(
                    (0, 0, 0), (0, 0, 1), theta
                )
                add(
                    key + "Lock" + str(direction),
                    cheek,
                    placed.translate(
                        pos(
                            l.coxa + l.femur / 2,
                            direction * (l.gap / 2 + l.cheek),
                            l.tibia,
                        )
                    ),
                )
        bolt(
            side + "Bezel",
            "ear",
            (sign * p.bezel_screw_x, -b.cap_y / 2 + b.cap_wall,
             b.floor + b.height - b.lid + b.eye_z + p.bezel_screw_dz),
            (0, -1, 0),
            b.cap_wall,
            (p.shin_pilot, p.bezel_pilot_depth),
        )
        for row in (-1, 1):
            seat = p.column["seat"]
            bolt(
                side + "post" + str(row),
                "deck",
                (sign * (d.x / 2 - d.inset), d.dy + row * (d.y / 2 - d.inset), d.z - seat),
                (0, 0, 1),
                seat + d.height,
            )
    deck = sc("LoadDeck")
    add("LoadDeck", deck, deck.translate((0, d.dy, d.z)))
    model = cq.Assembly(name="Crabby_fixed")
    bounds = {}
    for n, obj in bodies.items():
        color = "ef986f" if n in extra else "82c3ad" if "_" in n else "ffebca"
        model.add(
            obj,
            name=n,
            color=cq.Color(*[int(color[i : i + 2], 16) / 255 for i in (0, 2, 4)]),
        )
        bounds[n] = obj.BoundingBox()
    hits = {}
    contacts = {n: set() for n in bodies}
    for i, j in combinations(bodies, 2):
        u, v = bounds[i], bounds[j]
        if any(
            getattr(u, k + "min") > getattr(v, k + "max") + 0.001
            or getattr(v, k + "min") > getattr(u, k + "max") + 0.001
            for k in "xyz"
        ):
            continue
        if bodies[i].distance(bodies[j]) < 0.001:
            contacts[i].add(j)
            contacts[j].add(i)
            vol = bodies[i].intersect(bodies[j]).Volume()
            if vol > 0.01:
                hits[i + " / " + j] = vol
    assert len(bolts) == 64
    for name, obj in bolts.items():
        u = obj.BoundingBox()
        for other, part in {**bodies, **bolts}.items():
            if name == other:
                continue
            v = part.BoundingBox() if other not in bounds else bounds[other]
            if any(
                getattr(u, k + "min") >= getattr(v, k + "max") - 0.001
                or getattr(v, k + "min") >= getattr(u, k + "max") - 0.001
                for k in "xyz"
            ):
                continue
            vol = obj.intersect(part).Volume()
            if vol > 0.01:
                hits[name + " / " + other] = round(vol, 4)
        model.add(obj, name=name, color=cq.Color(0.27, 0.34, 0.39))
    # Contact continuity is necessary, never sufficient for strength.
    reached = {"LoadDeck"}
    while True:
        new = set.union(reached, *(contacts[n] for n in reached))
        if new == reached:
            break
        reached = new
    isolated = sorted(set(bodies) - reached)
    soles = sorted(n for n in reached if n.endswith("_Foot"))
    report = dict(
        count=len(bodies),
        fasteners=len(bolts),
        hardware_counts=hardware_counts,
        intersections=hits,
        disconnected=isolated,
        connected_soles=soles,
        contacts={n: sorted(q) for n, q in contacts.items()},
    )
    (out / "P1S").mkdir(exist_ok=True)
    (out / "P1S" / "fixture.json").write_text(json.dumps(report, indent=2) + "\n")
    print(
        "Fixed rig",
        len(bodies),
        "pieces",
        len(soles),
        "soles",
        hits,
        isolated,
        flush=True,
    )
    if hits or isolated or len(soles) != 6:
        raise RuntimeError("Fixed fixture failed")
    model.export(str(out / "P1S" / "Fixed.step"))
    model.export(str(out / "P1S" / "Fixed.glb"), tolerance=0.05, angularTolerance=0.15)
    return extra
