"""A4 power chain as one time-stepped model: cell, U11/Q1, U8, U7, U5, D2, U6, ESP32 and USB.

    .venv/bin/python track-b-sim/power_chain.py            (numpy)

pcba_spice.py checks single stages in detail. This model connects their thresholds and delays, so
it shows sequences: start, brown-out cycling, USB plug and unplug, protection trip and recovery.
Averaged converters and datasheet numbers. Load currents are estimates, none is measured.
"""
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, replace
import os

from pcba_spice import C10, C22, ESR, POLY, VOUT

DT = 4e-6
CSW, C5, CHOLD = 2*C22 + C10, POLY + 3*C22, POLY + C10
MS = 1e-3


@dataclass
class Case:
    name: str = ''
    voc: float = 3.7
    path: float = .05             # Cell, leads, F1 and copper, without Q1
    rq: float = 6e-3              # Q1, both FETs
    end: float = .6
    plug: bool = False            # Battery contact at t = 0 with empty capacitors
    run: tuple = ((0., 1),)       # Switch J6: (time, closed)
    usb: tuple = ()               # (time, plugged)
    idle: float = .05             # A per servo without a command (power_1s.py)
    servo_uf: float = 0.          # Total input capacitance of 22 servos
    start: tuple = ()             # (time, servos, A each, duration)
    short: tuple = ()             # (time, ohm on the 5 V rail, duration)
    vth: float = 3.08             # U8 falling threshold, +-2 %
    hyst: float = .012
    reset: float = .2             # U8 release delay, 0.13 to 0.27 s
    ocd: float = .100             # U11 +-15 mV
    ocd_t: float = 20e-3
    scd: float = .5
    scd_t: float = 250e-6
    uvp: float = 2.8
    uvp_t: float = .144
    eta: float = .93
    limit: float = 15.            # U5 switch current limit
    c12: float = 100e3            # pF at U7 CT
    div: float = 4e3              # R56 + R57, discharges C9 after USB is unplugged


def at(schedule, t, default=0):
    for when, value in schedule:
        if t >= when:
            default = value
    return default


