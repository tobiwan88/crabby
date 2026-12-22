"""Generate rear-view probe locations from native pad centers with KiCad Python."""
from math import hypot
from pathlib import Path
import csv
import sys
import pcbnew as pcb

board = pcb.LoadBoard(str(Path(__file__).with_name('crabby.kicad_pcb')))
with Path(__file__).with_name('testpoints.csv').open() as source:
    probes = list(csv.DictReader(source))
points = [(r['Ref'],1,r['Net']) for r in probes]
assert len(points) == 20
svg = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1280 840" width="1280" height="840">',
       '<rect width="1280" height="840" fill="#fafbf8"/>',
       '<rect x="40" y="115" width="780" height="660" rx="3" fill="#153d3c"/>']


def label(x,y,text,size=16,color='#153d3c',anchor='start'):
    svg.append(f'<text x="{x}" y="{y}" text-anchor="{anchor}" xml:space="preserve" font-family="monospace" '
               f'font-size="{size}" fill="{color}">{text}</text>')


def center(pad):
    x,y = pcb.ToMM(pad.GetPosition())
    return 40+(165-x)*12, 115+(y-55)*12


label(40,50,'CRABBY   /   A4     +     BENCH PROBE MAP',28)
label(40,84,'BACK VIEW     USB AT REAR     /     PAD CENTERS IN mm FROM UPPER LEFT     +X RIGHT   +Y DOWN',15)
label(850,124,'TP   NET         SILK      X       Y',16)
for fp in board.GetFootprints():
    for pad in fp.Pads():
        if not pad.IsOnLayer(pcb.B_Cu):
            continue
        x,y = center(pad)
        w,h = pcb.ToMM(pad.GetSize())
        if round(pad.GetOrientationDegrees()/90)%2:
            w,h = h,w
        color = '#fafbf8' if fp.GetReference().startswith('H') else '#64827d'
        svg.append(f'<rect x="{x-w*6}" y="{y-h*6}" width="{w*12}" height="{h*12}" '
                   f'rx="{min(3,w*6,h*6)}" fill="{color}"/>')
markers = []
for number,(ref,pin,net) in enumerate(points,1):
    pad = board.FindFootprintByReference(ref).FindPadByNumber(str(pin))
    assert pad.GetNetname() == '/'+net
    x,y = center(pad)
    row = probes[number-1]
    assert pad.IsOnLayer(pcb.B_Cu) and not pad.IsOnLayer(pcb.F_Cu) and pad.GetSize().x == 1000000
    assert pad.IsOnLayer(pcb.B_Mask) and not pad.IsOnLayer(pcb.B_Paste)
    assert abs(float(row['X_back_mm']) - (x-40)/12) < .001
    assert abs(float(row['Y_back_mm']) - (y-115)/12) < .001
    assert all(hypot(x-a,y-b)>23 for a,b in markers), (ref,pin)
    markers.append((x,y))
    svg.append(f'<circle cx="{x}" cy="{y}" r="11" fill="#ffce76" stroke="#153d3c"/>')
    label(x,y+4,number,13,anchor='middle')
    line = 164+(number-1)*29
    for offset,value in [(0,f'{number:02}'),(48,net),(168,row['Silk']),
                         (246,f'{(x-40)/12:.2f}'),(324,f'{(y-115)/12:.2f}')]:
        label(850+offset,line,value)
label(850,741,'3V3 UART only. Cross RX and TX.',15)
label(850,766,'G = system GND = J4.1 (pack return).',15)
label(40,810,'FRONT     /     1S SIMULATOR ONLY     /     1 mm EXPOSED PADS     /     DO NOT INJECT POWER',14)
Path(sys.argv[1]).write_text('\n'.join(svg+['</svg>']))
