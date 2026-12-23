"""Build link inertias and visual meshes from the placed Crabby assembly."""
from collections import defaultdict
import hashlib
import json
import re
from xml.etree.ElementTree import SubElement, tostring

import mujoco as mj
import numpy as np
import trimesh

import animations as an
from sweep import group


def vector(values):
    return " ".join(f"{v:.12g}" for v in values)


def parts(path):
    scene = trimesh.load_scene(path, process=False)
    faces = defaultdict(list)
    # CadQuery writes millimetres in glTF Y-up coordinates.
    z_up = trimesh.transformations.rotation_matrix(np.pi/2, [1, 0, 0])
    for node in scene.graph.nodes_geometry:
        name = scene.graph.transforms.parents[node]
        if name.startswith("Route_"):
            continue
        matrix, geom = scene.graph[node]
        mesh = scene.geometry[geom]
        faces[name].append((mesh.copy().apply_transform(z_up @ matrix), mesh.visual.material.main_color))
    for name, items in faces.items():
        mesh = trimesh.util.concatenate([m for m, _ in items])
        mesh.merge_vertices(merge_tex=True, merge_norm=True)
        yield name, mesh, items[0][1]


def masses(names):
    loads = json.loads((an.out / "loads.json").read_text())
    ledger, result = loads["mass_g"], dict(loads["printed_g"])
    for key, match, count in [
        ("12 hip and yaw drives", "_Servo(Yaw|Hip)", 12), ("6 knee drives", "ServoKnee", 6),
        ("4 arm drives", "^[LR]Servo", 4), ("22 horns", "Horn", 22),
        ("board with", "PCB", 1), ("103450", "Pack_", 1), ("display", "OLED$", 1),
    ]:
        selected = [n for n in names if re.search(match, n)]
        assert len(selected) == count and not result.keys() & set(selected), selected
        total, = [v for k, v in ledger.items() if k.startswith(key)]
        result.update({n: total/count for n in selected})
    # Leads, protection and miscellaneous fixings are lumped at the board.
    result["PCB"] += sum(v for k, v in ledger.items() if k.startswith(("22 leads", "protection", "screws", "Faceboard", "2 antenna")))
    np.testing.assert_allclose(sum(result.values()), an.MASS_G)
    return result


def build(root, out):
    # Evaluate all 23 local frames at the CAD datum (90 degree knees).
    m = mj.MjModel.from_xml_string(tostring(root, encoding="unicode"))
    d = mj.MjData(m)
    d.qpos[9:25:3] = np.pi/2
    mj.mj_forward(m, d)
    keys = {"shell": "body"}
    for r in an.RIG:
        keys.update({r.key+"hip": r.key+"thigh", r.key+"knee": r.key+"shin"})
    bodies = {keys.get(b.get("name"), b.get("name")): b for b in root.iter("body")}
    source = an.out / "Crabby.glb"
    objects = list(parts(source))
    mass = masses([name for name, _, _ in objects])
    visuals = defaultdict(list)
    tensors = defaultdict(list)
    report = dict(glb_sha256=hashlib.sha256(source.read_bytes()).hexdigest(), parts=len(objects),
                  links={}, box_fallback=[])
    for name, mesh, color in objects:
        key = group(name)
        frame = d.body(bodies[key].get("name"))
        mesh.vertices = (mesh.vertices*.001 - frame.xpos) @ frame.xmat.reshape(3, 3)
        visuals[key, tuple(color)].append(mesh)
        if name not in mass:
            continue
        if not mesh.is_volume:
            report["box_fallback"].append(name)
            mesh = mesh.bounding_box
        kg = mass[name]*.001
        tensors[key].append((kg, mesh.center_mass, mesh.moment_inertia * (kg/mesh.volume)))
    for key, body in bodies.items():
        items = tensors[key]
        kg = sum(w for w, _, _ in items)
        com = sum(w*p for w, p, _ in items)/kg
        inertia = np.zeros((3, 3))
        for w, p, tensor in items:
            r = p-com
            inertia += tensor + w*((r @ r)*np.eye(3)-np.outer(r, r))
        full = inertia[[0, 1, 2, 0, 0, 1], [0, 1, 2, 1, 2, 2]]
        body.find("inertial").attrib = dict(pos=vector(com), mass=str(kg), fullinertia=vector(full))
        report["links"][key] = dict(mass_g=kg*1000, com_mm=(com*1000).tolist(), inertia_kg_m2=full.tolist())
    (out / "cad.json").write_text(json.dumps(report, indent=2))
    (out / "physics.xml").write_text(tostring(root, encoding="unicode"))
    assets = SubElement(root, "asset")
    (out / "meshes").mkdir(exist_ok=True)
    for i, ((key, color), meshes) in enumerate(visuals.items()):
        name = f"{key}_{i}"
        path = f"meshes/{name}.stl"
        trimesh.util.concatenate(meshes).export(out / path)
        SubElement(assets, "mesh", name=name, file=path, inertia="shell")
        rgba = np.sqrt(np.array(color)/255)
        SubElement(bodies[key], "geom", type="mesh", mesh=name, rgba=vector(rgba),
                   mass="0", contype="0", conaffinity="0")
    (out / "crabby.xml").write_text(tostring(root, encoding="unicode"))
    return mj.MjModel.from_xml_path(str(out / "physics.xml"))
