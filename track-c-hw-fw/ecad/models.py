"""Generate nominal, unfilleted ECAD fit envelopes from the assembly config.

Run with the project virtualenv. These STEP files represent occupied space,
not supplier geometry, pads, or mating clearances. Coordinates are mm.
"""
import csv
import json
from pathlib import Path
import re
import tempfile

import cadquery as cq

here = Path(__file__).resolve().parent
config = json.loads((here.parents[1] / "config/crabby.json").read_text())
board = config["board"]
pack = config["pack"]
out = here / "CRABBY.3dshapes"
out.mkdir(exist_ok=True)


def body(x, y, z):
    return cq.Workplane().box(x, y, z, centered=(True, True, False)).val()


def save(name, shape):
    assert shape.isValid(), name
    with tempfile.TemporaryDirectory() as work:
        path = Path(work) / "envelope.step"
        cq.exporters.export(shape, str(path))
        data = path.read_text()
    # Keep exported paths and timestamps out of the design source.
    data = re.sub(r"FILE_NAME\(.*?\);", "FILE_NAME('Envelope','',(''),(''),'','','');",
                  data, count=1, flags=re.S)
    (out / f"{name}_envelope.step").write_text(data)


for ref in ("U4", "U5", "L1", "L2", "J3", "J4"):
    part = body(*config["envelopes"][ref])
    if ref == "J4":  # Origin at pin 1, body centered between pins
        with (here / "placement.csv").open() as stream:
            pin_x = next(float(row[1]) for row in csv.reader(stream) if row[0] == ref)
        part = part.translate((board["xt_x"] - pin_x, 0, 0))
    save(ref, part)

pitch = board["pitch"]
strip = body(3 * pitch, 11 * pitch, board["strip_h"])
tail = board["height"] + pack["tail_max"]
pin = body(board["pin"], board["pin"], board["pin_h"] + tail)
pins = [pin.translate((i * pitch, j * pitch, -tail))
        for i in range(-1, 2) for j in range(-5, 6)]
save("Servo", strip.fuse(*pins))
