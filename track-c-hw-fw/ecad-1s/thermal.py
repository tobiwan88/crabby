"""Steady heat flow in the A4 board from the filled layout. Junction temperatures of the power parts.

    .venv/bin/python track-c-hw-fw/ecad-1s/thermal.py        (numpy, scipy)

Six copper layers on a 0.25 mm grid with FR4 between them and the real vias. Copper conducts
sideways only within one net. The die is tied to its pads, the pads to the board, the board to
air through one film coefficient per side. `reference` runs the same solver on a JEDEC 2s2p
board: TI states 71.4 K/W for U5 there. Losses are estimates, no shell and no part surface is
modelled. The bench measurement stays necessary.
"""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import splu

from ir_drop import DEPTH, KICAD, LAYERS, PLATING

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parents[1] / 'track-b-sim'))
from power_1s import HEAD_PEAK, VOUT  # noqa: E402

STEP = .25                              # mm
CU, FR4_Z, FR4_XY = .385, .3e-3, .8e-3  # W/mm K
OUTER, INNER = .035, .0152              # mm, 0.5 oz inner copper is the worse build
X0, Y0, NX, NY = 100., 55., 260, 220    # board corner in KiCad and cells
# U5 with L2 at 3.3 V: TI figure 7-5 shows 96 to 97 % at 3.6 V to 5.5 V. The FET resistances and
# 500 kHz switching give the same 0.35 W at 2.7 A. 94 % is the pessimistic case.
ETA = (.96, .94)
# Average rail current and head share: highest motion averages of track-b-sim/power_motion.py with
# expected and with adverse servos, then the bounds used before those existed.
LOADS = ((1.05, HEAD_PEAK), (2.4, HEAD_PEAK), (2.7, 0.), (2.7 + HEAD_PEAK, HEAD_PEAK))
# Die to pads in K/W. U5 is below TI's psi-JB of 13.4 to 15.8, which includes board spreading.
JP = {'U5': 10, 'U7': 3.7, 'U4': 3.8, 'U6': 39, 'Q1': 5, 'L2': 5, 'F1': 10, 'D2': 15, 'D6': 15, 'U1': 5}
# Name, air next to the board in C, film coefficient top and bottom in W/m2 K with radiation.
AIR = {'open bench': (25, 12, 9), 'closed shell': (40, 8, 6), 'closed shell, still air': (50, 6, 4)}


def raster(poly, x0, y0, nx, ny):
    pts = np.asarray(poly)
    ax, ay = pts[:, 0], pts[:, 1]
    bx, by = np.roll(ax, -1), np.roll(ay, -1)
    for j in range(max(0, int((ay.min()-y0)/STEP) - 1), min(ny, int((ay.max()-y0)/STEP) + 2)):
        y = y0 + (j + .5)*STEP
        hit = (ay > y) != (by > y)
        xs = np.sort(ax[hit] + (y-ay[hit])*(bx[hit]-ax[hit])/(by[hit]-ay[hit]))
        for a, b in zip(xs[::2], xs[1::2]):
            lo, hi = max(0, int(np.ceil((a-x0)/STEP - .5))), min(nx, int(np.floor((b-x0)/STEP - .5)) + 1)
            if hi > lo:
                yield j, slice(lo, hi)


