"""Fail on a stale, blank or incomplete manual. Run after manual.py (manual.sh does)."""

import csv
import json
import re
import sys
from pathlib import Path

from PIL import Image, ImageChops

root = Path(__file__).resolve().parents[1]
out = root / "track-a-cad/out/manual"
html = {n: (out / n).read_text() for n in ("index.html", "parts.html", "fit-check.html")}
errors = []
# The pictures come from the exported assembly; it must be newer than what defines it.
cad = (out.parent / "Crabby.glb").stat().st_mtime
errors += [
    f"{p}: changed after the CAD export, run scripts/check.sh"
    for p in ("config/crabby.json", "track-a-cad/assembly.py", "track-a-cad/recipes.py", "track-a-cad/keys.py")
    if (root / p).stat().st_mtime > cad
]
with (out.parent / "erp/BOM.csv").open() as f:
    for row in csv.DictReader(f):
        used = re.search(rf'<tr id="{row["ERP"]}"><td><img src="(img/[^"]+)"', html["parts.html"])
        if int(row["Qty"]) < 1 or not used:
            errors.append(f"{row['ERP']}: no quantity or no picture in parts.html")
frames = json.loads((root / "scripts/lego_frames.json").read_text())
for name in (f[0] for card in frames.values() for f in card):
    if f'src="img/{name}.png"' not in html["index.html"]:
        errors.append(f"frame {name} is not in the manual")
pictures = sorted({src for page in html.values() for src in re.findall(r'src="(img/[^"]+\.png)"', page)})
for src in pictures:
    path = out / src
    if not path.is_file():
        errors.append(f"{src}: missing")
        continue
    image = Image.open(path).convert("RGB")
    ink = ImageChops.difference(image, Image.new("RGB", image.size, "white")).convert("L")
    share = sum(ink.histogram()[25:]) / (image.width * image.height)
    if share < 0.004:
        errors.append(f"{src}: blank ({share:.2%} drawn)")
if not pictures:
    errors.append("no pictures referenced")
if errors:
    sys.exit("\n".join(["Manual gate failed:", *errors]))
print(f"Manual gate: {len(pictures)} pictures drawn from a current CAD, every ERP part pictured")
