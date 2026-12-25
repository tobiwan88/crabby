"""Write the JLCPCB upload set: panel with rails in the Gerbers, BOM with DNP lines, CPL.

    $KICAD_PY scripts/upload_set.py [A4 FACE-D]    after building the packages

The order form has no remark field, so the files carry every instruction:
- A 6 mm frame or wider with mouse-bite tabs, 2 mm tooling holes and 1 mm fiducials
  replaces the rails JLCPCB would add. Order as "Panel by Customer", 1 x 1.
- Hand-fitted parts are BOM lines with the comment DNP, no part number and no CPL line.
- Through-hole parts are bought separately, see ecad-1s/tht-order.csv.

The board keeps its coordinates, so CPL.csv is the checked one. Every plotted object of
the checked package must reappear unchanged, apart from outline, fiducials and new holes.
"""
from collections import Counter
import csv
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile

import pcbnew as P

ROOT = Path(__file__).resolve().parents[1]
CLI = shutil.which('kicad-cli') or '/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli'
SLOT = 2.0                      # routed gap
TAB = 5.35                      # tab width, 6 holes
BITE, PITCH, OFFSET = .6, .85, .3   # holes just outside the finished edge
FIDUCIAL = 3.85                 # from the panel edges
TOOLING = 2.0
DESIGNS = {
    # frame: left, bottom, right, top width. gap: slot width at the bottom and top edge.
    # tabs: centre heights on the left and right edge.
    'A4': dict(folder='ecad-1s', name='crabby', size=(65, 55), frame=(6, 6, 6, 6), gap=(SLOT, 10),
               tabs=((20, 36), (20, 36)), paste=['F.Paste'], sides=['F'],
               inner=['In1.Cu', 'In2.Cu', 'In3.Cu', 'In4.Cu']),
    'FACE-D': dict(folder='ecad-face-d', name='crabby-face', size=(36, 24), frame=(15, 21, 15, 21),
                   gap=(SLOT, SLOT), tabs=((7.5, 16), (7.2, 20.3)), paste=['F.Paste', 'B.Paste'],
                   sides=['F', 'B'], inner=['In1.Cu', 'In2.Cu']),
}
if not __debug__:
    raise RuntimeError('Checks require Python assertions')


