"""Cross-check A0 pin and purchasing tables against KiCad. Does not replace ERC or DRC."""
import csv
import shutil
import subprocess
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

here = Path(__file__).resolve().parent
cli = shutil.which("kicad-cli") or "/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"

def rows(path):
    with (here / path).open(newline="", encoding="utf-8-sig") as src:
        return list(csv.DictReader(src))

with tempfile.TemporaryDirectory() as work:
    xml = Path(work) / "native.xml"
    subprocess.run([cli, "sch", "export", "netlist", "--format", "kicadxml",
                    "-o", str(xml), str(here / "crabby.kicad_sch")], check=True)
    root = ET.parse(xml)

parts = {p.get("ref"): p for p in root.findall("components/comp")}
nets = {}
for net in root.findall("nets/net"):
    name = net.get("name").lstrip("/")
    if name.startswith("unconnected-"):
        name = "NC"
    for node in net.findall("node"):
        key = (node.get("ref"), node.get("pin"))
        if key[0] in parts:
            assert key not in nets, key
            nets[key] = name
pinout = rows("pinout.csv")
expected = {(r["Ref"], r["Pin"]): r["Net"] for r in pinout}
assert len(expected) == len(pinout)
assert nets == expected, nets.items() ^ expected.items()
source = {row["code"] for row in rows("../../docs/parts.csv")}
seen = set()
for line in rows("bom.csv"):
    refs = line["Ref"].split()
    assert len(refs) == int(line["Qty"])
    assert line["LCSC"] in source or set(refs) <= {"J1", "J2", "J6"}
    for ref in refs:
        comp = parts[ref]
        assert ref not in seen
        seen.add(ref)
        assert comp.findtext("value") == line["Value"], ref
        assert comp.findtext("footprint") == line["Footprint"], ref
        assert (comp.findtext("fields/field[@name='LCSC']") or "") == line["LCSC"], ref
assert seen == set(parts) == {row["Ref"] for row in rows("placement.csv")}
for connector, side in [("J1", "L"), ("J2", "R")]:
    joints = [side + leg + "_" + joint for leg in "FMR" for joint in "CFT"]
    joints += [side + "_Y", side + "_P"]
    for row, name in enumerate(joints):
        assert [nets[connector, str(3 * row + i)] for i in [1, 2, 3]] == ["GND", "5V_SERVO", "S_" + name]
        res = "R" + str(row + (1 if side == "L" else 12))
        assert nets[res, "1"] == name and nets[res, "2"] == "S_" + name
assert [nets["U4", k] for k in ("1", "2", "3", "10", "23", "24")] == ["NC"] * 6
assert [nets["U1", k] for k in ("28", "29", "30")] == ["NC"] * 3
print(f"Matched {len(parts)} components, {len(nets)} pins, {len(set(nets.values()) - {'NC'})} named nets and 22 servo channels.")
named = {row["Net"]: set(row["Endpoints"].split()) for row in rows("netlist.csv")}
assert named == {n: {ref + "." + pin for (ref, pin), name in nets.items() if name == n}
                 for n in set(nets.values()) - {"NC"}}

# A0 is a non-charging fit study. Revisit these checks with the interlock design.
assert named["CHG_EN"] == {"U4.12", "R40.2"} and nets["R40", "1"] == "GND"
assert parts["R40"].findtext("value") == "5k1"
assert named["NTC"] == {"U4.4", "J6.3", "R38.1"} and nets["J6", "4"] == "GND"
assert [nets["J4", pin] for pin in ("1", "2")] == ["GND", "VBAT"]

# Compare channel order to the firmware contract separately from the CSV comparison.
tibias = ("LF_T", "LM_T", "LR_T", "RF_T", "RM_T", "RR_T")
for i, (pin, name) in enumerate(zip((4, 5, 6, 20, 21, 22), tibias)):
    assert nets["U1", str(pin)] == name
    assert [nets[f"R{44+i}", p] for p in ("1", "2")] == [name, "GND"]
pwm = [leg + "_" + joint for leg in ("LF", "LM", "LR", "RF", "RM", "RR")
       for joint in ("C", "F")] + ["L_Y", "L_P", "R_Y", "R_P"]
assert [nets["U2", str(i)] for i in (*range(6, 14), *range(15, 23))] == pwm
assert named["PWM_OE"] == {"U1.19", "U2.23", "R31.1"} and nets["R31", "2"] == "3V3_LOGIC"
assert named["USB_DM"] == {"U1.13", "R25.2"} and named["USB_DP"] == {"U1.14", "R26.2"}
assert named["USB_N"] == {"J3.A7", "J3.B7", "R25.1"}
assert named["USB_P"] == {"J3.A6", "J3.B6", "R26.1"}
assert named["BUCK_EN"] == {"R50.2", "R51.1", "U5.3"}
assert nets["R50", "1"] == "VBAT_SW" and nets["R51", "2"] == "GND"
assert named["COMP"] == {"U5.6", "C20.1", "C21.1"}
assert named["RC"] == {"C20.2", "R43.1"} and nets["R43", "2"] == "GND"
assert named["FB"] == {"U5.5", "R41.2", "R42.1"}
assert nets["R41", "1"] == "5V_SERVO" and nets["R42", "2"] == "GND"
for ref, value in {"R50":"100k", "R51":"22k", "R41":"52k3", "R42":"10k",
                   "R43":"37k4", "C19":"22n", "C20":"22n", "C21":"22p",
                   "C22":"470u 10V", "C23":"470u 10V", "C24":"22u",
                   "C25":"330u 6V3", "R31":"10k", "R25":"22", "R26":"22"}.items():
    assert parts[ref].findtext("value") == value, ref