def simulate(c):
    vb = vc = 0. if c.plug else c.voc
    vsw = v5 = vh = v3 = en = 0.
    dsg, u8, u7, on = not c.plug, not c.plug, False, False
    # TPS22990 equations 1 and 2, with CT in pF and the result in us.
    slew = .8*c.voc/((.011*c.voc + .002)*c.c12 + 4.7*c.voc + 7.8)*1e6
    pg_t = ((.013*c.voc + .04)*c.c12 + 4.7*c.voc + 129)*1e-6
    ramp = pg = ss = ss6 = 0.
    buck = u9 = u4 = False
    lost = 1.
    under = over = ocd = scd = uvp = rev = good = u9_wait = 0.
    vbus, share, boot = 0., 0., None
    c5 = C5 + c.servo_uf*1e-6
    log = dict(vb=9., i=0., starts=0, trips=0, uvps=0, boots=0, browns=0, resets=0, v5=9., up=None,
               run=0., i9=0., why='', sense=0., first=None, alive=False)
    n = round(c.end/DT)
    changes = sorted({0.} | {x[0] for x in (*c.run, *c.usb)})
    closed = plugged = 0
    for k in range(n):
        t = k*DT
        if changes and t >= changes[0]:
            changes.pop(0)
            closed, plugged = at(c.run, t), at(c.usb, t)
        # U8 releases RUN after the delay and pulls it low about 30 us after an undervoltage.
        if vb < c.vth:
            under += DT
            over = 0.
            if under > 30e-6 and u8:
                u8 = False
                log['resets'] += 1
        elif vb > c.vth*(1 + c.hyst):
            under, over = 0., over + DT
            u8 = u8 or over > c.reset
        run = closed and u8 and vb > 1.1
        if run and not u7:
            u7, on, ramp, pg, ss = True, False, 0., 0., 0.
            log['starts'] += 1
        elif not run:
            u7 = on = False
            pg = ss = 0.
        log['run'] += DT*run

        # 5 V rail loads. Servo electronics start at about 3 V.
        i5 = 0.
        if v5 > 3.:
            i5 = 22*c.idle*min(1., (v5 - 3)/.5)
            for when, count, amps, span in c.start:
                if when <= t < when + span:
                    i5 += count*(amps - c.idle)*min(1., v5/5)
        if c.short and c.short[0] <= t < c.short[0] + c.short[2]:
            i5 += v5/c.short[1]
        # D2 and U6. The buck draws constant power.
        i2 = max(0., (v5 - vh - .25)/(.06 + DT/c5 + DT/CHOLD))
        i5 += i2
        buck = vh > (3.06 if buck else 3.5)
        i3 = 0.
        if v3 > 1.:
            i3 = .04
            if boot is not None:
                age = t - boot
                # Boot, then radio calibration and transmit peaks on top of the running CPU.
                i3 = .1 if age < .05 else .5 if age % .02 < .004 else .2
        if buck:
            ss6 = min(3.3, ss6 + DT*3.3/4e-3)
            new = max(v3 - i3*DT/36e-6, min(ss6, vh - .15))
            i6 = max(0., v3*(i3 + 36e-6*(new - v3)/DT)/(.88*max(vh, 1.)))
        else:
            ss6, i6, new = 0., 0., max(0., v3 - i3*DT/36e-6)
        v3 = new
        en += (v3 - en)*DT/(10e-3 if v3 > en else 1e-3)
        if boot is None and en > .75*3.3 and v3 > 3.:
            boot = t
            log['boots'] += 1
            log['first'] = log['first'] or t
        elif boot is not None and (v3 < 2.7 or en < .25*3.3):
            boot = None
            log['browns'] += 1

        # USB. U4 feeds OUT from IN at 4.4 V, or connects OUT to the battery in both directions.
        vbus = 5. if plugged else vbus*(1 - DT/(c.div*1e-6))
        if not plugged and vbus > 4.4:
            vbus = 4.4
        # Input valid 1.2 ms after VBUS rises. The OUT regulator stays on for 20 ms after VBUS falls,
        # so OUT and the battery are connected only after that.
        valid = vbus > max(3.3, vb + .08)
        good, lost = (good + DT, 0.) if valid else (0., lost + DT)
        u4 = good > 2e-3 or (u4 and lost < 20e-3)
        want = vbus > (1.32 if u9_wait else 2.2)
        u9_wait = u9_wait + DT if want else 0.
        enabled = u9_wait > 1e-3
        i9 = supplement = 0.
        if enabled:
            r = .135 + (.0 if u9_wait > 3e-3 else 1.*(3e-3 - u9_wait)/2e-3)
            if u4:
                i9 = min(.8, max(0., (4.4 - vh)/(r + DT/CHOLD)))
                if not valid:
                    i9 = supplement = max(0., min(i9, (vb - .05 - vh)/(r + DT/CHOLD)))
                elif i9 > .45:
                    supplement = max(0., min(i9, (vb - .05 - vh)/(r + DT/CHOLD)) - .45)
                    i9 = .45 + supplement
                rev = 0.
            else:
                i9 = min(.8, (vb - vh)/(r + .05 + DT/CHOLD))
                # Reverse blocking after 3 to 7 ms, until the output is below the input again.
                rev = rev + DT if vh - vb > .135 else (0. if vh < vb else rev)
                if rev > 5e-3:
                    i9 = 0.
                supplement = i9
        if i9 < log['i9']:
            log['i9'], log['t9'] = i9, t
        vh = max(0., vh + DT*(i2 + i9 - i6)/CHOLD)

        # U5 and the body diode of its high-side FET.
        body = max(0., (vsw - v5 - .7)/(.05 + DT/c5))
        io = iin = 0.
        if on and pg > pg_t and vsw > 1.9:
            ss = min(VOUT, ss + DT*VOUT/3e-3)
            share += (i5 - share)*DT/40e-6
            if v5 < ss + .05 and ss > vsw - .5:
                io = max(0., share + c5*(ss - v5)/40e-6 + c5*VOUT/3e-3*(ss < VOUT))
                io = min(io, c.limit*.85*c.eta*vsw/max(v5, vsw))
                iin = io*max(v5, vsw)/(c.eta*vsw)
                body = body if v5 < vsw - .8 else 0.
        else:
            share = 0.
        v5 = max(0., v5 + DT*(io + body - i5)/c5)
        load = iin + body
        pg += DT*u7

        # VBAT node: cell branch, C31 behind its ESR, U7 with the switch-side capacitors.
        rs = c.path + c.rq if dsg else 2200.
        g, amps = 1/rs + 1/ESR, c.voc/rs + vc/ESR - supplement - 50e-6*(vb > .5)
        if on:
            vb = (amps - load + CSW*vsw/DT)/(g + CSW/DT)
            vsw = max(0., vb)
        elif u7:
            ramp += DT*slew
            target = max(vsw, min(ramp, vb))
            i7 = CSW*(target - vsw)/DT + load
            vsw = target
            vb = (amps - i7)/g
            on = vsw >= vb - .02
        else:
            vb = amps/g
            vsw = max(0., vsw - DT*(load + vsw/9.3e3)/CSW)
        vb = max(0., vb)
        vc += DT*(vb - vc)/ESR/POLY
        i = (c.voc - vb)/rs

        # U11 in the pack return. R64 bypasses the discharge FET with 2.2 kohm.
        if dsg:
            sense = i*c.rq
            ocd = ocd + DT if sense > c.ocd else 0.
            scd = scd + DT if sense > c.scd else 0.
            uvp = uvp + DT if vb + sense < c.uvp else 0.
            if ocd > c.ocd_t or scd > c.scd_t or uvp > c.uvp_t:
                dsg = False
                log['why'] = 'SCD' if scd > c.scd_t else 'OCD' if ocd > c.ocd_t else 'UVP'
                log['uvps' if log['why'] == 'UVP' else 'trips'] += 1
                ocd = scd = uvp = off = 0.
            if t > 1e-3 or not c.plug:
                log['i'], log['sense'] = max(log['i'], i), max(log['sense'], sense)
        else:
            off = off + DT if 't_off' in log else 0.
            log['t_off'] = True
            if vb > 1.3 and off > 8e-3 and c.voc > c.uvp + .1:
                dsg = True
                del log['t_off']
        if log['up'] is None and v5 > 4.8:
            log['up'] = t
        if log['up'] is not None:
            log['v5'] = min(log['v5'], v5)
            log['vb'] = min(log['vb'], vb)
        elif u7:
            log['vb'] = min(log['vb'], vb)
    log['alive'] = boot is not None
    log['end5'], log['endb'], log['dsg'] = v5, vb, dsg
    return log


