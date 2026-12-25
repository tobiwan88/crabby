"""Fit clearances and horn couplings measured on the placed CAD solids, not read back from the config."""

from OCP.BRepAdaptor import BRepAdaptor_Surface

LEGS = [s + r for s in "LR" for r in "FMR"]
# (part with pegs, part with holes, peg and hole pairs that must be found, diametral range in mm)
PAIRS = [
    ("PackGuard", "Chassis", 4, (0.05, 0.25)),
    ("Blush1", "Canopy", 2, (0.05, 0.25)),
    ("Blush-1", "Canopy", 2, (0.05, 0.25)),
    ("Feeler1", "Canopy", 1, (0.05, 0.25)),
    ("Feeler-1", "Canopy", 1, (0.05, 0.25)),
    *[(f"{k}_Foot", f"{k}_Blade1", 1, (0.05, 0.25)) for k in LEGS],
    # Running pivots: knee pin in the fixed blade and in the cheek, hip cap journal in the cheek.
    *[(f"{k}_PinKnee", f"{k}_Foot", 1, (0.1, 0.2)) for k in LEGS],
    *[(f"{k}_PinKnee", f"{k}_Cheek", 1, (0.2, 0.3)) for k in LEGS],
    *[(f"{k}_PinHip", f"{k}_Cheek", 1, (0.2, 0.3)) for k in LEGS],
]


def cylinders(shape):
    """(point on axis, axis direction, radius, is_hole, bounding box) of every cylindrical face."""
    for face in shape.Faces():
        if face.geomType() != "CYLINDER":
            continue
        cyl = BRepAdaptor_Surface(face.wrapped).Cylinder()
        origin, axis = cyl.Location(), cyl.Axis().Direction()
        o = (origin.X(), origin.Y(), origin.Z())
        d = (axis.X(), axis.Y(), axis.Z())
        point = face.positionAt(0.5, 0.5)
        normal = face.normalAt(point)
        rel = [p - q for p, q in zip(point.toTuple(), o)]
        along = sum(r * k for r, k in zip(rel, d))
        radial = [r - along * k for r, k in zip(rel, d)]
        hole = sum(n * r for n, r in zip(normal.toTuple(), radial)) < 0
        yield o, d, cyl.Radius(), hole, face.BoundingBox()


def round_fits(parts):
    for male, female, expected, limits in PAIRS:
        found = {}
        holes = [c for c in cylinders(parts[female]) if c[3]]
        for o, d, r, hole, box in cylinders(parts[male]):
            if hole:
                continue
            for o2, d2, r2, _, box2 in holes:
                if abs(sum(a * b for a, b in zip(d, d2))) < 0.999 or abs(r2 - r) > 0.6:
                    continue
                rel = [a - b for a, b in zip(o2, o)]
                along = sum(a * b for a, b in zip(rel, d))
                if sum((a - along * b) ** 2 for a, b in zip(rel, d)) > 0.05**2:
                    continue
                # Peg and hole must share real length, a post resting on a hole rim is not a fit.
                axial = "xyz"[max(range(3), key=lambda k: abs(d[k]))]
                if min(getattr(box, axial + "max"), getattr(box2, axial + "max")) - max(
                        getattr(box, axial + "min"), getattr(box2, axial + "min")) < 0.5:
                    continue
                # Key by the axis foot point, so a face split in two counts once.
                t = sum(a * b for a, b in zip(o, d))
                key = tuple(round(a - t * b, 1) for a, b in zip(o, d))
                found[key] = min(found.get(key, 9), 2 * (r2 - r))
        yield dict(male=male, female=female, expected=expected, found=len(found), limits=limits,
                   clearance_mm=round(min(found.values()), 3) if found else None)


def flats(shape, axis, window):
    """Positions along `axis` of the flat faces normal to it that reach into the window box."""
    found = []
    for face in shape.Faces():
        if face.geomType() != "PLANE" or abs(face.normalAt().toTuple()[axis]) < 0.999:
            continue
        box = face.BoundingBox()
        spans = [(box.xmin, box.xmax), (box.ymin, box.ymax), (box.zmin, box.zmax)]
        at = sum(spans[axis]) / 2
        if all(lo < window[i][1] and hi > window[i][0] if i != axis else window[i][0] < at < window[i][1]
               for i, (lo, hi) in enumerate(spans)):
            found.append(at)
    return found


def flat_fit(male_name, female_name, male, female, axis, window, limits):
    """Tongue in a slot: distance between the outer flats of each, male against female."""
    m, f = flats(male, axis, window), flats(female, axis, window)
    ok = len(m) >= 2 and len(f) >= 2
    clearance = round((max(f) - min(f)) - (max(m) - min(m)), 3) if ok else None
    return dict(male=male_name, female=female_name, expected=1, found=int(ok), limits=limits,
                clearance_mm=clearance)


def measure(parts, local_shapes, cfg):
    out = list(round_fits(parts))
    leg, pv, pr, arm = cfg["leg"], cfg["pivot"], cfg["print"], cfg["arm"]
    tenon_limits = (0.3, 0.5)
    # Cheek and drive plate share their local x and z, only y differs.
    for k in LEGS:
        cheek = local_shapes[k + "_Cheek"].translate((0, -(leg["gap"] / 2 + pv["cap_room"]), 0))
        drive = local_shapes[k + "_Drive"].translate((0, leg["gap"] / 2 + leg["cheek"], 0))
        half = pr["tie_width"] / 2 + 0.5
        window = [(-half, half), (leg["gap"] / 2 + 0.05, leg["gap"] / 2 + pr["tenon"] - 0.05), (-half, half)]
        for axis in (0, 2):
            out.append(flat_fit(f"{k}_Cheek tie tenon {'xz'[axis // 2]}", f"{k}_Drive", cheek, drive,
                                axis, window, tenon_limits))
    wrist = arm["wrist"]
    for side in "LR":
        tongue, claw = parts[side + "Arm"], parts[side + "Claw"]
        box = tongue.BoundingBox()
        # The tongue is the front end of the forearm (-y).
        x = (box.xmin + box.xmax) / 2
        reach = arm["web"] / 2 + 0.3
        window = [(x - reach, x + reach), (box.ymin + 0.3, box.ymin + wrist["tongue_len"] - 0.8),
                  (-1000, 1000)]
        out.append(flat_fit(side + "Arm wrist tongue", side + "Claw", tongue, claw, 0, window, (0.15, 0.25)))
    return out


def engaged_mm(horn, driven, point, axis, turn=12):
    """Twist the horn in its seat. Whatever now overlaps the driven part transmits torque;
    return its length along the axis. A round hub overlaps nothing."""
    end = tuple(p + a for p, a in zip(point, axis))
    both = horn.rotate(point, end, turn).intersect(driven)
    if both.Volume() < 0.01:
        return 0.0
    along = [sum(c * a for c, a in zip(v.toTuple(), axis)) for v in both.Vertices()]
    return round(max(along) - min(along), 3)


def drive_train(parts, couplings, cfg):
    import cadquery as cq

    rows = []
    for horn, driven, point, axis, kind in couplings:
        radius = cfg["horn"][kind]["hub_d"] / 2
        hub = parts[horn].intersect(cq.Solid.makeCylinder(
            radius, 40, cq.Vector(*[p - 20 * a for p, a in zip(point, axis)]), cq.Vector(*axis)))
        rows.append(dict(
            horn=horn, driven=driven, kind=kind, measured=cfg["horn"][kind]["measured"],
            engagement_mm=engaged_mm(parts[horn], parts[driven], point, axis),
            hub_only_mm=engaged_mm(hub, parts[driven], point, axis),
        ))
    return rows
