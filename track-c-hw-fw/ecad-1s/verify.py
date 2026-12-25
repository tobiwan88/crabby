"""Run the qualified review, then compare Monkey BOM and board placement with A2."""
import csv
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

here = Path(__file__).resolve().parent
repo = here.parents[1]
skill = repo / ".agents/skills/kicad-review/scripts/review.py"
# kcr and the review tools live in the project venv.
os.environ["PATH"] = f"{repo / '.venv-ecad/bin'}{os.pathsep}{os.environ['PATH']}"
evidence = repo / ".artifacts/ecad"
evidence.mkdir(parents=True, exist_ok=True)
run = Path(tempfile.mkdtemp(prefix="esp32-1s-", dir=evidence))
print(f"Evidence in {run}", flush=True)
if not __debug__:
    raise RuntimeError("Run without Python optimization so all checks execute")


def rows(path):
    with path.open(newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def indexed(path):
    data = rows(path)
    result = {r["Designator"]: r for r in data}
    assert len(result) == len(data), path
    return result


def execute(*args):
    subprocess.run(args, cwd=here, check=True)


execute(sys.executable, here / "check.py")
execute(sys.executable, skill, "--qualify")
# This fixture checks the project's written pin table. Independent sign-off is separate.
groups = {}
for pin in rows(here / "pinout.csv"):
    endpoint = pin["Ref"] + "." + pin["Pin"]
    key = pin["Net"] if pin["Net"] != "NC" else "NC_" + endpoint
    groups.setdefault(key, []).append(endpoint)
fixture = run / "pin-table.json"
fixture.write_text(json.dumps({"nets": groups}, indent=2))
report = run / "review"
execute(sys.executable, skill, here / "crabby.kicad_sch", "--layout",
        "--expect", fixture, "--out-dir", report)
models = Path("/Applications/KiCad/KiCad.app/Contents/SharedSupport/3dmodels")
if models.is_dir():
    os.environ.setdefault("KICAD10_3DMODEL_DIR", str(models))
execute("kcr", "health", "crabby.kicad_pro", "--fail-on-issues", "-o", run / "health")

report, = report.glob("crabby-*")
monkey = report / "monkey"
bom = indexed(monkey / "bom.csv")
pnp = indexed(monkey / "pcb/pnp.csv")
placements = rows(here / "placement.csv")
assert set(bom) == set(pnp) == {row["Ref"] for row in placements}
assert len(placements) == len(pnp)
for group in rows(here / "bom.csv"):
    for ref in group["Ref"].split():
        row = bom[ref]
        for field in ("Value", "Footprint"):
            assert row[field] == group[field], (ref, field)
        assert row["SPN"] == group["LCSC"] and row["DNP"] == "No", ref
for row in placements:
    ref = row["Ref"]
    item = pnp[ref]
    assert item["Layer"] == row["Side"] == "Top" and item["Fitted"] == "Yes", ref
    assert item["Footprint"] == bom[ref]["Footprint"], ref
    assert item["Comment"] == bom[ref]["Value"], ref
    assert abs(float(item["Center-X(mm)"]) - float(row["X_from_left_mm"])) < .001, ref
    assert abs(float(item["Center-Y(mm)"]) - float(row["Y_from_front_mm"])) < .001, ref
    assert (float(item["Rotation"]) - float(row["Rotation_deg"])) % 360 == 0, ref

board = json.loads((monkey / "pcb/board_summary.json").read_text())
cfg = json.loads((repo / "config/crabby.json").read_text())["board"]
geometry, stack = board["geometry"], board["stackup"]
assert [geometry["width_mm"], geometry["height_mm"]] == [cfg["x"], cfg["y"]]
assert stack["total_thickness_mm"] == cfg["height"] and stack["copper_layer_count"] == 6
assert board["drills"]["slot_count"] == 4 and board["drills"]["npth_count"] == 6
print(f"Matched {len(pnp)} fitted parts, board geometry, placement and BOM. Hardware hold remains.")

# Monkey 2026.12.4 may list no board nets for KiCad 10 inline net names.
# Check every pad using KiCad itself, even when Monkey reports a matching count.
recon = board["reconciliation"]
if recon["pcb_net_count"] == 0:
    print("Monkey board net inventory empty. Using native pad audit for PCB connectivity.")
else:
    assert not recon["schematic_only_nets"] and not recon["pcb_only_nets"], recon
bundled = Path("/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3")
python = os.environ.get("KICAD_PYTHON", str(bundled) if bundled.is_file() else sys.executable)
execute(python, here / "audit_board.py")
execute(python, here / "returns.py")
execute(python, here / "probe.py", run / "probe.svg")
gate = [sys.executable, skill.with_name("pcba_gate.py")]
execute(*gate, "--selftest")
for name in ("erc", "drc"):  # no rule may be silenced in crabby.kicad_pro
    execute(*gate, "--report", report / f"{name}.json")
# placement.csv lists the hand-soldered parts too. quote.py checks the CPL and the paste layer.
execute(*gate, "--xml", report / "netlist.xml", "--cpl", here / "placement.csv", "--required-fields", "LCSC",
        "--pcb", here / "crabby.kicad_pcb", "--profile", "6layer_1oz")
print("ESP32 design checks complete. Bench qualification pending.")