def show(c, r):
    return (f'{c.name:50} starts {r["starts"]}, U8 {r["resets"]}, U11 {r["trips"]}{" "+r["why"] if r["why"] else ""}, '
            f'ESP boots {r["boots"]} drops {r["browns"]}, VBAT min {r["vb"]:.2f}, pack {r["i"]:.1f} A, '
            f'5 V {"min %.2f" % r["v5"] if r["up"] is not None else "never"}'
            + (f', U9 back {-r["i9"]:.1f} A at {r["t9"]*1e3:.0f} ms' if r['i9'] < -.05 else ''))


def steady(r):
    """One start, no reset, no trip and a running ESP32 at the end."""
    return r['starts'] == 1 and not r['resets'] and not r['trips'] and r['boots'] == 1 and r['alive']


def startup():
    base = Case()
    out = []
    for voc, path in ((4.2, .05), (3.7, .05), (3.7, .08), (3.5, .08)):
        out.append(replace(base, name=f'switch on, {voc} V, {path*1e3:.0f} mOhm', voc=voc, path=path))
    out += [
        replace(base, name='switch on, 3.7 V, 1 mF in the servos', path=.08, servo_uf=1000),
        replace(base, name='switch bounces for 8 ms', path=.08,
                run=((0., 1), (1*MS, 0), (2*MS, 1), (3.5*MS, 0), (4*MS, 1), (7*MS, 0), (8*MS, 1))),
        replace(base, name='off for 50 ms, on again', path=.08, run=((0., 1), (.2, 0), (.25, 1)), end=.8),
        replace(base, name='battery plugged with the switch closed', plug=True, end=1.4),
    ]
    return out


