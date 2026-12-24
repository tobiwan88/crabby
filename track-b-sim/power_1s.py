"""A4 constant-power pulse screen. All load and path estimates need measurements."""
import json
import math
from pathlib import Path

VOUT = .6 * (1 + 73.2 / 10)
EFF = .90
UV = 3.08  # TLV803EA30 typical falling threshold at VBAT
# Head on J8, fed from the 5 V rail: XIAO webcam peak (Seeed) and U10 limiter upper value.
HEAD_PEAK, HEAD_LIMIT = .35, .86


def pulse(voc, ohms, starts, margin=1., rail=VOUT, efficiency=EFF, head=0.):
    # Lump cell + PCM + wiring + board path at boost input. This pessimistically
    # applies board drop to the supervisor as well. Choose the high voltage root.
    load = .50 + (22-starts)*.05 + starts*.60
    load = load*margin + head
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


def buffered(voc, path, count, head=0.):
    load, vin, amps, peak, flag = pulse(voc, path, count, 1.25, 5.19, .85, head)
    if vin is None:
        return 'collapse'
    ok = flag == 'screen' and vin >= 3.30 and amps <= 5.0
    return f'{load:.3f} A rail, {vin:.3f} V loaded, {amps:.2f} A input, {peak:.2f} A peak L, ' + (
        'candidate' if ok else 'reject')


# Q1 CSD87313DMS, both FETs in series. Typical 25 C at 3.5 V gate, maximum hot.
Q1_TYP, Q1_MAX = .0052, .0080
OCD_MIN, OCD_TYP, OCD_MAX = .085, .100, .115  # U11 BQ29700 over-current threshold


def protection():
    print(f'U11 discharge trip {OCD_MIN/Q1_MAX:.0f} A worst case, {OCD_TYP/Q1_TYP:.0f} A typical, '
          f'{OCD_MAX/.0046:.0f} A at most, 16 to 24 ms')
    for amps in (5., 7., 8.):
        for ohms in (Q1_TYP, Q1_MAX):
            loss = ohms*amps**2
            print(f'Q1 {amps:.0f} A at {ohms*1e3:.1f} mOhm: {amps*ohms*1e3:.0f} mV, {loss:.2f} W, '
                  f'+{45*loss:.0f} K on 1 in2 copper to +{125*loss:.0f} K on minimum pads')
    # 8 A has to stay below the lowest threshold, also hot.
    assert 8*Q1_MAX < .8*OCD_MIN


def thermal():
    # Steady-state sensitivity only. Two TI reference boards, no enclosure model.
    # Assigning ALL converter losses to U5 is a conservative screening case.
    print('Thermal screen at 40 C local ambient, 3.3 V loaded input, 4.992 V output')
    for load in (1., 1.6, 2.15, 2.7, 2.7+HEAD_PEAK, 2.7+HEAD_LIMIT, 4.0):
        for eta in (.85, .90, .95):
            current = VOUT*load/(3.3*eta)
            loss = VOUT*load*(1/eta-1)
            print(f'5 V {load:.2f} A eta {eta:.0%}: U5 loss allowance {loss:.2f} W, '
                  f'Tj EVM {40+33.6*loss:.0f} C / standard {40+71.4*loss:.0f} C, '
                  f'U7 at 5.7 mOhm {40+51.4*.0057*current**2:.0f} C, '
                  f'L2 DC loss {current**2*.0085:.2f} W')
    for load in (.10,.20,.25,.30,.50):
        ploss = 3.273 * load * (1.0 / 0.89 - 1.0)
        print(f'U6 AP63200WU-7 {load:.2f} A (~89% eff, 3.8-32 V in), Tj {40+160*ploss:.1f} C')
    print(f'U4 BQ24074RGTR at 5.25 V to 3.0 V, 445 mA charge (805 mA typ ILIM, 9.07 h timer), Tj {40+44.5*2.25*.445:.1f} C')
    print('F1 S1206-FA-8.0A 6.7 mOhm DCR; no transient duration, ambient rise, mutual heating or measured board theta included.')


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
    # TI TPS61288 first-order CCM approximation at the design test point.
    ratio = 3.2/VOUT
    rhpz = VOUT/5 * ratio**2/(2*math.pi*1.2e-6)
    for uf in (440, 536.1, 866.1):
        fc = 100e3*ratio*.6*180e-6*13.5/(2*math.pi*VOUT*uf*1e-6)
        print(f'{uf:g} uF approximate crossover {fc:.0f} Hz, RHPZ/5 {rhpz/5:.0f} Hz')
    config = Path(__file__).resolve().parents[1] / "config/crabby.json"
    mah = json.loads(config.read_text())["pack"]["mah"]
    print(f'{mah} mAh at 445 mA ideally {mah/445:.2f} h before taper and losses')
    print('25% above total demand, 5.19 V high rail, 85% efficiency, 5 A input ceiling')
    for voc in (4.2, 3.7, 3.5):
        for path in (.05, .08):
            for count in (0,1,2,3,6):
                print(voc, path, count, buffered(voc,path,count))
    print('One servo start with the head on J8, same margins as above')
    for voc in (4.2, 3.7, 3.5):
        for path in (.05, .08):
            for head in (0., HEAD_PEAK, HEAD_LIMIT):
                print(voc, path, f'head {head:.2f} A', buffered(voc, path, 1, head))
    thermal()
    protection()
    assert buffered(3.7,.08,1).endswith('candidate')
    # Open finding: with the head streaming, a start exceeds the 5 A ceiling below a full cell.
    assert buffered(4.2,.05,1,HEAD_PEAK).endswith('candidate')
    assert buffered(3.7,.05,1,HEAD_PEAK).endswith('reject')
    assert buffered(3.7,.08,2).endswith('reject')
    assert buffered(3.5,.08,1).endswith('reject')
    assert pulse(3.7,.05,3)[-1] == 'screen'
    assert 'UV' in pulse(3.5,.08,6)[-1] or pulse(3.5,.08,6)[-1] == 'collapse'