class Board:
    """Conductance matrix without air. nets holds a net number per cell, 0 is bare FR4."""

    def __init__(self, nets, thick, depth, barrels, dies):
        nl, ny, nx = self.shape = nets.shape
        size = nets.size
        cell = np.arange(size).reshape(nets.shape)
        rows, cols, vals = [], [], []

        def link(a, b, g):
            a, b = np.ravel(a), np.ravel(b)
            rows.append(a); cols.append(b); vals.append(np.broadcast_to(np.ravel(g), a.shape).astype(float))

        gaps = np.diff(depth)
        slab = [(gaps[k-1] if k else 0)/2 + (gaps[k] if k < nl-1 else 0)/2 for k in range(nl)]
        for k in range(nl):
            for a, b in ((np.s_[k, :, :-1], np.s_[k, :, 1:]), (np.s_[k, :-1], np.s_[k, 1:])):
                same = (nets[a] == nets[b]) & (nets[a] > 0)
                link(cell[a], cell[b], FR4_XY*slab[k] + CU*thick[k]*same)
            if k < nl-1:
                link(cell[k], cell[k+1], FR4_Z*STEP**2/gaps[k])
        for i, j, drill, net in barrels:
            tied = [k for k in range(nl) if nets[k, j, i] == net]
            for a, b in zip(tied, tied[1:]):
                link(cell[a, j, i], cell[b, j, i], CU*np.pi*drill*PLATING/(depth[b]-depth[a]))
        self.dies = {}
        for name, (cells, ohm) in dies.items():
            self.dies[name] = node = size + len(self.dies)
            link(np.full(len(cells), node), cell[0][tuple(np.array(cells).T)], 1/ohm/len(cells))
        n = size + len(self.dies)
        r, c, v = map(np.concatenate, (rows, cols, vals))
        self.lap = coo_matrix((np.r_[-v, -v, v, v], (np.r_[r, c, r, c], np.r_[c, r, r, c])), shape=(n, n)).tocsc()
        self.cell, self.size, self.n = cell, size, n

    def solver(self, top, bottom, mask=None):
        """Film coefficients in W/m2 K. Returns temperature rise for a dict of die losses."""
        film = np.zeros(self.n)
        film[self.cell[0].ravel()] += top*1e-6*STEP**2
        film[self.cell[-1].ravel()] += bottom*1e-6*STEP**2
        lu = splu((self.lap + coo_matrix((film, (range(self.n),)*2)).tocsc()), permc_spec='MMD_AT_PLUS_A',
                  options={'SymmetricMode': True}, diag_pivot_thresh=0.)

        def rise(loss, spread=0.):
            q = np.zeros(self.n)
            for name, watt in loss.items():
                q[self.dies[name]] = watt
            if spread:                  # copper loss, over the power area of the top layer
                area = self.cell[0][20:180, 40:140].ravel()
                q[area] += spread/area.size
            t = lu.solve(q)
            assert abs(film @ t - q.sum()) < 1e-3*max(q.sum(), 1e-9), 'heat balance'
            return {k: t[i] for k, i in self.dies.items()}, t[:self.size].reshape(self.shape)
        return rise


def layout(extra=()):
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / 'copper.json'
        subprocess.run([os.environ.get('KICAD_PYTHON', KICAD), here/'ir_drop.py', '--export', out, '--all'],
                       check=True, stderr=subprocess.DEVNULL)
        data = json.loads(out.read_text())
    nets, barrels, dies = np.zeros((6, NY, NX), np.int32), [], {}
    number = {name: i for i, name in enumerate(data, 1)}
    for name, net in data.items():
        for layer, poly in net['poly']:
            for j, s in raster(poly, X0, Y0, NX, NY):
                nets[LAYERS.index(layer), j, s] = number[name]
        barrels += [(int((x-X0)/STEP), int((y-Y0)/STEP), d, number[name]) for x, y, d in net['via']]
        for ref, pin, layer, shapes in net['pad']:
            if ref in JP and layer == 'F.Cu':
                for poly in shapes:
                    dies.setdefault(ref, set()).update(
                        (j, i) for j, s in raster(poly, X0, Y0, NX, NY) for i in range(NX)[s])
    barrels += [(int(x/STEP), int((55-y)/STEP), d, number[name]) for x, y, d, name in extra]
    barrels = [b for b in barrels if 0 <= b[0] < NX and 0 <= b[1] < NY]
    assert dies.keys() == JP.keys()
    return Board(nets, [OUTER, *[INNER]*4, OUTER], DEPTH, barrels, {k: (sorted(v), JP[k]) for k, v in dies.items()})


