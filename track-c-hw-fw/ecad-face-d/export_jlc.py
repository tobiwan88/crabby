"""Check Crabby Faceboard Rev D and write manufacturing/JLCPCB-FACE-D-HOLD.

Run with KiCad's Python (it needs pcbnew):
    $KICAD_PY export_jlc.py

Steps: ERC and DRC (0 violations, 0 unconnected, 0 parity), Gerbers and
Excellon drills, BOM.csv, CPL.csv and SHA256SUMS.

CPL convention (same as the kicad-jlcpcb-tools plugin):
- Mid X / Mid Y are footprint origins in the board frame. The origin is the
  lower-left corner (the aux origin), +X right, +Y up. Both sides are
  measured from the top view, so bottom X is not mirrored.
- Top rotation is CCW from the top view.
- Bottom rotation is CCW from the bottom view, with the board flipped
  about its vertical (Y) axis.

Every rotation comes from EasyEDA pad anchors (jlc_anchors.csv). Each anchor
must land inside the KiCad pad with the same number, and exactly one angle
in {0, 90, 180, 270} may pass. One LCSC code must also get the same offset
from the KiCad angle on the top and bottom sides. The JLCPCB DFM placement
preview still has to be checked before ordering.
"""
import csv
import hashlib
import re
import xml.etree.ElementTree as ET
from collections import Counter
from math import cos, hypot, radians, sin
from pathlib import Path
import shutil
import subprocess
import tempfile
import zipfile

import pcbnew as P

here = Path(__file__).resolve().parent
repo = here.parents[1]
out = repo / 'manufacturing/JLCPCB-FACE-D-HOLD'
CLI = shutil.which('kicad-cli') or '/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli'
BOARD, SCH = 'crabby-face.kicad_pcb', 'crabby-face.kicad_sch'
LAYERS = ('F.Cu,In1.Cu,In2.Cu,B.Cu,F.Mask,B.Mask,F.Silkscreen,B.Silkscreen,'
          'F.Paste,B.Paste,Edge.Cuts')
GERBER_EXT = ['gtl', 'g1', 'g2', 'gbl', 'gts', 'gbs', 'gto', 'gbo', 'gtp', 'gbp', 'gm1']
W, H = 36.0, 24.0
if not __debug__:
    raise RuntimeError('Checks require Python assertions')


def run(*args):
    subprocess.run([str(a) for a in args], cwd=here, check=True)


def rows(path):
    with Path(path).open(newline='', encoding='utf-8-sig') as f:
        return list(csv.DictReader(f))


def write(path, fields, data):
    with Path(path).open('w', newline='') as f:
        w = csv.writer(f, lineterminator='\n')
        w.writerow(fields)
        w.writerows(data)


def checks():
    run(CLI, 'sch', 'erc', '--severity-all', '--exit-code-violations', '-o', 'erc.rpt', SCH)
    run(CLI, 'pcb', 'drc', '--schematic-parity', '--severity-all', '--all-track-errors',
        '--exit-code-violations', '-o', 'drc.rpt', BOARD)
    drc = (here / 'drc.rpt').read_text()
    for line in ('Found 0 DRC violations', 'Found 0 unconnected pads',
                 'Found 0 Footprint errors'):
        assert line in drc, line
    assert '** ERC messages: 0' in (here / 'erc.rpt').read_text()


def fitted_parts():
    """Map each JLC-placed ref to (LCSC, value, footprint, side) from bom.csv."""
    parts = {}
    for g in rows(here / 'bom.csv'):
        if not g['LCSC']:
            continue
        refs = g['Ref'].split()
        assert len(refs) == int(g['Qty'])
        side = 'Top' if g['Process'].startswith('Front') else 'Bottom'
        assert g['Process'].startswith(('Front SMT', 'Back SMT')), g['Process']
        for r in refs:
            assert r not in parts
            parts[r] = (g['LCSC'], g['Value'], g['Footprint'], g['MPN'], side)
    # Refuse stale purchasing tables even when the footprint and rotation still fit.
    with tempfile.TemporaryDirectory() as tmp:
        xml = Path(tmp) / 'net.xml'
        run(CLI, 'sch', 'export', 'netlist', '--format', 'kicadxml', '-o', xml, SCH)
        native = {}
        root = ET.parse(xml)
        nets = {(node.get('ref'), node.get('pin')): net.get('name')
                for net in root.findall('nets/net') for node in net.findall('node')}
        for comp in root.findall('./components/comp'):
            ref = comp.get('ref')
            if ref.startswith('TP'):
                continue
            fields = {f.get('name'): f.text for f in comp.findall('fields/field')}
            process = fields['Process']
            if ref in ('J2', 'R14'):
                assert not fields.get('LCSC')
                continue
            assert process.startswith(('Front SMT', 'Back SMT')), ref
            native[ref] = (fields['LCSC'], comp.findtext('value'),
                           comp.findtext('footprint').split(':')[-1], fields['MPN'],
                           'Top' if process.startswith('Front') else 'Bottom')
    assert native == parts, 'Regenerate bom.csv from the schematic'

    # The same LCSC code can be used on both sides. Count combined demand.
    demand = Counter(item[0] for item in parts.values())
    checked = set()
    for row in rows(here / 'availability.csv'):
        code = row['LCSC']
        refs = row['References'].split()
        assert len(refs) == int(row['Qty_per_board'])
        for ref in refs:
            assert ref not in checked and (code, row['MPN']) == (parts[ref][0], parts[ref][3]), ref
            checked.add(ref)
        assert row['SMT_service'] in ('Standard Only', 'Economic and Standard'), code
        assert row['Status'] == 'InStock' and int(row['JLC_stock_snapshot']) >= 2 * demand[code], code
    assert checked == set(parts), 'Refresh availability.csv'
    return parts, nets


