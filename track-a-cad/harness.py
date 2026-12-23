"""Generate neutral cable paths on a millimetre occupancy grid."""

import numpy as np
from keys import saddle_dims
from scipy.ndimage import distance_transform_edt
from skimage.graph import MCP_Geometric
import vtk
from vtk.util.numpy_support import vtk_to_numpy
import cadquery as cq
import json


def grid(parts):
    low = (
        np.floor(
            np.min(
                [
                    [s.BoundingBox().xmin, s.BoundingBox().ymin, s.BoundingBox().zmin]
                    for s in parts.values()
                ],
                axis=0,
            )
        ).astype(int)
        - 3
    )
    high = (
        np.ceil(
            np.max(
                [
                    [s.BoundingBox().xmax, s.BoundingBox().ymax, s.BoundingBox().zmax]
                    for s in parts.values()
                ],
                axis=0,
            )
        ).astype(int)
        + 3
    )
    mask = np.zeros(high - low, dtype=bool)
    for name, obj in parts.items():
        poly = obj.toVtkPolyData(0.05, 0.2)
        b = np.array(poly.GetBounds()).reshape(3, 2)
        start = np.floor(b[:, 0]).astype(int)
        size = np.ceil(b[:, 1]).astype(int) - start + 1
        if name == "OLEDFlex":
            # The ribbon is thinner than a voxel. Reserve the entire loop so
            # no servo lead can be threaded through the removable display.
            mask[tuple(slice(i, i + n) for i, n in zip(start - low, size))] = True
            continue
        # The canopy wall is thinner than a voxel. Sample it at half spacing so no route slips through.
        shifts = np.ndindex(2, 2, 2) if name == "Canopy" else [None]
        for shift in shifts:
            offset = 0.013 + (0 if shift is None else np.array(shift) / 2 - 0.25)
            stencil = vtk.vtkPolyDataToImageStencil()
            stencil.SetInputData(poly)
            stencil.SetOutputOrigin(*(start + offset))
            stencil.SetOutputSpacing(1, 1, 1)
            stencil.SetOutputWholeExtent(
                0, int(size[0] - 1), 0, int(size[1] - 1), 0, int(size[2] - 1)
            )
            img = vtk.vtkImageStencilToImage()
            img.SetInputConnection(stencil.GetOutputPort())
            img.SetInsideValue(1)
            img.SetOutsideValue(0)
            img.Update()
            vox = vtk_to_numpy(img.GetOutput().GetPointData().GetScalars()).reshape(
                size, order="F"
            )
            mask[tuple(slice(i, i + n) for i, n in zip(start - low, size))] |= vox > 0
    return low, distance_transform_edt(~mask)


def route(parts, model, cfg, out):
    low, dist = grid(parts)

    print("grid", low, dist.shape, flush=True)
    paths = plan(cfg, low, dist)
    refine(paths, parts, cfg)
    for item in paths:
        if "Servo" in item["from"]:
            src = item["from"]
            servo_key = (
                "knee_servo"
                if src.endswith("Knee")
                else "arm_servo"
                if "_" not in src
                else "afrc"
            )
            item["remaining_after_reserve_mm"] = round(
                cfg[servo_key]["lead"]
                - cfg["hardware"]["wire_reserve"]
                - item["length_mm"],
                2,
            )
            if item["remaining_after_reserve_mm"] < 0:
                raise ValueError(item)
    (out / "harness.json").write_text(json.dumps(paths, indent=2) + "\n")
    for item in paths:
        pts = np.asarray(item["points_mm"])
        tubes = []
        for x, y in zip(pts, pts[1:]):
            length = float(np.linalg.norm(y - x))
            if length > 1e-5:
                tubes.append(
                    cq.Solid.makeCylinder(
                        item["radius_mm"], length, tuple(x), tuple((y - x) / length)
                    )
                )
        model.add(
            cq.Compound.makeCompound(tubes),
            name="Route_" + item["from"],
            color=cq.Color(0.23, 0.12, 0.08)
            if "Servo" in item["from"]
            else cq.Color(0.83, 0.19, 0.12),
        )


