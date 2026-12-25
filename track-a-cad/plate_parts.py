"""Write each physical polymer part once, in bed coordinates, from the assembly."""

import json
import shutil
from pathlib import Path
import cadquery as cq
import trimesh
import numpy as np


def bed_orientation(n, cfg=None):
    if n == "Canopy":
        return "06_Canopy", "X", 180  # flat top on the bed, prints without supports
    if n.startswith("Feeler"):
        return "07_Feelers", "X", 180  # flat-topped ball on the bed, peg up
    if n == "Bezel" or n.startswith("Blush"):
        return "05_Face_and_claws", "X", 90
    if n.endswith("Claw"):
        return "05_Face_and_claws", "X", -90
    if n.endswith("Pedestal"):
        return "02_Yaw_saddles", "Z", 0
    if n.endswith("Cheek"):
        return "10_Motor_cheeks", "X", 90
    if n.endswith("Drive"):
        return "10_Motor_cheeks", "X", -90
    if n.endswith(("PinHip", "PinKnee")):
        return "11_Pivots", "X", -90  # journal up
    if n.endswith("Blade1"):
        return "03_Links", "X", -90
    if n.endswith("Arm"):
        return "03_Links", "Y", 90 if n[0] == "L" else -90  # horn pocket up
    if n.endswith("Bridge"):
        return "03_Links", "X", 90  # on its side: no support, layers along the beam
    if n.endswith("Shoulder"):
        return "03_Links", "Y", 180
    if n == "PackGuard":
        return "01_Chassis", "X", 180
    if n.endswith("Foot"):
        return "04_Soles", "X", 90
    return "01_Chassis", "Z", 0


def export_parts(local_shapes, printed, out, cfg, fixture_parts):
    dest = out / "P1S" / "STL"
    if dest.exists():
        shutil.rmtree(dest)  # drop meshes of parts that no longer exist
    dest.mkdir(parents=True, exist_ok=True)
    records = []

    def write(n, sh, plate, axis="Z", angle=0):
        if angle:
            sh = sh.rotate(
                (0, 0, 0), dict(X=(1, 0, 0), Y=(0, 1, 0), Z=(0, 0, 1))[axis], angle
            )
        folder = dest / plate
        folder.mkdir(exist_ok=True)
        path = folder / (n + ".stl")
        vertices, faces = sh.tessellate(0.015, 0.10)
        mesh = trimesh.Trimesh([v.toTuple() for v in vertices], faces)
        mesh.apply_translation(
            [-mesh.bounds[:, 0].mean(), -mesh.bounds[:, 1].mean(), -mesh.bounds[0, 2]]
        )
        mesh.export(path)
        mesh = trimesh.load_mesh(path)
        if (
            not mesh.is_volume
            or mesh.body_count != 1
            or abs(mesh.volume / sh.Volume() - 1) > 0.01
        ):
            raise ValueError(
                f"{n}: invalid part, {mesh.body_count} bodies, watertight {mesh.is_watertight}"
            )
        flat = mesh.area_faces[np.all(mesh.triangles[:, :, 2] < 0.001, axis=1)].sum()
        if flat < 1:
            raise ValueError(f"{n} needs a print face")
        records.append(
            dict(
                name=n,
                plate=plate,
                extents=mesh.extents.round(3).tolist(),
                first_face_mm2=round(float(flat), 2),
                volume_mm3=round(float(mesh.volume), 2),
            )
        )

    for n in printed:
        write(n, local_shapes[n], *bed_orientation(n, cfg))
    for n, sh in fixture_parts.items():
        if "Fixed" in n:
            write(n, sh, "08_Fixed_axes", "X", 90)
        else:
            write(n, sh, "09_Load_deck")
    for n, plate in (
        ("AFRCGauge", "00A_Fit"),
        ("KneeGauge", "00A_Fit"),
        ("ArmGauge", "00A_Fit"),
        ("FitCoupon", "00A_Fit"),
        ("FitCoupon", "00B_Fit"),
        ("PackDummy", "00A_Fit"),
        ("HornCoupon", "00A_Fit"),
    ):
        write(n, cq.importers.importStep(str(out / (n + ".step"))).val(), plate)
    (dest.parent / "manifest.json").write_text(json.dumps(records, indent=2) + "\n")
    print("Print meshes", len(records), "including gauges", flush=True)
