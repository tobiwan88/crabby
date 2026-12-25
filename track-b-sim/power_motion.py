"""5 V rail and pack current of the MuJoCo repertoire, with a DC motor in every servo.

    .venv/bin/python track-b-sim/power_motion.py       (after drive.py and its training run)

The position actuator's force over its limit is the motor duty, and the joint damping holds the
back-EMF. Motor current is stall current times (duty - speed/no-load speed). The supply sees it
times the duty. Stall and idle currents are estimates: no servo has been measured.
'spread' gives every servo its own update time inside the 20 ms frame, as the PCA9685 can.
"""
from concurrent.futures import ProcessPoolExecutor
import os

import mujoco as mj
import numpy as np

from drive import Drive, F, INV, OUT, State, compile_c
from drive_eval import repertoire
from pcba_spice import OCD, Q1_MAX, VOUT
from power_1s import HEAD_PEAK, UV

NO_LOAD = np.radians(60)/.09                 # rad/s at 5 V, config/crabby.json
# name: stall A, idle A per servo, logic A, actuator stiffness in Nm/rad (None keeps the model's)
SERVOS = {'expected': (.6, .01, .25, None), 'adverse': (.9, .05, .35, 1.5)}
PACK_LIMIT = 5.
TRIP = UV*1.02                             # U8 upper falling threshold


def trace(args):
    name, requests, seed, height, kind, spread = args
    stall, idle, logic, kp = SERVOS[kind]
    weights = np.load(OUT/'actor.npy')
    lib = trace.lib = getattr(trace, 'lib', None) or compile_c(weights)
    trial = Drive(lib, requests, seed, height)
    if kp:
        trial.m.actuator_gainprm[:, 0], trial.m.actuator_biasprm[:, 1] = kp, -kp
    limit = trial.m.actuator_forcerange[:, 1]
    rows, hold, target = [], trial.d.ctrl.copy(), trial.d.ctrl.copy()
    when = np.arange(22)*trial.substeps//22

    def log(m, d):
        if spread:
            tick = len(rows) % trial.substeps
            if tick == 0:
                target[:] = d.ctrl
            hold[when == tick] = target[when == tick]
            d.ctrl[:] = hold
        duty = d.actuator_force/limit
        motor = stall*abs(duty - np.clip(d.qvel[6:]/NO_LOAD, -1, 1))
        rows.append((motor*abs(duty)).sum())

    state, slots = State(), (F*22)()
    mj.set_mjcb_control(log)
    try:
        for i, (x, y, yaw, g) in enumerate(requests):
            assert lib.drive_frame(state, (F*3)(x, y, yaw), int(g),
                                   (F*6)(*(trial.sensor + trial.noise[i])), slots)
            trial.step(np.zeros(2), np.array(slots)[INV])
    finally:
        mj.set_mjcb_control(None)
    rows = np.array(rows)
    return name, kind, spread, trial.fell, rows + 22*idle + logic


def pack(rail, voc, path, eta=.93):
    """Cell current for a rail current. NaN where the source cannot deliver the power."""
    disc = voc**2 - 4*path*VOUT*rail/eta
    return np.where(disc > 0, (voc - np.sqrt(np.maximum(disc, 0)))/2/path, np.nan)


def over(hit):
    """Longest run of true samples, in ms."""
    best = now = 0
    for h in hit:
        now = now + 1 if h else 0
        best = max(best, now)
    return best


def lowest(rail, path, eta=.93):
    """Open-circuit cell voltage below which the peak pulls VBAT under U8's threshold."""
    return TRIP + path*VOUT*rail.max()/eta/TRIP


def main():
    compile_c(np.load(OUT/'actor.npy'))
    jobs = [(name, req, seed, height, kind, spread) for kind in SERVOS for spread in (False, True)
            for name, req in repertoire().items() for seed, height in ((8400, 0), (8401, 1.5), (8402, 3))]
    with ProcessPoolExecutor(min(6, os.cpu_count() or 1)) as pool:
        results = list(pool.map(trace, jobs, chunksize=3))
    print(f'Rail current with the head streaming ({HEAD_PEAK} A). Pack current at 3.7 V and 80 mOhm.')
    print('"cell above" is the open-circuit voltage needed at 50 / 80 mOhm to keep U8 from resetting.')
    print('servo    updates  motion          rail avg  p99   max | pack avg   max  ms>5A | cell above')
    for kind in SERVOS:
        for spread in (False, True):
            group = [r for r in results if r[1:3] == (kind, spread)]
            for name in repertoire():
                rails = [r[4] + HEAD_PEAK for r in group if r[0] == name]
                rail = np.concatenate(rails)
                amps = pack(rail, 3.7, .08)
                longest = max(over(~(pack(x, 3.7, .08) <= PACK_LIMIT)) for x in rails)
                print(f'{kind:8} {"spread" if spread else "at once":8} {name:14} {rail.mean():7.2f} '
                      f'{np.percentile(rail, 99):6.2f} {rail.max():6.2f} | {np.nanmean(amps):8.2f} {np.nanmax(amps):6.2f} '
                      f'{longest:5}  | {lowest(rail, .05):.2f} / {lowest(rail, .08):.2f}'
                      + ('  fell' if any(r[3] for r in group if r[0] == name) else ''))
            trip = max(over(~(pack(r[4] + HEAD_PEAK, 4.2, .05)*Q1_MAX <= OCD)) for r in group)
            # U11 needs 16 ms above its lowest limit.
            assert trip < 16
            print(f'{kind}, {"spread" if spread else "at once"}: highest average '
                  f'{max((r[4] + HEAD_PEAK).mean() for r in group):.2f} A, U11 over its lowest limit for {trip} ms\n')


if __name__ == '__main__':
    main()
