"""Bundle the checked static prototype separately from the motor-fit experiments."""

import json, math, zipfile
from pathlib import Path
from types import SimpleNamespace
from keys import saddle_dims

cad = Path(__file__).resolve().parent
kit = cad / "out/P1S"
cfg = json.loads((cad.parent / "config/crabby.json").read_text())
l, a, b, d, s, asv, h, p = (
    SimpleNamespace(**cfg[k])
    for k in ("leg", "arm", "body", "board", "afrc", "arm_servo", "hardware", "print")
)
manifest = json.loads((kit / "manifest.json").read_text())
slices = json.loads((kit / "slices.json").read_text())
fixture = json.loads((kit / "fixture.json").read_text())
assert (
    not fixture["disconnected"]
    and not fixture["intersections"]
    and len(fixture["connected_soles"]) == 6
)
counts = fixture["hardware_counts"]
assert fixture["fasteners"] == sum(counts.values()) == 64
hardware = [
    dict(kind=kind, quantity=qty, diameter_mm=p.hardware[kind][0],
         length_mm=p.hardware[kind][1], max_head_diameter_mm=p.hardware[kind][2],
         max_head_height_mm=p.hardware[kind][3])
    for kind, qty in sorted(counts.items())
]
hardware.append(dict(kind="nut", quantity=counts["through"], diameter_mm=p.hardware["through"][0],
                     max_corners_mm=p.hardware["nut_d"], max_height_mm=p.hardware["nut_h"]))
assert all(not x["warning"] for x in slices)
paper = [
    '<svg xmlns="http://www.w3.org/2000/svg" width="210mm" height="297mm" viewBox="0 0 210 297"><rect width="210" height="297" fill="white"/>'
]


def title(y, text, size=3.6):
    paper.append(
        f'<text x="105" y="{y}" text-anchor="middle" fill="#163947" font-family="Helvetica,Arial,sans-serif" font-size="{size}">{text}</text>'
    )


title(12, "CRABBY    /    A4 alignment sheet", 6)
title(20, "Print at actual size. Verify the 50 mm line before assembly.")
title(
    32,
    "01     UNDERSIDE     /     Rails under the belly     /     Front at bottom",
    4.1,
)
for face, y in [(-1, 89), (1, 217)]:
    paper.append(
        f'<g transform="translate(105 {y}) scale({face} -1)" stroke-width=".28" stroke="#24495a" fill="none">'
    )

    def rect(cx, cy, w, d, r, fill="none"):
        paper.append(
            f'<rect x="{cx - w / 2}" y="{cy - d / 2}" width="{w}" height="{d}" rx="{r}" fill="{fill}"/>'
        )

    def circle(x, y, r):
        paper.append(f'<circle cx="{x}" cy="{y}" r="{r}"/>')

    rect(0, 0, b.x, b.y, b.corner, "#f3f5f6")
    if face > 0:
        rect(0, 0, b.frame_x, b.frame_y, b.frame_r)
        rect(0, cfg["pack"]["dy"], cfg["pack"]["x"], cfg["pack"]["y"], 1)
    for sx in (-1, 1):
        for sy in (-1, 1):
            circle(
                sx * (d.x / 2 - d.inset), d.dy + sy * (d.y / 2 - d.inset),
                p.column["bore"] / 2 if face < 0 else p.post_bore / 2,
            )
            if face > 0:
                circle(sx * p.guard_x, cfg["pack"]["dy"] + sy * p.guard_y, h.post_d / 2)
                if [sx, sy] == p.guard_key:  # keyed (fat) guard peg
                    circle(sx * p.guard_x, cfg["pack"]["dy"] + sy * p.guard_y, p.guard_key_peg_hole / 2)
        stations = [
            (
                sx * (l.front_x if q else l.mid),
                q * l.front_y,
                (0 if sx == 1 else 180) + sx * q * l.fan_deg,
                p.rail_lap if q else 0,
                q != 0,
                s,
            )
            for q in (-1, 0, 1)
        ]
        stations.append((sx * a.x, a.y, -90, 0, True, asv))
        for x, cy, angle, lap, raised, sv in stations:
            sv_off = sv.length / 2 - sv.offset_est
            paper.append(f'<g transform="translate({x} {cy}) rotate({angle})">')
            if face < 0:
                rect(-sv_off - lap / 2, 0, sv.ear_span + lap, h.rail_w, 1, "#eab08d")
            else:
                g = saddle_dims(sv, p, h.plug, h.wire_radius)
                q_ = 0 if raised is False or sv is asv else (1 if cy > 0 else -1)
                shelf = (p.label_h + 2.0) * (1 if x > 0 else -1) * (-q_ if q_ else 1)
                rect(-sv_off + (g.outer - g.lead_outer) / 2, shelf / 2, g.outer + g.lead_outer, g.width + abs(shelf), 0, "#aedbd0")
                if raised:
                    rect(0, 0, h.rail_w, h.rail_w, 1)
                for t in (-1, 1):
                    circle(-sv_off + t * sv.ear_pitch / 2, 0, p.pilot / 2)
            paper.append('<path d="M-2 0H2 M0 -2V2" stroke="#993916"/></g>')
    paper.append("</g>")
title(146, "Robot left is on the left. The nearer pair of bolt holes is at the front.")
title(155, "02     TOP     /     Saddles and risers     /     Front at bottom", 4.1)
title(162, "Crosses mark output axes. Small squares mark the six risers.")
title(
    273, "Robot left is now on the right. Align both views using the four deck bolts."
)
paper.append('<path d="M80 281v4m0 -2h50m0 -2v4" stroke="#153a46" stroke-width=".3"/>')
title(290, "50 mm")
(kit / "Alignment.svg").write_text("\n".join(paper + ["</svg>"]))
fit_count = sum(1 for r in manifest if r["plate"].startswith("00"))
# The moving cheeks and pivots (plates 10 and 11) are not part of the static rig.
selected = [r for r in slices if int(r["plate"][:2]) <= 9]
assert (
    len(selected) == len({r["plate"] for r in manifest if int(r["plate"][:2]) <= 9})
    and sum(r["parts"] for r in selected) == fixture["count"] + fit_count
)
physical = [r for r in manifest if 1 <= int(r["plate"][:2]) <= 9]
assert set(r["name"] for r in physical) == set(fixture["contacts"])
with zipfile.ZipFile(kit / "Crabby-P1S.zip", "w", zipfile.ZIP_DEFLATED) as z:
    for record in selected:
        file = record["plate"] + ".3mf"
        z.write(kit / "Projects" / file, f"Plates/{record['material']}-{file}")
    for file in ("Alignment.svg", "Fixed.glb", "Fixed.step", "Ballast_deck.png", "fixture.json"):
        z.write(kit / file, file)
    z.write(cad / "BUILD.md", "START-HERE.md")
    z.writestr("hardware.json", json.dumps(hardware, indent=2))
    z.writestr("slice-report.json", json.dumps(selected, indent=2))
    z.writestr("parts.json", json.dumps(physical, indent=2))
for material in sorted({r["material"] for r in selected}):
    rows = [r for r in selected if r["material"] == material]
    print(material, sum(r["seconds"] for r in rows), "s", round(sum(r["grams"] for r in rows), 1), "g")
