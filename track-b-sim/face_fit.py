"""FACE C static tolerance sweep in mm. See ecad-face/JLCPCB.md for drawings.
All scenarios are deterministic. No assumptions about production distributions.
"""
from itertools import product
import json
from math import pi, isclose
from pathlib import Path

cfg = json.loads((Path(__file__).resolve().parents[1] / 'config/crabby.json').read_text())
b, f = cfg['body'], cfg['face']


def loop(length, insertion, exit_shift, height):
    # Same external tangents as assembly.py, with a variable film exit plane.
    y0 = -b['cap_y']/2 - b['panel_clearance'] - b['panel'][1]/2 + exit_shift
    z0 = b['floor'] + b['height'] - b['lid'] + b['eye_z'] - b['panel'][2]/2
    z1 = f['bottom_z'] + f['j2_mouth']
    r = (f['face_y'] - height - y0)/2
    zt = (z0 + z1 + insertion + pi*r - length)/2
    legs = z0-zt, z1-zt
    assert isclose(sum(legs) + pi*r + insertion, length)
    return r-b['flex_thickness']/2, *legs, zt-r-b['flex_thickness']/2


def contact(width, opening, span, finger, edge_error, side):
    # Ideal contact centres at 0.5 pitch. Edge error shifts the whole array.
    # No spring width, local pitch variation, skew or housing offset specified.
    if width > opening:
        return None
    shift = side*(opening-width)/2 + edge_error
    return min(finger/2 - abs(shift + (i/29-.5)*(span-14.50)) for i in range(30))


def main():
    # HC front view B+0.10/-0.05, distinct from applicable cable width.
    widths = [i/100 for i in range(1540,1561)]
    openings = [i/100 for i in range(1551,1567)]
    assert contact(15.60,15.51,14.5,.3,0,0) is None
    assert isclose(contact(15.50,15.56,14.5,.3,0,1),.120)
    for label,lo,hi in [('full',15.40,15.60), ('HC cable',15.41,15.51),
                        ('screen',15.41,15.50)]:
        cases = [(w,o) for w in widths if lo<=w<=hi for o in openings]
        gaps = [o-w for w,o in cases]
        print(f'{label}: total gap {min(gaps):.3f} .. {max(gaps):.3f}')
        for error in (0,.025,.05):
            margins = [contact(w,o,s,.27,e,side) for (w,o),s,e,side in
                       product(cases,(14.47,14.53),(-error,error),(-1,0,1)) if w<=o]
            print(f'  array offset ±{error:.3f}: worst centre-to-edge {min(margins):.3f}')
    # Bound total registration at the contact line, including assembly errors.
    for offset in (.05,.10,.12):
        margin = min(contact(15.50,15.56,s,.27,e,0)
                     for s,e in product((14.47,14.53),(-offset,offset)))
        print(f'controlled array offset ±{offset:.3f}: margin {margin:.3f}')
        assert isclose(margin,.120-offset,abs_tol=1e-12)
    L,D,H = b['flex_length'], f['j2_insertion'], f['j2_contact_height']
    print('inside radius, glass straight, return straight, lowest outer Z')
    print('nominal', *(round(v,4) for v in loop(L,D,0,H)))
    # Winstar length tolerance. Other perturbations are sensitivity cases only.
    runs = [loop(*p) for p in product((L-.2,L+.2),(D-.3,D+.3),
                                      (-.3,.3),(H-.2,H+.2))]
    for column in zip(*runs):
        print(f'{min(column):.4f} .. {max(column):.4f}')
    assert min(r[0] for r in runs)>=1.5 and min(r[1] for r in runs)>=2


if __name__ == '__main__':
    main()
