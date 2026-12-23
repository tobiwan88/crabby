"""Rebuild editable P1S projects and validate each with the installed Bambu Studio.

print.profiles in config/crabby.json picks material, walls, infill, shells and brim per plate.
print.materials holds the shrinkage and hole compensation of each material, both start values
to correct with the fit coupon.
slices.json also holds the net grams of each part (no purge, brim or support) for the mass ledger.
"""

import json, sys, tempfile, subprocess, shutil, zipfile, re
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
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


def net_grams(gcode, slice_info, total):
    """Filament per part from the G-code, scaled to the slicer total."""
    ids = {
        o.get("identify_id"): o.get("name").removesuffix(".stl")
        for o in ET.fromstring(slice_info).iter("object")
    }
    used, spent = defaultdict(float), 0.0
    part = next(iter(ids.values())) if len(ids) == 1 else None
    feature = ""
    for line in gcode.splitlines():
        if line.startswith("; FEATURE: "):
            feature = line[11:]
        elif line.startswith("; start printing object, unique label id: ") and len(ids) > 1:
            part = ids[line.rsplit(" ", 1)[1]]
        elif line.startswith("; stop printing object") and len(ids) > 1:
            part = None
        elif move := re.match(r"G[123] (?=.*[XY]).*E([.\d]+)", line):  # extruding moves and arcs
            spent += float(move[1])
            if part and feature not in ("Brim", "Skirt", "Custom", ""):
                used[part] += float(move[1])
    return {n: round(e / spent * total, 3) for n, e in used.items()}


def slice_plate(plate, records, tmp):
    dest = folder / "Projects"
    settings = bs.flatten("process", "0.16mm Optimal @BBL X1C")
    profile = {**cfg["profiles"]["default"], **cfg["profiles"].get(plate.split("_")[0], {})}
    material = profile["material"]
    fit = cfg["materials"][material]
    preset = fit.get("filament", bs.FILAMENT[material])
    filament = bs.flatten("filament", preset)
    assert bs.MACHINE in filament["compatible_printers"], (material, "has no P1S profile")
    filament["filament_shrink"] = [f"{fit['shrink_pct']}%"]
    settings.update(
        wall_loops=str(profile["walls"]),
        sparse_infill_density=f"{profile['infill']}%",
        sparse_infill_pattern="gyroid",
        curr_bed_type="Textured PEI Plate",
        enable_prime_tower="0",
        brim_type="outer_only" if profile["brim"] else "no_brim",
        brim_width=str(profile["brim"]),
        xy_hole_compensation=str(fit["hole_comp"]),
        enable_support="0",
        top_shell_layers=str(profile["top"]),
        bottom_shell_layers=str(profile["bottom"]),
        wall_generator="arachne",
    )
    for kind, data in [
        ("machine", bs.flatten("machine", bs.MACHINE)),
        ("process", settings),
        ("filament", filament),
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
            and conf["filament_settings_id"][0] == preset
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
        assert "; FEATURE: Support" not in gcode, plate
        assert conf["filament_shrink"] == filament["filament_shrink"], conf["filament_shrink"]
        assert float(conf["xy_hole_compensation"]) == fit["hole_comp"]
        slice_info = f.read("Metadata/slice_info.config").decode()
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
    grams = info["filaments"][0]["total_used_g"]
    net = net_grams(gcode, slice_info, grams)
    assert set(net) == {r["name"] for r in records}, (plate, net)
    result = dict(
        material=material,
        plate=plate,
        parts=len(records),
        grams=round(grams, 2),
        net_g=net,
        volume_mm3={r["name"]: r["volume_mm3"] for r in records},
        profile=profile,
        seconds=round(info["total_predication"]),
        warning=info.get("warning_message", ""),
    )
    print({k: v for k, v in result.items() if k not in ("net_g", "volume_mm3")}, "net", round(sum(net.values()), 2), flush=True)
    shutil.copyfile(tmp / "project.3mf", dest / (plate + ".3mf"))
    return result


if __name__ == "__main__":
    def job(item):
        with tempfile.TemporaryDirectory() as work:
            return slice_plate(*item, Path(work))

    dest = folder / "Projects"
    shutil.rmtree(dest, ignore_errors=True)
    dest.mkdir()
    with ThreadPoolExecutor(4) as pool:
        results = list(pool.map(job, sorted(groups.items())))
    (folder / "slices.json").write_text(json.dumps(results, indent=2) + "\n")
