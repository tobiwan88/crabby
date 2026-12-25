"""DC copper simulation of the A4 high-current path from the filled board layout.

    .venv/bin/python track-c-hw-fw/ecad-1s/ir_drop.py        (numpy, scipy)

KiCad Python exports the real pours, tracks, vias and pads. Each net becomes a
resistor grid. Compares JLC's default 0.5 oz inner copper with 1 oz. Copper at
60 C. Contacts, solder, connectors and heating by neighbours are not modelled.
"""
import json
import os
from pathlib import Path
import subprocess
import sys

here = Path(__file__).resolve().parent
KICAD = '/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3'
LAYERS = ('F.Cu', 'In1.Cu', 'In2.Cu', 'In3.Cu', 'In4.Cu', 'B.Cu')
DEPTH = (0., .13, .71, .84, 1.42, 1.55)     # mm, approximate JLC 6-layer 1.6 mm build
RHO = 1.72e-5 * (1 + .0039 * 40)            # ohm mm at 60 C
PLATING = .018                              # mm, JLC minimum average barrel
PITCH = .1
PACK, RAIL = 5.0, 2.7                       # A, input ceiling and 5 V rail of power_1s.py

HEAD, BUCK = .9, 1.0                        # A, U10 maximum limit and 3V3 buck input ceiling
MAIN = 8                                    # paths in the pack loop total

SERVO = [(ref, str(3*i + 2)) for ref in ('J1', 'J2') for i in range(11)]
SERVO_GND = [(ref, str(3*i + 1)) for ref in ('J1', 'J2') for i in range(11)]
FET_GND = [('Q1', '7'), ('Q1', '8')]
# name, net, current, source pads, sink pads
PATHS = [
    ('pack + to fuse', '/VBAT_IN', PACK, [('J4', '2')], [('F1', '1')]),
    ('fuse to U7', '/VBAT', PACK, [('F1', '2')], [('U7', '3'), ('U7', '11')]),
    ('U7 to L2', '/VBAT_SW', PACK, [('U7', p) for p in ('8', '9', '10')], [('L2', '1')]),
    ('L2 to U5', '/LX', PACK, [('L2', '2')], [('U5', '4'), ('U5', '9')]),
    ('U5 to 22 servo pins', '/5V_SERVO', RAIL, [('U5', '5')], SERVO),
    ('servo return to Q1', '/GND', RAIL, SERVO_GND, FET_GND),
    ('U5 return to Q1', '/GND', PACK - RAIL, [('U5', '3')], FET_GND),
    ('Q1 to pack -', '/CELL_NEG', PACK, [('Q1', '5'), ('Q1', '6')], [('J4', '1')]),
    # Branches, not part of the pack loop total.
    ('U5 to head limiter', '/5V_SERVO', HEAD, [('U5', '5')], [('U10', '1')]),
    ('U10 to D6', '/HEAD_SW', HEAD, [('U10', '6')], [('D6', '2')]),
    ('D6 to head plug', '/HEAD_5V', HEAD, [('D6', '1')], [('J8', '2')]),
    ('head return to U5', '/GND', HEAD, [('J8', '1')], [('U5', '3')]),
    ('D2 to 3V3 buck', '/HOLD', BUCK, [('D2', '1')], [('U6', '3')]),
]


