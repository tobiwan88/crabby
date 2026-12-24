# Crabby mainboard · Rev A4 · ESP32-S3 · 1S

**1S only**, 3.7 V nominal, 4.20 V charge target. Keep real cells disconnected. Bench qualification is open.

The design is [crabby.kicad_pro](crabby.kicad_pro). Connectivity and parts are in [pinout.csv](pinout.csv), [netlist.csv](netlist.csv), [bom.csv](bom.csv) and [testpoints.csv](testpoints.csv). [check.py](check.py) states the power and sensor contract.

- [Bench build and wiring](BUILD.md)
- [Factory questions and placement approval](JLCPCB.md)
- [Rules for design changes](AGENTS.md)

```sh
python3 verify.py                 # rules, netlist, pads, planes
python3 jlc_stock.py              # refresh stock snapshot
python3 quote.py                  # manufacturing/JLCPCB-A4
../../.venv/bin/python ir_drop.py                      # copper drop and via load
../../.venv/bin/python ../../track-b-sim/pcba_spice.py  # plug-in, inrush, boost loop, load steps
```

## Firmware notes

- Keep `PWM_OE` high until the PWM controller is initialised.
- `USB_PG_N` (GPIO7) and `CHG_N` (GPIO21) are open drain, active low. Enable the internal pull-ups and inhibit motion while either is low.
- Keep GPIO35–37 unused on N16R8.
- J8 (JST GH, 4 pins: GND, 5V, TX, RX) feeds the head module. UART on GPIO41 (out) and GPIO42 (in), 3.3 V. On a XIAO ESP32S3 Sense, TX goes to D7 and RX to D6. U10 limits it to about 0.8 A.

## Not provable in software

- Scope USB and battery plug-in: the protection values come from a simplified simulation.
- Measure OFF-state battery drain (C31, D5) and temperatures of U4, U5, U6 and L2.
- There is no onboard cell protection. Never use a bare cell.
- Firmware cannot cut the servo rail.