def endpoints(cfg):
    from types import SimpleNamespace

    l, s, ks, asv, a, b, d, h, p = (
        SimpleNamespace(**cfg[k])
        for k in (
            "leg",
            "afrc",
            "knee_servo",
            "arm_servo",
            "arm",
            "body",
            "board",
            "hardware",
            "pack",
        )
    )
    top = d.z + d.height
    yield (
        "Pack",
        "XT30Mate",
        [p.x / 2, p.dy + p.y / 4, p.z + p.height / 2],
        [
            d.xt_x - d.x / 2,
            d.xt_y - d.y / 2 + d.dy,
            top + cfg["envelopes"]["J4"][2] + h.xt_mate[2],
        ],
        h.power_r,
    )
    f = SimpleNamespace(**cfg["face"])
    # Both sockets are side-entry. Terminate at the centre of each mouth.
    _, depth, height = cfg["envelopes"]["J7"]
    yield (
        "FaceJ1",
        "J7",
        [f.j1_x, f.face_y + f.board[1] + f.j1[1] / 2, f.j1_z - f.j1[2] / 2 - 0.3],
        [d.j7_x - d.x / 2, d.j7_y - d.y / 2 + d.dy - depth / 2, top + height / 2],
        h.wire_radius,
    )
    yield (
        "PackNTC",
        "J6",
        [-p.x / 2, p.dy + p.y / 4, p.z + p.height / 2],
        [-22.89, 14.6, top + d.pin_h],
        h.wire_radius,
    )
    off = s.length / 2 - s.offset_est
    k_off = ks.length / 2 - ks.offset_est
    a_off = asv.length / 2 - asv.offset_est
    tunnel_drop = cfg["print"]["tunnel_drop"]
    exit_z = l.yaw_z - s.height / 2 + s.seat_z - tunnel_drop
    bridge_z = l.yaw_z - s.height / 2 + s.overall + l.axial_clearance
    arm_floor_z = bridge_z - asv.overall - l.axial_clearance
    arm_exit_z = arm_floor_z + asv.seat_z - tunnel_drop
    for side, sign in (("L", 1), ("R", -1)):
        rows = []
        for row, letter in enumerate("FMR"):
            q = row - 1
            az = np.radians((0 if sign == 1 else 180) + sign * q * l.fan_deg)
            u = np.array([np.cos(az), np.sin(az), 0])
            v = np.array([-u[1], u[0], 0])
            axis = np.array(
                [sign * (l.front_x if q else l.mid), q * l.front_y, l.yaw_z]
            )
            key = side + letter + "_Servo"
            rows.append(
                (
                    key + "Yaw",
                    axis - u * (s.length - s.offset_est) + [0, 0, exit_z - l.yaw_z],
                )
            )
            for joint, arm, sv, sv_off in [
                ("Hip", l.coxa, s, off),
                ("Knee", l.coxa + l.femur, ks, k_off),
            ]:
                rows.append(
                    (
                        key + joint,
                        axis
                        + u * (arm - sv.width / 2)
                        - v * sv.width / 2
                        + [0, 0, l.tibia - l.yaw_z - sv_off],
                    )
                )
        rows.append(
            (side + "ServoYaw", [sign * a.x, a.y + a_off + asv.length / 2, arm_exit_z])
        )
        rows.append(
            (
                side + "ServoPitch",
                [
                    sign * (a.x - asv.width / 2),
                    a.y - a.reach + asv.width / 2,
                    a.z - a_off,
                ],
            )
        )
        for row, (name, pos) in enumerate(rows):
            yield (
                name,
                f"{side}JR{row + 1:02d}",
                pos,
                [
                    sign * (d.x / 2 - d.header),
                    d.dy + (row - 5) * d.pitch,
                    top + d.strip_h + h.plug[2],
                ],
                h.wire_radius,
            )