def export(path, everything=False):
    import pcbnew as pcb
    board = pcb.LoadBoard(str(here / 'crabby.kicad_pcb'))
    ids = {name: board.GetLayerID(name) for name in LAYERS}
    wanted = {str(n) for n in board.GetNetsByName()} if everything else {p[1] for p in PATHS}
    out = {net: {'poly': [], 'via': [], 'pad': []} for net in wanted}

    def outlines(shape):
        shape.Fracture()
        for i in range(shape.OutlineCount()):
            line = shape.Outline(i)
            yield [pcb.ToMM(line.CPoint(k)) for k in range(line.PointCount())]

    def add(item, layer, net):
        shape = pcb.SHAPE_POLY_SET()
        item.TransformShapeToPolygon(shape, ids[layer], 0, 5000, pcb.ERROR_INSIDE)
        polys = [[list(p) for p in o] for o in outlines(shape)]
        out[net]['poly'] += [(layer, o) for o in polys]
        return polys

    for zone in board.Zones():
        net = zone.GetNetname()
        if net in wanted and not zone.GetIsRuleArea():
            for layer in LAYERS:
                if zone.IsOnLayer(ids[layer]) and zone.HasFilledPolysForLayer(ids[layer]):
                    fill = pcb.SHAPE_POLY_SET(zone.GetFilledPolysList(ids[layer]))
                    out[net]['poly'] += [(layer, [list(p) for p in o]) for o in outlines(fill)]
    for track in board.GetTracks():
        net = track.GetNetname()
        if net not in wanted:
            continue
        if isinstance(track, pcb.PCB_VIA):
            out[net]['via'].append([*pcb.ToMM(track.GetPosition()), pcb.ToMM(track.GetDrillValue())])
        for layer in LAYERS:
            if track.IsOnLayer(ids[layer]):
                add(track, layer, net)
    for fp in board.GetFootprints():
        for pad in fp.Pads():
            net = pad.GetNetname()
            if net not in wanted:
                continue
            hole = pad.GetAttribute() == pcb.PAD_ATTRIB_PTH
            for layer in LAYERS:
                if pad.IsOnLayer(ids[layer]):
                    shapes = add(pad, layer, net)
                    out[net]['pad'].append([fp.GetReference(), pad.GetNumber(), layer, shapes])
            if hole:
                x, y = pcb.ToMM(pad.GetPosition())
                out[net]['via'].append([x, y, pcb.ToMM(min(pad.GetDrillSize()))])
    Path(path).write_text(json.dumps(out))


def solve(data, sources, sinks, amps, inner):
    import numpy as np
    from scipy.sparse import coo_matrix
    from scipy.sparse.linalg import spsolve
    nx, ny = 670, 570
    x0, y0 = 99., 54.

    def raster(poly):
        """Even-odd scanline fill at cell centres."""
        pts = np.asarray(poly)
        ax, ay = pts[:, 0], pts[:, 1]
        bx, by = np.roll(ax, -1), np.roll(ay, -1)
        for j in range(max(0, int((ay.min()-y0)/PITCH) - 1), min(ny, int((ay.max()-y0)/PITCH) + 2)):
            y = y0 + (j + .5)*PITCH
            hit = (ay > y) != (by > y)
            xs = np.sort(ax[hit] + (y-ay[hit])*(bx[hit]-ax[hit])/(by[hit]-ay[hit]))
            for a, b in zip(xs[::2], xs[1::2]):
                lo = max(0, int(np.ceil((a-x0)/PITCH - .5)))
                hi = min(nx, int(np.floor((b-x0)/PITCH - .5)) + 1)
                if hi > lo:
                    yield j, slice(lo, hi)

    copper = np.zeros((6, ny, nx), bool)
    for layer, poly in data['poly']:
        for j, s in raster(poly):
            copper[LAYERS.index(layer), j, s] = True
    index = np.full(copper.shape, -1)
    index[copper] = np.arange(copper.sum())
    n = int(copper.sum()) + 2
    src, snk = n-2, n-1
    thick = [.035 if k in (0, 5) else inner for k in range(6)]
    rows, cols, vals = [], [], []

    def link(a, b, g):
        a, b = np.atleast_1d(a), np.atleast_1d(b)
        rows.append(a); cols.append(b); vals.append(np.broadcast_to(np.asarray(g, float), a.shape))

    for k in range(6):
        g = thick[k]/RHO
        for a, b in ((index[k, :, :-1], index[k, :, 1:]), (index[k, :-1], index[k, 1:])):
            ok = (a >= 0) & (b >= 0)
            link(a[ok], b[ok], g)
    barrels = []
    for x, y, drill in data['via']:
        i, j = int((x-x0)/PITCH), int((y-y0)/PITCH)
        present = [k for k in range(6) if index[k, j, i] >= 0]
        for a, b in zip(present, present[1:]):
            g = 3.14159*drill*PLATING/(RHO*(DEPTH[b]-DEPTH[a]))
            barrels.append((index[a, j, i], index[b, j, i], g, drill, x, y))
            link(index[a, j, i], index[b, j, i], g)
    found = set()
    for ref, number, layer, shapes in data['pad']:
        node = src if (ref, number) in sources else snk if (ref, number) in sinks else None
        if node is None:
            continue
        for poly in shapes:
            cells = [c for j, s in raster(poly) for c in index[LAYERS.index(layer), j, s] if c >= 0]
            if cells:
                found.add((ref, number))
                link(np.full(len(cells), node), np.array(cells), 1e5)
    assert found == set(sources) | set(sinks), set(sources) | set(sinks) - found
    r, c, v = map(np.concatenate, (rows, cols, vals))
    lap = coo_matrix((np.concatenate([-v, -v, v, v]),
                      (np.concatenate([r, c, r, c]), np.concatenate([c, r, r, c]))), shape=(n, n)).tocsr()
    # Drop copper islands not tied to the terminals by grounding them weakly.
    lap = lap + coo_matrix((np.full(n, 1e-9), (range(n), range(n))), shape=(n, n)).tocsr()
    keep = np.arange(n) != snk
    rhs = np.zeros(n); rhs[src] = amps
    volt = np.zeros(n)
    volt[keep] = spsolve(lap[keep][:, keep].tocsc(), rhs[keep])
    via = max(((abs(volt[a]-volt[b])*g/drill*.3, x, y) for a, b, g, drill, x, y in barrels),
              default=(0, 0, 0))
    # Cell current density, 99.9th percentile of loaded copper to ignore corner singularities.
    peak = 0
    for k in range(6):
        grid = np.where(index[k] >= 0, volt[np.maximum(index[k], 0)], np.nan)
        if np.isfinite(grid).any():
            dy, dx = np.gradient(grid, PITCH)
            j = np.hypot(dx, dy)/RHO
            j = j[np.isfinite(j)]
            if j.size:
                peak = max(peak, np.percentile(j, 99.9))
    return volt[src]/amps, volt[src]*amps, peak, via