def panelize(board, d):
    """Replace the outline by frame, slots and tabs. Return the panel rectangle in mm."""
    origin = board.GetDesignSettings().GetAuxOrigin()
    at = lambda x, y: P.VECTOR2I(origin.x + P.FromMM(x), origin.y - P.FromMM(y))

    def box(x0, y0, x1, y1):
        poly = P.SHAPE_POLY_SET()
        poly.NewOutline()
        for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
            poly.Append(at(x, y))
        return poly

    outline = P.SHAPE_POLY_SET()
    assert board.GetBoardPolygonOutlines(outline, True) and outline.OutlineCount() == 1
    w, h = d['size']
    left, bottom, right, top = d['frame']
    low, high = d['gap']
    rect = (-SLOT - left, -low - bottom, w + SLOT + right, h + high + top)
    slots = box(-SLOT, -low, w + SLOT, h + high)
    slots.BooleanSubtract(outline)
    for x0, x1, heights in ((-SLOT - 1, .5, d['tabs'][0]), (w - .5, w + SLOT + 1, d['tabs'][1])):
        for y in heights:
            slots.BooleanSubtract(box(x0, y - TAB/2, x1, y + TAB/2))
    panel = box(*rect)
    panel.BooleanSubtract(slots)
    assert panel.OutlineCount() == 1 and panel.HoleCount(0) == 4      # one piece, four slots

    for item in [i for i in board.GetDrawings() if i.GetLayer() == P.Edge_Cuts]:
        board.Delete(item)
    chains = [panel.Outline(0)] + [panel.Hole(0, i) for i in range(panel.HoleCount(0))]
    for chain in chains:
        points = [chain.CPoint(i) for i in range(chain.PointCount())]
        for a, b in zip(points, points[1:] + points[:1]):
            line = P.PCB_SHAPE(board, P.SHAPE_T_SEGMENT)
            line.SetLayer(P.Edge_Cuts)
            line.SetWidth(P.FromMM(.05))
            line.SetStart(P.VECTOR2I(a))
            line.SetEnd(P.VECTOR2I(b))
            board.Add(line)

    def add(name, x, y, size, side=None):
        fp = P.FOOTPRINT(board)
        fp.SetReference(name)
        fp.Reference().SetVisible(False)
        fp.Value().SetVisible(False)
        fp.SetAttributes(P.FP_EXCLUDE_FROM_BOM | P.FP_EXCLUDE_FROM_POS_FILES | P.FP_BOARD_ONLY)
        fp.SetAllowMissingCourtyard(True)
        fp.SetPosition(at(x, y))
        pad = P.PAD(fp)
        pad.SetShape(P.PAD_SHAPE_CIRCLE)
        pad.SetSize(P.VECTOR2I_MM(size, size))
        layers = P.LSET()
        if side is None:
            pad.SetAttribute(P.PAD_ATTRIB_NPTH)
            pad.SetDrillSize(P.VECTOR2I_MM(size, size))
            layers = pad.UnplatedHoleMask()
        else:
            pad.SetAttribute(P.PAD_ATTRIB_SMD)
            for layer in ((P.F_Cu, P.F_Mask) if side == 'F' else (P.B_Cu, P.B_Mask)):
                layers.AddLayer(layer)
            pad.SetLocalSolderMaskMargin(P.FromMM(size/2))
        pad.SetLayerSet(layers)
        pad.SetPosition(at(x, y))
        fp.Add(pad)
        board.Add(fp)

    x0, y0, x1, y1 = rect
    bites = 0
    for x, heights in ((-OFFSET, d['tabs'][0]), (w + OFFSET, d['tabs'][1])):
        for y in heights:
            for i in range(6):
                add(f'MB{bites}', x, y + (i - 2.5)*PITCH, BITE)
                bites += 1
    # Three fiducials leave one corner empty, so the panel cannot be loaded rotated.
    for side in d['sides']:
        for i, (x, y) in enumerate(((x0 + FIDUCIAL, y0 + FIDUCIAL), (x1 - FIDUCIAL, y0 + FIDUCIAL),
                                    (x0 + FIDUCIAL, y1 - FIDUCIAL))):
            add(f'PFID{side}{i}', x, y, 1, side)
    inset = 10
    for i, (x, y) in enumerate(((x0 + inset, y0 + 3), (x1 - inset, y0 + 3), (x0 + inset, y1 - 3), (x1 - 3, y1 - inset))):
        add(f'TH{i}', x, y, TOOLING)
    return rect, bites + 4


def objects(text):
    """Drawing commands without attributes and aperture numbers."""
    return Counter(line for line in text.splitlines() if re.match(r'[XYIJ].*D0[123]\*$', line))


def drills(text):
    tools = dict(re.findall(r'^(T\d+)C([\d.]+)$', text, re.M))
    tool, hits = None, Counter()
    for line in text.splitlines():
        if line in tools:
            tool = line
        elif line.startswith('X'):
            hits[float(tools[tool]), line] += 1
    return hits


