"""KiCad Python screen for JLC's generic land and placement guidance.

Conservative rectangular bounds for each masked copper pad. Joined pad
sections are reported separately. This does not model bodies or paste flow.
"""
import csv
from itertools import combinations
from math import hypot
from pathlib import Path
import pcbnew as pcb

here = Path(__file__).resolve().parent
board = pcb.LoadBoard(str(here/'crabby.kicad_pcb'))
with (here/'bom.csv').open() as file:
    fitted = {r for group in csv.DictReader(file) if group['Process'] != 'Manual THT'
              for r in group['Ref'].split()}
lands = {}
print('DFM REVIEW REQUIRED. See JLCPCB.md. No assembly release.')
edge, = [a for a in board.GetDrawings() if a.GetLayer() == pcb.Edge_Cuts]
if edge.GetShape() != pcb.SHAPE_T_RECT:
    raise ValueError('Recheck panel dimensions for revised board outline')
size = pcb.ToMM(edge.GetEnd()-edge.GetStart())
print('Finished size %.2f x %.2f mm. Standard assembly minimum 70 x 70 mm including carrier.'
      % tuple(map(abs, size)))
for ref in sorted(fitted):
    fp = board.FindFootprintByReference(ref)
    pads = [p for p in fp.Pads() if p.IsOnLayer(pcb.F_Cu) and p.IsOnLayer(pcb.F_Mask)
            and p.GetAttribute() == pcb.PAD_ATTRIB_SMD]
    if not pads:
        raise ValueError(f'No exposed SMD copper for {ref}')
    lands[ref] = [p.GetBoundingBox() for p in pads]
    narrow = sorted({min(p.GetSizeX(),p.GetSizeY())/1e6 for p in pads
                     if min(p.GetSizeX(),p.GetSizeY()) < 250000})
    if narrow:
        print(f'{ref} pad sections below 0.25 mm: {narrow} mm')
    if ref == 'Q2':
        pitch = min(hypot(a.GetPosition().x-b.GetPosition().x,
                          a.GetPosition().y-b.GetPosition().y)
                    for a,b in combinations(pads,2))/1e6
        print(f'Q2 minimum center spacing {pitch:.3f} mm. Confirm CSP process against 0.35 mm IC guidance.')


def gap(a,b):
    return hypot(max(0,a.GetLeft()-b.GetRight(),b.GetLeft()-a.GetRight()),
                 max(0,a.GetTop()-b.GetBottom(),b.GetTop()-a.GetBottom()))/1e6


print('Pairs below 1 mm near QFN or similar leadless packages (advisory proxy)')
for a,b in combinations(lands,2):
    if not {a,b}.intersection({'U3','U4','U5','U7','U9','Q2'}):
        continue
    distance = min(gap(x,y) for x in lands[a] for y in lands[b])
    if distance < .99999:
        print(f'{a} {b} {distance:.3f} mm')