def plan(cfg, low, dist):
    reports = []
    available = np.full(dist.shape, 100, dtype=np.float32)
    ends = list(endpoints(cfg))
    for name, dest, start, end, r in ends:
        a, b = np.array(start) - low, np.array(end) - low
        margin = 22
        origin = np.maximum(np.minimum(a, b).astype(int) - margin, 0)
        hi = np.minimum(np.maximum(a, b).astype(int) + margin, dist.shape)
        box = tuple(slice(x, y) for x, y in zip(origin, hi))
        free = np.minimum(
            dist[box] - (1.0 if name.endswith("Knee") else 0.55), available[box]
        )
        cost = np.where(free >= r, 1 + 1 / np.maximum(free, 0.5), np.inf)
        # Leave room to approach the plug from above instead of clipping the corner.
        if dest in ("XT30Mate", "J6"):
            size = np.array(
                cfg["hardware"]["xt_mate"][:2]
                if dest == "XT30Mate"
                else [4 * cfg["board"]["pitch"], cfg["board"]["pitch"]]
            )
            extent = size / 2 + r + 1
            lo = np.maximum(0, np.floor(b[:2] - origin[:2] - extent).astype(int))
            top = np.ceil(b - origin + r + 1).astype(int)
            hi = np.ceil(b[:2] - origin[:2] + extent).astype(int)
            cost[lo[0] : hi[0], lo[1] : hi[1], int(b[2] - origin[2] - 5) : top[2]] = (
                np.inf
            )
        # Keep each adjacent crimp exit free for its own straight strain relief.
        for _, plug, _, pos, rad in ends:
            if "JR" not in plug or plug == dest:
                continue
            q = np.array(pos) - origin - low
            lo = np.maximum(0, np.floor(q - [r + rad, r + rad, 0]).astype(int))
            hi = np.ceil(q + [r + rad, r + rad, 4]).astype(int)
            if np.all(hi > lo):
                cost[tuple(slice(x, y) for x, y in zip(lo, hi))] = np.inf

        def snap(x):
            p = np.rint(x - origin).astype(int)
            zone = np.array(list(np.ndindex(13, 13, 13))) - 6 + p
            zone = zone[np.isfinite(cost[tuple(zone.T)])]
            return tuple(zone[np.argmin(np.linalg.norm(zone + origin - x, axis=1))])

        src = snap(a)
        dst = snap(b + [0, 0, r + (2 if dest in ("XT30Mate", "J6") else 1)])
        m = MCP_Geometric(cost)
        costs, _ = m.find_costs([src], [dst])
        if not np.isfinite(costs[dst]):
            # The closest exit can be inside an isolated pocket. Snap again
            # within the same local search radius on the plug's connected side.
            costs, _ = m.find_costs([dst])
            cost[~np.isfinite(costs)] = np.inf
            src = snap(a)
            m.find_costs([src], [dst])
        path = np.array(m.traceback(dst))
        points = [path[0]]
        i = 0
        while i < len(path) - 1:
            for j in range(len(path) - 1, i, -1):
                line = np.linspace(path[i], path[j], 4 * (j - i) + 1)
                if (
                    j == i + 1
                    or np.isfinite(cost[tuple(np.rint(line).astype(int).T)]).all()
                ):
                    break
            points.append(path[j])
            i = j
        route = np.vstack([a, np.array(points) + origin, b])
        route = route[
            np.r_[True, np.linalg.norm(np.diff(route, axis=0), axis=1) > 1e-5]
        ]
        # Extend short yaw exits away from the case before the first bend.
        if name.endswith("ServoYaw") and np.linalg.norm(route[1] - a) < 2 * r:
            delta = route[1] - a
            route[1] = a + delta * (2 * r / np.linalg.norm(delta))
        length = float(np.linalg.norm(np.diff(route, axis=0), axis=1).sum())
        for x, y in zip(route, route[1:]):
            for point in np.linspace(x, y, int(np.linalg.norm(x - y) * 2) + 2):
                start = np.rint(point).astype(int) - 4
                sl = tuple(slice(j, j + 9) for j in start)
                xyz = np.indices((9, 9, 9)).transpose(1, 2, 3, 0) + start
                available[sl] = np.minimum(
                    available[sl], np.linalg.norm(xyz - point, axis=-1) - r - 0.25
                )
        print(name, dest, round(length, 1), len(route), flush=True)
        reports.append(
            dict(
                zip(("from", "to"), (name, dest)),
                length_mm=round(length, 2),
                radius_mm=r,
                points_mm=(route + low).round(4).tolist(),
            )
        )
    return reports


def clearance(out, names, meshes, centers, radii):
    """Capsule checks of the route reservations, excluding their two terminations."""
    import fcl
    from scipy.spatial.transform import Rotation

    issues = set()
    spans = []
    for path in json.loads((out / "harness.json").read_text()):
        name = path["from"]
        points = np.array(path["points_mm"])
        radius = path["radius_mm"]
        for index, (x, y) in enumerate(zip(points, points[1:])):
            u = y - x
            length = np.linalg.norm(u)
            rot = Rotation.align_vectors([u / length], [[0, 0, 1]])[0].as_matrix()
            mid = (x + y) / 2
            span = fcl.CollisionObject(
                fcl.Capsule(radius, length), fcl.Transform(rot, mid)
            )
            near = np.flatnonzero(
                (abs(centers - mid) - radii - abs(u) / 2 - radius).max(1) < 0
            )
            for i in near:
                if index == 0 and (
                    names[i] == name
                    or (name.startswith("Pack") and names[i].startswith("Pack_"))
                ):
                    continue
                if index == len(points) - 2 and names[i] == path["to"]:
                    continue
                if fcl.collide(
                    span, meshes[i], fcl.CollisionRequest(), fcl.CollisionResult()
                ):
                    issues.add((name, names[i], index))
            for other, obj in spans:
                if name != other and fcl.collide(
                    span, obj, fcl.CollisionRequest(), fcl.CollisionResult()
                ):
                    issues.add((name, other, index))
            spans.append((name, span))
    (out / "routing_conflicts.json").write_text(
        json.dumps(sorted(issues), indent=2) + "\n"
    )
    print("Neutral route conflicts", len(issues), sorted(issues), flush=True)
    return issues


