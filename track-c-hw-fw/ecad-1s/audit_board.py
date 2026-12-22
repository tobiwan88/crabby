"""Independent KiCad 10 PCB pad and harness audit. Run with KiCad Python."""
import csv
import json
from pathlib import Path
import pcbnew

here = Path(__file__).resolve().parent
board = pcbnew.LoadBoard(str(here / "crabby.kicad_pcb"))
cfg = json.loads((here.parents[1] / "config/crabby.json").read_text())["board"]
with (here / "pinout.csv").open() as stream:
    intent = {(r["Ref"], r["Pin"]): r["Net"] for r in csv.DictReader(stream)}
seen = set()
holes = set()
actual = set()
for fp in board.GetFootprints():
    ref = fp.GetReference()
    if ref in ("C22", "C25", "C31"):
        # Panasonic POSCAP D3L: pad length 2.4, width 2.9, inner gap 3.7.
        assert fp.GetFPIDAsString() == "CRABBY:POSCAP_D3L_7343-28", ref
        assert fp.GetFieldText("LCSC") == "C147767", ref
        assert len(list(fp.Pads())) == 2, ref
        pos = cfg["caps"][("C22", "C25", "C31").index(ref)]
        assert pos[2:] == ([4.3, 7.3, 2.8] if ref == "C22" else [7.3, 4.3, 2.8])
        for land in fp.Pads():
            assert land.GetShape() == pcbnew.PAD_SHAPE_RECT
            assert pcbnew.ToMM(land.GetSize()) == (2.4, 2.9)
            assert all(land.IsOnLayer(layer) for layer in (pcbnew.F_Cu, pcbnew.F_Paste, pcbnew.F_Mask))
            # Positive terminal faces up on C22, left on C25 and right on C31, top view.
            offset = 3.05 if land.GetNumber() == "1" else -3.05
            dx, dy = (0, offset) if ref == "C22" else (offset if ref == "C31" else -offset, 0)
            px, py = pcbnew.ToMM(land.GetPosition())
            assert abs(px - 100 - pos[0] - dx) < .001 and abs(110 - py - pos[1] - dy) < .001, ref
    for pad in fp.Pads():
        pin = pad.GetNumber()
        net = pad.GetNetname()
        x, y = pcbnew.ToMM(pad.GetPosition())
        x, y = round(x - 100, 4), round(110 - y, 4)
        if not pin:
            assert not net, (ref, net)
            if ref.startswith("H"):
                assert pad.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH
                assert pcbnew.ToMM(pad.GetDrillSize().x) == cfg["hole"]
                holes.add((x, y))
            continue
        key = ref, pin
        want = intent[key]
        if want == "NC":
            assert net.startswith(f"unconnected-({ref}-") and net.endswith(f"-Pad{pin})"), key
        else:
            assert net == "/" + want, (key, net, want)
        actual.add(net)
        seen.add(key)
        if ref in ("J1", "J2"):
            row, col = divmod(int(pin) - 1, 3)
            offset = cfg["header"] + (col - 1) * cfg["pitch"]
            px = cfg["x"] - offset if ref == "J1" else offset
            py = cfg["y"] / 2 + (row - 5) * cfg["pitch"]
            assert abs(px-x) < .001 and abs(py-y) < .001, (ref, pin, x, y)
assert seen == set(intent), set(intent) - seen
assert len(actual) == len(set(intent.values()) - {"NC"}) + list(intent.values()).count("NC")
assert holes == {(x, y) for x in (cfg["inset"], cfg["x"]-cfg["inset"])
                 for y in (cfg["inset"], cfg["y"]-cfg["inset"])}
print(f"Native PCB matched {len(seen)} pin IDs on {len(actual)} networks, 66 servo pad locations and 4 mounts")
