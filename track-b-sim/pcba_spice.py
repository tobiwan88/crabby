"""A4 power-path transients and boost loop in KiCad's bundled ngspice.

    .venv/bin/python track-b-sim/pcba_spice.py        (numpy)

Behavioural models built from datasheet numbers, not vendor models. Switching
ripple, layout parasitics and temperature are left out. A pass here means the
values are sensible. It does not replace the bench measurements.
"""
import ctypes
from concurrent.futures import ProcessPoolExecutor
import os
from pathlib import Path
import tempfile

import numpy as np
from power_1s import HEAD_LIMIT

LIB = os.environ.get('NGSPICE_LIB',
                     '/Applications/KiCad/KiCad.app/Contents/PlugIns/sim/libngspice.0.dylib')
# DC-bias derated effective values: 0805 22 uF 25 V about 15 uF at 5 V, 10 uF about 7 uF.
C22, C10 = 15e-6, 7e-6
POLY, ESR = 220e-6, 25e-3                    # 10TPE220ML
L2, KCOMP, GM = 1e-6, 13.5, 180e-6           # TPS61288
R41, R42, VREF = 73.2e3, 10e3, .6
VOUT = VREF*(1 + R41/R42)
# U11 BQ29700 lower limits. Q1 CSD87313DMS, both FETs in series, hot maximum.
Q1_MAX = 8e-3
OCD, OCD_DELAY, SCD, SCD_DELAY = 85e-3, 16e-3, .4, 125e-6


def spice(netlist, analysis, names):
    """Run one netlist in this process and return its vectors."""
    lib = ctypes.CDLL(LIB)
    log = []
    text = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_void_p)
    leave = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_int, ctypes.c_bool, ctypes.c_bool,
                             ctypes.c_int, ctypes.c_void_p)
    keep = text(lambda s, i, u: log.append(s.decode(errors='replace')) or 0), leave(lambda *a: 0)
    lib.ngSpice_Init(keep[0], None, keep[1], None, None, None, None)
    lines = ['* crabby', *[x for x in netlist.splitlines() if x.strip()], '.end']
    lib.ngSpice_Circ((ctypes.c_char_p*(len(lines) + 1))(*[x.encode() for x in lines], None))
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / 'data.txt'
        for command in (analysis, f'wrdata {out} ' + ' '.join(names)):
            lib.ngSpice_Command(command.encode())
        if not out.exists():
            raise RuntimeError('\n'.join(log[-30:]))
        data = np.loadtxt(out)
    if analysis.startswith('ac'):
        return data[:, 0], [data[:, 3*i + 1] + 1j*data[:, 3*i + 2] for i in range(len(names))]
    return data[:, 0], [data[:, 2*i + 1] for i in range(len(names))]


def battery_plug(lead):
    """Contact closure into C31 and the ceramics. U7 and U4 BAT: 6 V and 5 V absolute limits."""
    t, (v, i) = spice(f"""
V1 cell 0 pwl(0 0 1u 0 1.05u 4.2)
R1 cell a 50m
L1 a b {lead}
Vm b c 0
RF c vbat 6.7m
C1 vbat 0 {2*C10}
Rp vbat p {ESR}
C31 p 0 {POLY}
RL vbat 0 10k""", 'tran 50n 400u 0 50n uic', ['v(vbat)', 'i(vm)'])
    return f'battery plug-in, {lead*1e9:.0f} nH lead', f'VBAT peak {v.max():.2f} V, {i.max():.0f} A', v.max() < 5.0


def longest(t, over):
    """Longest uninterrupted time a condition holds."""
    best, start = 0., None
    for x, hit in zip(t, over):
        start = (x if start is None else start) if hit else None
        best = max(best, 0. if start is None else x - start)
    return best


def quiet(t, volts):
    """U11 stays closed if no threshold is exceeded for its minimum delay."""
    ocd, scd = longest(t, volts > OCD), longest(t, volts > SCD)
    return (f'Q1 {volts.max()*1e3:.0f} mV peak, {ocd*1e6:.0f} us above OCD, {scd*1e6:.0f} us above SCD',
            ocd < OCD_DELAY/2 and scd < SCD_DELAY/2)


