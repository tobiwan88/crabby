"""Poka-yoke geometry shared by assembly.py, harness.py and kit.py. Millimetres.

saddle_dims(): servo saddle footprint, ear fences and the plug-sized lead tunnel.
label(): debossed stroke text (no fonts) and a lead-direction arrow.
"""

import math
from types import SimpleNamespace


def saddle_dims(sv, pr, plug, wire_r=0.85):
    """Saddle numbers in the saddle frame (servo body centre at x=0, bottom z=0, lead end at -x)."""
    sv = sv if isinstance(sv, SimpleNamespace) else SimpleNamespace(**sv)
    pr = pr if isinstance(pr, SimpleNamespace) else SimpleNamespace(**pr)
    # The inner pillar face keeps the original body clearance; the ear pitch and body
    # length are datasheet values, so the inboard pilot wall cannot grow.
    inner = sv.ear_pitch / 2 - pr.ear_land / 2
    fence_in = sv.ear_span / 2 + pr.ear_gap
    outer = max(sv.ear_pitch / 2 + pr.pilot / 2 + pr.ear_wall, fence_in + pr.ear_fence_w)
    # Lead end has no fence: its pillar stops at the wall rule (still past the ear tip), which
    # keeps the lead exit where the harness can turn it up beside the pack.
    lead_outer = max(sv.ear_pitch / 2 + pr.pilot / 2 + pr.ear_wall, sv.ear_span / 2)
    tw = plug[0] + 2 * pr.plug_clear  # tunnel width, the plug passes flat
    width = max(sv.width, tw + 2 * pr.tunnel_wall)
    apex = sv.seat_z - pr.pilot_depth - 0.6  # 0.6 mm of plastic under every pilot tip
    rise = tw / 2 * math.tan(math.radians(pr.tunnel_roof_deg))
    roof = apex - rise
    bottom = roof - (plug[1] + 2 * pr.plug_clear)
    lead_z = sv.seat_z - pr.tunnel_drop
    half_at_lead = (apex - lead_z) / math.tan(math.radians(pr.tunnel_roof_deg))
    return SimpleNamespace(
        inner=inner,
        outer=outer,
        lead_outer=lead_outer,
        fence_in=fence_in,
        width=width,
        tw=tw,
        apex=apex,
        roof=roof,
        bottom=bottom,
        lead_z=lead_z,
        inner_wall=sv.ear_pitch / 2 - pr.pilot / 2 - inner,
        outer_wall=lead_outer - sv.ear_pitch / 2 - pr.pilot / 2,
        side_wall=(width - tw) / 2,
        wire_ok=bottom + wire_r <= lead_z and half_at_lead >= wire_r,
        body_gap=inner - sv.length / 2,
    )


# Stroke glyphs on a 2 x 4 grid (x right, y up). Each stroke becomes a square-capped bar.
STROKES = {
    "L": [((0, 4), (0, 0)), ((0, 0), (2, 0))],
    "R": [((0, 0), (0, 4)), ((0, 4), (2, 4)), ((2, 4), (2, 2)), ((2, 2), (0, 2)), ((0.7, 2), (2, 0))],
    "A": [((0, 0), (0, 4)), ((0, 4), (2, 4)), ((2, 4), (2, 0)), ((0, 2), (2, 2))],
    "H": [((0, 0), (0, 4)), ((2, 0), (2, 4)), ((0, 2), (2, 2))],
    "K": [((0, 0), (0, 4)), ((0, 2), (2, 4)), ((0, 2), (2, 0))],
    "1": [((1, 0), (1, 4)), ((0.2, 3.2), (1, 4))],
    "2": [((0, 4), (2, 4)), ((2, 4), (2, 2)), ((2, 2), (0, 2)), ((0, 2), (0, 0)), ((0, 0), (2, 0))],
    "3": [((0, 4), (2, 4)), ((2, 4), (2, 0)), ((2, 0), (0, 0)), ((0.7, 2), (2, 2))],
    "+": [((0, 2), (2, 2)), ((1, 1), (1, 3))],
    "-": [((0, 2), (2, 2))],
    " ": [],
}


def text_segments(text, height, stroke):
    """Segments for text centred on the origin (baseline along +x). Returns (segments, width)."""
    unit = (height - stroke) / 4
    gap = max(0.6, stroke)
    advance = 2 * unit + stroke + gap
    width = len(text) * advance - gap
    segs = []
    for i, ch in enumerate(text):
        ox = -width / 2 + stroke / 2 + i * advance
        for (x0, y0), (x1, y1) in STROKES[ch]:
            segs.append(((ox + x0 * unit, (y0 - 2) * unit), (ox + x1 * unit, (y1 - 2) * unit)))
    return segs, width


def arrow_segments(length, head):
    """Arrow centred on the origin, pointing +x."""
    tip = (length / 2, 0)
    return [((-length / 2, 0), tip), (tip, (length / 2 - head, head)), (tip, (length / 2 - head, -head))]


def transform(segs, dx=0, dy=0, angle=0):
    import math as m

    c, s_ = m.cos(m.radians(angle)), m.sin(m.radians(angle))
    return [
        tuple((x * c - y * s_ + dx, x * s_ + y * c + dy) for x, y in seg) for seg in segs
    ]


def bars(segs, stroke, z0, z1):
    """Square-capped bars for the segments between z0 and z1, fused into one solid."""
    import cadquery as cq

    solids = []
    for (x0, y0), (x1, y1) in segs:
        length = math.hypot(x1 - x0, y1 - y0)
        angle = math.degrees(math.atan2(y1 - y0, x1 - x0))
        bar = cq.Solid.makeBox(length + stroke, stroke, z1 - z0, cq.Vector(-(length + stroke) / 2, -stroke / 2, z0))
        solids.append(bar.rotate((0, 0, 0), (0, 0, 1), angle).translate(((x0 + x1) / 2, (y0 + y1) / 2, 0)))
    out = solids[0]
    if len(solids) > 1:
        out = out.fuse(*solids[1:]).clean()
    return out
