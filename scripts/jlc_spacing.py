"""Screen leadless IC to chip spacing on both boards with KiCad Python.

The JLCPCB QFN-to-chip recommendation of 1 mm is used as an advisory
proxy for LGA and WSON too. Use populated bodies on the same side.
These are nominal rectangles, not a placement tolerance analysis.
"""
from pathlib import Path
import json
from math import hypot

import pcbnew as pcb

ROOT = Path(__file__).resolve().parents[1]
CONFIG = json.loads((ROOT / 'config/crabby.json').read_text())
ENV = CONFIG['envelopes']


def box(fp, size):
    x, y = pcb.ToMM(fp.GetPosition())
    w, h = size[:2]
    angle = fp.GetOrientationDegrees()
    if angle % 90:
        raise ValueError(f'Check non-orthogonal part {fp.GetReference()}')
    if angle % 180:
        w, h = h, w
    return (x, y, w, h, fp.IsFlipped())


def screen(project, ic_sizes):
    board = pcb.LoadBoard(str(ROOT / 'track-c-hw-fw' / project))
    ics, chips = {}, {}
    for fp in board.GetFootprints():
        ref = fp.GetReference()
        if ref in ic_sizes:
            ics[ref] = box(fp, ic_sizes[ref])
        elif ref.startswith(('R', 'C', 'FB')):
            pattern = fp.GetFPIDAsString()
            if pattern == 'CRABBY:POSCAP_D3L_7343-28':
                continue  # polarized polymer package, outside the chip class
            if any(code in pattern for code in ('0402', '0603', '0805')):
                size = ENV['C0402' if '0402' in pattern else 'C0805' if '0805' in pattern else 'C']
                chips[ref] = box(fp, size)
            else:
                raise ValueError(f'No chip dimensions for {ref} {pattern}')
    if set(ics) != set(ic_sizes) or not chips:
        raise ValueError(f'Incomplete body check for {project}')
    passed = True
    for ref, (x, y, w, h, rear) in sorted(ics.items()):
        gaps = []
        for chip, (u, v, i, j, back) in chips.items():
            if rear != back:
                continue
            gap = hypot(max(0, abs(u - x) - (w + i) / 2),
                        max(0, abs(v - y) - (h + j) / 2))
            if gap <= 0:
                raise ValueError(f'Body contact {project} {ref} {chip}')
            gaps.append((gap, chip))
        if not gaps:
            raise ValueError(f'No chip candidates for {project} {ref}')
        gaps.sort()
        flagged = [(g, c) for g, c in gaps if g < 1 - 1e-6]
        passed &= not flagged
        for gap, chip in flagged or gaps[:1]:
            print(f'{project.split("/")[0]} {ref} {chip} {gap:.4f} mm '
                  f'{"REVIEW" if flagged else "nearest"}')
    return passed


if __name__ == '__main__':
    main_ok = screen('ecad-1s/crabby.kicad_pcb', {r: ENV[r] for r in ('U3', 'U4', 'U5', 'U7', 'U11', 'Q1')})
    x, _, z = CONFIG['face']['ic']
    face_ok = screen('ecad-face/crabby-face.kicad_pcb', {'U1': (x, z), 'U6': (2, 2)})
    if not (main_ok and face_ok):
        raise SystemExit('Review nominal body spacing below 1 mm')