def job(args):
    path, data, inner = args
    name, net, amps, a, b = path
    return (name, net, amps, inner, *solve(data, set(a), set(b), amps, inner))


def main():
    import tempfile
    from concurrent.futures import ProcessPoolExecutor
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / 'copper.json'
        subprocess.run([os.environ.get('KICAD_PYTHON', KICAD), __file__, '--export', out],
                       check=True, stderr=subprocess.DEVNULL)
        nets = json.loads(out.read_text())
    jobs = [(p, nets[p[1]], inner) for inner in (.0152, .0305) for p in PATHS]
    with ProcessPoolExecutor(min(4, os.cpu_count() or 1)) as pool:
        results = list(pool.map(job, jobs))
    print(f'Pack {PACK} A, 5 V rail {RAIL} A, 1 oz outer copper, 60 C')
    print('inner  path                      mOhm    mV   loss mW  A/mm2  worst 0.3 mm via')
    totals, failed = {}, []
    for name, net, amps, inner, ohm, watt, dens, via in results:
        oz = '0.5oz' if inner < .02 else '1 oz '
        totals.setdefault(oz, [0, 0])
        if name in {p[0] for p in PATHS[:MAIN]}:
            totals[oz][0] += ohm*amps
            totals[oz][1] += watt
        print(f'{oz}  {name:24} {ohm*1e3:6.2f} {ohm*amps*1e3:5.1f} {watt*1e3:8.1f} {dens:6.1f}'
              f'  {via[0]:.2f} A at {via[1]-100:.1f}, {110-via[2]:.1f}')
        # Self-heating of a barrel held at copper temperature on both ends:
        # rho (I L / A)^2 / 8k, with k = 0.39 W/mm K and a full 1.55 mm barrel.
        rise = RHO*(via[0]*1.55/(3.14159*.3*PLATING))**2/(8*.39)
        if ohm*amps > .060 or rise > 5:
            failed.append(f'{name}: {ohm*amps*1e3:.0f} mV, via +{rise:.1f} K')
    for oz, (volts, watts) in totals.items():
        print(f'{oz} total copper drop {volts*1e3:.0f} mV, loss {watts*1e3:.0f} mW')
    assert not failed, failed


if __name__ == '__main__':
    export(sys.argv[2], '--all' in sys.argv) if '--export' in sys.argv else main()
