"""Cross-check A4 pin and purchasing tables against KiCad. Does not replace ERC or DRC."""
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
source = {row["code"] for row in rows("../../docs/parts.csv")} | {row["LCSC Part Number"] for row in rows("tht-order.csv")}
seen = set()
for line in rows("bom.csv"):
    refs = line["Ref"].split()
    assert len(refs) == int(line["Qty"])
    assert line["LCSC"] in source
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

# Independently stated A4 power and sensor contract.
for ref, expected in {
    "U4": "NTC VBAT VBAT SW GND CHG_OUT USB_PG_N GND CHG_N CHG_OUT CHG_OUT ILIM VBUS TMR NC ISET GND",
    "U5": "FB COMP GND LX 5V_SERVO BOOST_EN VBAT_SW BST LX GND VCC",
    "U6": "FB_3V3 HOLD HOLD GND SW_3V3 BST_3V3",
    "U7": "SLEW NC VBAT VBAT RUN GND BOOST_EN VBAT_SW VBAT_SW VBAT_SW VBAT",
    "U8": "GND RUN VBAT",
    "U9": "CHG_OUT GND USB_EN NC ILIM_USB HOLD",
    "U10": "5V_SERVO GND 5V_SERVO NC ILIM_HEAD HEAD_SW",
    "D4": "USB_P GND USB_N USB_N VBUS USB_P",
    "J4": "CELL_NEG VBAT_IN",
    "F1": "VBAT_IN VBAT",
    "U11": "NC CHG_GATE DSG_GATE CELL_NEG BAT_FILT PACK_SENSE",
    "Q1": "CHG_GATE FET_MID FET_MID DSG_GATE CELL_NEG CELL_NEG GND GND",
    "R62": "VBAT BAT_FILT",
    "R63": "PACK_SENSE GND",
    "R64": "FET_MID CELL_NEG",
    "C34": "BAT_FILT CELL_NEG",
    "J6": "SW SW_FEED NTC GND",
    "J5": "GND 3V3_LOGIC SCL SDA GND",
    "J7": "GND 3V3_LOGIC TOF_SCL TOF_SDA TOF_INT TOF_LPN GND",
    "J8": "GND HEAD_5V HEAD_TX HEAD_RX GND",
    "D1": "5V_SERVO GND",
    "D2": "HOLD 5V_SERVO",
    "D5": "VBAT GND",
    "D6": "HEAD_5V HEAD_SW",
    "C31": "VBAT GND",
    "L2": "VBAT_SW LX",
    "L3": "SW_3V3 3V3_LOGIC",
    "R35": "VBAT SW_FEED",
    "R39": "SW RUN",
    "R40": "RUN GND",
    "R50": "VBAT_SW BOOST_EN",
    "R51": "TOF_SDA 3V3_LOGIC",
    "R52": "TOF_SCL 3V3_LOGIC",
    "R53": "3V3_LOGIC FB_3V3",
    "R54": "FB_3V3 GND",
    "R55": "ILIM_USB GND",
    "R56": "USB_EN GND",
    "R57": "VBUS USB_EN",
    "R58": "ILIM_HEAD GND",
    "R60": "HEAD_TXD HEAD_TX",
    "R61": "HEAD_RXD HEAD_RX",
    "C15": "BST LX",
    "C16": "VCC GND",
    "C30": "BST_3V3 SW_3V3",
    "C32": "5V_SERVO GND",
    "C33": "HEAD_5V GND",
}.items():
    pins = [str(i+1) for i in range(len(expected.split()))]
    if ref in ("J5", "J7", "J8"):
        pins[-1] = "MP"
    assert [nets[ref, p] for p in pins] == expected.split(), ref
