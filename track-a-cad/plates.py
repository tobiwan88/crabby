"""Rebuild editable P1S projects and validate each with the installed Bambu Studio."""

import json, sys, tempfile, subprocess, shutil, zipfile, re
from pathlib import Path
from collections import defaultdict
from xml.etree import ElementTree as ET

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / ".agents/skills/solidcraft-cad/scripts"))
import slice_mass as bs

folder = root / "track-a-cad/out/P1S"
cfg = json.loads((root / "config/crabby.json").read_text())["print"]
groups = defaultdict(list)
for part in json.loads((folder / "manifest.json").read_text()):
    groups[part["plate"]].append(part)


def slice_plate(material, plate, records, tmp):
    dest = folder / material
    dest.mkdir(exist_ok=True)
    label = plate[:2]
    settings = bs.flatten("process", "0.16mm Optimal @BBL X1C")
    supports = label in ("06", "07")
    brim = label in ("06", "07", "05", "01", "09")
    settings.update(
        wall_loops=str(cfg["walls"]),
        sparse_infill_density=f"{cfg['infill']}%",
        sparse_infill_pattern="gyroid",
        curr_bed_type="Textured PEI Plate",
        enable_prime_tower="0",
        brim_type="outer_only" if brim else "no_brim",
        brim_width=str(cfg["brim"]),
        enable_support=str(int(supports)),
        support_type="normal(auto)",
        support_on_build_plate_only="1",
        support_interface_top_layers="3",
        support_top_z_distance="0.24" if material == "PETG" else "0.2",
        top_shell_layers="5",
        bottom_shell_layers="4",
        wall_generator="arachne",
    )
    for kind, data in [
        ("machine", bs.flatten("machine", bs.MACHINE)),
        ("process", settings),
        ("filament", bs.flatten("filament", bs.FILAMENT[material])),
    ]:
        (tmp / f"{kind}.json").write_text(json.dumps(data))
    args = [
        str(bs.BIN),
        "--load-settings",
        f"{tmp}/machine.json;{tmp}/process.json",
        "--load-filaments",
        str(tmp / "filament.json"),
        "--orient",
        "0",
        "--arrange",
        "1",
        "--slice",
        "0",
        "--outputdir",
        str(tmp),
        "--export-3mf",
        "project.3mf",
    ]
    inputs = [str(folder / "STL" / plate / (o["name"] + ".stl")) for o in records]
    run = subprocess.run(args + inputs, capture_output=True, text=True, timeout=420)
    data = json.loads((tmp / "result.json").read_text())
    if run.returncode or data["return_code"] or len(data["sliced_plates"]) != 1:
        raise RuntimeError(
            (
                plate,
                data.get("error_string"),
                run.stderr[-500:],
                len(data.get("sliced_plates", [])),
            )
        )
    info = data["sliced_plates"][0]
    with zipfile.ZipFile(tmp / "project.3mf") as f:
        assert f.testzip() is None
        conf = json.loads(f.read("Metadata/project_settings.config"))
        assert (
            conf["printer_settings_id"] == bs.MACHINE
            and conf["filament_settings_id"][0] == bs.FILAMENT[material]
        ), (conf["printer_settings_id"], conf["filament_settings_id"])
        model = ET.fromstring(f.read("3D/3dmodel.model"))
        assert len(model.findall(".//{*}build/{*}item")) == len(records)
        assert f.getinfo("Metadata/plate_1.gcode").file_size > 10000
        gcode = f.read("Metadata/plate_1.gcode").decode()
        markers = set(re.findall(r"; start printing object.*", gcode))
        assert len(records) == 1 or len(markers) == len(records), (plate, len(markers))
        # A thin open shell starts with perimeters and no bottom infill.
        first = gcode.split("; layer num/total_layer_count: 1/", 1)[1].split(
            "; layer num/total_layer_count: 2/", 1
        )[0]
        assert "; FEATURE: Outer wall" in first and re.search(
            r"G1 X.* Y.* E[.0-9]", first
        )
        if len(records) > 1:
            assert len(set(re.findall(r"; start printing object.*", first))) == len(
                records
            ), plate
        if label == "06":
            assert "; FEATURE: Support" in gcode
        assert conf["curr_bed_type"] == "Textured PEI Plate" and conf[
            "layer_height"
        ] == str(cfg["layer"])
    assert len(info["objects"]) == len(records)
    for o in info["objects"]:
        b = o["bbox"]
        assert (
            abs(b["z"]) < 0.01
            and min(b["x"], b["y"]) >= 0
            and max(b["x"] + b["width"], b["y"] + b["depth"]) <= 256
        )
    result = dict(
        material=material,
        plate=plate,
        parts=len(records),
        grams=round(info["filaments"][0]["total_used_g"], 2),
        seconds=round(info["total_predication"]),
        supports=supports,
        brim=brim,
        warning=info.get("warning_message", ""),
    )
    print(result, flush=True)
    shutil.copyfile(tmp / "project.3mf", dest / (plate + ".3mf"))
    return result


if __name__ == "__main__":
    results = []
    for material in ("PETG", "PLA"):
        for plate, records in sorted(groups.items()):
            with tempfile.TemporaryDirectory() as work:
                results.append(slice_plate(material, plate, records, Path(work)))
    (folder / "slices.json").write_text(json.dumps(results, indent=2) + "\n")