def usb():
    base = Case(end=.9)
    out = []
    for voc in (4.2, 3.7, 3.5):
        out += [replace(base, name=f'USB in and out while running, {voc} V', voc=voc, path=.08, usb=((.3, 1), (.6, 0))),
                replace(base, name=f'USB first, then switch on, {voc} V', voc=voc, path=.08, usb=((0., 1),), run=((.3, 1),)),
                replace(base, name=f'switch off on USB, {voc} V', voc=voc, path=.08, usb=((.2, 1),), run=((0., 1), (.5, 0)))]
    return out


# U11 and Q1 at the end that trips early, and at the end that trips late.
EARLY = dict(ocd=.085, ocd_t=16e-3, scd=.4, scd_t=125e-6, rq=8e-3)
LATE = dict(ocd=.115, ocd_t=24e-3, scd=.6, scd_t=375e-6, rq=4.6e-3)


def protection():
    base = Case(voc=4.2, path=.03, end=1.2, eta=.90)
    out = []
    for name, limits in (('early', EARLY), ('late', LATE)):
        out += [replace(base, name=f'{name} U11, {n} servos start together', start=((.25, n, .6, .25),), **limits)
                for n in (6, 9, 12, 22)]
        out += [replace(base, name=f'{name} U11, 5 V shorted by {ohm} ohm for 100 ms', short=(.25, ohm, .1), **limits)
                for ohm in (.5, .05)]
        out.append(replace(base, name=f'{name} U11, short stays', short=(.25, .05, 9.), **limits))
        out.append(replace(base, name=f'{name} U11, cell at 2.70 V', voc=2.7, **limits))
    return out


def job(c):
    return c, simulate(c)


def main():
    with ProcessPoolExecutor(min(6, os.cpu_count() or 1)) as pool:
        print('Start')
        for c, r in pool.map(job, startup()):
            print(' ', show(c, r))
            assert r['alive'] and not r['resets'] and not r['trips'], c.name
        print('USB')
        for c, r in pool.map(job, usb()):
            print(' ', show(c, r))
            assert r['boots'] == 1 and r['alive'] and not r['resets'] and r['i9'] > -2.5, c.name
        print('Largest total servo input capacitance that still starts, at 80 mOhm')
        sizes = range(200, 3400, 200)
        for voc in (3.5, 3.7, 4.2):
            good = [c.servo_uf for c, r in pool.map(job, [Case(voc=voc, path=.08, servo_uf=u, end=.3) for u in sizes])
                    if steady(r)]
            print(f'  {voc} V: {max(good, default=0)} uF')
        print('Protection at the tolerance limits')
        for c, r in pool.map(job, protection()):
            print(' ', show(c, r))
            if ' 6 servos' in c.name or ' 9 servos' in c.name:
                assert steady(r), c.name
            if '100 ms' in c.name or '12 servos' in c.name:
                assert r['alive'] and r['end5'] > 4.7, c.name + ' does not recover'
        print('Nearly empty: starts in 1.5 s and share of the time RUN is high')
        cells = range(305, 350, 5)
        grid = [Case(voc=v/100, path=p, idle=i, end=1.5) for p, i in ((.05, .01), (.05, .05), (.08, .01), (.08, .05))
                for v in cells]
        rows = list(pool.map(job, grid))
        print('  mOhm idle/servo ' + ''.join(f'{v/100:>10.2f}' for v in cells))
        for k in range(0, len(rows), len(cells)):
            c = rows[k][0]
            print(f'  {c.path*1e3:4.0f} {c.idle*1e3:5.0f} mA   '
                  + ''.join(f'{r["starts"]*bool(r["run"]):4}x{r["run"]/c.end:5.0%}' for c, r in rows[k:k+len(cells)]))
    print('Sequences hold in the model. Bench qualification stays open.')


if __name__ == '__main__':
    main()
