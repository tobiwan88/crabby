"""A1 constant-power pulse screen. All load and path estimates need measurements."""
import json
import math
from pathlib import Path

VOUT = .6 * (1 + 73.2 / 10)
EFF = .90
# Q2 at 2.5 V drive, R53 at +1%, assumed PCB path. Screen at 25 C.
SENSE_MOHM = 6.10 + 5.05 + 5.5
UV = 3.08  # TLV803EA30 typical falling threshold at J4


def pulse(voc, ohms, starts, margin=1., rail=VOUT, efficiency=EFF):
    # Lump cell + PCM + wiring + board path at boost input. This pessimistically
    # applies board drop to the supervisor as well. Choose the high voltage root.
    load = .50 + (22-starts)*.05 + starts*.60
    load *= margin
    watts = rail * load / efficiency
    disc = voc*voc - 4*ohms*watts
    if disc < 0:
        return load, None, None, None, 'collapse'
    vin = (voc + math.sqrt(disc))/2
    amps = watts/vin
    ripple = vin*(1-vin/rail)/(.8e-6 * 440e3)
    peak = amps + ripple/2
    flags = []
    for condition, reason in [(vin <= UV, 'UV'), (amps >= 10, 'switch'),
                              (peak >= 12, 'peak'), (load > 5, 'rail')]:
        if condition:
            flags.append(reason)
    return load, vin, amps, peak, '+'.join(flags) or 'screen'


def buffered(voc, path, count):
    load, vin, amps, peak, flag = pulse(voc, path, count, 1.25, 5.19, .85)
    if vin is None:
        return 'collapse'
    ok = flag == 'screen' and vin >= 3.30 and amps <= 5.0 and amps*SENSE_MOHM < 85
    return f'{load:.3f} A rail, {vin:.3f} V loaded, {amps:.2f} A input, {peak:.2f} A peak L, ' + (
        'candidate' if ok else 'reject')


def thermal():
    print(f'U9 path {SENSE_MOHM:.2f} mOhm at 25 C assumed, 85 mV crossing {85/SENSE_MOHM:.2f} A')
    for amps in (5., 8.27):
        print(f'{amps:g} A: Q2 {amps**2*.0061:.3f} W, R53 {amps**2*.00505:.3f} W, sense {amps*SENSE_MOHM:.1f} mV')
    # Steady-state sensitivity only. Two TI reference boards, no enclosure model.
    # Assigning ALL converter losses to U5 is a conservative screening case.
    print('Thermal screen at 40 C local ambient, 3.3 V loaded input, 4.992 V output')
    for load in (1., 1.6, 2.15, 2.7, 4.0):
        for eta in (.85, .90, .95):
            current = VOUT*load/(3.3*eta)
            loss = VOUT*load*(1/eta-1)
            print(f'5 V {load:.2f} A eta {eta:.0%}: U5 loss allowance {loss:.2f} W, '
                  f'Tj EVM {40+33.6*loss:.0f} C / standard {40+71.4*loss:.0f} C, '
                  f'U7 at 5.7 mOhm {40+51.4*.0057*current**2:.0f} C, '
                  f'L2 DC loss {current**2*.0085:.2f} W')
    for load in (.10,.20,.25,.30,.50):
        print(f'U6 {load:.2f} A at HOLD=4.6 V / 5.0 V, Tj '
              f'{40+184*1.3*load:.1f} / {40+184*1.7*load:.1f} C')
    print(f'U4 at 5.25 V to 3.0 V, 100 mA, Tj {40+63.5*2.25*.1:.1f} C')
    print('No transient duration, ambient rise, mutual heating or measured board theta included.')


if __name__ == '__main__':
    lo = .588*(1+7.32*.99/1.01)
    hi = .612*(1+7.32*1.01/.99)
    print(f'PWM static divider {VOUT:.3f} V, tolerance {lo:.3f} to {hi:.3f} V')
    print('Voc  mOhm starts  rail_A  Vin_V  pack_A  Lpeak_A  flags')
    for cell in (4.2, 3.7, 3.5, 3.3):
        for resistance in (30, 50, 80):
            for count in (0, 1, 3, 6, 9, 22):
                *numbers, result = pulse(cell, resistance/1000, count)
                values = ' '.join(f'{v:7.2f}' if v is not None else '      -' for v in numbers)
                print(f'{cell:.1f} {resistance:5} {count:5} {values}  {result}')
    # Rpath above already includes the protection path. Do not add this twice.
    print('Q2 at 25 C, R53 at +1%, assumed 5.5 mOhm copper')
    for count in (1, 3, 6):
        current = pulse(3.7, .05, count)[2]
        for rss in (2.80, 3.95, 6.10):  # 3.1 V typical/max, 2.5 V max
            mv = current*(rss + 5.05 + 5.5)
            print(f'{count} starts, Q2 {rss} mOhm, {mv:.1f} mV, '
                  f'{current**2*rss/1000:.2f} W Q2 loss, '
                  f'{"possible OCD" if mv >= 85 else "below 85 mV"}')
    # TI TPS61288 first-order CCM approximation at the design test point.
    ratio = 3.2/VOUT
    rhpz = VOUT/5 * ratio**2/(2*math.pi*1.2e-6)
    for uf in (300, 396.1, 726.1):
        fc = 100e3*ratio*.6*180e-6*13.5/(2*math.pi*VOUT*uf*1e-6)
        print(f'{uf:g} uF approximate crossover {fc:.0f} Hz, RHPZ/5 {rhpz/5:.0f} Hz')
    config = Path(__file__).resolve().parents[1] / "config/crabby.json"
    mah = json.loads(config.read_text())["pack"]["mah"]
    print(f'{mah} mAh at 92 mA ideally {mah/92:.2f} h before taper and losses')
    print('25% above total demand, 5.19 V high rail, 85% efficiency, 5 A input ceiling')
    for voc in (4.2, 3.7, 3.5):
        for path in (.05, .08):
            for count in (0,1,2,3,6):
                print(voc, path, count, buffered(voc,path,count))
    thermal()
    assert buffered(3.7,.08,1).endswith('candidate')
    assert buffered(3.7,.08,2).endswith('reject')
    assert buffered(3.5,.08,1).endswith('reject')
    assert pulse(3.7,.05,3)[-1] == 'screen'
    assert 'UV' in pulse(3.5,.08,6)[-1] or pulse(3.5,.08,6)[-1] == 'collapse'