def protected_plug(volts):
    """Contact closure while Q1 is already on, with C31 at the given voltage."""
    t, (i,) = spice(f"""
V1 cell 0 pwl(0 {volts} 1u {volts} 1.05u 4.2)
R1 cell a 30m
L1 a b 150n
Vm b c 0
RF c vbat {6.7e-3 + Q1_MAX}
C1 vbat 0 {2*C10} ic={volts}
Rp vbat p {ESR}
C31 p 0 {POLY} ic={volts}
RL vbat 0 10k""", 'tran 50n 2m 0 50n uic', ['i(vm)'])
    text, ok = quiet(t, i*Q1_MAX)
    return f'U11 at plug-in, Q1 on, C31 at {volts:.1f} V', text, ok


def wake(args):
    """Discharge FET off at first contact. R64 charges C31 until V- is 1.3 V below BAT."""
    voc, leak = args
    t, (v,) = spice(f"""
V1 cell 0 {voc}
R64 cell vbat 2.2k
C1 vbat 0 {POLY + 2*C10} ic=0
Rl vbat 0 {voc/leak}""", 'tran 1m 4 0 1m uic', ['v(vbat)'])
    # Upper limit of the start voltage is not specified. Ask for 1.3 V plus half a volt.
    on = v > 1.8
    return (f'U11 wake-up through R64, {voc} V cell, {leak*1e6:.0f} uA leakage',
            f'VBAT {v[-1]:.2f} V, 1.8 V after {t[np.argmax(on)]*1e3:.0f} ms', on[-1] and t[np.argmax(on)] < 1)


def usb_plug(_):
    """Undamped worst case without the D4 clamp."""
    t, (v, en) = spice("""
V1 src 0 pwl(0 0 1u 0 1.1u 5.5)
R1 src a 150m
L1 a vbus 1u
C9 vbus 0 0.8u
R57 vbus en 2k
R56 en 0 2k
RL vbus 0 1k""", 'tran 20n 100u 0 20n uic', ['v(vbus)', 'v(en)'])
    return ('USB plug-in at 5.5 V, 1 uH cable', f'VBUS {v.max():.1f} V (U4 IN 28 V), '
            f'USB_EN {en.max():.1f} V (U9 7 V)', v.max() < 26 and en.max() < 6.5)


def switch_on(args):
    """U7 slews C13/C14/C17, then C22 and C25 through the boost and D2 diodes."""
    voc, path, slew = args
    t, (vbat, i, sw) = spice(f"""
V1 cell 0 {voc}
Vm cell a 0
R1 a vbat {path}
C1 vbat 0 {2*C10} ic={voc}
Rp vbat p {ESR}
C31 p 0 {POLY} ic={voc}
Vr ramp 0 pwl(0 0 0.1m 0 {1e-4 + 6/slew} 6)
Bsw vbat sw i = min((v(vbat)-v(sw))/5m, max(0, 300*(v(ramp)-v(sw))))
Csw sw 0 {2*C22 + C10} ic=0
Rs sw 0 122k
RL2 sw lx 10m
.model body d(is=1e-9 n=1 rs=10m)
.model sch d(is=3e-5 n=1.1 rs=30m)
D1 lx v5 body
Rq v5 q {ESR}
Cq q 0 {POLY} ic=0
C5 v5 0 {3*C22} ic=0
R5 v5 0 50
D2 v5 hold sch
Rh hold h {ESR}
Ch h 0 {POLY + C10} ic=0""", 'tran 2u 12m 0 2u uic', ['v(vbat)', 'i(vm)', 'v(sw)'])
    dip = vbat.min()
    return (f'U7 turn-on {voc} V, {path*1e3:.0f} mOhm, {slew/1e3:.1f} V/ms',
            f'{i.max():.1f} A peak, VBAT dips to {dip:.2f} V' + ('' if dip > 3.08 else ', U8 resets'),
            i.max() < 8 and (dip > 3.08 or voc < 3.5) and quiet(t, i*Q1_MAX)[1])