def reference(film=11.):
    """U5 on a JEDEC 2s2p board: 76 x 114 mm, full 1 oz planes, 0.25 mm traces fanning out, no vias."""
    nx, ny = int(76/STEP), int(114/STEP)
    nets = np.zeros((4, ny, nx), np.int32)
    nets[1:3] = 1
    cx, cy, cells = nx//2, ny//2, []
    pin, run = 2, int(25/STEP)
    for side, leads in ((0, 3), (1, 3), (2, 3), (3, 2)):      # JESD51-7: 0.25 mm wide, 25 mm long
        for lead in range(leads):
            across = int(round((lead - (leads-1)/2)*.5/STEP))
            for r in range(int(.75/STEP), run):
                j, i = [(cy+across, cx+r), (cy+across, cx-r), (cy+r, cx+across), (cy-r, cx+across)][side]
                nets[0, j, i] = pin
                if r*STEP < 1.5:
                    cells.append((j, i))
            pin += 1
    b = Board(nets, [.07, .035, .035, .07], (0, .25, 1.35, 1.6), [], {'U5': (sorted(set(cells)), JP['U5'])})
    return b.solver(film, film)({'U5': 1.})[0]['U5']


def losses(load, vin, eta, head):
    """Watts per part. eta is U5 with L2, as in TPS61288 figure 7-5."""
    out = VOUT*load
    amps = out/eta/vin
    coil = amps**2*.0085*1.2 + .05                      # hot copper and an estimate for the core
    return {'U5': out*(1/eta - 1) - coil, 'L2': coil, 'U7': amps**2*.0057*1.3, 'F1': amps**2*.0067*1.2,
            'Q1': amps**2*.008, 'D2': .25*.42, 'U6': .10, 'U1': .5, 'D6': head*.42}, amps**2*.0112


def ceiling(rise, ambient, eta, head, limit=110.):
    """Continuous 5 V rail current at which the hottest of U5, U7, U6 and Q1 reaches the limit."""
    lo, hi = 0., 6.
    while hi - lo > .01:
        load = (lo + hi)/2
        die, _ = rise(*losses(load, 3.3, eta, head))
        if ambient + max(die[k] for k in ('U5', 'U7', 'U6', 'Q1')) < limit:
            lo = load
        else:
            hi = load
    return lo


def main():
    ref = reference()
    print(f'Check: U5 on a JEDEC 2s2p board {ref:.0f} K/W, TI states 71.4')
    assert abs(ref/71.4 - 1) < .15
    board = layout()
    for air, (ambient, top, bottom) in AIR.items():
        rise = board.solver(top, bottom)
        print(f'\n{air}: {ambient} C, {top} and {bottom} W/m2 K. Junction temperatures in C at 3.3 V input')
        print(' rail_A  eta   U5_W   total_W' + ''.join(f'{k:>6}' for k in JP if k != 'U4') + '  board')
        for load, head in LOADS:
            for eta in ETA:
                loss, spread = losses(load, 3.3, eta, head)
                die, field = rise(loss, spread)
                if air == 'closed shell' and load < 2.5:
                    assert ambient + die['U5'] < 110, 'U5 too hot at the motion averages'
                print(f'{load:7.2f} {eta:5.2f} {loss["U5"]:6.2f} {sum(loss.values())+spread:8.2f}  '
                      + ''.join(f'{ambient+die[k]:6.0f}' for k in JP if k != 'U4') + f'{ambient+field.mean():7.0f}')
        # Charging is only possible with RUN open: no boost, logic from USB through U4 and U9.
        # U4 lowers the current by itself at 125 C.
        die, _ = rise({'U4': (5.25-3.0)*.445 + (5.25-4.4)*.25, 'U1': .5, 'U6': .1})
        print(f'charging at 445 mA from 3.0 V: U4 {ambient+die["U4"]:.0f} C')
        print('continuous rail current for 110 C: ' + ', '.join(
            f'{ceiling(rise, ambient, eta, head):.1f} A at eta {eta:.2f}{" with head" if head else ""}'
            for eta in ETA for head in (0., HEAD_PEAK)))


if __name__ == '__main__':
    main()