assert named["NTC"] == {"U4.1", "J6.3", "TP8.1"}
assert named["ILIM"] == {"U4.12", "R37.1"}
assert named["ISET"] == {"U4.16", "R36.1"}
assert named["TMR"] == {"U4.14", "R38.1"}
assert named["FB_3V3"] == {"U6.1", "R53.2", "R54.1"}
assert named["BST_3V3"] == {"U6.6", "C30.1"}
assert named["SW_3V3"] == {"U6.5", "C30.2", "L3.1"}
# Head plug: switched and limited 5 V, UART on IO41 (out) and IO42 (in). The boot console stays on TP2/TP3.
assert named["HEAD_SW"] == {"U10.6", "D6.2"} and named["HEAD_5V"] == {"D6.1", "C33.1", "J8.2"}
assert named["HEAD_TXD"] == {"U1.34", "R60.1"} and named["HEAD_RXD"] == {"U1.35", "R61.1"}
assert named["ILIM_HEAD"] == {"U10.5", "R58.1"}
assert named["ILIM_USB"] == {"U9.5", "R55.1"}
assert named["CHG_OUT"] == {"U4.6", "U4.10", "U4.11", "C28.1", "U9.1"}
assert named["HOLD"] == {"C25.1", "C26.1", "D2.1", "TP15.1", "U6.2", "U6.3", "U9.6"}
# EN tolerates 7 V. Half of VBUS stays below it through a hot-plug overshoot.
assert named["USB_EN"] == {"U9.3", "R56.1", "R57.2"}
# Open-drain charger status. Firmware must enable the internal pull-ups.
assert named["USB_PG_N"] == {"U4.7", "U1.7"} and named["CHG_N"] == {"U4.9", "U1.23"}
# U6 needs 2 x 22 uF at its output, U1 needs 22 uF. C2 does both.
assert nets["C2", "1"] == nets["C27", "1"] == "3V3_LOGIC"
assert all(nets["R"+str(i),"2"]=="GND" for i in (33,34,36,37,38,54,55,56))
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
assert named["USB_N"] == {"J3.A7", "J3.B7", "D4.3", "D4.4", "R25.1"}
assert named["USB_P"] == {"J3.A6", "J3.B6", "D4.1", "D4.6", "R26.1"}
assert named["COMP"] == {"U5.2", "C20.1", "C21.1"} and nets["C21","2"] == "GND"
assert named["RC"] == {"C20.2", "R43.1"} and nets["R43", "2"] == "GND"
assert named["FB"] == {"U5.1", "R41.2", "R42.1"}
assert nets["R41", "1"] == "5V_SERVO" and nets["R42", "2"] == "GND"
assert [nets["U1", str(p)] for p in (8, 9, 10, 11)] == ["TOF_INT", "TOF_LPN", "TOF_SDA", "TOF_SCL"]
for ref, value in {"R33":"22k", "R35":"2k", "R36":"2k", "R37":"2k", "R38":"68k",
                   "R41":"73k2", "R42":"10k", "R43":"100k", "R51":"4k7", "R52":"4k7",
                   "R53":"47k", "R54":"15k", "R55":"33k", "R58":"33k", "R60":"470", "R61":"470", "R56":"100k", "R57":"100k",
                   "C10":"10u", "C12":"10n", "C20":"3n3",
                   "C21":"47p", "C16":"4u7", "C22":"220u 10V", "C25":"220u 10V", "C31":"220u 10V",
                   "C26":"10u", "C2":"22u", "C27":"22u", "C28":"10u", "C30":"100n", "L2":"1uH 13A",
                   "L3":"4u7 2.5A", "F1":"S1206-FA-8.0A", "D1":"SMAJ6.0A",
                   "D2":"SS54", "D5":"SS54", "D6":"SS54", "D4":"USBLC6-2SC6", "U6":"AP63200WU-7", "U9":"TPS2553DBVR", "U10":"TPS2553DBVR", "J8":"SM04B-GHS-TB",
                   "C32":"100n", "C33":"22u",
                   "U11":"BQ29700DSER", "Q1":"CSD87313DMS", "R62":"330", "R63":"2k2", "R64":"2k2", "C34":"100n",
                   "R31":"10k", "R25":"22", "R26":"22"}.items():
    assert parts[ref].findtext("value") == value, ref

# Cell protection in the pack return. J4.1 must reach system ground only through both FETs of Q1.
assert named["CELL_NEG"] == {"J4.1", "Q1.5", "Q1.6", "U11.4", "C34.2", "R64.2"}
assert named["FET_MID"] == {"Q1.2", "Q1.3", "R64.1"}
assert named["CHG_GATE"] == {"U11.2", "Q1.1"} and named["DSG_GATE"] == {"U11.3", "Q1.4"}
assert named["BAT_FILT"] == {"U11.5", "C34.1", "R62.2"} and named["PACK_SENSE"] == {"U11.6", "R63.1"}
assert not {"Q2","C29","D3"}.intersection(parts)
assert not {"TERM","FET_S1"}.intersection(named)
assert named["UART_RX"] == {"U1.36","TP2.1"} and named["UART_TX"] == {"U1.37","TP3.1"}