def switch_off(qod):
    """U7 opens at 4.2 V. PG sinks VBAT_SW through R50. The N variant has no 218 ohm discharge."""
    t, (sw, en) = spice(f"""
Csw sw 0 {54e-6} ic=4.2
R32 sw 0 122k
R50 sw en 10k
Rpg en 0 200
Ren en 0 850k
{'Rq sw 0 218' if qod else ''}""", 'tran 1m 3 0 1m uic', ['v(sw)', 'v(en)'])
    gone = t[np.argmax(sw < .5)]
    return (f'U7 turn-off, {"DMLT with discharge" if qod else "NDMLT without discharge"}',
            f'VBAT_SW below 0.5 V after {gone*1e3:.0f} ms, BOOST_EN at most {en[1:].max():.2f} V',
            en[1:].max() < .4 and sw[-1] < .5)


def boost(voc, path, load, ceramic, drive=None, step=0.):
    """Averaged current-mode boost. The energy term of L gives the right half-plane zero.

    drive sets COMP to a fixed voltage and leaves the loop open for the AC run.
    """
    loop = 'Rb comp ctl 1' if drive is None else f'Vi ctl 0 dc {drive} ac 1'
    # Servos draw constant current. The AC run uses the datasheet's resistive load,
    # which has a single operating point. Constant current also allows a collapsed one.
    draw = (f'Bl vo 0 i = {load} + {step}*(time > 1m)*(time < 4m)' if drive is None
            else f'Rl vo 0 {VOUT/load}')
    return f"""
V1 cell 0 {voc}
R1 cell vin {path}
C1 vin 0 {2*C22 + C10}
Rp vin p {ESR}
C31 p 0 {POLY}
Bref ref 0 v = min(15, max(0, {KCOMP}*(v(ctl)-0.55)))
Rf ref il 1k
Cf il 0 {1/(2*np.pi*1e3*1e5)}
Bdi dil 0 v = {L2}*{2*np.pi*1e5}*(v(ref)-v(il))
Bin vin 0 i = v(il)
Bout 0 vo i = v(il)*(v(vin) - v(dil) - 25m*v(il))/max(1, v(vo))
Rq vo q {ESR}
C22 q 0 {POLY}
Cc vo 0 {ceramic}
{draw}
R41 vo fb {R41}
R42 fb 0 {R42}
Bg 0 comp i = 20u*tanh({GM/20e-6}*({VREF}-v(fb)))
Ro comp 0 10meg
R43 comp rc 100k
C20 rc 0 3.3n
C21 comp 0 47p
Dhi comp hi clamp
Vhi hi 0 1.88
.model clamp d(is=1e-9 n=0.05)
.nodeset v(vo)={VOUT} v(vin)={voc*.95} v(comp)=0.8 v(ctl)=0.8 v(il)=2 v(ref)=2 v(fb)={VREF}
{loop}"""


def margin(args):
    voc, path, load, ceramic = args
    watts = VOUT*load
    vin = voc - path*watts/voc
    for _ in range(50):
        amps = (watts + .025*(watts/vin)**2)/vin
        vin = voc - path*amps
    f, (fb,) = spice(boost(voc, path, load, ceramic, .55 + amps/KCOMP), 'ac dec 100 10 1e6', ['v(fb)'])
    s = 2j*np.pi*f
    comp = -GM*fb/(1/10e6 + 1/(100e3 + 1/(s*3.3e-9)) + s*47e-12)
    gain, phase = 20*np.log10(abs(comp)), np.unwrap(np.angle(comp))
    phase = np.degrees(phase)
    # Plant DC gain of a current source into R/2 proves the operating point is the regulated one.
    dc = KCOMP*vin/VOUT*VOUT/load/2*VREF/VOUT
    assert .6 < abs(fb[0])/dc < 1.2, f'wrong operating point, gain {abs(fb[0]):.2f} instead of {dc:.2f}'
    k = np.argmax(gain < 0)
    # comp is the loop gain including the inversion, so instability is at 0 deg.
    phase -= 360*np.round((phase[k] - 90)/360)
    pm = phase[k]
    below = np.where(phase[k:] <= 0)[0]
    gm = -gain[k + below[0]] if len(below) else np.inf
    # TPS61288 equation 12, which ignores ESR: the simulated value has to be in its range.
    rule = 100e3*vin/VOUT*VREF*GM*KCOMP/(2*np.pi*VOUT*(POLY + ceramic))
    assert .7 < f[k]/rule < 1.6, f'crossover {f[k]:.0f} Hz against {rule:.0f} Hz by datasheet'
    return (f'boost loop {voc} V, {load:.2f} A, {ceramic*1e6:.0f} uF ceramic',
            f'crossover {f[k]/1e3:.1f} kHz, phase margin {pm:.0f} deg, gain margin {gm:.0f} dB', pm > 45 and gm > 10)