def lands(fp, origin, x, y, angle, side, anchors):
    """True if every EasyEDA anchor at (x, y, angle) lands in its KiCad pad."""
    c, s = cos(radians(angle)), sin(radians(angle))
    k = 1 if side == 'Top' else -1       # the bottom view mirrors X
    for pin, u, v in anchors:
        point = origin + P.VECTOR2I_MM(x + k * (c * u + s * v), -y - s * u + c * v)
        pads = [p for p in fp.Pads() if p.GetNumber() == pin]
        if not pads or not any(p.HitTest(point) for p in pads):
            return False
    return True


def placements(parts, nets):
    board = P.LoadBoard(str(here / BOARD))
    origin = board.GetDesignSettings().GetAuxOrigin()
    fps = {f.GetReference(): f for f in board.GetFootprints()}
    # Reference the supplier pin table independently of the generated symbol.
    expected = ("GND C2P C2N C1P C1N 3V6 NC GND 3V0 GND 3V0 GND GND OLED_RES "
                "GND GND GND SCL_O SDA_O SDA_O GND GND GND GND GND IREF VCOMH "
                "VCC_OLED GND GND").split()
    tail = sorted(fps["J2"].Pads(), key=lambda pad: int(pad.GetNumber()))
    assert len(tail) == len(expected) == 30
    for i, (pad, signal) in enumerate(zip(tail, expected)):
        assert pad.GetNumber() == str(i+1)
        net = pad.GetNetname()
        assert net.startswith("unconnected-") if signal == "NC" else net == "/" + signal
        x, y = P.ToMM(pad.GetPosition() - origin)
        assert abs(x - (7.85 + .7*i)) < 1e-5 and abs(y + 2.10) < 1e-5
        assert pad.IsOnLayer(P.F_Cu) and not pad.IsOnLayer(P.F_Paste)
    assert fps["R14"].IsDNP()
    assert {pad.GetNetname() for pad in fps["R14"].Pads()} == {"/IREF", "/GND"}
    assert len(parts) == 42 and not {"R14", "J2"}.intersection(parts)
    seen = set()
    for ref, fp in fps.items():
        for pad in fp.Pads():
            if pad.GetNumber():
                key = ref, pad.GetNumber()
                assert nets[key] == pad.GetNetname(), (key, nets[key], pad.GetNetname())
                seen.add(key)
    assert seen == set(nets), seen ^ set(nets)
    # DRC permits same-net via-in-pad. FACE is quoted without filled vias.
    # Screen both sides against conservative pad bounds, including the FPC.
    lands_on_board = [p.GetBoundingBox() for f in fps.values() for p in f.Pads()
                      if p.GetNumber() and p.GetAttribute() == P.PAD_ATTRIB_SMD]
    vias = [v for v in board.GetTracks() if v.GetClass() == 'PCB_VIA']
    def drill_gap(v, box):
        x, y = v.GetPosition()
        return hypot(max(0, box.GetLeft() - x, x - box.GetRight()),
                     max(0, box.GetTop() - y, y - box.GetBottom())) - v.GetDrillValue() / 2
    gap = min(drill_gap(v, box) for v in vias for box in lands_on_board) / 1e6
    assert gap >= 0.25, f'Via drill near exposed land: {gap:.4f} mm'
    print(f'{len(vias)} vias, minimum drill-to-SMD bounding box gap {gap:.3f} mm')
    anchors = {}
    for r in rows(here / 'jlc_anchors.csv'):
        anchors[r['LCSC']] = [(p, float(a), float(b)) for p, a, b in
                              (t.split(':') for t in r['KiCad_pin:x_mm:y_down_mm'].split())]
    assert set(anchors) == {v[0] for v in parts.values()}
    # The board and the BOM must list the same JLC-placed parts.
    placed = {r for r, f in fps.items()
              if not f.IsExcludedFromBOM() and not f.IsExcludedFromPosFiles()
              and not (r.startswith(('TP', 'H')))}
    assert placed == set(parts), placed ^ set(parts)
    cpl, offsets, points = [], {}, 0
    for ref in sorted(parts, key=lambda r: (r.rstrip('0123456789'), int(r.lstrip('ABCDEFGHIJKLMNOPQRSTUVWXYZ')))):
        code, _, _, _, side = parts[ref]
        fp = fps[ref]
        assert fp.IsFlipped() == (side == 'Bottom'), ref
        pos = fp.GetPosition() - origin
        x, y = P.ToMM(pos.x), -P.ToMM(pos.y)
        assert 0 < x < W and 0 < y < H, ref
        good = [a for a in (0, 90, 180, 270) if lands(fp, origin, x, y, a, side, anchors[code])]
        assert len(good) == 1, (ref, good)
        angle = good[0]
        theta = round(fp.GetOrientationDegrees()) % 360
        base = theta if side == 'Top' else (180 - theta) % 360
        offsets.setdefault(code, set()).add((angle - base) % 360)
        points += len(anchors[code])
        cpl.append([ref, f'{x:.4f}', f'{y:.4f}', str(angle), side])
    for code, off in offsets.items():
        assert len(off) == 1, (code, off)  # the same correction on both sides
    print(f'CPL: {len(cpl)} placements '
          f'({sum(r[4] == "Top" for r in cpl)} top, {sum(r[4] == "Bottom" for r in cpl)} bottom), '
          f'{points} anchor points verified')
    print('JLC corrections vs KiCad angle:', {c: o.pop() for c, o in sorted(offsets.items())})
    return cpl


