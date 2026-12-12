"""Audit filled copper and layer changes in KiCad Python. Distances are mm."""
from collections import defaultdict
from math import ceil, hypot
from pathlib import Path
import pcbnew as pcb

board = pcb.LoadBoard(str(Path(__file__).with_name('crabby.kicad_pcb')))
assert board.GetCopperLayerCount() == 6
planes = {}
for layer, outer in [(pcb.In1_Cu, pcb.F_Cu), (pcb.In4_Cu, pcb.B_Cu)]:
    zone, = [z for z in board.Zones() if z.GetLayer() == layer]
    assert zone.GetNetname() == '/GND' and not zone.GetIsRuleArea()
    planes[outer] = zone.GetFilledPolysList(layer)
    assert planes[outer].OutlineCount() == 1, 'Ground plane split'

vias = defaultdict(list)
terminals = defaultdict(list)
segments = []
for track in board.GetTracks():
    if isinstance(track, pcb.PCB_VIA):
        vias[track.GetNetname()].append(pcb.ToMM(track.GetPosition()))
    else:
        assert track.GetLayer() in planes, 'Inner signal trace'
        segments.append(track)
for fp in board.GetFootprints():
    for pad in fp.Pads():
        if pad.GetDrillSize().x:
            box = pad.GetBoundingBox()
            box.Inflate(200000)
            terminals[pad.GetNetname()].append(box)
            vias[pad.GetNetname()].append(pcb.ToMM(pad.GetPosition()))
ground = vias['/GND']
returns = []
for track in board.GetTracks():
    if not isinstance(track, pcb.PCB_VIA):
        continue
    net = track.GetNetname()
    if net in {'/GND','/VBAT','/VBAT_SW','/5V_SERVO','/3V3_LOGIC'}:
        continue
    x, y = pcb.ToMM(track.GetPosition())
    distance = min(hypot(x-a, y-b) for a, b in ground)
    returns.append((distance, net))
print(f'{len(ground)} grounded holes. Farthest signal return {max(returns)[0]:.2f} mm, '
      f'USB {max(d for d,n in returns if n.startswith("/USB")):.2f} mm')
# Probe as-built fill at 50 micron intervals. Ignore a net's own via and
# through-hole terminal clearances. Detect other antipads and plane slots.
gaps = defaultdict(float)
for track in segments:
    net = track.GetNetname()
    plane = planes[track.GetLayer()]
    x, y = pcb.ToMM(track.GetStart())
    u, v = pcb.ToMM(track.GetEnd())
    length = hypot(u-x, v-y)
    steps = max(1, ceil(length/.05))
    for j in range(steps):
        t = (j+.5)/steps
        a, b = x+t*(u-x), y+t*(v-y)
        if plane.Contains(pcb.VECTOR2I_MM(a,b)):
            continue
        if any(hypot(a-i,b-k) <= .51 for i,k in vias[net]):
            continue
        if any(box.Contains(pcb.VECTOR2I_MM(a,b)) for box in terminals[net]):
            continue
        gaps[net] += length/steps
print('Unreferenced centerline lengths outside own terminals (mm)',
      {n: round(d,2) for n,d in sorted(gaps.items())})

assert not gaps, gaps
assert max(returns)[0] <= 3
assert max(d for d,n in returns if n.startswith('/USB')) <= 1.5