def load_step(args):
    voc, path, base, step = args
    t, (vo, vin) = spice(boost(voc, path, base, 3*C22, step=step), 'tran 2u 7m 0 2u', ['v(vo)', 'v(vin)'])
    on = t > .9e-3
    assert abs(vo[on][0] - VOUT) < .05, 'not in regulation before the step'
    return (f'5 V rail step {base:.2f} to {base + step:.2f} A at {voc} V, {path*1e3:.0f} mOhm',
            f'{vo[on].min():.2f} to {vo[on].max():.2f} V, U5 input {vin[on].min():.2f} V',
            vo[on].min() > 4.6 and vo[on].max() < 5.5 and vin[on].min() > 3.08)


def rise(args):
    """400 kHz I2C permits 300 ns from 30 to 70 percent and 3 mA sink."""
    name, pull, cap, sink = args
    ns = .8473*pull*cap*1e9
    return f'I2C rise {name}', f'{ns:.0f} ns, {sink*1e3:.1f} mA low-level sink', ns < 300 and sink < 3e-3


def run(job):
    return job[0](job[1])


JOBS = [
    (battery_plug, 150e-9), (battery_plug, 400e-9), (usb_plug, None),
    # C12 = 100 nF gives 0.7 V/ms (TPS22990 equation 1). Twice that covers tolerance.
    (switch_on, (4.2, .05, .7e3)), (switch_on, (4.2, .05, 1.4e3)),
    (switch_on, (3.7, .08, .7e3)), (switch_on, (3.5, .08, .7e3)), (switch_on, (3.3, .08, .7e3)),
    (protected_plug, 0.), (protected_plug, 1.3),
    (wake, (4.2, 50e-6)), (wake, (3.3, 50e-6)), (wake, (3.3, 300e-6)),
    (switch_off, True), (switch_off, False),
    *[(margin, (voc, .05, load, cer)) for voc in (4.2, 3.7, 3.3) for load in (.5, 2.7, 2.7 + HEAD_LIMIT) for cer in (30e-6, 66e-6)],
    (load_step, (3.7, .05, .5, .6)), (load_step, (3.7, .05, .5, 1.5)), (load_step, (3.7, .08, 1., .6)),
    # The same start and stop steps with the head drawing its limit.
    (load_step, (3.7, .05, .5 + HEAD_LIMIT, 1.5)), (load_step, (3.7, .08, 1. + HEAD_LIMIT, .6)),
    (rise, ('mainboard bus', 4.7e3, 60e-12, 3.3/4.7e3)),
    (rise, ('ToF cable bus', 4.7e3, 70e-12, 3.3/4.7e3 + 1.8/2.2e3 + 3/4.7e3)),
]


def main():
    # One fresh process per job, because libngspice keeps global state.
    with ProcessPoolExecutor(min(4, os.cpu_count() or 1), max_tasks_per_child=1) as pool:
        results = list(pool.map(run, JOBS))
    for name, value, ok in results:
        print(f'{"ok  " if ok else "FAIL"} {name:52} {value}')
    failed = [r[0] for r in results if not r[2]]
    if failed:
        raise SystemExit(f'{len(failed)} of {len(results)} outside limits')
    print(f'{len(results)} scenarios inside limits. Bench qualification stays open.')


if __name__ == '__main__':
    main()