def gerbers(tmp, parts):
    fab = tmp / 'layers'
    fab.mkdir()
    run(CLI, 'pcb', 'export', 'gerbers', '--use-drill-file-origin', '--check-zones',
        '-l', LAYERS, '-o', str(fab) + '/', BOARD)
    run(CLI, 'pcb', 'export', 'drill', '--drill-origin', 'plot', '--excellon-separate-th',
        '-o', str(fab) + '/', BOARD)
    names = []
    for ext in GERBER_EXT:
        layer, = fab.glob('*.' + ext)
        text = layer.read_text()
        assert '%MOMM*%' in text and text.rstrip().endswith('M02*'), layer
        if ext in ('gtp', 'gbp'):
            side = 'Top' if ext == 'gtp' else 'Bottom'
            expected = {ref for ref, part in parts.items() if part[-1] == side}
            actual = set(re.findall(r'%TO\.C,([^*]+)', text))
            assert actual == expected, (side, actual ^ expected)
        names.append(layer)
    drills = sorted(fab.glob('*.drl'))
    assert [d.name for d in drills] == ['crabby-face-NPTH.drl', 'crabby-face-PTH.drl']
    assert (fab / 'crabby-face-NPTH.drl').read_text().count('\nX') == 4   # H1-H4
    outline = (fab / 'crabby-face-Edge_Cuts.gm1').read_text()
    assert 'X36000000Y1000000' in outline or 'X36000000Y-1000000' in outline
    zpath = out / 'Gerber.zip'
    with zipfile.ZipFile(zpath, 'w', zipfile.ZIP_DEFLATED) as z:
        for f in names + drills:
            info = zipfile.ZipInfo(f.name, date_time=(2026, 12, 16, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(info, f.read_bytes())
    with zipfile.ZipFile(zpath) as z:
        assert z.testzip() is None and len(z.namelist()) == 13


def main():
    checks()
    parts, nets = fitted_parts()
    cpl = placements(parts, nets)
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as t:
        gerbers(Path(t), parts)
    groups = {}
    for ref, (code, value, footprint, mpn, side) in parts.items():
        groups.setdefault((code, value, footprint, mpn), []).append(ref)
    bom = [[mpn, ','.join(sorted(refs, key=lambda r: int(r.lstrip('ABCDEFGHIJKLMNOPQRSTUVWXYZ')))), footprint, code]
           for (code, value, footprint, mpn), refs in sorted(groups.items(), key=lambda kv: kv[1][0])]
    write(out / 'BOM.csv', ['Comment', 'Designator', 'Footprint', 'LCSC Part #'], bom)
    write(out / 'CPL.csv', ['Designator', 'Mid X', 'Mid Y', 'Rotation', 'Layer'], cpl)
    sums = [f'{hashlib.sha256((out / n).read_bytes()).hexdigest()}  {n}'
            for n in ('BOM.csv', 'CPL.csv', 'Gerber.zip')]
    (out / 'SHA256SUMS').write_text('\n'.join(sums) + '\n')
    print('\n'.join(sums))


if __name__ == '__main__':
    main()