def build(rev, d):
    package = ROOT / 'manufacturing' / f'JLCPCB-{rev}'
    out = ROOT / 'manufacturing/JLCPCB-UPLOAD' / rev
    stamp = package / 'GIT_SHA'
    define = ['-D', 'GIT_SHA=' + stamp.read_text().strip()] if stamp.exists() else []
    with tempfile.TemporaryDirectory() as tmp:
        work, fab = Path(tmp) / d['folder'], Path(tmp) / 'fab'
        shutil.copytree(ROOT / 'track-c-hw-fw' / d['folder'], work)
        fab.mkdir()
        file = work / (d['name'] + '.kicad_pcb')
        board = P.LoadBoard(str(file))
        rect, holes = panelize(board, d)
        board.Save(str(file))
        # Arcs become chords. Allow 5 um on the edge rule, far above the 0.2 mm JLCPCB needs.
        project = work / (d['name'] + '.kicad_pro')
        settings = json.loads(project.read_text())
        settings['board']['design_settings']['rules']['min_copper_edge_clearance'] -= .005
        project.write_text(json.dumps(settings))

        def run(*args):
            subprocess.run([CLI, *map(str, args)], cwd=work, check=True, stdout=subprocess.DEVNULL)
        run('pcb', 'drc', '--severity-all', '--all-track-errors', '-o', 'panel.rpt', file)
        report = (work / 'panel.rpt').read_text()
        # Mouse bites are 0.25 mm apart as JLCPCB recommends. Nothing else may be reported.
        for finding in re.split(r'^(?=\[)', report.split('** Found 0 unconnected')[0], flags=re.M)[1:]:
            assert finding.startswith('[hole_to_hole]') and finding.count(' pad of MB') == 2, finding
        assert 'Found 0 unconnected pads' in report
        layers = ['F.Cu', *d['inner'], 'B.Cu', 'F.Mask', 'B.Mask', 'F.Silkscreen', 'B.Silkscreen', *d['paste'], 'Edge.Cuts']
        run('pcb', 'export', 'gerbers', '--use-drill-file-origin', *define, '-l', ','.join(layers), '-o', f'{fab}/', file)
        run('pcb', 'export', 'drill', '--drill-origin', 'plot', '--excellon-separate-th', '-o', f'{fab}/', file)

        with zipfile.ZipFile(package / 'Gerber.zip') as z:
            checked = {n: z.read(n).decode() for n in z.namelist()}
        made = {p.name: p.read_text() for p in fab.iterdir() if p.suffix != '.gbrjob'}
        assert set(made) == set(checked), set(made) ^ set(checked)
        for name, old in checked.items():
            new = made[name]
            if name.endswith('.gm1'):
                continue
            count = drills if name.endswith('.drl') else objects
            a, b = count(old), count(new)
            if name.endswith('.drl'):
                extra = holes if 'NPTH' in name else 0
            elif name.endswith(('.gts', '.gbs')):       # mask is open at every new hole
                extra = holes + (3 if name.endswith('.gts') or 'B' in d['sides'] else 0)
            else:
                extra = 3 if name.endswith('.gtl') or name.endswith('.gbl') and 'B' in d['sides'] else 0
            assert not a - b and sum((b - a).values()) == extra, (rev, name, sum((a - b).values()), sum((b - a).values()))

        shutil.rmtree(out, ignore_errors=True)
        out.mkdir(parents=True)
        with zipfile.ZipFile(out / f'{rev}-Gerber.zip', 'w', zipfile.ZIP_DEFLATED) as z:
            for name in checked:
                z.write(fab / name, name)
    shutil.copy(package / 'CPL.csv', out / f'{rev}-CPL.csv')
    placed = {r['Designator'] for r in csv.DictReader((package / 'CPL.csv').open())}
    lines = list(csv.reader((package / 'BOM.csv').open()))
    unfitted = [(r['Ref'], r['Footprint'].split(':')[-1])
                for r in csv.DictReader((ROOT / 'track-c-hw-fw' / d['folder'] / 'bom.csv').open())
                if not set(r['Ref'].split()) & placed]
    lines += [['DNP', ref, footprint, ''] for ref, footprint in unfitted]
    with (out / f'{rev}-BOM.csv').open('w', newline='') as f:
        csv.writer(f, lineterminator='\n').writerows(lines)
    x0, y0, x1, y1 = rect
    print(f'{rev}: panel {x1 - x0:g} x {y1 - y0:g} mm, {len(placed)} placements unchanged, '
          f'DNP {" ".join(r for r, _ in unfitted)}')


if __name__ == '__main__':
    for rev in sys.argv[1:] or DESIGNS:
        build(rev, DESIGNS[rev])
