"""JLCPCB A4 top-side export and independent land alignment check."""
import csv
from math import cos, radians, sin
from pathlib import Path
import sys

here = Path(__file__).resolve().parent

# Key by exact catalog part. Degrees CCW, then translation in the Gerber
# frame (+Y up). Translations apply only at the listed native rotation.
# Keep KiCad's origin and the placement.csv mechanical contract untouched.
corrections = {
    # (code, ref): (native angle, JLC angle, dx, dy)
    ('C2913202', 'U1'): (0, 0, 0, -3.625),     # center of perimeter land rows
    ('C2071868', 'U6'): (0, 180, 0, 0),        # EasyEDA BR pin-1 orientation
    ('C55266', 'U9'): (0, 180, 0, 0),          # EasyEDA BR pin-1 orientation
    ('C55266', 'U10'): (90, 270, 0, 0),
    ('C189895', 'J8'): (0, 0, 0, .25),         # EasyEDA origin centers pads and tabs
    ('C7519', 'D4'): (180, 90, 0, 0),          # EasyEDA BL pin-1 orientation
    ('C5219223', 'U5'): (90, 90, -0.4625, 0),  # asymmetric RQQ origin
    ('C2150113', 'U7'): (270, 180, 0, 0),
    ('C5218924', 'U8'): (0, 180, 0, 0),
    ('C147767', 'C22'): (270, 90, 0, 0),
    ('C147767', 'C25'): (0, 180, 0, 0),
    ('C147767', 'C31'): (180, 0, 0, 0),
    ('C2863848', 'Q1'): (180, 90, .569, 0),    # EasyEDA origin sits off the body centre
    ('C165948', 'J3'): (180, 180, 0, -1.395),  # register both locating pegs
}


def placement(ref, code, x, y, angle):
    if (code, ref) in corrections:
        native, target, dx, dy = corrections[(code, ref)]
        if angle % 360 != native:
            raise ValueError(f'Review placement for {ref} {code}')
        return x + dx, y + dy, target
    return x, y, angle % 360


def check(cpl):
    import pcbnew as pcb

    board = pcb.LoadBoard(str(here / 'crabby.kicad_pcb'))
    origin = board.GetDesignSettings().GetAuxOrigin()
    footprints = {fp.GetReference(): fp for fp in board.GetFootprints()}
    with (here / 'bom.csv').open() as source:
        codes = {ref: row['LCSC'] for row in csv.DictReader(source)
                 if row['Process'] != 'Manual THT' for ref in row['Ref'].split()}
    with (here / 'jlc_anchors.csv').open() as source:
        anchors = {r['LCSC']: r['KiCad_pin:x_mm:y_down_mm'].split() for r in csv.DictReader(source)}
    assert set(anchors) == set(codes.values()) and {c for c, _ in corrections} <= anchors.keys()
    assert all(len(points) >= 2 for points in anchors.values())
    with Path(cpl).open() as source:
        items = list(csv.DictReader(source))
    assert len(items) == len(codes) == 122 and {i['Designator'] for i in items} == set(codes)
    def register(item, turn=0):
        """Project the supplier's points onto the lands. Returns their number."""
        ref = item['Designator']
        fp = footprints[ref]
        assert item['Layer'] == 'Top' and not fp.IsFlipped(), ref
        x, y, angle = (float(item[k]) for k in ('Mid X', 'Mid Y', 'Rotation'))
        assert 0 <= x <= 65 and 0 <= y <= 55 and angle in (0, 90, 180, 270), ref
        angle += turn
        c, s = cos(radians(angle)), sin(radians(angle))
        # Supplier coordinates are screen-style Y down. KiCad board Y also
        # increases downwards, while the assembly file measures Y upwards.
        for anchor in anchors[codes[ref]]:
            pin, a, b = anchor.split(':')
            u, v = float(a), float(b)
            point = origin + pcb.VECTOR2I_MM(x + c*u + s*v, -y - s*u + c*v)
            pads = [p for p in fp.Pads() if p.GetNumber() == pin]
            if not any(p.HitTest(point) for p in pads):
                raise ValueError(f'{ref} {pin} misses land at {pcb.ToMM(point)}')
        return len(anchors[codes[ref]])

    count = sum(register(item) for item in items)
    for item in items:  # the check itself has to notice every wrong rotation
        for turn in (90, 180, 270):
            try:
                register(item, turn)
            except ValueError:
                continue
            raise AssertionError(f"{item['Designator']} passes when turned by {turn} degrees")
    print(f'JLCPCB: {len(items)} placements, {len(anchors)} parts, {count} alignment points')


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Checks require Python assertions')
    check(sys.argv[1])
