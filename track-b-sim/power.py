"""Crabby A0 screening model. Run with Python 3, redirect stdout for CSV."""
import csv
import itertools
import math
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
VOUT = .8 * (1 + 52.3 / 10)
START, STOP = (1.25 * (1 + 100 / 22) - bias * .1 for bias in (1, 4))
CAP = 962e-6
EFF = .85
LIMIT = 5.0


def check_inputs():
    with (ROOT / 'track-c-hw-fw/ecad/bom.csv').open() as f:
        values = {r: row['Value'] for row in csv.DictReader(f) for r in row['Ref'].split()}
    for ref, value in dict(U4='IP2326', U5='TPS54531DDAR', U6='AP2112K-3.3TRG1',
                           R50='100k', R51='22k', R41='52k3', R42='10k', R36='180k',
                           R38='82k', R40='5k1', C19='22n', C22='470u 10V',
                           C23='470u 10V', C24='22u', C25='330u 6V3').items():
        if values.get(ref) != value:
            raise ValueError(f'{ref} changed, review model')


def screen(voc, ohms, demand):
    # Constant power, high-voltage root. Above the rating, estimate only
    # what the converter could draw while delivering its nameplate limit.
    load = min(demand, LIMIT)
    disc = voc**2 - 4 * ohms * VOUT * load / EFF
    flags = []
    reserve_us = ''
    if demand > LIMIT:
        flags.append('over-5A')
        deficit = demand - LIMIT
        reserve_us = round(1e6 * CAP * max(0, .5 - .010 * deficit) / deficit, 1)
    if disc < 0:
        return '', '', reserve_us, ' '.join(flags + ['collapse'])
    vin = (voc + math.sqrt(disc)) / 2
    amps = VOUT * load / (EFF * vin)
    if voc < START:
        flags.append('no-cold-start')
    if vin < STOP:
        flags.append('UVLO')
    if .91 * (vin - load * .2 + .55) - load * .030 - .55 < VOUT:
        flags.append('dropout')
    if amps > 5:
        flags.append('pack-over-5A')
    return round(vin, 3), round(amps, 3), reserve_us, ' '.join(flags) or 'within-model'


def ntc(v, microamps, shunt, r25, beta):
    # Resistance in kOhm
    r = 1 / (microamps / (1000 * v) - 1 / shunt)
    return 1 / (1 / 298.15 + math.log(r / r25) / beta) - 273.15


def main():
    check_inputs()
    log = lambda *args: print(*args, file=sys.stderr)
    log(f'U5 nominal start/stop {START:.3f}/{STOP:.3f} V, target {VOUT:.3f} V')
    log(f'Capacitor ramp current {(CAP + .000330)*VOUT/.0088:.3f} A')
    for threshold in (1.32, .56, .43):
        corners = [ntc(threshold, i, 82*s, 100*r, 4100*b)
                   for i, s, r, b in itertools.product((19, 21), *[(.99, 1.01)]*3)]
        log(f'{threshold} V NTC {ntc(threshold,20,82,100,4100):.1f} C, '
            f'screen {min(corners):.1f} to {max(corners):.1f} C')
    imax = 90000 / (180000 * .99) * 1.10
    log(f'U4 high {imax:.3f} A, USB estimate {8.5*imax/(4.5*EFF)+.030:.2f} A')
    for amps in (.25, .35, .50):
        log(f'U6 at {amps} A sustained, estimated Tj {40+(4.6-3.3)*amps*184:.1f} C')
    out = csv.writer(sys.stdout)
    out.writerow(['event','active','hold_A_each','active_A_each','logic_A','Voc_V',
                  'path_ohm','demand_A','U5_input_V','pack_A','us_to_drop_0.5V','screen'])
    for event, active, logic in [('hold',0,.35),('move',.25,.35),
                                  ('start',.60,.50),('stall',1,.50)]:
        counts = [0] if not active else [1, 3, 6, 9, 22]
        for n, hold, voc, path in itertools.product(counts, (.025,.05,.1),
                                                    (8.4,7.4,7,6.8), (.06,.12,.18)):
            demand = round(logic + n*active + (22-n)*hold, 4)
            out.writerow([event,n,hold,active,logic,voc,path,demand,*screen(voc,path,demand)])


if __name__ == '__main__':
    main()
