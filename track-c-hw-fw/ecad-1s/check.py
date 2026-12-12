"""Cross-check A1 pin and purchasing tables against KiCad. Does not replace ERC or DRC."""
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
probes = {r["Ref"]:r["Net"] for r in rows("testpoints.csv")}
assert len(probes)==20 and set(parts) == seen | set(probes)
assert all(nets[r,"1"] == n for r,n in probes.items())
assert seen == {row["Ref"] for row in rows("placement.csv")}
for connector, side in [("J1", "L"), ("J2", "R")]:
    joints = [side + leg + "_" + joint for leg in "FMR" for joint in "CFT"]
    joints += [side + "_Y", side + "_P"]
    for row, name in enumerate(joints):
        assert [nets[connector, str(3 * row + i)] for i in [1, 2, 3]] == ["GND", "5V_SERVO", "S_" + name]
        res = "R" + str(row + (1 if side == "L" else 12))
        assert nets[res, "1"] == name and nets[res, "2"] == "S_" + name
assert [nets["U1", k] for k in ("28", "29", "30")] == ["NC"] * 3
print(f"Matched {len(parts)} components, {len(nets)} pins, {len(set(nets.values()) - {'NC'})} named nets and 22 servo channels.")
named = {row["Net"]: set(row["Endpoints"].split()) for row in rows("netlist.csv")}
assert named == {n: {ref + "." + pin for (ref, pin), name in nets.items() if name == n}
                 for n in set(nets.values()) - {"NC"}}

# Independently stated A1 power contract, including all charger NCs.
for ref, expected in {
    "U4": "VBUS ISET GND TERM NC NC NC NC NTC VBAT GND",
    "U5": "FB COMP GND LX 5V_SERVO BOOST_EN VBAT_SW BST LX GND VCC",
    "U7": "SLEW NC VBAT VBAT RUN GND BOOST_EN VBAT_SW VBAT_SW VBAT_SW VBAT",
    "U8": "GND RUN VBAT",
    "J4": "CELL_NEG VBAT",
    "U9": "NC CHG_GATE DSG_GATE CELL_NEG BAT_FILT PACK_SENSE",
    "C28": "BAT_FILT CELL_NEG",
    "R51": "VBAT BAT_FILT",
    "R52": "PACK_SENSE GND",
    "J6": "SW SW_FEED NTC GND",
    "Q1": "SW GND NTC",
    "L2": "VBAT_SW LX",
    "R35": "VBAT SW_FEED",
    "R39": "SW RUN",
    "R40": "RUN GND",
    "R50": "VBAT_SW BOOST_EN",
    "C15": "BST LX",
    "C16": "VCC GND",
}.items():
    assert [nets[ref, str(i+1)] for i in range(len(expected.split()))] == expected.split(), ref
assert named["NTC"] == {"U4.9", "J6.3", "R38.1", "Q1.3", "TP8.1"}
assert named["TERM"] == {"U4.4", "R37.1"}
assert named["ISET"] == {"U4.2", "R36.1"}
assert all(nets["R"+str(i),"2"]=="GND" for i in (34,36,37,38))
assert named["LX"] == {"U5.4","U5.9","C15.2","L2.2"}

# Compare channel order to the firmware contract separately from the CSV comparison.
tibias = ("LF_T", "LM_T", "LR_T", "RF_T", "RM_T", "RR_T")
for i, (pin, name) in enumerate(zip((4, 5, 6, 20, 21, 22), tibias)):
    assert nets["U1", str(pin)] == name
    assert [nets[f"R{44+i}", p] for p in ("1", "2")] == [name, "GND"]
pwm = [leg + "_" + joint for leg in ("LF", "LM", "LR", "RF", "RM", "RR")
       for joint in ("C", "F")] + ["L_Y", "L_P", "R_Y", "R_P"]
assert [nets["U2", str(i)] for i in (*range(6, 14), *range(15, 23))] == pwm
assert named["PWM_OE"] == {"U1.19", "U2.23", "R31.1", "TP20.1"} and nets["R31", "2"] == "3V3_LOGIC"
assert named["USB_DM"] == {"U1.13", "R25.2"} and named["USB_DP"] == {"U1.14", "R26.2"}
assert named["USB_N"] == {"J3.A7", "J3.B7", "R25.1"}
assert named["USB_P"] == {"J3.A6", "J3.B6", "R26.1"}
assert named["COMP"] == {"U5.2", "C20.1", "C21.1"} and nets["C21","2"] == "GND"
assert named["RC"] == {"C20.2", "R43.1"} and nets["R43", "2"] == "GND"
assert named["FB"] == {"U5.1", "R41.2", "R42.1"}
assert nets["R41", "1"] == "5V_SERVO" and nets["R42", "2"] == "GND"
for ref, value in {"R36":"5k1", "R37":"2k", "R38":"237k", "R41":"73k2", "R42":"10k",
                   "R43":"100k", "C12":"10n", "C20":"3n3", "C21":"47p", "C16":"4u7",
                   "C22":"330u 6V3", "C25":"330u 6V3", "L2":"1uH 13A",
                   "R31":"10k", "R25":"22", "R26":"22"}.items():
    assert parts[ref].findtext("value") == value, ref

assert [nets["Q2",str(k)] for k in range(1,11)] == [
    "FET_S1","FET_S1","DSG_GATE","FET_S1","FET_S1",
    "GND","GND","CHG_GATE","GND","GND"]
assert named["CELL_NEG"] == {"J4.1","U9.4","C28.2","R53.1"}
assert named["FET_S1"] == {"R53.2","Q2.1","Q2.2","Q2.4","Q2.5"}
assert parts["R53"].findtext("value") == "5m 1% 1W"
assert named["UART_RX"] == {"U1.36","TP2.1"} and named["UART_TX"] == {"U1.37","TP3.1"}