def refine(paths, parts, cfg):
    """Clear voxel corner grazes with local bends checked against full triangle meshes."""
    import fcl
    from scipy.spatial.transform import Rotation

    bodies = []
    centers = []
    radii = []
    labels = []
    for name, obj in parts.items():
        vertices, faces = obj.tessellate(0.02, 0.12)
        v = np.asarray([pt.toTuple() for pt in vertices])
        mesh = fcl.BVHModel()
        mesh.beginModel(len(faces), len(v))
        mesh.addSubModel(v, np.asarray(faces, dtype=np.int32))
        mesh.endModel()
        bodies.append(fcl.CollisionObject(mesh))
        centers.append((v.min(0) + v.max(0)) / 2)
        radii.append(np.ptp(v, axis=0) / 2)
        labels.append(name)
    offsets = np.array(list(np.ndindex(13, 13, 13))) - 6
    offsets = offsets[np.argsort(np.linalg.norm(offsets, axis=1))]
    for item in paths:
        name = item["from"]
        radius = item["radius_mm"]
        points = np.asarray(item["points_mm"])
        if name.endswith("ServoYaw"):
            # Center the exit segment in the transverse saddle tunnel.
            arm = len(name.split("_")[0]) != 2
            row = 0 if arm else "FMR".index(name[1]) - 1
            az = np.radians(row * cfg["leg"]["fan_deg"])
            direction = (
                np.array([0.0, 1.0, 0.0])
                if arm
                else np.array(
                    [(-1 if name[0] == "L" else 1) * np.cos(az), -np.sin(az), 0]
                )
            )
            sv = cfg["arm_servo"] if arm else cfg["afrc"]
            # Run straight out through the keyed saddle's lead tunnel (keys.saddle_dims).
            g = saddle_dims(sv, cfg["print"], cfg["hardware"]["plug"], radius)
            travel = g.lead_outer - sv["length"] / 2 + radius * 1.35
            points[1] = points[0] + direction * travel
        c = np.asarray(centers)
        r = np.asarray(radii)

        def segment(x, y):
            delta = y - x
            length = np.linalg.norm(delta)
            if length < 0.05:
                return None
            rot = Rotation.align_vectors([delta / length], [[0, 0, 1]])[0].as_matrix()
            return fcl.CollisionObject(
                fcl.Capsule(radius, length), fcl.Transform(rot, (x + y) / 2)
            )

        def clear(i, x, y):
            shape = segment(x, y)
            if shape is None:
                return False
            near = np.flatnonzero(
                (abs(c - (x + y) / 2) - r - abs(x - y) / 2 - radius).max(1) < 0
            )
            for k in near:
                owner = labels[k]
                if i == 0 and (
                    owner == name
                    or (name.startswith("Pack") and owner.startswith("Pack_"))
                ):
                    continue
                if i == len(points) - 2 and owner == item["to"]:
                    continue
                if fcl.collide(
                    shape, bodies[k], fcl.CollisionRequest(), fcl.CollisionResult()
                ):
                    return False
            return True

        for i in range(len(points) - 1):
            if clear(i, *points[i : i + 2]):
                continue
            for delta in offsets:
                for k in (i + 1, i):
                    if k <= 0 or k >= len(points) - 1:
                        continue
                    via = points[k] + delta
                    if clear(k - 1, points[k - 1], via) and clear(
                        k, via, points[k + 1]
                    ):
                        points[k] = via
                        break
                else:
                    continue
                break
            else:
                print("Unresolved route", name, i, flush=True)
        for x, y in zip(points, points[1:]):
            bodies.append(segment(x, y))
            centers.append((x + y) / 2)
            radii.append(abs(x - y) / 2 + radius)
            labels.append("Route_" + name)
        item["points_mm"] = points.round(4).tolist()
        item["length_mm"] = round(
            float(np.linalg.norm(np.diff(points, axis=0), axis=1).sum()), 2
        )
